import sys,unittest,json,pathlib
sys.path.insert(0,"backend")
from hna.vendors.cisco import parse_tunnels_brief,is_allowed
class T(unittest.TestCase):
 def test_parse(self): self.assertEqual(parse_tunnels_brief("Tunnel1 10.0.0.1 10.0.0.2 up")["tunnels"][0]["state"],"up")
 def test_empty(self): self.assertEqual(parse_tunnels_brief("no tunnels")["status"],"ok")
 def test_allow(self): self.assertTrue(is_allowed("show mpls traffic-eng tunnels brief"));self.assertFalse(is_allowed("configure terminal"))
 def test_sample(self): json.load(open("contracts/cisco_sample.json"));json.load(open("contracts/schemas.json"))
if __name__=="__main__": unittest.main()
