# Runbook Retrieval

A Python command-line tool for finding an incident response procedure in eight fictional service runbooks. Each answer contains the exact passage and a Markdown section reference. A question with insufficient matching evidence returns `insufficient_evidence`.

## Ask a question

Run from this directory with Python 3.11 or later. The default BM25 retriever uses only the Python standard library.

~~~sh
python runbook.py ask "The queue has no connected consumers. What should the operator look at?"
python runbook.py ask "Which region stores our quarterly billing records?"
~~~

The first question returns [No connected consumers](runbooks/consumers.md#no-connected-consumers), which directs the operator to compare worker replicas with broker connections. The second returns an empty answer and source. Source paths are relative to this directory.

## Retrieval and evaluation

The search index contains 16 sections. Each section includes its document title, heading and body. BM25 ranks them with `k1=1.2` and `b=0.75`. The top section supplies the answer when its score meets the cutoff.

Twelve development questions set the cutoff. The objective weights correct citations on answerable questions and correct abstentions on unsupported questions equally. Ties use the higher cutoff. The evaluator then scores a separate set of 18 held-out questions. [Development questions](data/development.json) · [Held-out questions](data/held-out.json)

| Held-out measure | BM25 result |
| --- | ---: |
| Answerable questions with the labeled section in the first three results | 14 / 14 |
| Answerable questions that received the correct citation | 11 / 14 |
| Unsupported questions that received an abstention | 4 / 4 |

For the question about taking a replica down without interrupting in-flight handlers (`test-13`), the drain procedure ranked first. Its score fell below the development cutoff of 7.2024, so the operator received no answer. This example accounts for one of the three missed citations. [Drain procedure](runbooks/maintenance.md#draining-a-worker) · [All measured outcomes](results/bm25.json)

~~~sh
python runbook.py eval
python -m unittest discover
~~~

GitHub Actions runs the unit tests and reproduces the recorded BM25 evaluation. An optional dense retriever uses Ollama's `/api/embed` endpoint on localhost, normalizes the vectors and ranks the same passages by cosine similarity. With `all-minilm:22m` available, `python runbook.py --method dense eval` runs that evaluation. The published figures above cover BM25.
