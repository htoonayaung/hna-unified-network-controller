"""HNA-007C3 secure continuous read-only lab discovery polling.

Stdlib only. Read-only show-command allowlist, bounded concurrency/timeouts,
no overlapping cycles, per-device exponential backoff, per-device/per-section
freshness + stale labels (last-known preserved), error taxonomy distinguishing
SSH availability from parser / unsupported-command errors, cycle metrics.

Disabled by default: runner requires explicit enable flag + credentials via
environment (never stored in repo). No router configuration commands.
"""
import hashlib, json, os, re, resource, select, shutil, sqlite3, subprocess, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

COMMANDS = {
    "device": "show version",
    "interfaces": "show ip interface brief",
    "ospf": "show ip ospf neighbor",
    "ted": "show mpls traffic-eng topology",
    "rsvp": "show ip rsvp interface",
    "tunnels": "show mpls traffic-eng tunnels brief",
}
SECTIONS = tuple(COMMANDS)
# Exact allowlist only: no prefixes, pipes, extra args, or chained commands.
ALLOWED_COMMANDS = frozenset(COMMANDS.values())
# Management IP allowlist: PNETLab R1-R10 only. Nothing else is ever dialed.
ALLOWED_MGMT_IPS = frozenset(f"172.31.250.{i}" for i in range(1, 11))

def is_allowed(cmd):
    return isinstance(cmd, str) and cmd in ALLOWED_COMMANDS

def validate_mgmt_ip(host):
    if host not in ALLOWED_MGMT_IPS:
        raise ValueError(f"management IP not allowlisted: {host!r}")
    return host

def now_iso():
    return datetime.now(timezone.utc).isoformat()

class SshUnavailable(Exception): pass
class UnsupportedCommand(Exception): pass
class ParseError(Exception): pass
class IncompleteOutput(Exception): pass  # truncated/timed-out/partial: never healthy

# ---------------- parsers (normalized, schema 1.1 compatible) ----------------
def parse_section(section, raw):
    if "% Invalid" in raw or "% Ambiguous" in raw or "% Incomplete" in raw:
        raise UnsupportedCommand(section)
    if section == "device":
        v = re.search(r"Version ([\w.()]+)", raw)
        h = re.search(r"(\S+) uptime is", raw)
        if not v or not h:
            raise IncompleteOutput("device: version/hostname missing (partial output?)")
        return {"hostname": h.group(1) if h else None,
                "os_version": v.group(1) if v else None, "vendor": "cisco_ios"}
    if section == "interfaces":
        rows = []
        for line in raw.splitlines():
            m = re.match(r"(\S+)\s+(\S+)\s+YES\s+\S+\s+(administratively down|up|down)\s+(\S+)\s*$", line)
            if m:
                rows.append({"name": m.group(1),
                             "ip": None if m.group(2) == "unassigned" else m.group(2),
                             "status": m.group(3).strip(), "protocol": m.group(4)})
        if not rows:
            raise ParseError("interfaces: none parsed")
        return rows
    if section == "ospf":
        if "Neighbor ID" not in raw:
            raise IncompleteOutput("ospf: header missing (partial output?)")
        rows = []
        for line in raw.splitlines():
            m = re.match(r"(\S+)\s+\d+\s+(\S+)\s+\S+\s+(\S+)\s+(\S+)", line)
            if m and "FULL" in line:
                rows.append({"neighbor_id": m.group(1), "state": m.group(2),
                             "address": m.group(3), "interface": m.group(4)})
        return rows  # empty is valid (no neighbors), not a failure
    if section == "ted":
        try:
            from .ted_parser import parse_ted
        except ImportError:
            from hna.ted_parser import parse_ted
        ted = parse_ted(raw, observed_at=now_iso(), stale=False, provenance="live")
        links = ted["directed_links"]
        if not links or not ted["nodes"]:
            raise IncompleteOutput("ted: no nodes/links parsed")
        for l in links:
            if (l["resolution_status"] != "resolved" or not l["physical_link_id"]
                    or l["te_metric"] is None or l["physical_bw_kbps"] is None
                    or l["max_reservable_bw_global_kbps"] is None
                    or any(v is None for v in l["unreserved_bw_global_kbps"])
                    or any(v is None for v in l["allocated_bw_kbps"])):
                raise IncompleteOutput(
                    f"ted: incomplete link {l.get('directed_link_id')} "
                    f"status={l['resolution_status']} (partial/truncated output?)")
        ted["directed_link_count"] = len(links)
        ted["physical_link_count"] = len({l["physical_link_id"] for l in links})
        ted["node_count"] = len(ted["nodes"])
        return ted
    if section == "rsvp":
        if not any(l.lower().startswith("interface") for l in raw.splitlines()[:3]):
            raise IncompleteOutput("rsvp: header missing (partial output?)")
        rows = []
        for line in raw.splitlines()[1:]:
            p = line.split()
            if len(p) >= 5 and re.match(r"(Et|Gi|Fa|Te|Se|Lo)", p[0]):
                rows.append({"interface": p[0], "rsvp": p[1], "allocated": p[2],
                             "if_max": p[3], "flow_max": p[4]})
        return rows
    if section == "tunnels":
        rows = []
        for line in raw.splitlines():
            m = re.match(r"(HNA-\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", line)
            if m:
                rows.append({"name": m.group(1), "destination": m.group(2),
                             "up_if": None if m.group(3) == "-" else m.group(3),
                             "down_if": None if m.group(4) == "-" else m.group(4),
                             "state": m.group(5)})
        disp = re.search(r"Displayed.*", raw)
        if not disp:
            raise IncompleteOutput("tunnels: summary line missing (partial output?)")
        return {"tunnels": rows, "displayed": disp.group(0)}
    raise UnsupportedCommand(section)

