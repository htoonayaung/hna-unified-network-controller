import glob, json, os, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(__file__),"..","..","backend"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__),"..","hna008a"))
from test_runtime_qualification import cycle, registry, NOW
from hna.poll_runner import DESIGN_INTENTS
from hna.runtime_qualification import qualify_run
from hna.live_state import live_state, live_cspf_preview
from hna.ted_parser import parse_ted

LIVE={"provenance":{"source":"live"}}
def live_cycles(n=3, start=0):
    return [cycle(start+i, **LIVE) for i in range(n)]

class Qual(unittest.TestCase):
    def runq(self,cycles,**kw):
        return qualify_run(cycles,registry(),design_intents=DESIGN_INTENTS,
                           live_runtime_available=True,**kw)
    def test_replayed_duplicate_rejected(self):
        c=live_cycles(2); r=self.runq([c[0],c[0],c[1],cycle(2,**LIVE)])
        self.assertEqual(r["verdict"],"FAIL")  # latest streak 2 after replay break? c1,c2 =2
        self.assertTrue(any("replayed" in f or "out of order" in f
                            for f in r["cycles"][1]["findings"]))
    def test_provenance_override_prevented(self):
        r=qualify_run([cycle(i) for i in range(3)],registry(),
                      design_intents=DESIGN_INTENTS,live_runtime_available=True,
                      require_live_provenance=False,require_tunnel_up=False)
        self.assertEqual(r["verdict"],"FAIL")
    def test_latest_consecutive_not_best(self):
        bad=cycle(3,tunnels=[],**LIVE)
        r=self.runq(live_cycles(3)+[bad])
        self.assertEqual(r["verdict"],"FAIL")
        self.assertEqual(r["latest_consecutive_healthy"],0)
    def test_stale_and_gap_rejected(self):
        r=self.runq(live_cycles(3),now=NOW+timedelta(minutes=10))
        self.assertEqual(r["verdict"],"FAIL")
        r=self.runq([cycle(0,**LIVE),cycle(10,**LIVE),cycle(11,**LIVE),cycle(12,**LIVE)])
        self.assertTrue(any("gap" in f for f in r["cycles"][1]["findings"]))
    def test_tunnel_existence_not_up(self):
        for tunnels in (list(DESIGN_INTENTS),
                        [{"name":n,"state":"down"} for n in DESIGN_INTENTS]):
            r=self.runq([cycle(i,tunnels=tunnels,**LIVE) for i in range(3)])
            self.assertEqual(r["verdict"],"FAIL",tunnels[:1])
            self.assertTrue(any("not operational UP" in f
                                for f in r["cycles"][0]["findings"]))

def snapshot_file(collected, healthy=True):
    devices=[]
    fix=os.path.join(os.path.dirname(__file__),"..","hna007c2","fixtures")
    for f in sorted(glob.glob(os.path.join(fix,"r*_ted.json"))):
        d=json.load(open(f))
        ted=parse_ted(d["ted"],observed_at=collected.isoformat())
        devices.append({"id":d["device"],"mgmt_ip":"172.31.250.1","sections":{
            "device":{"status":"ok","data":{"os_version":"15.4"}},
            "ted":{"status":"ok","data":ted},
            "tunnels":{"status":"ok","data":{"tunnels":[
                {"name":n,"destination":"1.1.1.10","down_if":"Tu1","state":"up/up"}
                for n in DESIGN_INTENTS if n.startswith("HNA-TE-"+d["device"]+"-")]}}}})
    snap={"provenance":"live","healthy":healthy,"collected_at":collected.isoformat(),
          "ted_summary":{"node_count":10,"directed_link_count":36,"physical_link_count":18},
          "devices":devices}
    fd,path=tempfile.mkstemp(suffix=".json");os.write(fd,json.dumps(snap).encode());os.close(fd)
    return path

class LiveState(unittest.TestCase):
    def test_modes(self):
        now=datetime.now(timezone.utc)
        self.assertEqual(live_state(None,now=now)["mode"],"UNAVAILABLE")
        p=snapshot_file(now); st=live_state(p,now=now)
        self.assertEqual((st["mode"],len(st["devices"]),len(st["links"]),len(st["tunnels"])),
                         ("LIVE",10,36,6),st["notes"])
        self.assertTrue(all(t["up"] for t in st["tunnels"]))
        old=snapshot_file(now-timedelta(minutes=10))
        self.assertEqual(live_state(old,now=now)["mode"],"STALE")
    def test_cspf_preview_live_and_refused_stale(self):
        now=datetime.now(timezone.utc); p=snapshot_file(now)
        r=live_cspf_preview(p,registry(),src="R1",dst="R10",
                            bandwidth_bps=20_000_000,now=now)
        self.assertEqual(r["cspf_activation"],"disabled")
        self.assertEqual(r["mode"],"LIVE",r)
        self.assertIsNotNone(r["result"]["primary"],r)
        old=snapshot_file(now-timedelta(minutes=10))
        r=live_cspf_preview(old,registry(),src="R1",dst="R10",
                            bandwidth_bps=20_000_000,now=now)
        self.assertEqual(r["status"],"REFUSED_NOT_LIVE")

if __name__=="__main__": unittest.main()
