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
if __name__=="__main__":
    unittest.main()