# ---------------- SSH transport (lab profile, bounded) ----------------
def extract_command_output(raw, cmd):
    """Strip PTY echo/prompts/pager from interactive session output."""
    text = raw.replace("\r", "").replace("--More--", "")
    lines = text.splitlines()
    out = []
    for line in lines:
        stripped = line.strip()
        if stripped.endswith(cmd) or stripped.endswith("terminal length 0"):
            continue
        if re.fullmatch(r"\S+#", stripped):
            continue
        out.append(line)
    return "\n".join(out).strip() + ("\n" if out else "")

def build_ssh_args(host, user, known_hosts_path, connect_timeout=8):
    """Pinned host keys only. StrictHostKeyChecking=yes with a dedicated
    known_hosts; no /dev/null, no accept-new, no global fallback."""
    validate_mgmt_ip(host)
    if not known_hosts_path or not os.path.isfile(known_hosts_path):
        raise SshUnavailable("pinned known_hosts file missing; enroll host keys first")
    with open(known_hosts_path) as f:
        if not any(line.split()[:1] == [host] for line in f if line.strip() and not line.startswith("#")):
            raise SshUnavailable(f"no pinned host key for {host}; enroll first")
    return ["ssh", "-tt", "-o", f"ConnectTimeout={connect_timeout}",
            "-o", "StrictHostKeyChecking=yes",
            "-o", f"UserKnownHostsFile={known_hosts_path}",
            "-o", "GlobalKnownHostsFile=/dev/null",
            "-o", "HashKnownHosts=no",
            "-o", "PreferredAuthentications=password", "-o", "PubkeyAuthentication=no",
            "-o", "NumberOfPasswordPrompts=1",
            "-o", "KexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group-exchange-sha1",
            "-o", "HostKeyAlgorithms=+ssh-rsa",
            "-o", "Ciphers=+aes128-cbc,aes256-cbc,3des-cbc",
            f"{user}@{host}"]

class _Askpass:
    """Per-session askpass helper in a private 0700 temp dir (unpredictable
    path, 0700 helper), removed on exit. Password travels only in the ssh
    child's environment, never on disk, argv, or in logs."""
    def __init__(self, password):
        self.password = password; self.dir = None; self.path = None
    def __enter__(self):
        self.dir = tempfile.mkdtemp(prefix="hna-askpass-")
        os.chmod(self.dir, 0o700)
        fd, self.path = tempfile.mkstemp(dir=self.dir, prefix="askpass-")
        with os.fdopen(fd, "w") as f:
            f.write('#!/bin/sh\nprintf %s "$HNA_ASKPASS_PW"\n')
        os.chmod(self.path, 0o700)
        return self
    def env(self):
        return dict(os.environ, HNA_ASKPASS_PW=self.password,
                    SSH_ASKPASS=self.path, SSH_ASKPASS_REQUIRE="force", DISPLAY=":0")
    def __exit__(self, *exc):
        if self.dir:
            shutil.rmtree(self.dir, ignore_errors=True)
        self.password = None

