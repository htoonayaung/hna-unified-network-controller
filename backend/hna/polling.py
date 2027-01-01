"""HNA-007A2 continuous read-only lab discovery polling.

Stdlib only. Read-only show-command allowlist, bounded concurrency/timeouts,
no overlapping cycles, per-device exponential backoff, per-device/per-section
freshness + stale labels (last-known preserved), error taxonomy distinguishing
SSH availability from parser / unsupported-command errors, cycle metrics.

Disabled by default: runner requires explicit enable flag + credentials via
environment (never stored in repo). No router configuration commands.
"""
import json, os, re, resource, select, sqlite3, subprocess, threading, time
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
DENY = ("configure", "reload", "write", "copy ", "clear ", "debug", "terminal", ";", "|")

def is_allowed(cmd):
    c = cmd.strip().lower()
    return c.startswith("show ") and not any(x in c for x in DENY)

def now_iso():
    return datetime.now(timezone.utc).isoformat()

class SshUnavailable(Exception): pass
class UnsupportedCommand(Exception): pass
class ParseError(Exception): pass

# ---------------- parsers (normalized, schema 1.1 compatible) ----------------
def parse_section(section, raw):
    if "% Invalid" in raw or "% Ambiguous" in raw or "% Incomplete" in raw:
        raise UnsupportedCommand(section)
    if section == "device":
        v = re.search(r"Version ([\w.()]+)", raw)
        h = re.search(r"(\S+) uptime is", raw)
        if not v and not h:
            raise ParseError("device: version/hostname not found")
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
        rows = []
        for line in raw.splitlines():
            m = re.match(r"(\S+)\s+\d+\s+(\S+)\s+\S+\s+(\S+)\s+(\S+)", line)
            if m and "FULL" in line:
                rows.append({"neighbor_id": m.group(1), "state": m.group(2),
                             "address": m.group(3), "interface": m.group(4)})
        return rows  # empty is valid (no neighbors), not a failure
    if section == "ted":
        # Keep actual TED text blocks per node; extract link lines when present.
        links = []
        for m in re.finditer(r"(\d+\.\d+\.\d+\.\d+)\s*->\s*(\d+\.\d+\.\d+\.\d+)", raw):
            links.append({"src": m.group(1), "dst": m.group(2)})
        return {"raw_chars": len(raw), "links": links,
                "nodes": len(re.findall(r"Node \d+:", raw)) or None}
    if section == "rsvp":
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
        return {"tunnels": rows, "displayed": disp.group(0) if disp else None}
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

