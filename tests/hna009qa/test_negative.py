import copy,sys,os,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","hna008a"))
from test_runtime_qualification import cycle,registry
sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","..","backend"))
from hna.poll_runner import DESIGN_INTENTS
from hna.runtime_qualification import qualify_run
def live(c): c["provenance"]={"source":"live"}; return c
class Neg(unittest.TestCase):
 def test_replayed_cycle_rejected(self):
  c=live(cycle(0)); r=qualify_run([c,copy.deepcopy(c),copy.deepcopy(c)],registry(),design_intents=DESIGN_INTENTS,live_runtime_available=True)
  self.assertNotEqual(r["verdict"],"PASS","replayed identical cycles must not pass")
 def test_unhealthy_final_after_streak(self):
  bad=live(cycle(3)); bad["tunnels"]=[]
  r=qualify_run([live(cycle(i)) for i in range(3)]+[bad],registry(),design_intents=DESIGN_INTENTS,live_runtime_available=True)
  self.assertNotEqual(r["verdict"],"PASS","latest unhealthy must fail")
 def test_provenance_override_blocked(self):
  r=qualify_run([cycle(i) for i in range(3)],registry(),design_intents=DESIGN_INTENTS,live_runtime_available=True,require_live_provenance=False)
  self.assertNotEqual(r["verdict"],"PASS","caller must not override live provenance")
 def test_down_tunnel_name_match(self):
  cs=[]
  for i in range(3):
   c=live(cycle(i)); c["tunnels"]=[{"name":n,"state":"down"} for n in DESIGN_INTENTS]; cs.append(c)
  r=qualify_run(cs,registry(),design_intents=DESIGN_INTENTS,live_runtime_available=True)
  self.assertNotEqual(r["verdict"],"PASS","down tunnels must not pass by name")
 def test_stale(self):
  cs=[live(cycle(0)),live(cycle(1)),live(cycle(2))]
  for c in cs:
   for s in c["sources"].values(): s["observed_at"]="2020-01-01T00:00:00+00:00"
  r=qualify_run(cs,registry(),design_intents=DESIGN_INTENTS,live_runtime_available=True)
  self.assertNotEqual(r["verdict"],"PASS")
if __name__=="__main__": unittest.main()
