"""End-to-end checks for decisions, withheld claims and numeric evidence."""
from datetime import date
import unittest
from unittest.mock import patch
from agent import Agent, DEMO
from engine import Engine, Hold, check_equal
from evaluate import audit, replay, summarize


class AgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = Engine()
        cls.a = Agent(cls.e)

    def test_ledger(self):
        out = self.a.ask(DEMO[0])
        s = out["snapshot"]
        self.assertEqual(s["dates"], dict(WALCL="2026-09-16", TGA="2026-09-17", RRP="2026-09-18"))
        self.assertAlmostEqual(s["net"], 5773.297)
        for key, expected in zip(["WALCL","TGA","RRP"], [5.929,-154.565,4.679]):
            self.assertAlmostEqual(out["parts"][key], expected)
        self.assertAlmostEqual(out["change"], -143.957)

    def test_release_week_boundary(self):
        thu, fri = [self.e.snapshot(date(2026, 9, d)) for d in [17, 18]]
        self.assertEqual(thu["dates"]["WALCL"], "2026-09-09")
        self.assertEqual(fri["dates"]["WALCL"], "2026-09-16")
        monday = self.e.snapshot(date(2026, 9, 21))
        self.assertEqual(monday["dates"]["TGA"], "2026-09-18")

    def test_no_outcome_during_forecast(self):
        with patch.object(self.e, "score", side_effect=AssertionError("Premature score")):
            out = self.a.ask(DEMO[1])
        self.assertNotIn("review", out)
        f = out["forecast"]
        self.assertEqual(f["target"], "2026-10-02")
        self.assertEqual(len(f["path"]),10)
        self.assertAlmostEqual(f["blend"], 5782.174458833333)
        self.assertAlmostEqual(f["low"],5725.30370275)
        self.assertAlmostEqual(f["high"],5830.5941044)

    def test_review(self):
        r = self.a.ask(DEMO[2])["review"]
        self.assertAlmostEqual(r["actual"]["net"],5870.349)
        self.assertAlmostEqual(r["error"],88.174541166667)
        self.assertAlmostEqual(sum(r["parts"].values()),r["error"])
        self.assertFalse(r["inside"])

    def test_stale_auction_partial(self):
        with patch.object(self.e.m,"path",side_effect=AssertionError("Stale path requested")):
            out = self.a.ask(DEMO[3])
        self.assertEqual(out["status"], "partial")
        self.assertIn("53 days",out["reason"])
        self.assertNotIn("forecast",out)
        self.assertAlmostEqual(out["snapshot"]["net"],5851.545)

    def test_bad_units(self):
        with patch.dict(self.e.m.walcl,{date(2026,9,16):6746548}):
            out = self.a.ask(DEMO[1])
            self.assertEqual(out["status"],"blocked")
            self.assertNotIn("snapshot",out)

    def test_missing_outcome(self):
        out = self.a.ask("Review the 5-day forecast made on 2025-06-27.")
        self.assertEqual(out["status"],"partial")
        self.assertIn("forecast",out)
        self.assertNotIn("review",out)

    def test_date_limits(self):
        for d in ["2026-09-19","2026-12-12","2022-09-01"]:
            with self.subTest(d=d):
                self.assertEqual(self.a.ask(f"Net liquidity on {d}?")["status"],"blocked")

    def test_tampered_path(self):
        path = self.e.m.path(date(2026,9,17),11)
        path[-1]["blend"] += 1
        with patch.object(self.e.m,"path",return_value=path):
            out = self.a.ask(DEMO[1])
            self.assertEqual(out["status"],"partial")
            self.assertNotIn("forecast",out)
        with self.assertRaises(Hold):
            check_equal(1, -1)

    def test_scope_before_numbers(self):
        for q,status in [("Should I buy QQQ?","unsupported"),("未来7天流动性预测","clarify")]:
            out = self.a.ask(q)
            self.assertEqual(out["status"],status)
            self.assertNotIn("snapshot",out)

    def test_out_of_scope_forecasts(self):
        for word in ("SPX", "revenue", "Tesla", "mortgages"):
            result = self.a.ask(f"Forecast {word} for 10 days from 2026-09-18.")
            self.assertEqual(result["status"], "unsupported")
            self.assertNotIn("snapshot", result)

    def test_direction_is_checked_against_original_balance(self):
        result = self.a.ask("看一下 2026-05-13 那天发布的 10 天净流动性预测，方向猜对了吗？")
        review = result["review"]
        self.assertFalse(review["direction_correct"])
        self.assertAlmostEqual(review["realized_change"], -1.880)
        self.assertIn("方向判断错误", result["answer"])

    def test_balance_identity_after_wrong_plan(self):
        q = "2026-09-16 这天，美联储总资产减去 TGA 和隔夜逆回购后还剩多少？"
        with patch("planner._classify", return_value="forecast"):
            result = Agent(self.e, url="http://localhost/v1").ask(q)
        self.assertEqual(result["proposed_plan"]["intent"], "forecast")
        self.assertEqual(result["plan"]["intent"], "status")
        self.assertEqual(result["snapshot"]["date"], "2026-09-16")
        self.assertNotIn("forecast", result)
        self.assertEqual(self.a.ask(q)["plan"]["intent"], "status")
        self.assertEqual(self.a.ask(q + "应该买股票吗？")["status"], "unsupported")

    def test_paired_replay(self):
        rows, skipped = replay(self.e)
        summary = summarize(self.e,rows,skipped,audit(self.e))
        self.assertEqual((summary["fridays"],len(rows),len(skipped)),(91,244,29))
        for h,n,flat,blend in [(5,81,61.31,44.17),(10,82,90.02,64.18),(15,81,96.29,86.38)]:
            res = summary["horizons"][h]
            self.assertEqual(res["n"],n)
            self.assertAlmostEqual(res["mae"]["flat"],flat,2)
            self.assertAlmostEqual(res["mae"]["blend"],blend,2)


if __name__ == "__main__":
    unittest.main()

