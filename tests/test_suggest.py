"""A question the page offers is answered, in both twins.

``suggest`` writes the page's suggestions into the index; the engine answers
each, its measured passage first, when it comes back word for word or close
enough in meaning, and leaves every other question to the usual rule.
"""

import copy
import json
import subprocess

import numpy as np

from web_search_helper.engine import same_words, search
from web_search_helper.index import save
from web_search_helper.site import asset
from web_search_helper.suggest import suggest

# Vague on purpose: the usual rule refuses it on the test corpus.
VAGUE = {"fr": "Et donc, pourquoi ?", "en": "What is that for?"}
OUTSIDE = {"fr": "la recette du cassoulet toulousain", "en": "the recipe for apple pie"}


def _with_suggestion(lang_index, embedder):
    idx = copy.deepcopy(lang_index)
    rep = suggest(idx, [VAGUE[idx.lang]], embedder)
    return idx, rep


def test_same_words_ignores_case_accents_and_punctuation():
    assert same_words("  Qu'est-ce que l'Éléphant ?") == same_words("qu est ce que l elephant")


def test_a_refused_suggestion_becomes_answered(lang_index, embedder):
    q = VAGUE[lang_index.lang]
    qv = embedder.encode([q])[0]
    assert not search(lang_index, q, qv)["sure"]
    idx, rep = _with_suggestion(lang_index, embedder)
    assert rep["suggested"][0]["rule_alone"] is False
    got = search(idx, q, qv, explain=True)
    assert got["sure"] and got["explain"]["suggested"] == q
    p = idx.meta["suggested"][0]["p"]
    assert got["hits"][0]["text"] in idx.passages[p]["t"]


def test_word_for_word_needs_no_vector(lang_index, embedder):
    idx, _ = _with_suggestion(lang_index, embedder)
    assert search(idx, VAGUE[idx.lang].upper() + " !!", words_only=True)["sure"]


def test_other_questions_keep_the_usual_rule(lang_index, embedder):
    idx, _ = _with_suggestion(lang_index, embedder)
    q = OUTSIDE[idx.lang]
    qv = embedder.encode([q])[0]
    assert search(idx, q, qv)["sure"] == search(lang_index, q, qv)["sure"] is False


def test_php_answers_suggestions_like_python(php, lang_index, embedder, tmp_path):
    idx, _ = _with_suggestion(lang_index, embedder)
    path = save(idx, tmp_path / f"{idx.lang}.php")
    runner = tmp_path / "runner.php"
    runner.write_text(
        "<?php define('WSH_NO_MAIN', true); require $argv[1]; $I = wsh_load($argv[2]);"
        "$out = []; foreach (json_decode(file_get_contents('php://stdin'), true) as $c)"
        " $out[] = wsh_search($I, $c['q'], $c['v']);"
        " echo json_encode($out, JSON_UNESCAPED_UNICODE | JSON_PRESERVE_ZERO_FRACTION);",
        encoding="utf-8",
    )
    qs = [VAGUE[idx.lang], VAGUE[idx.lang].upper(), OUTSIDE[idx.lang]]
    cases = []
    for q in qs:
        cases.append({"q": q, "v": None})
        cases.append({"q": q, "v": [float(x) for x in embedder.encode([q])[0]]})
    out = subprocess.run(
        [php, str(runner), str(asset("search.php")), str(path)],
        input=json.dumps(cases),
        capture_output=True,
        text=True,
        check=True,
    )
    for c, r in zip(cases, json.loads(out.stdout)):
        qv = None if c["v"] is None else np.asarray(c["v"], dtype=np.float32)
        ref = search(idx, c["q"], qv, words_only=qv is None)
        assert r["sure"] == ref["sure"], c
        assert [h["text"] for h in r.get("hits", [])] == [h["text"] for h in ref.get("hits", [])], c
