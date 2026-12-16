import unittest
from rule_parser import parse_rules
class RuleTests(unittest.TestCase):
    def test_chinese(self):
        e=parse_rules({"store":"KMS","type":"call"},{"text":"活动时间 2026年12月23日\n应募截止 2026年12月13日 23:59(北京时间)\n视频通话"})
        self.assertEqual(e["date"],"2026-12-23")
        self.assertEqual(e["deadline"],"2026-12-13T23:59:00+08:00")
    def test_ambiguous(self):
        e=parse_rules({"store":"X","type":"concert"},{"text":"2026.12.10 TOUR announcement"})
        self.assertIsNone(e["date"])
    def test_korean(self):
        e=parse_rules({"store":"X","type":"call"},{"text":"행사 일시: 2026.12.19 20:00 KST"})
        self.assertEqual(e["start"],"2026-12-19T20:00:00+09:00")
    def test_fromm_calendar_deadline(self):
        e=parse_rules({"store":"@fromm_store","type":"special"},{"text":"#ATEEZ 1:1 VIDEO CALL FANSIGN EVENT OPEN\n사인 폴라로이드\n스페셜 3분 영상통화\n📆 ~ 12.18 11:59 (KST)","published":"2026-12-16T03:00:00Z"})
        self.assertEqual(e["type"],"call")
        self.assertEqual(e["deadline"],"2026-12-18T11:59:00+09:00")
        self.assertIsNone(e["date"])
    def test_no_publication_year(self):
        e=parse_rules({"store":"@fromm_store","type":"call"},{"text":"VIDEO CALL FANSIGN EVENT OPEN\n📆 ~ 12.18 11:59 (KST)"})
        self.assertIsNone(e["deadline"])
if __name__=="__main__":
    unittest.main()
