# Net Liquidity Agent

CSYE 7374 · Fall 2026 · Individual final project

[Project report](docs/Net-Liquidity-Agent.pdf) · [Recorded cases](evidence/model-demo.json) · [Data sources](SOURCE.md) · [Test results](evidence/summary.json)

Ask what changed in US net liquidity, replay a forecast, and see why the agent sometimes refuses to produce a number. The agent runs locally against frozen public data. It accepts English and Chinese questions.

## Start in two commands

Use Python 3.10 or later. Open a terminal in the extracted folder. On macOS use `python3` if needed. The agent, browser interface, evaluation scripts and tests use the standard library.

~~~sh
python -m unittest discover -v
python app.py
~~~

Open [the local desk](http://127.0.0.1:8765/) and select English or 中文. Stop the server with Ctrl+C. The seven tabs replay recorded Qwen runs. Enter a question and press Run to execute a new request. The trace labels the active planner. Running locally does not fetch current market data.

~~~sh
python agent.py "What drove the 5-day change on 2026-09-18?"
python agent.py "Forecast liquidity for 10 weekdays from 2026-09-18." --json
python agent.py "Review the 10-day forecast made on 2026-09-18."
python agent.py "Forecast liquidity for 5 days from 2026-12-08."
python agent.py "截至2026-09-18，过去5天净流动性为什么变化？"
~~~

The default is offline rules. To use an existing local chat model, start an OpenAI-compatible endpoint with JSON output support and follow [PLANNER.md](PLANNER.md). The reference model was Qwen3.5-35B-A3B-Q4_K_M. Its weights are separate. To run the desk with that model, use the command below. An unavailable or invalid model response switches to labelled fallback rules.

~~~sh
python app.py --url http://127.0.0.1:18777/v1 --model Qwen3.5-35B-A3B-Q4_K_M
~~~

## Design

The earlier mortgage mini project answered questions over synthetic mortgage data and logged tool calls. This project carries the financial question-answering task into dated public records. It replaces open-ended model arithmetic with a bounded tool policy. The original liquidity research supplied the economic formula, the calendar and seasonal methods and the flat assumptions. The new work covers routing, reporting lags in the agent, data checks, conditional answers, independent recomputation, historical evaluation, a browser interface and error analysis.

| User goal | Actions | Possible stopping point |
| --- | --- | --- |
| Level | Select eligible records, normalize, recompute balance in integer millions | A missing or implausible balance blocks the level |
| Drivers | Reconstruct two snapshots, sign and sum the differences | Return only the current level if the comparison is unavailable |
| Forecast | Check the auction file, project TGA, verify the path and add an empirical range | Stale auction data allow a level but block the projection |
| Review | Reconstruct the requested forecast from its origin, then open the target observations and reconcile the error | An unobserved target gets no score |

The model selects an intent. Code extracts the explicit date and window, guards the inputs and chooses the next tool based on the returned evidence. The language model never supplies the numeric values. The agent does not place trades or infer returns. It handles one request at a time.

- Give one ISO date from 2025-01-01 through 2026-12-08. Without a date, the planner uses the latest archived RRP date. A review needs the original decision date. Weekends and missing exact RRP dates can be blocked.
- Choose 5, 10 or 15 weekdays. Default 5. Monday through Friday is an approximation and counts federal holidays. The end date is measured from the decision date, while the forecast starts at the earlier TGA anchor.
- All values are in USD billions. Net liquidity = WALCL − TGA − RRP. Snapshot rules require a WALCL observation at least two calendar days old, an earlier TGA close, and same-day RRP. The program accepts ages up to eight and four calendar days for WALCL and TGA. An eligible auction announcement within seven days of the TGA anchor is required for forecasting. These are prototype policies.
- The target uses its exact DTS close, exact RRP and the last WALCL observation on or before the target. Error = realized minus forecast. A positive error means the model projected too low. Only a review reads the realized target. A projection holds WALCL and RRP fixed and averages two TGA paths equally.
- The archive was captured on December 9, 2026. WALCL ends December 2, TGA December 7, RRP December 8 and auction announcements October 15. A request for the latest projection should return a partial answer. The records do not reconstruct revisions or exact release times. See [SOURCE.md](SOURCE.md) for inputs, units and the archived algorithm.

## Reproduce the experiments

~~~sh
python evaluate.py
python bands.py
python -m unittest discover -v
python app.py --export demo.html
~~~

The first command regenerates the numeric replay, omissions, timing audit and rules examples. The second runs a paired uncertainty experiment. The export reads the recorded model runs and evaluation results. It generates a portable HTML case viewer with no server and no live input box.

| Weekdays | N | Flat MAE | Calendar | Seasonal | 50/50 blend | Blend wins over flat | Band coverage |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 81 | 61.31 | 57.03 | 45.30 | 44.17 | 51 | 51.9% |
| 10 | 82 | 90.02 | 86.65 | 65.04 | 64.18 | 58 | 47.6% |
| 15 | 81 | 96.29 | 121.10 | 80.64 | 86.38 | 48 | 49.4% |

Mean absolute error (MAE) measures distance to the realized level in USD billions. The 91 Friday origins run from January 3, 2025 to September 25, 2026. Each method faces identical targets. Five unavailable origin Fridays removed 15 pairs, and missing outcome observations removed another 14. The windows overlap. The 244 pairs are descriptive replays with no claim of statistical independence, prospective performance or trading value. An independent replay of the archived pandas implementation reproduced all 244 targets and four methods within 1e-9 billion.

The original range uses the 20th and 80th percentiles of 2022–24 TGA errors, reversing their signs for net liquidity. A follow-up comparison limits both calibration methods to cases with complete outcomes. For 10 weekdays the common sample is 143, compared with 146 TGA-only observations in the original range. In the matched test, full net errors raised coverage from 48.8% to 63.4% and widened the band from 104.61 to 154.82 billion. Its mean interval score rose from 236.61 to 239.13. Lower is better. The score is width plus five times distance outside the range for a nominal central 60% interval. The wider interval did not consistently improve this combined metric. The prototype retains the original TGA range.

### Routing evaluation

An initial pilot and the revised development results are archived separately. A second agent created [36 new prompts](holdout.json) without access to the implementation after the planner was frozen. These are synthetic test cases, not a survey of users. The full intent, date and horizon matched on 35/36 with local Qwen and 24/36 with rules. A formula-only balance question triggered an incorrect forecast in the model. The final tab shows the original mistake. Routing accuracy and forecast error measure different outcomes.

After that evaluation, three changes were made in the application. Explicit balance identities get an additional task check, unrelated forecasts such as SPX or revenue are declined, and reviews now show whether the direction was correct. The original bilingual planner and saved results remain unchanged. The new checks are targeted regression tests, not another independent trial. Select Routing error in the local app, then click Run to compare the original failure with current behavior. The standalone HTML displays recorded runs only.

With the optional local server running, reproduce both sets without overwriting the reference files.

~~~sh
python planner_eval.py --out dev-local.json
python blind_eval.py --out holdout-local.json
~~~

| Evidence | Contents |
| --- | --- |
| [Recorded model examples](evidence/model-demo.json) and [offline examples](evidence/demo.json) | Question, plan, selected observations, result and trace |
| [Pilot](evidence/planner-pilot.json), [development](evidence/plans.json), [new prompts](evidence/holdout-results.json) | Expected and returned plans, including errors |
| [Summary](evidence/summary.json), [rows](evidence/replay.csv), [exclusions](evidence/omitted.csv) | Every origin and horizon in the replay |
| [Timing](evidence/timing.csv) | Observation-date vs lagged levels |
| [Band summary](evidence/bands.json) and [intervals](evidence/intervals.csv) | Matched calibration experiment |

## Project report

The [three-page report](docs/Net-Liquidity-Agent.pdf) links to this repository. Only rebuilding the PDF needs ReportLab. To add a shareable presentation link, supply the optional `--video` argument. The exported PDF is separate from the underlying data and code.

~~~sh
python -m pip install reportlab
python report.py --output Net-Liquidity-Agent.pdf
~~~

## Attribution

Mingjie Shen selected the research question and supplied the earlier liquidity framework. OpenAI Codex assisted in implementing the agent, preparing the data, creating tests and question sets, running comparisons, and drafting the report and demonstration notes. The recorded planning calls used local Qwen. The evidence files preserve the observed failures and the assumptions behind each comparison.
