"""Pure calculation tools and data gates. All monetary values are USD billions."""
from bisect import bisect_right
from datetime import date, timedelta
from functools import cached_property
from math import isclose, isfinite
from model import Model

DAY = timedelta(days=1)
HORIZONS = (5, 10, 15)
START = date(2025, 1, 1)
SIGNS = {"WALCL": 1, "TGA": -1, "RRP": -1}


class Hold(ValueError):
    """A missing precondition with an actionable explanation."""


def shift(day, steps):
    while steps:
        day += DAY if steps > 0 else -DAY
        if day.weekday() < 5:
            steps += -1 if steps > 0 else 1
    return day


def fridays(first, last):
    day = first + ((4 - first.weekday()) % 7) * DAY
    while day <= last:
        yield day
        day += 7 * DAY


def last_before(dates, cutoff, name):
    i = bisect_right(dates, cutoff)
    if not i:
        raise Hold(f"No eligible {name} record by {cutoff}.")
    return dates[i - 1]


def check_equal(a, b):
    if not isclose(a, b, abs_tol=1e-7, rel_tol=0):
        raise Hold("Arithmetic cross-check failed. Inspect units, signs and source values.")


def valid_values(values):
    # Broad magnitude check only for this historical sample, not a permanent economic rule.
    if not all(isfinite(v) for v in values.values()) or not (
        1000 <= values["WALCL"] <= 20000 and 0 <= values["TGA"] < 5000
        and 0 <= values["RRP"] < 5000
    ):
        raise Hold("Input outside the snapshot's USD billion ranges. Check units or missing values.")


def explain(start, end):
    parts = {k: SIGNS[k] * (end["values"][k] - start["values"][k]) for k in SIGNS}
    check_equal(sum(parts.values()), end["net"] - start["net"])
    return parts


def quantile(values, p):
    x = sorted(values)
    pos = (len(x) - 1) * p
    i = int(pos)
    return x[i] + (pos - i) * (x[min(i + 1, len(x)-1)] - x[i])


class Engine:
    def __init__(self, model=None):
        self.m = model or Model()
        self.w = sorted(self.m.walcl)
        self.t = sorted(self.m.tga)
        self.r = sorted(self.m.rrp)
        self.announcements = sorted({a.announced for a in self.m.auctions})
        self.latest = self.r[-1]

    def snapshot(self, d, *, realized=False):
        """Reconstruct a decision snapshot, or explicitly score an observation date."""
        if d not in self.m.rrp:
            raise Hold(f"No exact RRP observation on {d}. Select a reporting weekday.")
        wd = last_before(self.w, d if realized else d - 2 * DAY, "WALCL")
        td = d if realized else last_before(self.t, d - DAY, "TGA")
        if td not in self.m.tga:
            raise Hold(f"Missing exact TGA close on {d}. No carried-forward outcome.")
        if (d - wd).days > (6 if realized else 8):
            raise Hold(f"WALCL is too old for {d}. Last eligible observation {wd}.")
        if (d - td).days > 4:
            raise Hold(f"TGA is too old for {d}. Last eligible close {td}.")
        vals = {"WALCL": self.m.walcl[wd], "TGA": self.m.tga[td], "RRP": self.m.rrp[d]}
        valid_values(vals)
        net = vals["WALCL"] - vals["TGA"] - vals["RRP"]
        # The source balances have million-dollar precision. Recompute in integer millions.
        check_equal(net, sum(SIGNS[k] * round(vals[k] * 1000) for k in SIGNS) / 1000)
        return dict(date=str(d), values=vals, dates=dict(WALCL=str(wd), TGA=str(td), RRP=str(d)),
                    net=net, basis="outcome" if realized else "decision")

    def auction_check(self, s):
        anchor = date.fromisoformat(s["dates"]["TGA"])
        seen = last_before(self.announcements, anchor, "auction announcement")
        if (anchor - seen).days > 7:
            raise Hold(f"Last auction announcement {seen} is {(anchor-seen).days} days old at the "
                       f"{anchor} TGA anchor. Limit 7 days. Refresh the auction history before forecasting.")
        return seen

    def estimate(self, s, h):
        if h not in HORIZONS:
            raise Hold("Choose a 5, 10 or 15 weekday horizon.")
        seen = self.auction_check(s)
        anchor = date.fromisoformat(s["dates"]["TGA"])
        d = date.fromisoformat(s["date"])
        target = shift(d, h)
        count = sum((anchor + i*DAY).weekday() < 5 for i in range(1, (d - anchor).days + 1))
        try:
            rows = self.m.path(anchor, count + h)
        except ValueError as error:
            raise Hold(str(error)) from error
        if rows[-1]["date"] != str(target) or rows[0]["date"] != str(anchor):
            raise Hold("Calendar alignment failed. Check the decision date and target.")
        v = s["values"]
        fixed = v["WALCL"] - v["RRP"]
        cal = v["TGA"]
        for row in rows:
            cal += row["debt"] + row["nondebt"]
            check_equal(row["calendar"], cal)
            check_equal(row["blend"], (row["calendar"] + row["seasonal"]) / 2)
            row["net"] = fixed - row["blend"]
            check_equal(row["net"] - s["net"], v["TGA"] - row["blend"])
            if min(row["calendar"], row["seasonal"]) < 0:
                raise Hold("A TGA path crossed zero. Inspect assumptions before releasing a forecast.")
        last = rows[-1]
        return dict(target=str(target), h=h, anchor=str(anchor), last_auction=str(seen),
                    flat=s["net"], calendar=fixed-last["calendar"], seasonal=fixed-last["seasonal"],
                    blend=last["net"], tga=last["blend"], path=rows[count+1:])

    @cached_property
    def calibration(self):
        """Fixed training window. Only targets resolved before the evaluation period."""
        residuals = {h: [] for h in HORIZONS}
        for d in fridays(date(2022, 1, 1), date(2024, 12, 31)):
            try:
                s = self.snapshot(d)
                fc = self.estimate(s, 15)
            except Hold:
                continue
            for h in HORIZONS:
                t = shift(d, h)
                if t in self.m.tga and shift(t, 1) < START:
                    residuals[h].append(self.m.tga[t] - fc["path"][h-1]["blend"])
        return {h: (len(x), quantile(x, .2), quantile(x, .8))
                for h, x in residuals.items() if len(x) >= 30}

    def forecast(self, s, h):
        if date.fromisoformat(s["date"]) < START:
            raise Hold("The replay starts in 2025. Prior years are reserved for calibration.")
        fc = self.estimate(s, h)
        if h in self.calibration:
            n, q20, q80 = self.calibration[h]
            # TGA enters net liquidity with a minus sign. Reverse the bounds.
            fc.update(low=fc["blend"] - q80, high=fc["blend"] - q20, calibration_n=n)
        return fc

    def score(self, s, fc):
        t = date.fromisoformat(fc["target"])
        if t > self.latest or t >= max(self.t) + DAY:
            raise Hold(f"Target {t} has no settled observation in the archive.")
        outcome = self.snapshot(t, realized=True)
        predicted = dict(values={**s["values"], "TGA": fc["tga"]}, net=fc["blend"])
        parts = explain(predicted, outcome)
        error = outcome["net"] - fc["blend"]
        result = dict(actual=outcome, error=error, parts=parts,
                      flat_error=outcome["net"]-s["net"])
        if "low" in fc:
            result["inside"] = fc["low"] <= outcome["net"] <= fc["high"]
        return result