def ssh_transport(host, user, password, known_hosts_path=None,
                  connect_timeout=8, command_timeout=20):
    """Return transport(cmd)->raw using an interactive OpenSSH session with
    pinned host keys. Session-local `terminal length 0` precedes the exact
    allowlisted show command (not a config change). Output is accepted only
    when the device prompt returns before the deadline; timeout, pager, or
    missing prompt raises IncompleteOutput so partial data is never healthy.
    Legacy algorithms are scoped to this lab invocation only."""
    validate_mgmt_ip(host)
    args = build_ssh_args(host, user, known_hosts_path, connect_timeout)
    def run(cmd):
        if not is_allowed(cmd):
            raise UnsupportedCommand(cmd)
        deadline = time.time() + command_timeout
        with _Askpass(password) as ask:
            try:
                proc = subprocess.Popen(args, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, env=ask.env())
            except OSError as e:
                raise SshUnavailable(f"ssh spawn {host}: {e}")
            state = {"pager": False, "prompt": False}
            def read_until_prompt():
                buf = b""; state["prompt"] = False
                while time.time() < deadline:
                    ready, _, _ = select.select([proc.stdout], [], [], 0.5)
                    if ready:
                        chunk = os.read(proc.stdout.fileno(), 65536)
                        if not chunk:
                            break
                        buf += chunk
                        if b"--More--" in buf:
                            state["pager"] = True
                            proc.stdin.write(b" "); proc.stdin.flush()
                            buf = buf.replace(b"--More--", b"")
                        if re.search(rb"\S+#\s*$", buf.rstrip()):
                            state["prompt"] = True; break
                    if proc.poll() is not None and not ready:
                        break
                return buf
            try:
                login = read_until_prompt()
                if not state["prompt"]:
                    text = login.decode(errors="ignore")
                    if "REMOTE HOST IDENTIFICATION HAS CHANGED" in text or "Host key verification failed" in text:
                        raise SshUnavailable(f"host_key_mismatch {host}")
                    if "Permission denied" in text:
                        raise SshUnavailable(f"auth_denied {host}")
                    raise IncompleteOutput(f"no login prompt from {host} (timeout/partial)")
                proc.stdin.write(b"terminal length 0\n"); proc.stdin.flush()
                read_until_prompt()
                if not state["prompt"]:
                    raise IncompleteOutput(f"no prompt after terminal length 0 on {host}")
                proc.stdin.write((cmd + "\n").encode()); proc.stdin.flush()
                raw = read_until_prompt().decode(errors="ignore")
                if not state["prompt"]:
                    raise IncompleteOutput(f"command output incomplete on {host}: {cmd}")
                if state["pager"]:
                    raise IncompleteOutput(f"pager seen on {host}: output may be truncated")
                try:
                    proc.stdin.write(b"exit\n"); proc.stdin.flush()
                    proc.wait(timeout=5)
                except Exception:
                    proc.kill()
            except (SshUnavailable, IncompleteOutput):
                proc.kill(); raise
            except (BrokenPipeError, OSError) as e:
                proc.kill(); raise SshUnavailable(f"ssh {host}: {e}")
        out = extract_command_output(raw, cmd)
        if not out.strip():
            raise IncompleteOutput(f"empty output {host}: {cmd}")
        if "% Invalid" in out or "% Ambiguous" in out:
            raise UnsupportedCommand(cmd)
        return out
    return run

