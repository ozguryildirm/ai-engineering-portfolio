# Queue Triage Agent

A .NET 10 command-line application for message queue operations. The `triage` command reads a queue snapshot and produces a JSON recommendation. The `eval` command scores a decision method against the same set of labeled snapshots.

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

Twelve hand-labeled synthetic snapshots exercise sample validity, consumer availability, dead letters and waiting time. A decision earns credit when its execution status is `ok` and its action matches the expected label. A fallback caused by a runtime failure counts as an execution error, even when the expected decision is human review. [Labeled cases](data/cases.json)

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
