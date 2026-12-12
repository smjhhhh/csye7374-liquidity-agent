"""Exploratory paired calibration on full net liquidity vs TGA-only errors."""
import csv
from datetime import date
import json
from statistics import mean

from engine import Engine, HORIZONS, Hold, START, fridays, quantile, shift
from evaluate import OUT, rows_to_csv


def compare():
    e = Engine()
    with (OUT/"replay.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    report = {}
    records = []
    for h in HORIZONS:
        errors = {"tga":[], "net":[]}
        for d in fridays(date(2022,1,1),date(2024,12,31)):
            target = shift(d,h)
            if shift(target,1) >= START:
                continue
            try:
                s = e.snapshot(d)
                f = e.estimate(s,h)
                r = e.score(s,f)
            except Hold:
                continue
            errors["net"].append(r["error"])
            errors["tga"].append(r["parts"]["TGA"])
        report[h] = dict(train_n=len(errors["net"]))
        for name, err in errors.items():
            q20, q80 = [quantile(err,q) for q in (.2,.8)]
            group = []
            for row in rows:
                if int(row["h"]) != h:
                    continue
                y = float(row["actual"])
                lo, hi = float(row["blend"])+q20, float(row["blend"])+q80
                # Central 60% interval score. The penalty for a miss is 2 / 0.4 = 5.
                score = (hi-lo) + 5 * max(lo-y, y-hi, 0)
                group.append(dict(method=name,h=h,origin=row["origin"],target=row["target"],
                                  lo=lo,hi=hi,actual=y,inside=lo<=y<=hi,score=score))
            report[h][name] = dict(n=len(group),covered=sum(g["inside"] for g in group),
                                   coverage=mean(g["inside"] for g in group),
                                   width=q80-q20, score=mean(g["score"] for g in group))
            records.extend(group)
    rows_to_csv("intervals.csv",records)
    (OUT/"bands.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    return report


if __name__=="__main__":
    print(json.dumps(compare(),indent=2))