def enroll_host_keys(hosts, known_hosts_path):
    """Explicit one-time TOFU enrollment (operator-run, never automatic in
    the polling path). Writes pinned keys atomically 0600 and returns
    SHA256 fingerprints for out-of-band verification against each router
    console before trusting them."""
    for h in hosts:
        validate_mgmt_ip(h)
    lines = []
    for h in hosts:
        # ssh-keyscan cannot negotiate legacy ssh-rsa host keys on modern
        # OpenSSH, so enrollment uses one explicit accept-new connection
        # into a throwaway file. This is TOFU and operator-invoked only;
        # the polling path itself always uses StrictHostKeyChecking=yes.
        fd, tmp_kh = tempfile.mkstemp(prefix="hna-enroll-"); os.close(fd)
        try:
            subprocess.run(["ssh", "-o", "StrictHostKeyChecking=accept-new",
                            "-o", f"UserKnownHostsFile={tmp_kh}",
                            "-o", "GlobalKnownHostsFile=/dev/null",
                            "-o", "HashKnownHosts=no", "-o", "BatchMode=yes",
                            "-o", "ConnectTimeout=8",
                            "-o", "HostKeyAlgorithms=+ssh-rsa",
                            "-o", "KexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group-exchange-sha1",
                            "-o", "Ciphers=+aes128-cbc,aes256-cbc,3des-cbc",
                            f"hna-enroll@{h}", "exit"],
                           capture_output=True, text=True, timeout=30)
            with open(tmp_kh) as f:
                got = [l.strip() for l in f if l.startswith(h + " ")]
        finally:
            if os.path.exists(tmp_kh): os.unlink(tmp_kh)
        if not got:
            raise SshUnavailable(f"host key enrollment failed for {h}")
        lines.extend(got)
    d = os.path.dirname(os.path.abspath(known_hosts_path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".known_hosts-")
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(lines) + "\n"); f.flush(); os.fsync(f.fileno())
    os.chmod(tmp, 0o600); os.replace(tmp, known_hosts_path)
    fps = {}
    for line in lines:
        r = subprocess.run(["ssh-keygen", "-lf", "-"], input=line + "\n",
                           capture_output=True, text=True, timeout=10)
        parts = r.stdout.split()
        fps[line.split()[0]] = parts[1] if len(parts) > 1 else "unknown"
    return fps

