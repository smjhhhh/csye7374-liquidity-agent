"""Evaluate a frozen planner on separate bilingual prompts using a local model."""
import argparse
import json
from pathlib import Path

from planner import MODEL, plan

ROOT = Path(__file__).resolve().parent


def run(url, model):
    benchmark = json.loads((ROOT / "holdout.json").read_text(encoding="utf-8-sig"))
    results, counts = [], dict(rules=0, llm=0, fallbacks=0)
    for question, intent, as_of, h in benchmark:
        expected = dict(intent=intent, as_of=as_of, h=h)
        item = dict(question=question, expected=expected)
        for arm, endpoint in [("rules", None), ("llm", url)]:
            result = plan(question, url=endpoint, model=model)
            item[arm] = result
            correct = result["mode"] == arm and all(result[k] == v for k,v in expected.items())
            item[arm+"_exact"] = correct
            counts[arm] += int(correct)
            counts["fallbacks"] += int(result["mode"] == "fallback")
        results.append(item)
    return dict(model=model, temperature=0, n=len(benchmark), counts=counts, cases=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:18777/v1")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--out", type=Path, default=Path("holdout-results.json"))
    args = parser.parse_args()
    data = run(args.url, args.model)
    args.out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(data["counts"])

