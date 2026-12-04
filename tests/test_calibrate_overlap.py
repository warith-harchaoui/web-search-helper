"""Calibration when the inside and outside questions overlap."""

from web_search_helper.calibrate import Measure, _cost, _least_wrong

TH = {"sem_min": 0.55, "sec_min": 0.561, "lex_min": 5.0, "df_min": 9}


def m(q, inside, top, sectop, best=0.0, conj=False):
    return Measure(q, inside, True, 3, 0, conj, best, top, sectop)


def test_overlap_is_searched_and_an_invented_answer_costs_double():
    ms = [
        m("in a", True, 0.70, 0.50),
        m("in b", True, 0.66, 0.45),
        m("in c", True, 0.52, 0.40),  # lower than an outside one: cannot be saved for free
        m("out near", False, 0.60, 0.42),
        m("out far", False, 0.20, 0.10),
    ]
    assert _cost(ms, TH) == 3  # the defaults refuse all three inside questions
    th = _least_wrong(ms, TH)
    assert _cost(ms, th) == 1  # only "in c" stays refused; "out near" is never answered
    assert th["sem_min"] > 0.60 and th["sem_min"] <= 0.66
