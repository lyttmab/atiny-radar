import unittest
from ai_parser import iso_day, iso_timestamp, normalize

class ParserTests(unittest.TestCase):
    def test_dates(self):
        self.assertIsNone(iso_day("2027-02-30"))
        self.assertEqual(iso_day("2027-02-03"),"2027-02-03")
        self.assertIsNone(iso_timestamp("2027-02-03T12:00"))
        self.assertIsNotNone(iso_timestamp("2027-02-03T12:00+09:00"))
    def test_no_evidence_no_date(self):
        parent={"id":"x-1","canonical_post_id":"1","_raw":{"text":"private runtime field"}}
        event={"title":"测试","type":"call","date":"2027-02-03","start":"2027-02-03T12:00+09:00","evidence":"","members":["Wooyoung"],"notes":""}
        e=normalize(parent,[event])[0]
        self.assertIsNone(e["date"])
        self.assertIsNone(e["start"])
        self.assertFalse(e["verified"])
        self.assertNotIn("_raw",e)
    def test_distinct_sessions(self):
        p={"id":"x-1","canonical_post_id":"1"}
        x={"title":"巡演","type":"concert","date":"2027-02-03","evidence":"2/3","members":[]}
        y=dict(x,date="2027-02-04",evidence="2/4")
        a,b=normalize(p,[x,y])
        self.assertNotEqual(a["id"],b["id"])
        self.assertEqual(a["date"],"2027-02-03")

if __name__=="__main__":
    unittest.main()
