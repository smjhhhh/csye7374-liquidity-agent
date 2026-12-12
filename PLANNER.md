# Question routing

The planner selects one action. A separate engine decides whether the data support that action. The model receives only the question and the intent definitions. Python extracts the explicit date and horizon from the question, even if the model proposes other arguments.

| Intent | Interpretation |
| --- | --- |
| `status` | Net liquidity at the requested snapshot |
| `drivers` | Components of the change over the preceding horizon |
| `forecast` | Forward estimate from the selected origin |
| `review` | Compare a forecast issued on the specified date with the later outcome |
| `clarify` | Ask for a single task, supported horizon or valid date |
| `unsupported` | Decline trade advice and out-of-scope tasks |

Use one YYYY-MM-DD date and 5, 10 or 15 weekdays. The default is five. A missing date selects the latest archived snapshot except for a review, which requires the forecast issue date. A date outside the data window passes to the engine unchanged. The engine can then explain the coverage problem. The default mode is offline rules. With a local endpoint, malformed responses or connection failures switch to rules and set the mode to `fallback`.

## Development experiment

[Per-question plans](evidence/plans.json) cover 12 English and 12 Chinese questions, four per intent. A match requires the expected intent, date and horizon together. Fallbacks count as model failures. Both arms share the same date parser and scope checks, so these are complete routing results after validation.

| Router | Exact plans | Fallbacks |
| --- | ---: | ---: |
| Offline rules | 21/24 | 0 |
| Local Qwen3.5 35B A3B, Q4_K_M | 24/24 | 0 |

The rules asked for clarification on an English question about a 15-day swing and a Chinese question asking where liquidity would stand ten weekdays later. The more consequential error came from “How far off was the 15-day liquidity projection issued on 2026-09-18?” The rules routed it to a new forecast, omitting the realized error. A valid horizon and correct arithmetic cannot fix an incorrect task choice.

The first model prompt produced 23/24. It asked for clarification on a valid historical level query. The revised prompt delegates date and horizon checks to Python. The table reports the rerun on the same development cases. These cases were used during prompt development and cannot establish out-of-sample accuracy. The lexical filters can miss new phrasing, compound requests and unfamiliar time expressions. Inspect the selected intent before using the numbers.

## Reproduce

Run the offline tests from the project directory.

~~~sh
python -m unittest -v test_planner
~~~

For the optional model comparison, the reference run used llama.cpp from LM Studio backend 2.86.1 on a 32 GB NVIDIA RTX 5090 with an existing local GGUF. Start a compatible server in one terminal.

~~~sh
llama-server -m Qwen3.5-35B-A3B-Q4_K_M.gguf --alias Qwen3.5-35B-A3B-Q4_K_M -ngl 99 -c 4096 -np 1 --host 127.0.0.1 --port 18777 --reasoning off
~~~

In a second terminal, run the following command. It sends the 24 questions one at a time at temperature zero. The server must support chat completions and JSON object responses.

~~~sh
python planner_eval.py --url http://127.0.0.1:18777/v1 --model Qwen3.5-35B-A3B-Q4_K_M --out plans-local.json
~~~

Compare the saved results with the bundled evidence and check the fallback count. Output may vary with model weights, templates or inference runtime. Stop the server with Ctrl+C when finished. Model weights are optional and distributed separately.
