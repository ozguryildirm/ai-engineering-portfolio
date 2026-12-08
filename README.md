# AI Engineering Portfolio

I build Python tools for searching incident runbooks and evaluating how LLM agents handle backend operations.

## Runbook Retrieval | Python

Given an incident question, Runbook Retrieval finds a passage in an operations manual and cites its Markdown section. The default BM25 search runs offline with the Python standard library. If the best match falls below a calibrated threshold, the application returns an empty answer.

On 18 held-out questions, the correct section ranked in the first three for all 14 answerable questions. The application returned 11 correct citations and abstained on all four unsupported questions. [Implementation and examples](projects/runbook-retrieval/README.md) · [Per-question results](projects/runbook-retrieval/results/bm25.json)

## Queue Triage Evaluation | Python

Two Python policies recommend an operator action from queue measurements. On 20 synthetic boundary cases, a queue-depth alarm matched 7 decisions and identified 2 of 7 required handoffs. The ordered runbook matched all 20 decisions and identified all 7 handoffs. [Compare the policies](projects/queue-triage/README.md#compare-triage-policies-in-python) · [Per-case decisions](projects/queue-triage/results/policy-comparison.json)

The Python trace evaluator checks a separate 12-case run from the .NET reference agent. Qwen3 4B produced three correct decisions, eight timeouts and one response with missing tool evidence. The evaluator verifies the decisions against their labels and reports the tool calls, retries and observed latency. [Inspect a recorded decision](projects/queue-triage/README.md#evaluate-a-saved-run-with-python) · [Recorded model run](projects/queue-triage/results/qwen3-4b.json) · [Automated checks](https://github.com/ozguryildirm/ai-engineering-portfolio/actions/workflows/evaluate.yml)
