# AI Engineering Portfolio

I build and evaluate software that helps operators investigate backend incidents.

## Runbook Retrieval | Python

Given an incident question, Runbook Retrieval finds a passage in an operations manual and cites its Markdown section. The default BM25 search runs offline with the Python standard library. If the best match falls below a calibrated threshold, the application returns an empty answer.

On 18 held-out questions, the correct section ranked in the first three for all 14 answerable questions. The application returned 11 correct citations and abstained on all four unsupported questions. [Implementation and examples](projects/runbook-retrieval/README.md) · [Per-question results](projects/runbook-retrieval/results/bm25.json)

## Queue Triage Agent | C# and .NET

Queue Triage Agent recommends how an operator should respond to a message queue. Its Ollama adapter gives a model read-only access to the current snapshot and the service runbook. The host checks tool requests, enforces a call budget and hands the case to an operator when the evidence is incomplete.

On 12 labeled synthetic snapshots, a depth threshold matched four expected decisions and the ordered runbook matched all 12. In one local Qwen3 4B run, three cases produced correct decisions, eight timed out and one ended without the required tool evidence. The case records include the tool sequence, execution status and elapsed time. [Implementation and usage](projects/queue-triage/README.md) · [Model run](projects/queue-triage/results/qwen3-4b.json) · [Automated checks](https://github.com/ozguryildirm/ai-engineering-portfolio/actions/workflows/evaluate.yml)
