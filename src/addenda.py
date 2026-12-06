"""ADDED AFTER REGISTRATION (not pre-specified, not logged in plan section 13): analyses added
in December 2026 for the article version of the study, after the registered, exploratory and
post hoc analyses were complete. None replaces a registered result. Every output row has
label = "added".

Usage: python -I src/addenda.py

Inputs are the committed outputs (outputs/*.csv, q1_2023_selection.json) and the extracted
2023 indicator values; the functions are the deposited ones (src/score.py, src/q1_reproduce.py,
src/q2_robust.py, src/explore_udst.py, src/posthoc.py).

1. Critical change (Q4, rule R2, indicators 1, 2, 3, 4 and 6, rescaled). The registered noise
   threshold 1.96 SE of the change (plan 10.3) as a share of the 2022 score; with additive
   overdispersion 1.96 sqrt(SE^2 + tau^2) and with multiplicative overdispersion
   1.96 SE sqrt(phi) (tau^2 and phi from outputs/posthoc_summary.csv, binomial SEs). The change
   detectable with 80% power is (1.96 + 0.8416) / 1.96 times the critical change; the rho
   detectable with 80% power with n units is tanh((1.96 + 0.8416) sqrt(1.06 / (n - 3)))
   (Fieller's variance, plan 9.1).
2. R1 against R2: registered Q4 verdicts and the 95% multiplicative funnel position of each
   state under both rules (outputs/posthoc_q4_states.csv, binomial SEs).
3. Oldham sensitivity: src.posthoc.oldham (seed and draws of the post hoc analysis) without
   Lakshadweep, and without Lakshadweep and Ladakh.
4. Q1 band, rule R2: the indicator 7 expenditure ratio (points 10 x ratio) that would absorb
   the largest R2 excess with indicator 9 at full points: 1 + max violation / 10.
5. Q1 residual decomposition: total excess over the band before and after the exploratory
   indicator 3 scaling (outputs/exploratory_udst_scaling_2023.csv), rules R2 and R1.
6. Q2 against the base rebuilt ranking: central 95% of Spearman's rho between each weight
   draw's ranking and the base R2 ranking (the deposited draws: q2_robust.dirichlet_weights,
   same seed and number); the coefficient of variation of each Dirichlet(c w) weight,
   sqrt((1 - w) / (w (c + 1))); the largest rank move when indicator 4 is left out; the two
   lowest shares of draws in which a top- or bottom-fifth state keeps its fifth (c = 63).
7. Known-truth simulation of the Q1 admissibility band. For each of SIM_REPS replicates per
   scenario a synthetic published score is built for each scorable state as the partial score
   under the true rule from the true inputs plus 10 a7 + 5 a9, with a7 and a9 drawn
   independently from Uniform(low, 1); the evaluator rebuilds the partial score from the
   published inputs under a candidate rule and applies the registered band (0 to 15 points,
   tolerance TOL). Detected = share of replicates with at least one state outside the band.
   Scenarios: every true rule R1, R2 against every evaluator rule R1-R3; and indicator 3
   counts short by 5%, 10%, 20% and the observed shortfall 1 - 1/k (k of the exploratory
   analysis), true achievement = published / (1 - shortfall). One random.Random(SIM_SEED)
   per range of the unpublished achievements, drawn in the order written in simulate().

Writes outputs/addenda_summary.csv, outputs/addenda_critical_change.csv and
outputs/addenda_simulation.csv.
"""
import csv
import json
import math
import os
import random
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src import explore_udst as X  # noqa: E402
from src import posthoc as P  # noqa: E402
from src import q1_reproduce as Q1  # noqa: E402
from src import q2_robust as Q  # noqa: E402
from src import score as sc  # noqa: E402

