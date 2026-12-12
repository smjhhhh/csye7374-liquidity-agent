"""Build the portable CSV snapshot from saved FRED and Fiscal Data downloads."""
import argparse
import csv
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path


def pages(source, name):
    page = 1
    while True:
        payload = json.loads((source / f"{name}_p{page}.json").read_text(encoding="utf-8"))
        yield from payload["data"]
        if page == int(payload["meta"]["total-pages"]):
            return
        page += 1


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)


def missing(value):
    return value in (None, ".", "", "null")


def roll_forward(raw_date):
    day = date.fromisoformat(raw_date)
    return day if day.weekday() < 5 else day + timedelta(days=7 - day.weekday())


def prepare(source, output):
    output.mkdir(exist_ok=True, parents=True)
    for name, series, divisor in [("walcl", "WALCL", 1000), ("rrp", "RRPONTSYD", 1)]:
        with (source / f"fred_{series}.csv").open(encoding="utf-8-sig", newline="") as file:
            rows = [(r["observation_date"], Decimal(r[series]) / divisor)
                    for r in csv.DictReader(file) if not missing(r[series])]
        write_csv(output / f"{name}.csv", ["date", "usd_bn"], sorted(rows))

    balances = {}
    for r in pages(source, "dts_operating_cash_balance"):
        kind = r["account_type"]
        if "Closing Balance" in kind or kind in ("Federal Reserve Account", "Treasury General Account (TGA)"):
            amount = r["close_today_bal"]
            if missing(amount):
                amount = r["open_today_bal"]
            if not missing(amount):
                balances[r["record_date"]] = Decimal(amount) / 1000
    write_csv(output / "tga.csv", ["date", "usd_bn"], sorted(balances.items()))

    issues = []
    for r in pages(source, "auctions_query"):
        if r["issue_date"] < "2014-06-01":
            continue
        offer = Decimal(r["offering_amt"])
        accepted, soma = r["total_accepted"], r["soma_accepted"]
        public = offer if missing(accepted) else Decimal(accepted) - (0 if missing(soma) else Decimal(soma))
        issues.append((r["announcemt_date"], roll_forward(r["issue_date"]),
                       roll_forward(r["maturity_date"]), r["security_type"],
                       offer / 10**9, public / 10**9))
    write_csv(output / "auctions.csv", ["announced", "issued", "matures", "kind", "offer_bn", "public_bn"],
              sorted(issues))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw_directory", type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "data")
    args = parser.parse_args()
    prepare(args.raw_directory, args.output)
