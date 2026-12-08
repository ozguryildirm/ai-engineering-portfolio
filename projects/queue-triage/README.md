# Queue Triage Agent

This project uses Python to evaluate queue triage policies and verify recorded model decisions. The .NET 10 reference agent supplies the live Ollama tool loop and the archived model run.

## Compare triage policies in Python

Given the same snapshot, a depth alarm considers the number of waiting messages. The ordered runbook also checks sample freshness, new dead letters, consumer availability and waiting time. The 20 synthetic boundary cases include one-second changes at the freshness and waiting-time cutoffs, competing signals and incomplete measurements. Both policies run offline with Python 3.11 or later and the standard library.

| Policy | Matching decisions | Required handoffs correctly identified |
| --- | ---: | ---: |
| Depth alarm at 100 ready messages | 7 / 20 | 2 / 7 |
| Ordered runbook | 20 / 20 | 7 / 7 |

In `sample-age-120s` and `sample-age-121s`, four messages are waiting, one consumer is connected and the oldest message has waited 300 seconds. With a 120-second-old sample, the runbook recommends investigating the backlog. One second later the sample is stale, so the operator must review it. The depth alarm returns `monitor` for both. [Input snapshots and labels](data/policy-boundaries.json) · [Decisions for all 20 cases](results/policy-comparison.json)

Run these commands from the repository root.

~~~sh
python projects/queue-triage/policy_baselines.py
python projects/queue-triage/policy_baselines.py --case sample-age-120s
python projects/queue-triage/policy_baselines.py --case sample-age-121s
~~~

To reproduce the two baselines on the original 12 model-evaluation inputs, pass `--cases projects/queue-triage/data/cases.json`. [Python implementation](policy_baselines.py)

## Evaluate a saved run with Python

From the repository root, use Python 3.11 or later to verify the published run. The evaluator reads local JSON files with the standard library.

~~~sh
python projects/queue-triage/evaluate_run.py
python projects/queue-triage/evaluate_run.py --case mixed-signals
~~~

The summary recomputes decision accuracy, execution errors and required handoffs. It also counts tool calls and retries. The median and nearest-rank 95th percentile cover all case durations, including timeouts. For `mixed-signals`, the trace shows the model read the snapshot and the runbook before returning `inspect_dead_letters`.

You can pass the agent's raw `eval` JSON as the positional argument and an alternative label file via `--cases`. In an archived run the evaluator reads the full batch under `defaultRun.evaluation`, keeping warm-ups and single-case probes separate. An inconsistent label, trace or reported total exits with an error. [Python evaluator](evaluate_run.py) · [Archived run](results/qwen3-4b.json)

## Decision policy

The runbook checks sample validity and freshness before evaluating dead letters, consumer availability and the age of waiting messages. Rule order determines which action takes precedence when multiple signals are present. [Decision table](data/runbook.md)

| Case | Measurements | Depth threshold | Ordered runbook |
| --- | --- | --- | --- |
| `fresh-burst` | 240 ready, 6 consumers, oldest ready message 12 seconds | `investigate_backlog` | `monitor` |
| `stalled-small` | 12 ready, 0 consumers, oldest ready message 65 seconds | `monitor` | `inspect_consumers` |

## Tool execution

The Ollama adapter calls `http://127.0.0.1:11434/api/chat`. The model can request `get_queue_snapshot` and `read_triage_policy`. Both tools take an empty argument object and are bound to the current case. Case IDs and reference decisions stay in the evaluator.

The host accepts a final answer after both tools have supplied evidence and the model returns a recognized action. It allows up to four model requests and four tool calls per case. A temporary HTTP 503 can consume one retry inside that budget. Invalid arguments, unknown tools and exhausted budgets result in an operator handoff. The output records the tool sequence, retry count and status. Evaluation results also include elapsed milliseconds per case. [Adapter](OllamaTriage.cs)

## Evaluation

The archived model evaluation uses the original 12 labeled synthetic snapshots. A decision earns credit when its execution status is `ok` and its action matches the expected label. A fallback caused by a runtime failure counts as an execution error, even when the expected decision is human review. [Labeled cases](data/cases.json)

| Method | Matching decisions | Required handoffs correctly identified |
| --- | ---: | ---: |
| Depth threshold at 100 ready messages | 4 / 12 | 0 / 2 |
| Ordered runbook rules | 12 / 12 | 2 / 2 |
| Local Qwen3 4B, model-default thinking | 3 / 12 | 1 / 2 |

The recorded model run used Ollama 0.40.21, `qwen3:4b` (Q4_K_M) and an RTX 4070 Laptop GPU. The per-request timeout was 60 seconds. The `stalled-small` warm-up timed out before the batch. During the batch, eight cases timed out and one finished without the required tool evidence. The three successful cases were `fresh-burst`, `mixed-signals` and `stale-sample`. The measurements describe a single pass in dataset order, including startup effects. [Model digest, settings and per-case traces](results/qwen3-4b.json)

In one separate `stalled-small` probe with `--no-think`, the model read both tools. Its final response fell outside the accepted action codes. The host recorded `invalid_action` and handed the case to an operator. Eleven scripted HTTP checks exercise the protocol, including evidence requirements, retry behavior, request limits and the thinking option. [Adapter checks](../../tests/QueueTriage.Checks/Program.cs) · [CI workflow](../../.github/workflows/evaluate.yml)

## Run locally

Run from the repository root with the .NET 10 SDK.

~~~sh
dotnet run --project projects/queue-triage -- triage fresh-burst rules
dotnet run --project projects/queue-triage -- eval depth
dotnet run --project projects/queue-triage -- eval rules --check
dotnet run --project tests/QueueTriage.Checks
~~~

An evaluation returns exit code 1 on execution errors. The `--check` option also fails the command on a mismatched decision.

For local inference, start Ollama with a tool-capable model installed. Use its tag from `ollama list`. [Ollama tool calling](https://docs.ollama.com/capabilities/tool-calling)

~~~sh
dotnet run --project projects/queue-triage -- triage fresh-burst ollama qwen3:4b
dotnet run --project projects/queue-triage -- eval ollama qwen3:4b
~~~

The default CLI mode uses the ordered rules. On Ollama requests, `--no-think` sets `think` to `false`. Without that flag, Ollama uses the model's default thinking setting.
