"""Run with python3 reviews/test_packet.py from the review branch."""
import csv
import io
from pathlib import Path
import unittest

import packet


BASELINE = "c376e52b40bca0a3dd3e7e043d306d257273e0f8"


def sheet(rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=packet.FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    stream.seek(0)
    return stream


class ReviewSheetTests(unittest.TestCase):
    def setUp(self):
        self.expected = packet.assignment(BASELINE, ["P01", "R04"])
        self.rows = [dict(row, reviewer="Test only", date="2026-12-24", status="PASS",
                          evidence="Synthetic report, page 1", reason="fixture",
                          action="preserve", recheck="repeat") for row in self.expected.values()]

    def test_blank_sheet_matches_all_scope_items(self):
        full = packet.assignment(BASELINE, [])
        self.assertEqual(len(full), 36)
        path = Path(__file__).with_name("response.csv")
        self.assertEqual(path.read_text(encoding="utf-8"), sheet(full.values()).read())
        with self.assertRaisesRegex(ValueError, "missing reviewer"):
            packet.check(sheet(full.values()), full)

    def test_valid_assignment_in_any_order(self):
        self.assertEqual(packet.check(sheet(reversed(self.rows)), self.expected), [])

    def test_unresolved_answers_survive_format_check(self):
        for status in ["OPEN", "FIX", "NA"]:
            self.rows[1]["status"] = status
            self.assertEqual(packet.check(sheet(self.rows), self.expected), ["R04=" + status])

    def test_missing_duplicate_and_unassigned(self):
        for rows in [self.rows[:1], self.rows * 2, [dict(self.rows[0], id="Z01")]]:
            with self.assertRaises(ValueError):
                packet.check(sheet(rows), self.expected)

    def test_wrong_revision_or_incomplete_answers(self):
        for field, value in [("scope_sha256", "0" * 64), ("candidate_commit", "0" * 40),
                             ("gate", "rf"), ("status", "OK"), ("date", "2026-02-30"),
                             ("evidence", " "), ("reason", "TBD")]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                rows = [dict(self.rows[0], **{field: value}), self.rows[1]]
                packet.check(sheet(rows), self.expected)

    def test_invalid_assignment(self):
        for ids in [["P01", "P01"], ["Q99"]]:
            with self.assertRaises(ValueError):
                packet.assignment(BASELINE, ids)


if __name__ == "__main__":
    unittest.main()
