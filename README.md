# AI Engineering Portfolio

I build Python tools for searching incident runbooks and evaluating how LLM agents handle backend operations.

## Runbook Retrieval | Python

Given an incident question, Runbook Retrieval finds a passage in an operations manual and cites its Markdown section. The default BM25 search runs offline with the Python standard library. If the best match falls below a calibrated threshold, the application returns an empty answer.

On 18 held-out questions, the correct section ranked in the first three for all 14 answerable questions. The application returned 11 correct citations and abstained on all four unsupported questions. [Implementation and examples](projects/runbook-retrieval/README.md) · [Per-question results](projects/runbook-retrieval/results/bm25.json)

## Queue Triage Evaluation | Python

The Python evaluator reads a recorded queue triage run, checks every decision against its labeled case and verifies the reported totals. It exposes per-case tool traces, counts incomplete or timed-out calls, and summarizes observed latency. It runs offline with the standard library.

The reference agent was built in .NET. On 12 labeled synthetic snapshots, the ordered runbook matched all 12 decisions. In the recorded Qwen3 4B run, three cases produced correct decisions, eight timed out and one ended without the required tool evidence. [Run the Python evaluator](projects/queue-triage/README.md#evaluate-a-saved-run-with-python) · [Recorded decisions](projects/queue-triage/results/qwen3-4b.json) · [Automated checks](https://github.com/ozguryildirm/ai-engineering-portfolio/actions/workflows/evaluate.yml)
