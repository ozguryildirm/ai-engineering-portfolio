"""Passage retrieval over local Markdown runbooks."""

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class Passage:
    source: str
    document: str
    heading: str
    text: str

    @property
    def indexed_text(self) -> str:
        return f"{self.document}\n{self.heading}\n{self.text}"


@dataclass(frozen=True)
class Hit:
    passage: Passage
    score: float


def load_passages(directory: Path) -> list[Passage]:
    passages = []
    for path in sorted(directory.glob("*.md")):
        title, *sections = re.split(r"^## (.+)$", path.read_text(encoding="utf-8"), flags=re.M)
        if not title.startswith("# ") or not sections:
            raise ValueError(f"{path.name} requires a document title and at least one section")
        for heading, body in zip(sections[::2], sections[1::2], strict=True):
            heading, body = heading.strip(), body.strip()
            if not re.fullmatch(r"[A-Za-z0-9]+(?: [A-Za-z0-9]+)*", heading) or not body:
                raise ValueError(f"Invalid heading or empty section in {path.name}: {heading!r}")
            anchor = heading.lower().replace(" ", "-")
            passages.append(Passage(f"{directory.name}/{path.name}#{anchor}", title[2:].strip(), heading, body))
    if not passages or len({p.source for p in passages}) != len(passages):
        raise ValueError("The corpus must contain passages with unique citation anchors")
    return passages


_STOP = frozenset("a an and are as at be by can do does for from how i in is it of on or our should that the this to we what when which with".split())


def tokens(text: str) -> list[str]:
    return [word for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in _STOP]


class BM25:
    """BM25 with k1=1.2 and b=0.75. Ties use the citation path."""

    def __init__(self, passages: list[Passage]):
        self.passages = passages
        self.counts = [Counter(tokens(p.indexed_text)) for p in passages]
        lengths = [counts.total() for counts in self.counts]
        if not any(lengths):
            raise ValueError("The corpus has no indexable terms")
        average_length = sum(lengths) / len(passages)
        self.normalizers = [1.2 * (0.25 + 0.75 * n / average_length) for n in lengths]
        document_frequencies = Counter(term for counts in self.counts for term in counts)
        self.idf = {
            term: math.log1p((len(passages) - frequency + 0.5) / (frequency + 0.5))
            for term, frequency in document_frequencies.items()
        }

    def rank(self, questions: list[str]) -> list[list[Hit]]:
        rankings = []
        for question in questions:
            terms = sorted(set(tokens(question)) & self.idf.keys())
            hits = []
            for passage, counts, norm in zip(self.passages, self.counts, self.normalizers, strict=True):
                score = sum(self.idf[t] * 2.2 * counts[t] / (counts[t] + norm) for t in terms)
                if score > 0:
                    hits.append(Hit(passage, score))
            rankings.append(sorted(hits, key=lambda hit: (-hit.score, hit.passage.source)))
        return rankings


def embed(texts: list[str], model: str) -> list[list[float]]:
    payload = json.dumps({"model": model, "input": texts, "truncate": False}).encode()
    request = Request("http://127.0.0.1:11434/api/embed", payload, {"Content-Type": "application/json"})
    with urlopen(request, timeout=60) as response:
        vectors = json.load(response)["embeddings"]
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise ValueError("Embedding response length does not match the input batch")
    normalized = []
    for vector in vectors:
        if not isinstance(vector, list) or any(type(value) not in (int, float) for value in vector):
            raise ValueError("Embedding response must contain numeric vectors")
        length = math.hypot(*vector)
        if not math.isfinite(length) or length == 0:
            raise ValueError("Invalid embedding vector")
        normalized.append([value / length for value in vector])
    return normalized


class Dense:
    def __init__(self, passages: list[Passage], model: str):
        self.passages = passages
        self.model = model
        self.vectors = embed([p.indexed_text for p in passages], model)

    def rank(self, questions: list[str]) -> list[list[Hit]]:
        rankings = []
        for query in embed(questions, self.model):
            hits = [
                Hit(p, sum(x * y for x, y in zip(query, vector, strict=True)))
                for p, vector in zip(self.passages, self.vectors, strict=True)
            ]
            rankings.append(sorted(hits, key=lambda hit: (-hit.score, hit.passage.source)))
        return rankings
