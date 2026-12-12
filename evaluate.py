"""Rebuild the paired Friday replay and historical data-availability audit."""
import csv
from datetime import date
import json
from pathlib import Path
from statistics import mean, median

from agent import Agent, DEMO
from engine import Engine, Hold, fridays, HORIZONS, shift

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "evidence"
FIRST, LAST = date(2025, 1, 3), date(2026, 9, 25)
METHODS = ("flat", "calendar", "seasonal", "blend")


def rows_to_csv(name, rows):
    with (OUT / name).open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def replay(e):
    rows, skipped = [], []
    for d in fridays(FIRST, LAST):
        for h in HORIZONS:
            try:
                s = e.snapshot(d)
                f = e.forecast(s, h)
                r = e.score(s, f)
            except Hold as exc:
                skipped.append(dict(origin=str(d), h=h, target=str(shift(d,h)), reason=str(exc)))
                continue
            row = dict(origin=str(d), h=h, target=f["target"], anchor=f["anchor"],
                       walcl_day=s["dates"]["WALCL"], last_auction=f["last_auction"],
                       actual=r["actual"]["net"], **{m: f[m] for m in METHODS},
                       low=f["low"], high=f["high"], inside=r["inside"],
                       error=r["error"], **{k+"_error":v for k,v in r["parts"].items()})
            rows.append(row)
    return rows, skipped


def audit(e):
    # A naive join treats observation dates as contemporaneously available.
    # Compare it only on dates when both methods have an evaluable result.
    differences = []
    for d in e.r:
        if FIRST <= d <= LAST and d in e.m.tga:
            try:
                naive = e.snapshot(d, realized=True)
                aligned = e.snapshot(d)
            except Hold:
                continue
            differences.append(dict(date=str(d), naive=naive["net"], aligned=aligned["net"],
                                    naive_tga=naive["dates"]["TGA"], prior_tga=aligned["dates"]["TGA"],
                                    walcl_changed=naive["dates"]["WALCL"] != aligned["dates"]["WALCL"],
                                    abs_gap=abs(naive["net"]-aligned["net"])))
    return differences


def summarize(e, rows, skipped, differences):
    summary = dict(first=str(FIRST), last=str(LAST), fridays=len(list(fridays(FIRST, LAST))),
                   scored=len(rows), omitted=len(skipped), horizons={})
    for h in HORIZONS:
        sub = [r for r in rows if r["h"] == h]
        summary["horizons"][h] = dict(
            n=len(sub), calibration_n=e.calibration[h][0],
            mae={m:mean(abs(r[m]-r["actual"]) for r in sub) for m in METHODS},
            wins=sum(abs(r["error"]) < abs(r["flat"]-r["actual"]) for r in sub),
            covered=sum(r["inside"] for r in sub),
            coverage=mean(r["inside"] for r in sub),
            largest_miss=max(sub, key=lambda r: abs(r["error"]))["origin"])
    summary["naive_join"] = dict(n=len(differences),
                                 uses_early_tga=sum(r["naive_tga"] != r["prior_tga"] for r in differences),
                                 uses_early_walcl=sum(r["walcl_changed"] for r in differences),
                                 median_absolute_gap=median(r["abs_gap"] for r in differences))
    return summary


def main():
    OUT.mkdir(exist_ok=True)
    e = Engine()
    rows, omitted = replay(e)
    differences = audit(e)
    rows_to_csv("replay.csv", rows)
    rows_to_csv("omitted.csv", omitted)
    rows_to_csv("timing.csv", differences)
    summary = summarize(e, rows, omitted, differences)
    agent = Agent(e)
    for name, obj in [("summary", summary), ("demo", [agent.ask(q) for q in DEMO])]:
        (OUT / (name + ".json")).write_text(json.dumps(obj, indent=2, ensure_ascii=False,
                                                       allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

