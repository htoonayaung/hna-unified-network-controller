import json, os, unittest
HERE=os.path.dirname(os.path.abspath(__file__))
class TestLive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample=json.load(open(os.path.join(HERE,"fixtures","live_sample.json")))
    def test_ten_devices_live(self):
        self.assertEqual(len(self.sample["devices"]),10)
        self.assertEqual(self.sample["provenance"],"live")
    def test_all_sections_ok(self):
        for d in self.sample["devices"]:
            for sec in ["device","interfaces","ospf","ted","rsvp","tunnels"]:
                self.assertEqual(d["sections"][sec]["status"],"ok",d["id"]+sec)
    def test_ospf_full_neighbors(self):
        total=sum(len(d["ospf_neighbors"]) for d in self.sample["devices"])
        self.assertEqual(total,36)
    def test_tunnels_present(self):
        names={t["name"] for d in self.sample["devices"] for t in d["tunnels"]}
        self.assertIn("HNA-TE-R1-TO-R4",names)
        self.assertIn("HNA-TE-R8-TO-R10",names)
    def test_r3_r6_midpoints_not_failure(self):
        for rid in ["R3","R6"]:
            d=[x for x in self.sample["devices"] if x["id"]==rid][0]
            self.assertEqual(d["sections"]["tunnels"]["status"],"ok")
            self.assertGreater(len(d["tunnels"]),0)
    def test_fixtures_sanitized(self):
        for i in range(1,11):
            fx=json.load(open(os.path.join(HERE,"fixtures",f"r{i}.json")))
            blob=json.dumps(fx)
            self.assertNotIn("Processor board ID 6",blob)
if __name__=="__main__": unittest.main()
