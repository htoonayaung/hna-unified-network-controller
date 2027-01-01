import json,pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/"backend"))
from hna.ted_parser import parse_ted
FIX=pathlib.Path(__file__).parent/"fixtures"
class T(unittest.TestCase):
 def test_live_r1(self):
  d=json.loads((FIX/"r1_ted.json").read_text()); r=parse_ted(d["ted"],observed_at=d["collected_at"])
  self.assertEqual(len(r["directed_links"]),36); self.assertEqual(len(r["nodes"]),10)
  for l in r["directed_links"]:
   self.assertEqual(len(l["unreserved_bw_global_kbps"]),8)
   self.assertIsNotNone(l["directed_link_id"]); self.assertEqual(l["resolution_status"],"resolved")
   self.assertTrue(all(v is not None for v in l["unreserved_bw_global_kbps"]))
 def test_all_routers_same_ted(self):
  counts=[]
  for i in range(1,11):
   d=json.loads((FIX/f"r{i}_ted.json").read_text()); counts.append(len(parse_ted(d["ted"])["directed_links"]))
  self.assertEqual(counts,[36]*10)
 def test_missing_reverse_and_parallel_and_asym(self):
  txt="""IGP Id: 1.1.1.1, MPLS TE Id:1.1.1.1 Router Node
      link[0]: Point-to-Point, Nbr IGP Id: 2.2.2.2
\t  frag_id 2, Intf Address:10.0.0.1, Nbr Intf Address:10.0.0.2
\t  TE metric:10, IGP metric:10
\t  physical_bw: 100000 (kbps), max_reservable_bw_global: 50000 (kbps)
\tbw[0]: 0 50000 0
      link[1]: Point-to-Point, Nbr IGP Id: 2.2.2.2
\t  frag_id 2, Intf Address:10.0.0.5, Nbr Intf Address:10.0.0.6
\t  TE metric:20, IGP metric:20
"""
  r=parse_ted(txt); a,b=r["directed_links"]
  self.assertEqual(a["resolution_status"],"missing_reverse"); self.assertIsNone(a["physical_link_id"])
  self.assertNotEqual(a["directed_link_id"],b["directed_link_id"])  # parallel distinct
  self.assertEqual(a["unreserved_bw_global_kbps"][0],50000)
  self.assertIsNone(a["unreserved_bw_global_kbps"][7])  # not inferred
  self.assertIsNone(b["physical_bw_kbps"])  # missing bw not inferred
 def test_unresolved_and_stale(self):
  txt="IGP Id: 1.1.1.1, MPLS TE Id:1.1.1.1\n link[0]: Point-to-Point, Nbr IGP Id: 9.9.9.9\n"
  r=parse_ted(txt,stale=True); l=r["directed_links"][0]
  self.assertEqual(l["resolution_status"],"unresolved_endpoint"); self.assertTrue(l["stale"]); self.assertIsNone(l["directed_link_id"])
 def test_terminal_length_output_extract(self):
  sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/"backend"))
  from hna.polling import extract_command_output, is_allowed
  raw="R1#terminal length 0\r\nR1#show mpls traffic-eng topology\r\nMy_System_id: 1.1.1.1\r\n--More--\r\nlink[0]: x\r\nR1#"
  out=extract_command_output(raw,"show mpls traffic-eng topology")
  self.assertIn("My_System_id",out); self.assertNotIn("--More--",out); self.assertNotIn("terminal length",out)
  self.assertFalse(is_allowed("terminal length 0"))  # user cmd still show-only
if __name__=="__main__": unittest.main()
