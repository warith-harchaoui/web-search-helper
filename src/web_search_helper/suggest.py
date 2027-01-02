"""Write into an index the questions the page offers, so that each is answered.

A page that suggests "What does the logo mean?" under its search box makes a
promise: the visitor clicks it, the page must answer. The "I cannot answer"
rule does not know that promise; a short, vague suggestion often falls below
thresholds measured on longer questions. ``suggest`` records each suggestion
in ``meta["suggested"]`` with its vector and the passage that answers it best
(the first of the fused ranking, as if the rule had said yes); the engine then
answers it, that passage first, when it comes back word for word or within
``sug_min`` of its vector (see ``engine.suggested``).

The report says, for each suggestion, whether the rule alone would have
answered, and which section now answers: read it, a suggestion whose section
is wrong is a suggestion to rewrite.
"""

from __future__ import annotations

import numpy as np

from .engine import SUG_MIN, lexical, rrf, semantic, sure_enough
from .index import Index


def suggest(idx: Index, questions: list[str], embedder, sug_min: float | None = None) -> dict:
    """Suggestions measured and written into ``idx.meta`` (in memory), and a report."""
    vecs = embedder.encode(questions) if questions else np.zeros((0, idx.meta["dim"]))
    r = idx.meta["ranking"]
    sugs: list[dict] = []
    report = []
    for q, v in zip(questions, vecs):
        v = np.asarray(v, dtype=np.float64)
        kw = lexical(q, idx)
        sem = semantic(v, idx)
        p = rrf(kw["ranked"], sem["ranked"], r["rrf_k"], r["answer_pool"])[0]
        sugs.append({"q": q, "v": [round(float(x), 6) for x in v], "p": int(p)})
        report.append(
            {
                "q": q,
                "rule_alone": sure_enough(kw, sem, idx.meta["thresholds"]),
                "section": idx.passages[p]["s"],
                "top": round(sem["top"], 3),
            }
        )
    # Two suggestions closer than sug_min would capture each other's rewordings.
    th = sug_min if sug_min is not None else idx.meta["thresholds"].get("sug_min", SUG_MIN)
    close = []
    for i in range(len(sugs)):
        for j in range(i + 1, len(sugs)):
            c = float(np.dot(sugs[i]["v"], sugs[j]["v"]))
            if c >= th:
                close.append({"a": sugs[i]["q"], "b": sugs[j]["q"], "cos": round(c, 3)})
    idx.meta["suggested"] = sugs
    if sug_min is not None:
        idx.meta["thresholds"]["sug_min"] = sug_min
    return {"suggested": report, "too_close": close, "sug_min": th}
