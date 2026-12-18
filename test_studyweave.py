import contextlib
import io
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

import studyweave as sw


class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 12, 18)
        self.data = {"version": 1, "topics": []}

    def topic(self, title="Algebra", minutes=25, priority=3, deadline=None):
        return sw.add_topic(self.data, title, minutes, priority, self.today, deadline)

    def test_review_intervals_and_reset(self):
        t = self.topic()
        sw.review_topic(t, "good", self.today)
        self.assertEqual(t["due"], "2026-12-19")
        sw.review_topic(t, "easy", self.today)
        self.assertEqual(t["due"], "2026-12-25")
        sw.review_topic(t, "again", self.today)
        self.assertEqual(t["stage"], 0)
        self.assertEqual(len(t["reviews"]), 3)

    def test_budget_and_deadline_order(self):
        a = self.topic("Later", 30, 5)
        b = self.topic("Exam", 20, 1, date(2026, 12, 19))
        self.topic("Extra", 15, 2)
        chosen, deferred, left = sw.make_plan(self.data, self.today, 40)
        self.assertEqual(chosen[0], b)
        self.assertEqual(len(chosen), 2)
        self.assertIn(a, deferred)
        self.assertEqual(left, 5)

    def test_future_reviews_excluded(self):
        t = self.topic()
        sw.review_topic(t, "good", self.today)
        self.assertEqual(sw.make_plan(self.data, self.today, 60)[0], [])

    def test_validation(self):
        for args in [(" ", 10, 3), ("A", 0, 3), ("A", 10, 6)]:
            with self.assertRaises(ValueError):
                self.topic(*args)
        with self.assertRaises(ValueError):
            self.topic(deadline=date(2026, 12, 17))
        with self.assertRaises(ValueError):
            sw.make_plan(self.data, self.today, 0)
        with self.assertRaises(ValueError):
            sw.find_topic(self.data, "missing")

    def test_calendar_escapes_text(self):
        self.topic("Math, part 1; review")
        result = sw.calendar(self.data, datetime(2026, 12, 18, tzinfo=timezone.utc))
        self.assertIn("SUMMARY:Math\\, part 1\\; review", result)
        self.assertIn("DTSTART;VALUE=DATE:20261218", result)
        self.assertTrue(result.endswith("END:VCALENDAR\r\n"))

    def test_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.json"
            prefix = ["--file", str(path), "--date", self.today.isoformat()]
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(sw.main(prefix + ["init"]), 0)
                self.assertEqual(sw.main(prefix + ["init"]), 1)
                self.assertEqual(sw.main(prefix + ["add", "Biology", "--minutes", "15"]), 0)
                topic = sw.load(path)["topics"][0]
                self.assertEqual(sw.main(prefix + ["review", topic["id"], "good"]), 0)
                self.assertEqual(sw.main(prefix + ["export", str(Path(directory) / "plan.ics")]), 0)
            self.assertEqual(sw.load(path)["topics"][0]["due"], "2026-12-19")
            self.assertTrue((Path(directory) / "plan.ics").exists())


if __name__ == "__main__":
    unittest.main()
