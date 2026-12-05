"""The mixed route: meaning and words added, in both twins, and calibrated last."""

import copy
import json
import subprocess

import numpy as np

from web_search_helper.calibrate import Measure, _cost, _mix
from web_search_helper.engine import lexical, mixed, search, semantic
from web_search_helper.index import save
from web_search_helper.site import asset

QUESTIONS = {
    "fr": [
        "Quelle est la parabole de l'éléphant ?",
        "la recette du cassoulet toulousain",
        "audit des permissions",
    ],
    "en": ["What is the parable of the elephant?", "the recipe for apple pie", "audit of permissions"],
}


def test_the_route_is_off_without_a_threshold(lang_index, embedder):
    for q in QUESTIONS[lang_index.lang]:
        qv = embedder.encode([q])[0]
        on = copy.deepcopy(lang_index)
        on.meta["thresholds"]["mix_min"] = None
        assert search(on, q, qv)["sure"] == search(lang_index, q, qv)["sure"]


def test_a_low_threshold_answers_more(lang_index, embedder):
    idx = copy.deepcopy(lang_index)
    idx.meta["thresholds"].update(sem_min=2.0, lex_min=1e9)  # only the mixed route can answer
    q = QUESTIONS[idx.lang][0]
    qv = embedder.encode([q])[0]
    score = mixed(lexical(q, idx), semantic(qv, idx))
    idx.meta["thresholds"]["mix_min"] = score + 1e-6
    assert not search(idx, q, qv)["sure"]
    idx.meta["thresholds"]["mix_min"] = score - 1e-6
    assert search(idx, q, qv)["sure"]


def test_php_applies_the_mixed_route_like_python(php, lang_index, embedder, tmp_path):
    idx = copy.deepcopy(lang_index)
    idx.meta["thresholds"].update(sem_min=2.0, lex_min=1e9)
    vecs = embedder.encode(QUESTIONS[idx.lang])
    scores = sorted(mixed(lexical(q, idx), semantic(v, idx)) for q, v in zip(QUESTIONS[idx.lang], vecs))
    idx.meta["thresholds"]["mix_min"] = (scores[0] + scores[-1]) / 2  # some answered, some refused
    path = save(idx, tmp_path / f"{idx.lang}.php")
    runner = tmp_path / "runner.php"
    runner.write_text(
        "<?php define('WSH_NO_MAIN', true); require $argv[1]; $I = wsh_load($argv[2]);"
        "$out = []; foreach (json_decode(file_get_contents('php://stdin'), true) as $c)"
        " $out[] = wsh_search($I, $c['q'], $c['v'])['sure']; echo json_encode($out);",
        encoding="utf-8",
    )
    cases = [{"q": q, "v": [float(x) for x in v]} for q, v in zip(QUESTIONS[idx.lang], vecs)]
    out = subprocess.run(
        [php, str(runner), str(asset("search.php")), str(path)],
        input=json.dumps(cases),
        capture_output=True,
        text=True,
        check=True,
    )
    got = json.loads(out.stdout)
    ref = [search(idx, c["q"], np.asarray(c["v"], dtype=np.float32))["sure"] for c in cases]
    assert got == ref and any(ref) and not all(ref)


def _m(inside, top, best, conj=False):
    return Measure("q", inside, True, 4, 0, conj, best, top, 0.0)


def test_calibration_keeps_the_route_only_when_it_gains():
    th = {"sem_min": 0.9, "sec_min": 0.9, "lex_min": 99.0, "df_min": 9, "mix_min": None}
    # Inside questions with some meaning AND some words; outside ones with less of both.
    ms = [_m(True, 0.45, 6.0), _m(True, 0.5, 4.0), _m(False, 0.3, 1.0), _m(False, 0.35, 0.5)]
    found = _mix(ms, th)
    assert found["mix_min"] is not None and _cost(ms, found) == 0
    # Nothing separates them: the route stays off.
    flat = [_m(True, 0.4, 2.0), _m(False, 0.4, 2.0)]
    assert _mix(flat, th)["mix_min"] is None
