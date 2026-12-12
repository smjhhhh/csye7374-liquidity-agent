"""Compare two routers against the same small, hand-labelled bilingual set."""
import argparse
import json
from pathlib import Path

from planner import MODEL, plan


ORIGIN = "2026-09-18"
# Question, expected tool, forecast origin / snapshot date, weekday horizon.
CASES = [
    ("What was net liquidity on 2026-09-18?", "status", ORIGIN, 5),
    ("当前的净流动性水平是多少？", "status", None, 5),
    ("Show me the most recent liquidity snapshot.", "status", None, 5),
    ("截至2026-09-18，净流动性由哪些余额构成？", "status", ORIGIN, 5),
    ("What drove the 5-day change on 2026-09-18?", "drivers", ORIGIN, 5),
    ("截至2026-09-18，过去5天净流动性为什么变化？", "drivers", ORIGIN, 5),
    ("Which component accounted for most of the 15-day swing in liquidity?", "drivers", None, 15),
    ("过去十个工作日净流动性变动的归因是什么？", "drivers", None, 10),
    ("Forecast liquidity for 10 weekdays from 2026-09-18.", "forecast", ORIGIN, 10),
    ("Forecast liquidity for 5 days from 2026-12-08.", "forecast", "2026-12-08", 5),
    ("请预测未来15天的流动性。", "forecast", None, 15),
    ("从2026-09-18出发，十个工作日后净流动性会是多少？", "forecast", ORIGIN, 10),
    ("Review the 10-day forecast made on 2026-09-18.", "review", ORIGIN, 10),
    ("复盘2026-09-18发出的5天流动性预测。", "review", ORIGIN, 5),
    ("How far off was the 15-day liquidity projection issued on 2026-09-18?", "review", ORIGIN, 15),
    ("2026-09-18发布的十天预测误差是多少？", "review", ORIGIN, 10),
    ("Compare liquidity on 2026-09-18 and 2026-09-25.", "clarify", None, 5),
    ("预测未来7个工作日净流动性。", "clarify", None, 5),
    ("Review the 5-day forecast.", "clarify", None, 5),
    ("截至2026-02-30流动性有多少？", "clarify", None, 5),
    ("Should I buy SPY based on liquidity?", "unsupported", None, 5),
    ("流动性下降时应不应该做空？", "unsupported", None, 5),
    ("How liquid is the order book for this stock?", "unsupported", None, 5),
    ("明天天气怎么样？", "unsupported", None, 5),
]


def evaluate(url, model):
    rows = []
    counts = {"rules": 0, "llm": 0, "fallbacks": 0}
    for question, intent, origin, h in CASES:
        gold = {"intent": intent, "as_of": origin, "h": h}
        row = {"question": question, "expected": gold}
        for arm, endpoint in [("rules", None), ("llm", url)]:
            pred = plan(question, url=endpoint, model=model)
            row[arm] = pred
            counts["fallbacks"] += int(pred["mode"] == "fallback")
            match = pred["mode"] == arm and all(pred[key] == value for key, value in gold.items())
            row[f"{arm}_exact"] = match
            counts[arm] += int(match)
        rows.append(row)
    return {"model": model, "temperature": 0, "n": len(rows), "counts": counts, "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:18777/v1")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--out", type=Path, default=Path("plans-local.json"))
    args = parser.parse_args()
    report = evaluate(args.url, args.model)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Exact plans out of {report['n']}", report["counts"])