def write_snapshot_atomic(path, data):
    """Atomic JSON snapshot: temp file in same dir + fsync + os.replace +
    directory fsync. Readers never see a partial snapshot."""
    d = os.path.dirname(os.path.abspath(path)); os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".snapshot-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=1); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
        dfd = os.open(d, os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
    except BaseException:
        if os.path.exists(tmp): os.unlink(tmp)
        raise

# ---------------- poller ----------------
class Poller:
    def __init__(self, devices, transport_factory, interval=60, max_concurrent=3,
                 stale_after=180, db_path=None, backoff_base=60, backoff_max=900,
                 retention_cycles=1440, max_payload_bytes=5_000_000,
                 trust_registry=None):
        # bounded storage: keep newest retention_cycles cycles (default
        # 1440 = 24h at 60s); payloads are stored whole or rejected loudly,
        # never silently truncated. trust_registry (hna.trust/1 dict) makes
        # snapshot health fail-closed on non-console-verified devices.
        if retention_cycles < 1:
            raise ValueError("retention_cycles must be >= 1")
        self.retention_cycles = retention_cycles
        self.max_payload_bytes = max_payload_bytes
        self.trust_registry = trust_registry
        for d in devices:
            validate_mgmt_ip(d["mgmt_ip"])
        self.devices = devices  # [{id, mgmt_ip}]
        self.transport_factory = transport_factory
        self.interval, self.max_concurrent = interval, max_concurrent
        self.stale_after = stale_after
        self.backoff_base, self.backoff_max = backoff_base, backoff_max
        self._lock = threading.Lock()
        self.state = {}       # device_id -> {section: {status, collected_at, data, error, stale}}
        self.failures = {}    # device_id -> consecutive failure count
        self.next_due = {}    # device_id -> epoch (backoff)
        self.metrics = []
        self.db_path = db_path
        if db_path:
            self._db = sqlite3.connect(db_path, check_same_thread=False)
            self._db.execute("PRAGMA auto_vacuum=INCREMENTAL")
            self._db.execute("CREATE TABLE IF NOT EXISTS observations "
                             "(ts TEXT, device TEXT, section TEXT, status TEXT, payload TEXT, payload_bytes INT, payload_sha256 TEXT)")
            self._db.execute("CREATE TABLE IF NOT EXISTS cycles "
                             "(ts TEXT, duration_s REAL, ok INT, failed INT, cpu_s REAL, rss_mb REAL, db_bytes INT)")
            self._db.execute("CREATE TABLE IF NOT EXISTS snapshots "
                             "(ts TEXT, sha256 TEXT, healthy INT, payload TEXT)")
            self._db.commit()
        else:
            self._db = None

    def _collect_device(self, dev):
        did = dev["id"]
        transport = self.transport_factory(dev)
        result = {}
        ssh_down = False
        for section, cmd in COMMANDS.items():
            if ssh_down:
                result[section] = {"status": "ssh_unavailable", "collected_at": now_iso(),
                                   "data": None, "error": "ssh unavailable (skipped)"}
                continue
            try:
                raw = transport(cmd)
                data = parse_section(section, raw)
                result[section] = {"status": "ok", "collected_at": now_iso(),
                                   "data": data, "error": None}
            except SshUnavailable as e:
                ssh_down = True
                result[section] = {"status": "ssh_unavailable", "collected_at": now_iso(),
                                   "data": None, "error": str(e)[:200]}
            except UnsupportedCommand:
                result[section] = {"status": "unsupported", "collected_at": now_iso(),
                                   "data": None, "error": "unsupported command"}
            except ParseError as e:
                result[section] = {"status": "parse_error", "collected_at": now_iso(),
                                   "data": None, "error": str(e)}
            except IncompleteOutput as e:
                result[section] = {"status": "incomplete", "collected_at": now_iso(),
                                   "data": None, "error": str(e)[:200]}
        return did, result

    def run_cycle(self, force=False):
        """One polling cycle. Returns None if a cycle is already running
        (overlap prevention) unless force (tests)."""
        if not self._lock.acquire(blocking=False):
            return None
        try:
            start = time.time()
            cpu0 = resource.getrusage(resource.RUSAGE_SELF).ru_utime
            due = [d for d in self.devices
                   if force or self.next_due.get(d["id"], 0) <= start]
            skipped = [d["id"] for d in self.devices if d not in due]
            ok = failed = 0
            results_all = {}
            with ThreadPoolExecutor(max_workers=self.max_concurrent) as ex:
                for did, result in ex.map(self._collect_device, due):
                    results_all[did] = result
                    prev = self.state.get(did, {})
                    merged = {}
                    device_ok = all(s["status"] == "ok" for s in result.values())
                    for section, sec in result.items():
                        if sec["status"] == "ok":
                            merged[section] = {**sec, "stale": False}
                        elif section in prev and prev[section].get("data") is not None:
                            # preserve last-known, explicitly stale-labelled
                            merged[section] = {**prev[section], "stale": True,
                                               "last_status": sec["status"],
                                               "last_error": sec["error"],
                                               "last_attempt_at": sec["collected_at"]}
                        else:
                            merged[section] = {**sec, "stale": True}
                    self.state[did] = merged
                    if device_ok:
                        ok += 1
                        self.failures[did] = 0
                        self.next_due[did] = 0
                    else:
                        failed += 1
                        n = self.failures.get(did, 0) + 1
                        self.failures[did] = n
                        delay = min(self.backoff_max, self.backoff_base * (2 ** (n - 1)))
                        self.next_due[did] = start + delay
            duration = time.time() - start
            rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
            db_bytes = os.path.getsize(self.db_path) if self.db_path and os.path.exists(self.db_path) else 0
            metric = {"ts": now_iso(), "duration_s": round(duration, 2), "ok": ok,
                      "failed": failed, "skipped_backoff": skipped,
                      "cpu_s": round(resource.getrusage(resource.RUSAGE_SELF).ru_utime - cpu0, 3),
                      "rss_mb": round(rss_mb, 1), "db_bytes": db_bytes}
            self.metrics = (self.metrics + [metric])[-self.retention_cycles:]
            if self._db:
                snap = self.snapshot()
                payload = json.dumps(snap)
                try:
                    self._db.execute("BEGIN IMMEDIATE")
                    for did, result in results_all.items():
                        for section, sec in result.items():
                            payload = json.dumps(sec["data"])
                            nbytes = len(payload.encode())
                            if nbytes > self.max_payload_bytes:
                                raise ValueError(
                                    f"payload too large ({nbytes} > "
                                    f"{self.max_payload_bytes} bytes) for {did}/{section}; "
                                    "refusing to truncate")
                            self._db.execute(
                                "INSERT INTO observations VALUES (?,?,?,?,?,?,?)",
                                (sec["collected_at"], did, section, sec["status"],
                                 payload, nbytes,
                                 hashlib.sha256(payload.encode()).hexdigest()))
                    self._db.execute("INSERT INTO cycles VALUES (?,?,?,?,?,?,?)",
                                     (metric["ts"], metric["duration_s"], ok, failed,
                                      metric["cpu_s"], metric["rss_mb"], db_bytes))
                    self._db.execute("INSERT INTO snapshots VALUES (?,?,?,?)",
                                     (metric["ts"], hashlib.sha256(payload.encode()).hexdigest(),
                                      1 if snap["healthy"] else 0, payload))
                    self._prune_locked()
                    self._db.commit()
                except BaseException:
                    self._db.rollback(); raise
            return metric
        finally:
            self._lock.release()

    def _prune_locked(self):
        # bounded retention inside the cycle transaction: keep newest
        # retention_cycles snapshot timestamps across all tables
        rows = self._db.execute(
            "SELECT ts FROM snapshots ORDER BY ts DESC LIMIT 1 OFFSET ?",
            (self.retention_cycles,)).fetchall()
        if not rows:
            return
        cutoff = rows[0][0]
        for table in ("observations", "cycles", "snapshots"):
            self._db.execute(f"DELETE FROM {table} WHERE ts <= ?", (cutoff,))

    def freshness(self, at=None):
        at = at or time.time()
        out = {}
        for did, sections in self.state.items():
            out[did] = {}
            for section, sec in sections.items():
                try:
                    ts = datetime.fromisoformat(sec["collected_at"]).timestamp()
                    age = at - ts
                except Exception:
                    age = None
                out[did][section] = {"status": sec["status"], "age_s": round(age) if age is not None else None,
                                     "stale": bool(sec.get("stale")) or (age is not None and age > self.stale_after)}
        return out

    def snapshot(self):
        fresh = self.freshness()
        trust = None
        if self.trust_registry is not None:
            from .trust_gate import trust_status
            trust = trust_status(self.trust_registry,
                                 {d["id"] for d in self.devices})
        trust_ok = trust is None or (
            len(trust) == len(self.devices)
            and all(v["verified"] for v in trust.values()))
        healthy = trust_ok and bool(self.devices) and all(
            len(self.state.get(d["id"], {})) == len(SECTIONS) and
            all(sec["status"] == "ok" and not fresh[d["id"]][name]["stale"]
                for name, sec in self.state[d["id"]].items())
            for d in self.devices)
        ted = None
        for d in self.devices:
            sec = self.state.get(d["id"], {}).get("ted", {})
            if sec.get("status") == "ok" and sec.get("data"):
                ted = {"source_device": d["id"], "node_count": sec["data"].get("node_count"),
                       "directed_link_count": sec["data"].get("directed_link_count"),
                       "physical_link_count": sec["data"].get("physical_link_count")}
                break
        return {"schema": "1.1", "provenance": "live", "collected_at": now_iso(),
                "healthy": healthy, "health": "healthy" if healthy else "degraded",
                "stale_after_s": self.stale_after, "ted_summary": ted,
                "trust": trust, "trust_gate": ("console_verified" if trust_ok
                                               else "closed"),
                "devices": [{"id": d["id"], "mgmt_ip": d["mgmt_ip"],
                             "sections": self.state.get(d["id"], {})} for d in self.devices],
                "freshness": fresh, "metrics": self.metrics[-5:]}

    def run_scheduled(self, minutes, on_cycle=None, clock=time.time, sleep=time.sleep):
        """60s start-to-start scheduling: cycle starts are interval apart,
        never overlapping; an overrun is reported and the next cycle starts
        immediately (no catch-up burst). Returns list of cycle metrics."""
        deadline = clock() + minutes * 60
        next_start = clock(); out = []
        while True:
            wait = next_start - clock()
            if wait > 0:
                sleep(wait)
            start = clock()
            metric = self.run_cycle()
            if metric is None:
                metric = {"ts": now_iso(), "skipped_overlap": True}
            duration = clock() - start
            metric["scheduled_start_offset_s"] = round(start - (next_start), 3)
            metric["overrun_s"] = round(max(0.0, duration - self.interval), 3)
            out.append(metric)
            if on_cycle:
                on_cycle(metric, len(out))
            next_start = start + self.interval
            if next_start > deadline:
                break
            if clock() > next_start:
                next_start = clock()  # overrun: no burst catch-up
        return out

def reconcile_tunnels(snapshot_devices, design_intents):
    """design_intents: list of tunnel names expected. Returns observed vs intent."""
    observed = []
    for d in snapshot_devices:
        sec = d["sections"].get("tunnels", {})
        data = sec.get("data") or {}
        for t in data.get("tunnels", []):
            if t.get("down_if"):  # head-end only, avoid midpoint/tail duplicates
                observed.append(t["name"])
    observed = sorted(set(observed))
    return {"observed_heads": observed, "observed_count": len(observed),
            "design_intent_count": len(design_intents),
            "missing": sorted(set(design_intents) - set(observed)),
            "extra": sorted(set(observed) - set(design_intents))}
