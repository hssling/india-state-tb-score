"""Analyses added after registration (src/addenda.py), synthetic inputs only."""
import math
import random

import pytest

from src import addenda as ad


def test_power_factor_and_detectable_rho():
    assert ad.power_factor() == pytest.approx((1.96 + 0.8416) / 1.96)
    assert ad.power_factor() == pytest.approx(1.4294, abs=1e-4)
    assert ad.rho_detectable(19) == pytest.approx(math.tanh(2.8016 * math.sqrt(1.06 / 16)))
    assert ad.rho_detectable(19) == pytest.approx(0.618, abs=1e-3)
    assert ad.rho_detectable(100) < ad.rho_detectable(19)


def test_critical_change_reduces_to_the_registered_threshold_without_overdispersion():
    c = ad.critical(se=1.0, s_2022=50.0, tau2=0.0, phi=1.0)
    for k in ("critical", "critical_add", "critical_mult"):
        assert c[k] == pytest.approx(1.96)
    for k in ("critical_pct", "critical_add_pct", "critical_mult_pct"):
        assert c[k] == pytest.approx(3.92)
    w = ad.critical(se=3.0, s_2022=60.0, tau2=16.0, phi=4.0)
    assert w["critical_add"] == pytest.approx(1.96 * 5.0)
    assert w["critical_mult"] == pytest.approx(1.96 * 3.0 * 2.0)
    assert w["critical_add_pct"] == pytest.approx(100 * 9.8 / 60)


def test_dirichlet_cv_formula_and_its_draws():
    cv = ad.dirichlet_cv((2, 3), 63.0)  # equal points: w = 0.5
    assert cv[2] == pytest.approx(math.sqrt(0.5 / (0.5 * 64)))
    assert cv[2] == pytest.approx(cv[3])
    # agrees with the spread of the deposited Dirichlet draws
    draws = [d[2] / 100 for d in ad.Q.dirichlet_weights(63.0, 20000, 1, indicators=(2, 3))]
    mean = sum(draws) / len(draws)
    sd = math.sqrt(sum((x - mean) ** 2 for x in draws) / (len(draws) - 1))
    assert sd / mean == pytest.approx(cv[2], rel=0.03)


def test_band_is_the_registered_q1_band():
    lo, hi = ad.band()
    assert lo == pytest.approx(-ad.Q1.TOL - ad.Q1.EPS)
    assert hi == pytest.approx(15 + ad.Q1.TOL + ad.Q1.EPS)


def test_detect_never_flags_the_truth_and_always_flags_a_gross_error():
    truth = {"A": 50.0, "B": 60.0, "C": 70.0}
    st = sorted(truth)
    assert ad.detect(truth, truth, st, 0.0, random.Random(1), reps=500) == 0.0
    low_eval = {s: v - 20 for s, v in truth.items()}  # residual >= 20 > 15 + tol
    assert ad.detect(truth, low_eval, st, 0.0, random.Random(1), reps=50) == 1.0
    high_eval = {s: v + 0.5 for s, v in truth.items()}  # negative residual only if u < 0.5
    near = ad.detect(truth, high_eval, st, 0.8, random.Random(1), reps=200)
    assert near == 0.0  # u >= 0.8 x 15 = 12 > 0.5


def test_detect_rate_matches_its_probability():
    # one state, residual = u - 1 with u = 10 a + 5 b, a, b ~ U(0, 1): out of band iff u < 1 - tol,
    # P(u < x) = x^2 / 100 for x <= 5
    truth, ev = {"A": 0.0}, {"A": 1.0}
    rate = ad.detect(truth, ev, ["A"], 0.0, random.Random(7), reps=200000)
    assert rate == pytest.approx((1 - ad.Q1.TOL) ** 2 / 100, rel=0.1)


def _toy():
    ach = {"A": {1: 0.9, 2: 0.6, 3: 0.5, 4: 0.85}, "B": {1: 1.1, 2: 0.7, 3: 0.9, 4: 0.9},
           "C": {1: 0.7, 2: 0.95, 3: 0.4, 4: 0.6}, "D": {1: 1.0, 2: 0.5, 3: 0.7, 4: None}}
    pub = {"A": 80.0, "B": 90.0, "C": 70.0, "D": 75.0}
    return ach, pub, [1, 2, 3, 4]


def test_simulate_shape_true_rule_never_rejected_and_seeded():
    ach, pub, inds = _toy()
    assert ad.scorable(ach, pub, inds) == ["A", "B", "C"]  # D lacks indicator 4
    res, s_obs, n = ad.simulate(ach, pub, inds, k_obs=1.25, reps=200)
    assert n == 3 and s_obs == pytest.approx(0.2)
    assert len(res) == len(ad.U_DISTS) * 2 * (3 + len(ad.SIM_SHORT) + 1)
    for dname, _ in ad.U_DISTS:
        for t in ("R1", "R2"):
            assert res[("rule", t, t, dname)] == 0.0
            assert ("shortfall", t, s_obs, dname) in res
    again, _, _ = ad.simulate(ach, pub, inds, k_obs=1.25, reps=200)
    assert again == res


def test_largest_leave_out_move_on_a_toy_ranking():
    ach = {"A": {1: 1.0, 4: 0.0}, "B": {1: 0.5, 4: 1.0}, "C": {1: 0.0, 4: 0.9}}
    s, rb, ra = ad.largest_leave_out_move(ach, [1, 4], 4)
    # base (R2, points 20 and 15): A 20, B 25, C 13.5 -> ranks B 1, A 2, C 3;
    # without 4: A 1, B 2, C 3; largest move 1 rank, ties broken by name (max of (1, 'B'), (1, 'A'))
    assert (s, rb, ra) == ("B", 1, 2)
