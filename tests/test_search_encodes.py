"""``search`` encodes the question itself when the index names its model.

The README calls ``wsh.search(idx, q)`` with no vector. Before, that silently
ran the words-only engine, and every caller rebuilt the embedder from
``idx.meta["model"]`` to get the meaning half.
"""

from __future__ import annotations

import copy
import logging
import sys

import pytest

import web_search_helper as wsh
from web_search_helper import engine


def test_search_without_a_vector_uses_the_index_model(index, embedder):
    q = "audit des permissions"
    auto = wsh.search(index, q, explain=True)
    given = wsh.search(index, q, embedder.encode([q])[0], explain=True)
    assert auto["explain"]["top"] is not None, "the meaning half did not run"
    assert auto == given


def test_words_only_opts_out(index):
    r = wsh.search(index, "audit des permissions", explain=True, words_only=True)
    assert r["explain"]["top"] is None


def test_the_positional_signature_still_works(index, embedder):
    q = "audit des permissions"
    qv = embedder.encode([q])[0]
    assert wsh.search(index, q, qv, True) == wsh.search(index, q, qv, explain=True)


def test_missing_extra_falls_back_to_words_with_one_warning(index, monkeypatch, caplog):
    idx = copy.copy(index)
    idx.meta = {
        **index.meta,
        "model": {"python": "all-MiniLM-L6-v2", "browser": "Xenova/all-MiniLM-L6-v2"},
    }
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    monkeypatch.setattr(engine, "_WARNED", set())
    engine._index_embedder.cache_clear()
    q = "audit des permissions"
    with caplog.at_level(logging.WARNING, logger="web_search_helper.engine"):
        first = wsh.search(idx, q, explain=True)
        second = wsh.search(idx, q, explain=True)
    engine._index_embedder.cache_clear()
    assert first == second == wsh.search(index, q, explain=True, words_only=True)
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "words only" in warnings[0].getMessage()
    assert "pip install 'web-search-helper[embed]'" in warnings[0].getMessage()


@pytest.mark.parametrize("doc", ["README.md", "LISEZMOI.md"])
def test_the_python_example_runs_as_written(doc, tmp_path, monkeypatch):
    """The ``## Python`` block, on the quick start's sample corpus, with a weightless model."""
    import re
    from pathlib import Path

    from web_search_helper.embed import HashEmbedder

    text = (Path(__file__).resolve().parent.parent / doc).read_text(encoding="utf-8")
    code = re.search(r"## Python\n\n```python\n(.*?)```", text, re.S).group(1)
    sample = re.search(r"cat > corpus/elephant.jsonl <<'JSONL'\n(.*?)JSONL", text, re.S).group(1)
    (tmp_path / "corpus").mkdir()
    (tmp_path / "corpus" / "elephant.jsonl").write_text(sample, encoding="utf-8")
    (tmp_path / "build").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(wsh, "SentenceTransformerEmbedder", lambda: HashEmbedder(dim=32))
    printed = []
    monkeypatch.setattr("builtins.print", printed.append)
    exec(compile(code, doc, "exec"), {})
    assert printed and printed[0]["explain"]["top"] is not None
