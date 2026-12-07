# AI Engineering Portfolio

I build and evaluate LLM workflows for backend operations.

## Queue Triage Agent

Queue Triage Agent is a .NET 10 application that recommends how an operator should respond to a message queue. Its Ollama adapter exposes two read-only tools for the current queue snapshot and the service runbook. The host checks the model's tool requests, enforces a call budget and hands the case to an operator when the evidence is incomplete. Each result includes the action, tool sequence, retry count and execution status.

Queue depth alone can hide a stalled consumer or flag a healthy burst. On 12 labeled synthetic snapshots, the depth threshold matched 4 policy decisions. The ordered runbook matched all 12, including both cases that required human review. Ten scripted HTTP checks exercise the model integration, including tool access, recovery from a temporary outage and rejection of an unsupported action.

[Implementation and usage](projects/queue-triage/README.md) · [Evaluation cases](projects/queue-triage/data/cases.json) · [CI results](https://github.com/ozguryildirm/ai-engineering-portfolio/actions/workflows/evaluate.yml)