def ssh_transport(host, user, password, connect_timeout=8, command_timeout=20):
    """Return transport(cmd)->raw using an interactive OpenSSH session.

    Session setup sends the fixed exec command `terminal length 0` before
    the allowlisted show command so long output (e.g. TED) is not truncated
    by the IOS pager. This is session-local only, not a configuration
    change; user commands remain show-only via is_allowed().
    Legacy algorithms are scoped to this lab invocation only (-o flags),
    global SSH policy is not weakened."""
    def run(cmd):
        if not is_allowed(cmd):
            raise UnsupportedCommand(cmd)
        env = dict(os.environ, HNA_ASKPASS_PW=password,
                   SSH_ASKPASS="/tmp/hna_askpass.sh", SSH_ASKPASS_REQUIRE="force",
                   DISPLAY=":0")
        args = ["ssh", "-tt", "-o", f"ConnectTimeout={connect_timeout}",
                "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                "-o", "PreferredAuthentications=password", "-o", "PubkeyAuthentication=no",
                "-o", "KexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group-exchange-sha1",
                "-o", "HostKeyAlgorithms=+ssh-rsa",
                "-o", "Ciphers=+aes128-cbc,aes256-cbc,3des-cbc",
                f"{user}@{host}"]
        deadline = time.time() + command_timeout
        try:
            proc = subprocess.Popen(args, stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        except OSError as e:
            raise SshUnavailable(f"ssh spawn {host}: {e}")
        def read_until_prompt():
            buf = b""
            while time.time() < deadline:
                ready, _, _ = select.select([proc.stdout], [], [], 0.5)
                if ready:
                    chunk = os.read(proc.stdout.fileno(), 65536)
                    if not chunk:
                        break
                    buf += chunk
                    if b"--More--" in buf:  # pager fallback, should not occur
                        proc.stdin.write(b" "); proc.stdin.flush()
                        buf = buf.replace(b"--More--", b"")
                    if re.search(rb"(?m)^\S+#\s*$", buf) or buf.rstrip().endswith(b"#"):
                        # prompt at end of buffer
                        if re.search(rb"\S+#\s*$", buf.rstrip()):
                            break
                if proc.poll() is not None and not ready:
                    break
            return buf
        try:
            read_until_prompt()  # login prompt
            proc.stdin.write(b"terminal length 0\n"); proc.stdin.flush()
            read_until_prompt()
            proc.stdin.write((cmd + "\n").encode()); proc.stdin.flush()
            raw = read_until_prompt().decode(errors="ignore")
            if time.time() >= deadline and not raw.strip():
                raise SshUnavailable(f"timeout {host}")
            try:
                proc.stdin.write(b"exit\n"); proc.stdin.flush()
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        except SshUnavailable:
            proc.kill(); raise
        except (BrokenPipeError, OSError) as e:
            proc.kill(); raise SshUnavailable(f"ssh {host}: {e}")
        out = extract_command_output(raw, cmd)
        if not out.strip():
            raise SshUnavailable(f"ssh empty output {host}")
        return out
    return run

def ensure_askpass():
    path = "/tmp/hna_askpass.sh"
    with open(path, "w") as f:
        f.write('#!/bin/sh\nprintf %s "$HNA_ASKPASS_PW"\n')
    os.chmod(path, 0o700)
    return path

# ---------------- poller ----------------
class Poller:
    def __init__(self, devices, transport_factory, interval=60, max_concurrent=3,
                 stale_after=180, db_path=None, backoff_base=60, backoff_max=900):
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
            self._db.execute("CREATE TABLE IF NOT EXISTS observations "
                             "(ts TEXT, device TEXT, section TEXT, status TEXT, payload TEXT)")
            self._db.execute("CREATE TABLE IF NOT EXISTS cycles "
                             "(ts TEXT, duration_s REAL, ok INT, failed INT, cpu_s REAL, rss_mb REAL, db_bytes INT)")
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
            with ThreadPoolExecutor(max_workers=self.max_concurrent) as ex:
                for did, result in ex.map(self._collect_device, due):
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
                    if self._db:
                        for section, sec in result.items():
                            self._db.execute("INSERT INTO observations VALUES (?,?,?,?,?)",
                                             (sec["collected_at"], did, section, sec["status"],
                                              json.dumps(sec["data"])[:20000]))
            duration = time.time() - start
            rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
            db_bytes = os.path.getsize(self.db_path) if self.db_path and os.path.exists(self.db_path) else 0
            metric = {"ts": now_iso(), "duration_s": round(duration, 2), "ok": ok,
                      "failed": failed, "skipped_backoff": skipped,
                      "cpu_s": round(resource.getrusage(resource.RUSAGE_SELF).ru_utime - cpu0, 3),
                      "rss_mb": round(rss_mb, 1), "db_bytes": db_bytes}
            self.metrics.append(metric)
            if self._db:
                self._db.execute("INSERT INTO cycles VALUES (?,?,?,?,?,?,?)",
                                 (metric["ts"], metric["duration_s"], ok, failed,
                                  metric["cpu_s"], metric["rss_mb"], db_bytes))
                self._db.commit()
            return metric
        finally:
            self._lock.release()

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
        return {"schema": "1.1", "provenance": "live", "collected_at": now_iso(),
                "stale_after_s": self.stale_after,
                "devices": [{"id": d["id"], "mgmt_ip": d["mgmt_ip"],
                             "sections": self.state.get(d["id"], {})} for d in self.devices],
                "freshness": self.freshness(), "metrics": self.metrics[-5:]}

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
