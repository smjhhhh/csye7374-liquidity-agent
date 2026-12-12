"""Bilingual question router, state-dependent tool loop and evidence-bound answers."""
import argparse
from datetime import date
import json
import re
from engine import Engine, Hold, START, explain, shift
from planner import plan, _slots, PROJECT, REVIEW, TRADE, OTHER

DEMO = [
    "What drove the 5-day change on 2026-09-18?",
    "Forecast liquidity for 10 weekdays from 2026-09-18.",
    "Review the 10-day forecast made on 2026-09-18.",
    "Forecast liquidity for 5 days from 2026-12-08.",
    "What was net liquidity on 2026-12-08?",
]


def amounts(parts):
    return " / ".join(f"{k} {v:+,.3f}" for k, v in parts.items())


def check_task(question, proposed):
    """Apply post-evaluation scope checks without changing the frozen planner benchmark."""
    q = question.casefold()
    if re.search(r"\b(spx|tesla|tsla|mortgages?|loans?|revenue|earnings)\b|营收|房贷|贷款|特斯拉|标普指数", q):
        return "unsupported"
    if proposed == "forecast" and re.search(r"方向.*(?:对|准)|direction.*(?:right|correct)", q):
        return "review" if _slots(q)[0] else "clarify"
    # A balance identity with no forward-looking language is a spot calculation.
    formula = all(re.search(pattern, q) for pattern in (
        r"walcl|fed(?:eral reserve)? assets|美联储总资产",
        r"tga|treasury cash|财政部现金",
        r"rrp|reverse repos?|逆回购",
        r"minus|subtract|减去|扣除|[−-]\s*(?:tga|rrp)",
    ))
    if formula and not any(p.search(q) for p in (PROJECT, REVIEW, TRADE, OTHER)):
        try:
            _, _, explicit = _slots(q)
        except ValueError:
            return "clarify"
        if not explicit and not re.search(r"\b(change|difference|trend)\b|变化|趋势|变动", q):
            return "status"
    return proposed


