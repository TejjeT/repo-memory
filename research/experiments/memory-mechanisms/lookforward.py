"""Test A: does searching forward from a retrieved record find what changed it?

No language model is called. See PREDICTIONS.md for the rules fixed in advance.

    python lookforward.py rfc  RFC_INDEX_XML  OUT_JSON
    python lookforward.py lme  KU_JSONL  OUT_JSON

Needs numpy, scipy and fastembed.
"""

from __future__ import annotations

import calendar
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix

K, KEEP, SEEDS, RRF, DEPTH = 10, 6, 3, 60, 100
SESSIONS = 200  # per LongMemEval question
MONTHS = {name: i for i, name in enumerate(calendar.month_name) if name}
TOKEN = re.compile(r"[a-z0-9]+")
STOP = set(TOKEN.findall(
    "a an and are as at be by can do for from has have i in is it its my of on or that the "
    "this to was we were what which with you your how me about would could"
))


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


class Corpus:
    """BM25 and dense search over records with a date order."""

    def __init__(self, texts: list[str], order: list, vectors: np.ndarray):
        counts = [Counter(tokens(t)) for t in texts]
        self.vocab = {w: i for i, w in enumerate(sorted({w for c in counts for w in c}))}
        rows, cols, tf = [], [], []
        for r, c in enumerate(counts):
            for w, n in c.items():
                rows.append(r)
                cols.append(self.vocab[w])
                tf.append(n)
        n = len(texts)
        tf = np.array(tf, float)
        rows, cols = np.array(rows), np.array(cols)
        df = np.bincount(cols, minlength=len(self.vocab))
        self.idf = np.log(1 + (n - df + 0.5) / (df + 0.5))
        length = np.array([sum(c.values()) for c in counts], float)
        norm = 1.2 * (0.25 + 0.75 * length[rows] / length.mean())
        self.bm = csr_matrix((self.idf[cols] * tf * 2.2 / (tf + norm), (rows, cols)),
                             shape=(n, len(self.vocab))).tocsc()
        self.tfidf = csr_matrix((tf * self.idf[cols], (rows, cols)), shape=self.bm.shape)
        self.order, self.vectors = order, vectors
        rank = sorted(range(n), key=lambda i: order[i])
        self.age_rank = np.empty(n)
        self.age_rank[rank] = np.arange(n)[::-1]  # 0 is the newest

    def _top(self, scores: np.ndarray, mask=None) -> list[int]:
        if mask is not None:
            scores = np.where(mask, scores, -np.inf)
        best = np.argsort(-scores, kind="stable")[:DEPTH]
        return [int(i) for i in best if np.isfinite(scores[i])]

    def lexical(self, text=None, doc=None, mask=None) -> list[int]:
        if doc is None:
            ids = [self.vocab[w] for w in set(tokens(text)) if w in self.vocab]
        else:  # the 20 most distinctive words of the record
            row = self.tfidf[doc]
            ids = list(row.indices[np.argsort(-row.data)[:20]])
        return self._top(np.asarray(self.bm[:, ids].sum(axis=1)).ravel(), mask)

    def dense(self, vector: np.ndarray, mask=None) -> list[int]:
        return self._top(self.vectors @ vector, mask)


def fuse(*rankings: list[int]) -> list[int]:
    score: dict[int, float] = {}
    for ranking in rankings:
        for r, i in enumerate(ranking):
            score[i] = score.get(i, 0) + 1 / (RRF + r + 1)
    return sorted(score, key=lambda i: (-score[i], i))


def expand(c: Corpus, base: list[int], later_only: bool) -> list[int]:
    """Keep the top 6; fill 4 places from the neighbours of the top 3 hits."""
    lists = []
    for hit in base[:SEEDS]:
        mask = np.ones(len(c.order), bool)
        mask[hit] = False
        if later_only:
            mask &= np.array([o > c.order[hit] for o in c.order])
        lists += [c.lexical(doc=hit, mask=mask), c.dense(c.vectors[hit], mask)]
    kept = base[:KEEP]
    extra = [i for i in fuse(*lists) if i not in kept]
    return (kept + extra[: K - KEEP] + [i for i in base[KEEP:] if i not in extra[: K - KEEP]])[:K]


def systems(c: Corpus, query: str, vector: np.ndarray) -> dict[str, list[int]]:
    lex, den = c.lexical(text=query), c.dense(vector)
    base = fuse(lex, den)
    recent = sorted(base[:30], key=lambda i: c.age_rank[i])
    return {
        "bm25": lex[:K],
        "dense": den[:K],
        "fused": base[:K],
        "fused+feedback": expand(c, base, later_only=False),
        "fused+recent": fuse(base[:30], recent)[:K],
        "look-forward": expand(c, base, later_only=True),
    }


