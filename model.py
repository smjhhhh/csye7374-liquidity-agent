"""Offline Treasury General Account model. Amounts are in billions of US dollars."""
import csv
from bisect import bisect_left
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median
from typing import NamedTuple

DAY = timedelta(days=1)
DATA = Path(__file__).resolve().parent / "data"


def _forward(d):
    while d.weekday() >= 5:
        d += DAY
    return d


def _slot(d):
    """Coupon settlement slot, rolling weekend settlements to Monday."""
    previous_end = d.replace(day=1) - DAY
    if (d + DAY).day == 1 or d == _forward(previous_end):
        return "end"
    if d == _forward(d.replace(day=15)):
        return ("mid", d.month % 3)
    return None


def _anniversary(d, year):
    return d.replace(year=year, day=min(d.day, monthrange(year, d.month)[1]))


class Auction(NamedTuple):
    announced: date
    issued: date
    matures: date
    bill: bool
    offer: float
    public: float


def _read(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        yield from csv.DictReader(file)


class Model:
    def __init__(self, data_dir=DATA):
        directory = Path(data_dir)

        def series(name):
            return {date.fromisoformat(row["date"]): float(row["usd_bn"])
                    for row in _read(directory / f"{name}.csv")}

        self.walcl, self.tga, self.rrp = map(series, ("walcl", "tga", "rrp"))
        self.auctions = [
            Auction(date.fromisoformat(r["announced"]), date.fromisoformat(r["issued"]),
                    date.fromisoformat(r["matures"]), r["kind"] in ("Bill", "CMB"),
                    float(r["offer_bn"]), float(r["public_bn"]))
            for r in _read(directory / "auctions.csv")
        ]
        self._dates = sorted(self.tga)
        self._issues = defaultdict(list)
        self._maturities = defaultdict(list)
        # Actual flows only enter via past TGA dates. Assign holidays to the next DTS record.
        flows = defaultdict(float)
        for a in self.auctions:
            self._issues[a.issued].append(a)
            self._maturities[a.matures].append(a)
            for d, amount in ((a.issued, a.public), (a.matures, -a.public)):
                i = bisect_left(self._dates, d)
                if i < len(self._dates):
                    flows[self._dates[i]] += amount

        self._months = defaultdict(list)
        self._nondebt = {}
        for prior, d in zip(self._dates, self._dates[1:]):
            self._months[d.year, d.month].append(d)
            self._nondebt[d] = self.tga[d] - self.tga[prior] - flows[d]

    def _debt(self, anchor, d):
        # An announced amount can be used before settlement. Its actual award cannot.
        known = [a for a in self._issues[d] if a.announced <= anchor]
        old = [a for a in self._maturities[d] if a.issued <= anchor]
        bills = sum(a.offer for a in known if a.bill)
        bill_net = bills - sum(a.public for a in old if a.bill) if bills > 0 else 0.0
        coupons = sum(a.offer for a in known if not a.bill)
        slot = _slot(d)
        if slot is not None:
            for offset in range(101):
                previous = anchor - offset * DAY
                if previous.weekday() >= 5 or _slot(previous) != slot:
                    continue
                offers = [a.offer for a in self._issues[previous] if not a.bill]
                if offers:
                    coupons = max(coupons, sum(offers))
                    break
        return bill_net + coupons - sum(a.public for a in old if not a.bill)

    def _analog(self, d, year):
        month = self._months[year, d.month]
        if not month:
            raise ValueError("Missing a historical month for the calendar model")
        if _forward(d + DAY).month != d.month:
            return month[-1]
        if d == _forward(d.replace(day=1)):
            return month[0]
        target = _anniversary(d, year)
        return min(month, key=lambda x: abs(x - target))

    def path(self, anchor: date, h: int) -> list[dict]:
        """Forecast h Mon-Fri steps from a known DTS observation, including step 0."""
        if not isinstance(h, int) or not 0 <= h <= 20:
            raise ValueError("Expected a horizon from 0 to 20 weekdays")
        if anchor not in self.tga:
            raise ValueError("Anchor must be a DTS observation date")

        years = range(anchor.year - 3, anchor.year)
        segments = []
        for year in years:
            start = _anniversary(anchor, year)
            i = bisect_left(self._dates, start)
            segment = self._dates[i:i + h + 1]
            if len(segment) != h + 1 or segment[0] - start > 4 * DAY or segment[-1] > anchor:
                raise ValueError("Three years of seasonal history are required")
            segments.append([self.tga[t] - self.tga[segment[0]] for t in segment])

        d, initial = anchor, self.tga[anchor]
        cal = initial
        rows = [dict(date=d.isoformat(), calendar=cal, seasonal=cal, blend=cal, debt=0.0, nondebt=0.0)]
        for step in range(1, h + 1):
            d = _forward(d + DAY)
            debt = self._debt(anchor, d)
            nondebt = mean(self._nondebt[self._analog(d, y)] for y in years)
            cal += debt + nondebt
            seasonal = initial + median(s[step] for s in segments)
            rows.append(dict(date=d.isoformat(), calendar=cal, seasonal=seasonal, blend=(cal + seasonal) / 2,
                             debt=debt, nondebt=nondebt))
        return rows
