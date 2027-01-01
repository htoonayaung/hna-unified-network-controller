import sys,unittest,os
sys.path.insert(0,"backend")
from hna.vendors.cisco import CiscoAdapter,is_allowed
class T(unittest.TestCase):
 def test_parsers(self):
  a=CiscoAdapter()
  self.assertEqual(a.parse("device","R1 uptime is 1 day, Version 15.2, cisco ISR")["status"],"ok")
  self.assertTrue(a.parse("interfaces","GigabitEthernet0/1 10.0.0.1 YES manual up up")["data"][0]["oper_up"])
  self.assertEqual(a.parse("ospf","10.0.0.2 1 FULL/DR 00:00:30 10.0.0.2 GigabitEthernet0/1")["data"]["neighbors"][0]["state"],"FULL")
  ted=a.parse("ted","R1 -> R2 iface=Gi0/1 metric=10")["data"][0]; self.assertIsNone(ted["reservable_mbps"]); self.assertIn("->",ted["link_id"])
 def test_pilot_disabled(self):
  os.environ.pop("HNA_LIVE_PILOT",None)
  e=CiscoAdapter().collect({"device_id":"R1"},["device"],transport=lambda c:"x")
  self.assertEqual(e["errors"][0]["code"],"PILOT_DISABLED")
 def test_allowlist(self): self.assertFalse(is_allowed("show run | include x")); self.assertFalse(is_allowed("clear ip ospf process"))
 def test_compose(self):
  c=open("docker-compose.yml").read(); self.assertIn("edge:",c); self.assertIn("internal: true",c); self.assertIn("127.0.0.1",c)
if __name__=="__main__": unittest.main()
