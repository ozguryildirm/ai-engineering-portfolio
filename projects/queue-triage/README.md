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

| Deterministic method | Decisions matching the runbook | Required handoffs correctly identified |
| --- | ---: | ---: |
| Depth threshold at 100 ready messages | 4 / 12 | 0 / 2 |
| Ordered runbook rules | 12 / 12 | 2 / 2 |

The dataset contains 12 hand-labeled synthetic snapshots. A decision earns credit when its status is `ok` and its action matches the label. A service failure that returns `request_review` counts as an execution error, even when the case calls for review. Ten scripted HTTP checks cover the model protocol, including tool scoping, malformed responses, retry behavior and request limits. [Cases](data/cases.json) · [Protocol checks](../../tests/QueueTriage.Checks/Program.cs) · [CI workflow](../../.github/workflows/evaluate.yml)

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
