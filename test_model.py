"""Regression checks against the original calendar/seasonal module."""
import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

from model import DATA, Model, _slot


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = Model()

    def test_snapshot_scale_and_dates(self):
        m = self.model
        self.assertEqual(m.walcl[date(2026, 12, 2)], 6737.773)
        self.assertEqual(m.tga[date(2026, 12, 7)], 885.747)
        self.assertEqual(m.rrp[date(2026, 12, 8)], 0.481)
        self.assertEqual(max(a.announced for a in m.auctions), date(2026, 10, 15))

    def test_reference_forecasts(self):
        # Rounded only for display here. Values captured independently with s04_tga_lib.
        cases = [
            ("2020-02-28", 5, 394.25354193333334, 309.446, 351.84977096666665, 0, -1.4033333333333313),
            ("2024-02-29", 5, 803.9759134333334, 739.222, 771.5989567166666, 16.9971627, 2.458071533333291),
            ("2026-09-30", 20, 1015.7856217, 1077.08, 1046.43281085, 0, -1.418894466666643),
            ("2026-10-15", 5, 1006.6559811, 953.468, 980.06199055, 27.9982928, -10.410263),
        ]
        for day, h, *expected in cases:
            with self.subTest(day=day, h=h):
                out = self.model.path(date.fromisoformat(day), h)[-1]
                for key, value in zip(("calendar", "seasonal", "blend", "debt", "nondebt"), expected):
                    self.assertAlmostEqual(out[key], value, places=8, msg=key)

    def test_calendar_conservation_and_weekends(self):
        anchor = date(2026, 1, 30)
        rows = self.model.path(anchor, 20)
        self.assertEqual(len(rows), 21)
        self.assertEqual(rows[0]["blend"], self.model.tga[anchor])
        self.assertEqual(rows[1]["date"], "2026-02-02")
        self.assertEqual(_slot(date(2026, 2, 2)), "end")
        self.assertEqual(_slot(date(2026, 2, 16)), ("mid", 2))
        for previous, row in zip(rows, rows[1:]):
            self.assertAlmostEqual(row["calendar"] - previous["calendar"], row["debt"] + row["nondebt"])
            self.assertEqual(row["blend"], (row["calendar"] + row["seasonal"]) / 2)

    def test_truncate_future_inputs(self):
        # Remove future observations and later announcements, then poison awards
        # on announced-but-unsettled debt. Both forecasts must agree in every field.
        day = "2024-02-29"
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("walcl", "tga", "rrp", "auctions"):
                src = DATA / f"{name}.csv"
                with src.open(newline="") as infile, (Path(tmp) / src.name).open("w", newline="") as outfile:
                    reader = csv.DictReader(infile)
                    writer = csv.DictWriter(outfile, reader.fieldnames)
                    writer.writeheader()
                    for row in reader:
                        if row.get("announced", row.get("date")) > day:
                            continue
                        if name == "auctions" and row["issued"] > day:
                            row["public_bn"] = "987654"
                        writer.writerow(row)
            anchor = date.fromisoformat(day)
            self.assertEqual(Model(tmp).path(anchor, 20), self.model.path(anchor, 20))

    def test_invalid_inputs(self):
        for anchor, h in [(date(2026, 10, 4), 1), (date(2026, 9, 30), 21), (date(2016, 5, 3), 5)]:
            with self.subTest(anchor=anchor, h=h), self.assertRaises(ValueError):
                self.model.path(anchor, h)


if __name__ == "__main__":
    unittest.main()