class Agent:
    def __init__(self, engine=None, *, url=None, model=None):
        self.tools = engine or Engine()
        self.url, self.model = url, model

    def ask(self, question):
        request = plan(question, url=self.url, model=self.model)
        proposed = request["intent"]
        intent = check_task(question, proposed)
        if intent == proposed:
            return self.execute(question, request)
        checked = dict(request, intent=intent)
        if intent == "status":
            checked["as_of"], checked["h"], _ = _slots(question.casefold())
        result = self.execute(question, checked)
        result["proposed_plan"] = request
        result["trace"].insert(0, dict(tool="scope", detail=f"Planner chose {proposed}. Task check selected {intent}."))
        return result

    def execute(self, question, request):
        """Act on one bounded plan. A tool failure changes which claims may be made."""
        intent, h = request["intent"], request["h"]
        result = dict(question=question, plan=request, status="ok", trace=[], unit="USD bn")
        t = self.tools

        def log(tool, detail):
            result["trace"].append({"tool": tool, "detail": detail})

        def finish(status, en, zh):
            result.update(status=status, answer=zh if re.search("[一-鿿]", question) else en)
            return result

        log("plan", f"{request['mode']} / {intent}")
        if intent == "clarify":
            return finish("clarify", "Give one task, one YYYY-MM-DD date and a 5, 10 or 15 weekday window. "
                          "For a review, give the original forecast date.",
                          "请指定一项任务、一个日期（YYYY-MM-DD）和 5、10 或 15 个工作日。复盘请给出预测发出日。")
        if intent == "unsupported":
            return finish("unsupported", "I can explain or replay US net liquidity. Trade calls and other topics are outside this model.",
                          "我可以分析美国净流动性并复盘历史预测。交易建议和其他话题超出了模型范围。")
        d = date.fromisoformat(request["as_of"]) if request["as_of"] else t.latest
        try:
            if not START <= d <= t.latest:
                raise Hold(f"Decision date outside the replay window {START} to {t.latest}.")
            log("as_of", f"{d} / WALCL +2 calendar days / TGA prior close / RRP same day")
            s = t.snapshot(d)
            result["snapshot"] = s
            net = s["net"]
            log("verify", f"Recomputed in integer USD millions. Net {net:,.3f} bn.")
            base = f"{d} net liquidity was ${net:,.3f}bn in the replay."
            cn = f"{d} 回放净流动性为 {net:,.3f} 十亿美元。"
            if intent == "status":
                return finish("ok", base + " " + amounts(s["values"]) + " (USD bn).",
                              cn + "余额分别为 " + amounts(s["values"]) + "，单位为十亿美元。")
            if intent == "drivers":
                start = shift(d, -h)
                log("compare", f"Reconstruct {start} under the same release rules.")
                p = t.snapshot(start)
                parts = explain(p, s)
                delta = net - p["net"]
                leader = max(parts, key=lambda k: abs(parts[k]))
                result.update(previous=p, parts=parts, change=delta)
                log("reconcile", f"Three contributions sum to {delta:+,.3f} bn.")
                return finish("ok", base + f" Change since {start} was {delta:+,.3f}bn. "
                              f"{leader} had the largest absolute contribution. " + amounts(parts) + " (USD bn).",
                              cn + f"相对 {start} 变化 {delta:+,.3f}，影响最大的是 {leader}。各项贡献 "
                              + amounts(parts) + "，单位为十亿美元。")

            log("auction_check", "Require an announcement within 7 calendar days of the TGA anchor.")
            f = t.forecast(s, h)
            result["forecast"] = f
            log("forecast", f"{f['anchor']} TGA anchor / {h} weekdays from {d} / target {f['target']}")
            log("verify", "Calendar flows, 50/50 blend, target date and net liquidity change reconcile.")
            if "low" in f:
                log("interval", f"{f['calibration_n']} earlier TGA residuals. Reverse quantiles for net liquidity.")
            if intent == "forecast":
                band = f" TGA-based band {f['low']:,.3f} to {f['high']:,.3f}bn." if "low" in f else ""
                zband = f"按 TGA 历史残差估算的区间为 {f['low']:,.3f} 至 {f['high']:,.3f}。" if band else ""
                return finish("ok", f"{f['target']} forecast ${f['blend']:,.3f}bn "
                              f"({f['blend']-net:+,.3f}bn). WALCL and RRP held flat." + band,
                              f"预计 {f['target']} 净流动性为 {f['blend']:,.3f} 十亿美元，较起点变化 "
                              f"{f['blend']-net:+,.3f}。假设 WALCL 和 RRP 持平。" + zband)
            if intent != "review":
                raise Hold("Unrecognized tool plan.")
            log("score", "Open target observations only after fixing the estimate.")
            r = t.score(s, f)
            result["review"] = r
            log("reconcile", f"Signed errors sum to {r['error']:+,.3f} bn.")
            predicted = f["blend"] - net
            realized = r["actual"]["net"] - net
            same = (predicted > 0) - (predicted < 0) == (realized > 0) - (realized < 0)
            r.update(predicted_change=predicted, realized_change=realized, direction_correct=same)
            en = f"Direction {'matched' if same else 'missed'}. Predicted {predicted:+,.3f}bn, realized {realized:+,.3f}bn."
            zh = f"方向判断{'正确' if same else '错误'}。预测变化 {predicted:+,.3f}，实际变化 {realized:+,.3f}。"
            log("direction", en)
            return finish("ok", f"{f['target']} realized ${r['actual']['net']:,.3f}bn vs forecast "
                          f"${f['blend']:,.3f}bn. Actual minus forecast {r['error']:+,.3f}bn. "
                          + amounts(r["parts"]) + " (USD bn). " + en,
                          f"{f['target']} 实际 {r['actual']['net']:,.3f}，预测 {f['blend']:,.3f}，"
                          f"实际减预测为 {r['error']:+,.3f}。误差分解 " + amounts(r["parts"]) + "，单位为十亿美元。" + zh)
        except Hold as error:
            reason = str(error)
            result["reason"] = reason
            log("withhold", reason)
            if "snapshot" in result:
                if "forecast" in result:
                    return finish("partial", f"Forecast fixed at ${f['blend']:,.3f}bn. Review withheld. " + reason,
                                  f"保留预测 {f['blend']:,.3f} 十亿美元。暂不评分。"+reason)
                if reason.startswith("Last auction"):
                    return finish("partial", base + " Forecast withheld. " + reason,
                                  cn + f"拍卖公告只到 {max(t.announcements)}，超过 7 天时限。需更新拍卖数据后才能预测。")
                return finish("partial", base + " Further analysis withheld. " + reason, cn+"其余分析暂停。"+reason)
            return finish("blocked", "No result. " + reason, "无法给出可靠结果。"+reason)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("question", nargs="?", default=DEMO[0])
    p.add_argument("--json", action="store_true")
    p.add_argument("--url", help="Optional local OpenAI-compatible /v1 endpoint")
    p.add_argument("--model")
    args = p.parse_args()
    response = Agent(url=args.url, model=args.model).ask(args.question)
    if args.json:
        print(json.dumps(response, ensure_ascii=False, indent=2, allow_nan=False))
    else:
        print(response["answer"])
        for item in response["trace"]:
            print(f"  {item['tool']:>14}  {item['detail']}")