def embed(texts: list[str], query: bool = False) -> np.ndarray:
    from fastembed import TextEmbedding

    model = TextEmbedding("BAAI/bge-small-en-v1.5", threads=1)
    fn = model.query_embed if query else (
        lambda t: model.embed(t, batch_size=32, parallel=os.cpu_count()))
    # Batches of similar length avoid padding short records to the longest one.
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    done = list(fn([texts[i] for i in order]))
    out = np.empty((len(texts), len(done[0])), np.float32)
    out[order] = np.array(done)
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def rfc(path: str) -> list[dict]:
    ns = {"r": "https://www.rfc-editor.org/rfc-index"}
    docs = {}
    for e in ET.parse(path).getroot().findall("r:rfc-entry", ns):
        num = e.findtext("r:doc-id", namespaces=ns)
        abstract = " ".join("".join(p.itertext()) for p in e.findall("r:abstract/r:p", ns))
        words = " ".join(k.text or "" for k in e.findall("r:keywords/r:kw", ns))
        date = (int(e.findtext("r:date/r:year", namespaces=ns)),
                MONTHS[e.findtext("r:date/r:month", namespaces=ns)], int(num[3:]))
        link = {k: [d.text for d in e.findall(f"r:{k}/r:doc-id", ns)]
                for k in ("updated-by", "obsoleted-by")}
        if abstract:
            docs[num] = (e.findtext("r:title", namespaces=ns), abstract, words, date, link)
    ids = list(docs)
    at = {d: i for i, d in enumerate(ids)}
    texts = [" ".join(docs[d][:3]) for d in ids]
    c = Corpus(texts, [docs[d][3] for d in ids], embed(texts))
    asked = [d for d in ids if any(t in at for v in docs[d][4].values() for t in v)]
    vectors = embed([docs[d][0] for d in asked], query=True)
    rows = []
    for d, v in zip(asked, vectors, strict=True):
        link = {k: [at[t] for t in ts if t in at] for k, ts in docs[d][4].items()}
        got = systems(c, docs[d][0], v)
        # Exploratory, not in PREDICTIONS.md: how often the changer names the old ID.
        num = re.compile(rf"\brfc[ -]?0*{int(d[3:])}\b", re.I)
        row = {"id": d, "names_old": {k: [bool(num.search(texts[t])) for t in ts]
                                      for k, ts in link.items()}}
        for name, top in got.items():
            row[name] = {k: [t in top for t in ts] for k, ts in link.items()}
            row[name]["self"] = at[d] in top
        rows.append(row)
    return rows


def lme(path: str) -> list[dict]:
    """Read prepare_lme.py output. Each question keeps its evidence and random others."""
    items = [json.loads(line) for line in Path(path).read_text().splitlines()]
    rng = np.random.default_rng(0)
    text = {}
    for x in items:
        ids, gold = x["haystack_session_ids"], set(x["answer_session_ids"])
        others = [i for i, s in enumerate(ids) if s not in gold]
        keep = {i for i, s in enumerate(ids) if s in gold}
        keep |= set(rng.choice(others, SESSIONS - len(keep), replace=False).tolist())
        x["date"] = {ids[i]: x["haystack_dates"][i] for i in sorted(keep)}
        for i in keep:
            text[ids[i]] = " ".join(t["content"] for t in x["haystack_sessions"][i]) or "empty"
    ids = list(text)
    print(len(items), "questions,", len(ids), "sessions", flush=True)
    at = {s: i for i, s in enumerate(ids)}
    vec = embed([text[s][:800] for s in ids])
    qv = embed([x["question"] for x in items], query=True)
    rows = []
    for x, v in zip(items, qv, strict=True):
        date = x["date"]
        sids = list(date)
        c = Corpus([text[s] for s in sids], [date[s] for s in sids], vec[[at[s] for s in sids]])
        gold = sorted((s for s in x["answer_session_ids"] if s in date), key=date.get)
        row = {"id": x["question_id"]}
        for name, top in systems(c, x["question"], v).items():
            row[name] = [sids.index(s) in top for s in gold]  # oldest first; last is the update
        rows.append(row)
    return rows


if __name__ == "__main__":
    kind, src, out = sys.argv[1:]
    Path(out).write_text(json.dumps({"rfc": rfc, "lme": lme}[kind](src)))
