import unittest
from datetime import date, timedelta
from xml.etree import ElementTree
from scripts.generate_activity import generate, streaks


class ActivityTests(unittest.TestCase):
    def test_streak_with_today_zero(self):
        d = date(2026, 1, 1)
        self.assertEqual(streaks({d: 3, d+timedelta(days=1): 1, d+timedelta(days=2): 0}), (2, 2))

    def test_gap_breaks_streak(self):
        d = date(2026, 1, 1)
        self.assertEqual(streaks({d: 1, d+timedelta(days=1): 1, d+timedelta(days=3): 1}), (1, 2))

    def test_empty(self):
        self.assertEqual(streaks({}), (0, 0))

    def test_generate_full_calendar(self):
        d = date(2025, 12, 21)
        weeks = [{"contributionDays": [{"date": str(d+timedelta(days=w*7+i)), "contributionCount": (w+i)%7} for i in range(7)]} for w in range(53)]
        cal = {"totalContributions": 1000, "weeks": weeks}
        result = generate({"contributionCalendar": cal, "totalCommitContributions": 700,
            "totalPullRequestContributions": 12, "totalIssueContributions": 3,
            "totalPullRequestReviewContributions": 2})
        self.assertEqual(set(result), {"stats.svg","streak.svg","skyline.svg"})
        for content in result.values():
            ElementTree.fromstring(content)
        self.assertIn("1,000", result["skyline.svg"])
        self.assertEqual(result["skyline.svg"].count("contributions</title>"), 371)


if __name__ == "__main__":
    unittest.main()
