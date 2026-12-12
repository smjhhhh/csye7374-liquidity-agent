"""Offline checks of routing, fallback and time constraints."""
import io
import json
import unittest
from unittest.mock import patch

from planner import plan


class PlannerTests(unittest.TestCase):
    def test_demo_questions(self):
        for question, intent, h in [
            ("What was net liquidity on 2026-09-18?", "status", 5),
            ("What drove the 5-day change on 2026-09-18?", "drivers", 5),
            ("Forecast liquidity for 10 weekdays from 2026-09-18.", "forecast", 10),
            ("Review the 10-day forecast made on 2026-09-18.", "review", 10),
            ("截至2026-09-18，过去5天净流动性为什么变化？", "drivers", 5),
            ("请复盘2026-09-18发出的十五个工作日的流动性预测。", "review", 15),
        ]:
            with self.subTest(question=question):
                self.assertEqual(plan(question), dict(intent=intent, as_of="2026-09-18",
                                                      h=h, mode="rules"))

    def test_default_horizon(self):
        self.assertEqual(plan("Forecast liquidity"), dict(intent="forecast", as_of=None,
                                                         h=5, mode="rules"))

    def test_preserves_origin_even_if_snapshot_might_be_stale(self):
        self.assertEqual(plan("Forecast liquidity for 5 days from 2026-12-08."),
                         dict(intent="forecast", as_of="2026-12-08", h=5, mode="rules"))

    def test_ambiguous_requests(self):
        for question in ["", "2026-02-30流动性是多少？", "复盘上次的预测",
                         "Forecast liquidity over 5 or 10 days.",
                         "预测2026-09-18未来20天净流动性",
                         "Forecast liquidity for three days.",
                         "Forecast liquidity next month.",
                         "Liquidity on 2026-08-18 vs 2026-09-18?",
                         "What is liquidity on 9/18/2026?"]:
            with self.subTest(question=question):
                self.assertEqual(plan(question)["intent"], "clarify")

    @patch("planner._classify", return_value="forecast")
    def test_common_gates_after_model(self, classify):
        for q, expected in [("Should I buy SPY?", "unsupported"),
                            ("预测未来8天流动性", "clarify"),
                            ("Forecast liquidity for 2026-09-11 and 2026-09-18", "clarify")]:
            with self.subTest(question=q):
                self.assertEqual(plan(q, url="http://localhost/v1"),
                                 dict(intent=expected, as_of=None, h=5, mode="llm"))
        self.assertEqual(classify.call_count, 3)

    @patch("planner.build_opener")
    def test_model_has_no_control_over_slots(self, opener):
        body = json.dumps({"intent": "forecast", "as_of": "2000-01-01", "h": 5})
        response = {"choices": [{"message": {"content": body}}]}
        opener.return_value.open.return_value = io.BytesIO(json.dumps(response).encode())
        self.assertEqual(plan("Forecast liquidity for 15 days from 2026-09-18",
                              url="http://localhost/v1"),
                         dict(intent="forecast", as_of="2026-09-18", h=15, mode="llm"))

    @patch("planner.build_opener")
    def test_invalid_or_unavailable_model_marked_fallback(self, opener):
        response = {"choices": [{"message": {"content": '{"intent":"unknown"}'}}]}
        opener.return_value.open.side_effect = [TimeoutError(), io.BytesIO(b"bad JSON"),
                                                io.BytesIO(json.dumps(response).encode())]
        for _ in range(3):
            self.assertEqual(plan("Forecast liquidity for ten days", url="http://localhost/v1"),
                             dict(intent="forecast", as_of=None, h=10, mode="fallback"))


if __name__ == "__main__":
    unittest.main()