LABEL = "added"
YEAR = 2023
Z, Z80 = 1.96, 0.8416
IND7_POINTS = 10
SET_Q4 = "1,2,3,4,6"
DROPS = (("no_LD", ("Lakshadweep",)), ("no_LD_LA", ("Lakshadweep", "Ladakh")))
SIM_SEED, SIM_REPS = 20261205, 2000
SIM_SHORT = (0.05, 0.10, 0.20)
U_DISTS = (("uniform", 0.0), ("near_full", 0.8))  # unpublished achievements ~ Uniform(low, 1)
OUT_SUMMARY = os.path.join(ROOT, "outputs", "addenda_summary.csv")
OUT_CRIT = os.path.join(ROOT, "outputs", "addenda_critical_change.csv")
OUT_SIM = os.path.join(ROOT, "outputs", "addenda_simulation.csv")


def _rows(name):
    with open(os.path.join(ROOT, "outputs", name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def inputs(root=ROOT):
    """(achievement, published 2023 scores, indicators available) for score year 2023."""
    ext = os.path.join(root, "data", "extracted")
    rws = [r for r in sc.load(os.path.join(ext, "itr2024_indicators.csv"))
           if int(r["score_year"]) == YEAR]
    pub = {r["state"]: float(r["score"]) for r in sc.load(os.path.join(ext, "itr2024_scores.csv"))
           if int(r["score_year"]) == YEAR and r["score"].strip()}
    with open(os.path.join(root, "outputs", f"q1_{YEAR}_selection.json"), encoding="utf-8") as f:
        sel = json.load(f)
    return sc.achievement(rws), pub, list(sel["available_indicators"])


# ---- 1. critical change and power ---------------------------------------------------------

def power_factor(z=Z, z80=Z80):
    """Ratio of the change detectable with 80% power to the critical change."""
    return (z + z80) / z


def rho_detectable(n, z=Z, z80=Z80):
    """|rho| detectable with 80% power with n units (Fieller's variance 1.06 / (n - 3))."""
    return math.tanh((z + z80) * math.sqrt(1.06 / (n - 3)))


def critical(se, s_2022, tau2, phi, z=Z):
    """Critical change in points and in % of the 2022 score: binomial, additive, multiplicative."""
    c, a, m = z * se, z * math.sqrt(se ** 2 + tau2), z * se * math.sqrt(phi)
    return {"critical": c, "critical_pct": 100 * c / s_2022, "critical_add": a,
            "critical_add_pct": 100 * a / s_2022, "critical_mult": m,
            "critical_mult_pct": 100 * m / s_2022}


# ---- 6. Q2 against the base rebuilt ranking -------------------------------------------------

def dirichlet_cv(inds, c):
    """Coefficient of variation of each component of Dirichlet(c w), w = CTD points rescaled."""
    tot = sum(sc.POINTS[i] for i in inds)
    return {i: math.sqrt((1 - sc.POINTS[i] / tot) / (sc.POINTS[i] / tot * (c + 1))) for i in inds}


def rho_base_draws(ach, inds, c, rule="R2"):
    """(2.5th percentile, median, 97.5th percentile) of Spearman's rho between each deposited
    weight draw's ranking and the base rebuilt ranking."""
    base = sc.score(ach, rule, indicators=inds, rescale=True)
    fm = Q._fmatrix(ach, rule, inds)
    states = sorted(s for s, v in base.items() if v is not None)
    rb = Q.average_ranks({s: base[s] for s in states})
    rbv = [rb[s] for s in states]
    rho = []
    for wd in Q.dirichlet_weights(c, Q.N_DRAWS, Q.SEED, indicators=inds):
        wv = [wd[i] for i in inds]
        rd = Q.average_ranks({s: sum(x * y for x, y in zip(wv, fm[s])) for s in states})
        rho.append(Q._pearson([rd[s] for s in states], rbv))
    return Q._tails(rho)


def largest_leave_out_move(ach, inds, drop, rule="R2"):
    """(state, base rank, rank without indicator `drop`) of the largest rank move."""
    base = sc.score(ach, rule, indicators=inds, rescale=True)
    alt = Q.restrict_to_base(sc.score(ach, rule, indicators=[i for i in inds if i != drop],
                                      rescale=True), base)
    rb, ra = Q._common_ranks(base, alt)
    _, s = max((abs(ra[s] - rb[s]), s) for s in rb)
    return s, rb[s], ra[s]


# ---- 7. known-truth simulation of the band --------------------------------------------------

def band(tol=Q1.TOL, eps=Q1.EPS, width=15.0):
    """Registered band of the residual: 0 to the unpublished points, with tolerance."""
    return -tol - eps, width + tol + eps


def detect(truth_partial, eval_partial, states, low, rng, reps=SIM_REPS, bounds=None):
    """Share of `reps` replicates in which at least one state's residual leaves the band."""
    lo_b, hi_b = bounds or band()
    hits = 0
    for _ in range(reps):
        for s in states:
            u = 10 * rng.uniform(low, 1) + 5 * rng.uniform(low, 1)
            r = truth_partial[s] + u - eval_partial[s]
            if not lo_b <= r <= hi_b:
                hits += 1
                break
    return hits / reps


def scorable(ach, pub, inds):
    return sorted(s for s in pub if all(
        sc.score(ach, r, indicators=inds).get(s) is not None for r in ("R1", "R2", "R3")))


def simulate(ach, pub, inds, k_obs, reps=SIM_REPS, seed=SIM_SEED):
    """{(kind, true rule, evaluator rule or shortfall, range name): detection share}, the
    observed shortfall and the number of states."""
    states = scorable(ach, pub, inds)
    s_obs = 1 - 1 / k_obs
    part = {r: sc.score(ach, r, indicators=inds) for r in ("R1", "R2", "R3")}
    res = {}
    for dname, low in U_DISTS:
        rng = random.Random(seed)
        for t in ("R1", "R2"):
            for e in ("R1", "R2", "R3"):
                res[("rule", t, e, dname)] = detect(part[t], part[e], states, low, rng, reps)
            for sh in SIM_SHORT + (s_obs,):
                true = sc.score(X.scaled_achievement(ach, 1 / (1 - sh)), t, indicators=inds)
                res[("shortfall", t, sh, dname)] = detect(true, part[t], states, low, rng, reps)
    return res, s_obs, len(states)


# ---- run ------------------------------------------------------------------------------------

def _cell(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(int(v))
    return repr(v) if isinstance(v, float) else str(v)


def _write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        for r in rows:
            w.writerow([_cell(r.get(h)) for h in header])


def main():
    summary = []

    def add(analysis, rule, quantity, value, lo=None, hi=None, n=None, note=""):
        summary.append({"label": LABEL, "analysis": analysis, "rule": rule, "quantity": quantity,
                        "value": value, "lo": lo, "hi": hi, "n": n, "note": note})

    # 1. critical change
    od = {(r["rule"], r["quantity"]): float(r["value"]) for r in _rows("posthoc_summary.csv")
          if r["indicator_set"] == SET_Q4 and r["se_variant"] == "binomial" and r["value"]
          and r["quantity"] in ("phi", "tau2")}
    ph = [r for r in _rows("posthoc_q4_states.csv") if r["se_variant"] == "binomial"]
    by = {}
    for r in ph:
        by.setdefault(r["state"], {})[r["rule"]] = r
    reg = {r["state"]: r for r in _rows("q4_2022_2023_states.csv")
           if r["rule"] == "R2" and r["primary"] == "1"}
    tau2, phi = od[("R2", "tau2")], od[("R2", "phi")]
    crit_rows, comp = [], []
    for s in sorted(by):
        r2, r1 = by[s].get("R2"), by[s].get("R1")
        row = {"label": LABEL, "rule": "R2", "indicator_set": SET_Q4, "state": s,
               "net_notified_2022": reg[s]["net_notified_2022"] if s in reg else None,
               "s_2022": r2["s_2022"] if r2 else None, "change": r2["change"] if r2 else None,
               "pct_change": r2["pct_change"] if r2 else None,
               "se_change": r2["se_change"] if r2 else None,
               "exceeds_R2": r2["exceeds_registered"] if r2 else None,
               "exceeds_R1": r1["exceeds_registered"] if r1 else None}
        for rule, r in (("R2", r2), ("R1", r1)):
            row[f"funnel_high_{rule}"] = (None if not r or r["outside95_mult"] == "" else
                                          int(r["outside95_mult"] == "1" and float(r["z_funnel"]) > 0))
        if r2 and r2["se_change"] and r2["exceeds_registered"] != "":
            row.update(critical(float(r2["se_change"]), float(r2["s_2022"]), tau2, phi))
            comp.append(row)
        crit_rows.append(row)
    a = "critical change"
    pc = [r["critical_pct"] for r in comp]
    add(a, "R2", "n_states", len(comp), n=len(comp))
    add(a, "R2", "critical_pct_median", statistics.median(pc), min(pc), max(pc), len(comp),
        "1.96 SE of the change as % of the 2022 score; lo and hi = range")
    add(a, "R2", "abs_pct_change_median", statistics.median(abs(float(r["pct_change"])) for r in comp),
        n=len(comp))
    for q in ("critical_add", "critical_add_pct", "critical_mult_pct"):
        v = [r[q] for r in comp]
        add(a, "R2", q + "_range", None, min(v), max(v), len(comp),
            f"tau2 {tau2!r}, phi {phi!r} (posthoc_summary.csv, binomial)")
    add("power", "", "power80_factor", power_factor(), note="(1.96 + 0.8416) / 1.96")
    n_units = int(next(r["n"] for r in _rows("posthoc_summary.csv")
                       if r["quantity"] == "rho_point" and r["rule"] == "R2"))
    add("power", "R2", "rho_detectable_80", rho_detectable(n_units), n=n_units,
        note="tanh((1.96 + 0.8416) sqrt(1.06 / (n - 3)))")

    # 2. R1 against R2
    both = [r for r in crit_rows if r["exceeds_R2"] not in (None, "") and r["exceeds_R1"] not in (None, "")]
    flips = [r for r in both if r["exceeds_R1"] != r["exceeds_R2"]]
    add("R1 against R2", "R1,R2", "n_verdicts_agree", len(both) - len(flips), n=len(both),
        note="disagree: " + "; ".join(f"{r['state']} (beyond noise under "
                                      f"{'R2' if r['exceeds_R2'] == '1' else 'R1'} only)" for r in flips))
    for rule in ("R2", "R1"):
        high = [r["state"] for r in crit_rows if r[f"funnel_high_{rule}"] == 1]
        add("R1 against R2", rule, "n_funnel_high95_mult", len(high), note="; ".join(high))
    hb = [r["state"] for r in crit_rows if r["funnel_high_R2"] == 1 and r["funnel_high_R1"] == 1]
    add("R1 against R2", "R1,R2", "n_funnel_high95_mult_both", len(hb), note="; ".join(hb))

    # 3. Oldham sensitivity
    for rule in ("R2", "R1"):
        s22 = {s: float(d[rule]["s_2022"]) for s, d in by.items() if rule in d and d[rule]["s_2022"]}
        s23 = {s: float(d[rule]["s_2023"]) for s, d in by.items() if rule in d and d[rule]["s_2023"]}
        for tag, drop in DROPS:
            r, lo, hi, n, _, rho, slo, shi = P.oldham(
                {k: v for k, v in s22.items() if k not in drop},
                {k: v for k, v in s23.items() if k not in drop}, random.Random(P.SEED))
            note = f"without {' and '.join(drop)}; {P.N_BOOT} bootstrap draws, seed {P.SEED}"
            add("Oldham sensitivity", rule, f"oldham_r_{tag}", r, lo, hi, n, note)
            add("Oldham sensitivity", rule, f"oldham_rho_{tag}", rho, slo, shi, n, note)

    # 4-5. Q1 band
    q1 = _rows(f"q1_{YEAR}.csv")
    vmax = max(float(r["violation"]) for r in q1 if r["rule"] == "R2" and r["violation"])
    add("Q1 band", "R2", "indicator7_ratio_absorbing_max_excess", 1 + vmax / IND7_POINTS,
        note="1 + max violation / 10, indicator 9 at full points")
    ex = [r for r in _rows(f"exploratory_udst_scaling_{YEAR}.csv") if r["row_type"] == "state"]
    for rule in ("R2", "R1"):
        before = sum(float(r["violation"]) for r in q1 if r["rule"] == rule and r["violation"])
        after = sum(float(r["violation"]) for r in ex if r["rule"] == rule and r["violation"])
        add("Q1 decomposition", rule, "excess_before", before)
        add("Q1 decomposition", rule, "excess_after_indicator3_scaling", after)
        add("Q1 decomposition", rule, "share_removed", 1 - after / before)

    # 6. Q2
    ach, pub, inds = inputs()
    cv9 = dirichlet_cv(range(1, 10), 63.0)
    add("Q2 against base", "", "dirichlet_cv_c63_nine", None, min(cv9.values()), max(cv9.values()), 9,
        "sqrt((1 - w) / (w (c + 1))); lo and hi = range over the nine indicators")
    for sname, c in Q.SETTINGS:
        lo, med, hi = rho_base_draws(ach, inds, c)
        add("Q2 against base", "R2", f"rho_base_{sname}", med, lo, hi, Q.N_DRAWS,
            f"median and 2.5th-97.5th percentiles; seed {Q.SEED}")
    s, rb, ra = largest_leave_out_move(ach, inds, 4)
    add("Q2 against base", "R2", "leave_out_4_largest_move", ra - rb,
        note=f"{s}: rank {rb:g} to {ra:g}")
    fifths = sorted((float(r["share_stays"]), r["state"], r["base_fifth"])
                    for r in _rows(f"q2_{YEAR}_fifths.csv")
                    if r["rule"] == "R2" and r["setting"] == "c63" and r["share_stays"])
    for share, st, fifth in fifths[:2]:
        add("Q2 against base", "R2", "fifth_retention_lowest", share, note=f"{st} ({fifth} fifth)")

    # 7. simulation
    k_obs = float(next(r["k"] for r in _rows(f"exploratory_udst_scaling_{YEAR}.csv") if r["k"]))
    res, s_obs, n = simulate(ach, pub, inds, k_obs)
    sim_rows = []
    for (kind, t, x, dname), v in res.items():
        sim_rows.append({"label": LABEL, "scenario": kind, "true_rule": t,
                         "evaluator_rule": x if kind == "rule" else t,
                         "shortfall": x if kind == "shortfall" else None,
                         "observed_shortfall": int(kind == "shortfall" and x == s_obs),
                         "unpublished_range": f"{dict(U_DISTS)[dname]:g} to 1",
                         "reps": SIM_REPS, "n_states": n, "seed": SIM_SEED, "detected": v})
    add("simulation", "", "observed_shortfall", s_obs, n=n, note=f"1 - 1/k, k = {k_obs!r}")

    _write(OUT_SUMMARY, ["label", "analysis", "rule", "quantity", "value", "lo", "hi", "n", "note"],
           summary)
    _write(OUT_CRIT, ["label", "rule", "indicator_set", "state", "net_notified_2022", "s_2022",
                      "change", "pct_change", "se_change", "critical", "critical_pct",
                      "critical_add", "critical_add_pct", "critical_mult", "critical_mult_pct",
                      "exceeds_R2", "exceeds_R1", "funnel_high_R2", "funnel_high_R1"], crit_rows)
    _write(OUT_SIM, ["label", "scenario", "true_rule", "evaluator_rule", "shortfall",
                     "observed_shortfall", "unpublished_range", "reps", "n_states", "seed",
                     "detected"], sim_rows)
    print("ADDED analyses (after registration; not logged in plan section 13)")
    for r in summary:
        v = r["value"]
        v = f"{v:.4f}" if isinstance(v, float) else v
        ci = f" ({r['lo']:.3f} to {r['hi']:.3f})" if r["lo"] is not None else ""
        print(f"  {r['analysis']} | {r['rule']} | {r['quantity']}: {v}{ci}"
              + (f" | {r['note']}" if r["note"] else ""))
    for r in sim_rows:
        print(f"  simulation | true {r['true_rule']} eval {r['evaluator_rule']} "
              f"short {r['shortfall'] if r['shortfall'] is not None else '-'} "
              f"u {r['unpublished_range']}: {r['detected']:.4f}")
    print(f"wrote {', '.join(os.path.relpath(p, ROOT) for p in (OUT_SUMMARY, OUT_CRIT, OUT_SIM))}")


if __name__ == "__main__":
    main()
