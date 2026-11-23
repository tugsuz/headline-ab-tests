"""A shipping rule for headline tests, and a check that it is calibrated.

    python3 ship_rule.py data/upworthy-archive-exploratory-packages-03.12.2020.csv \
                         data/upworthy-archive-confirmatory-packages-03.12.2020.csv

The spread of true headline effects (tau) is estimated on the first file. The rule
is then applied to the second file and checked there on held-out traffic.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

from abtests import shrink, stats
from abtests.load import read_packages, test_table

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20261122
SRM_LEVEL = 0.001
SHIP_AT = 0.95
REPS = 20


def clean_arms(path):
    """Arms of the tests that pass the sample ratio check and are not flagged by the archive."""
    pk = read_packages(path)
    tests = test_table(pk)
    srm = pk.groupby("clickability_test_id").impressions.apply(stats.srm_p_value)
    keep = tests.test_id[(tests.flagged == 0) & (tests.test_id.map(srm) >= SRM_LEVEL)]
    pk = pk[pk.clickability_test_id.isin(keep)].sort_values("clickability_test_id")
    return pk.assign(t=pd.factorize(pk.clickability_test_id)[0])


def top_two(score, t):
    """Index of the best and the second best arm of each test, by `score`."""
    order = np.lexsort((-score, t))
    first = np.r_[True, t[order][1:] != t[order][:-1]]
    best = order[first]
    second = order[np.r_[False, first[:-1]]]
    return best, second


def rest_mean(x, t, best):
    """Average of x over the arms of each test other than the best one."""
    k = np.bincount(t)
    return (np.bincount(t, weights=x) - x[best]) / (k - 1)


def holdout_check(pk, tau, rng):
    """Predict the winner's lead from one half of the traffic, measure it on the other half."""
    t = pk.t.values
    rows, calib = [], []
    for _ in range(REPS):
        ca, na, cb, nb = stats.split_in_two(pk.clicks.values, pk.impressions.values, rng)
        ok = np.bincount(t, weights=(na == 0) | (nb == 0))[t] == 0
        ya, va = shrink.log_odds(ca, na)
        yb, vb = shrink.log_odds(cb, nb)
        da, k = shrink.center(ya, t)
        pm, pv = shrink.posterior(da, va, tau)

        best, second = top_two(pm, t)                    # same ranking as the raw gaps when traffic is equal
        naive = da[best] - rest_mean(da, t, best)
        shrunk = pm[best] - rest_mean(pm, t, best)
        held = yb[best] - rest_mean(yb, t, best)
        use = ok[best]
        slope = lambda x: float(np.cov(x[use], held[use])[0, 1] / np.var(x[use], ddof=1))
        rows.append({
            "naive_lead": float(np.mean(naive[use])), "shrunk_lead": float(np.mean(shrunk[use])),
            "holdout_lead": float(np.mean(held[use])),
            "slope_holdout_on_naive": slope(naive), "slope_holdout_on_shrunk": slope(shrunk),
        })
        # probability that the winner is again ahead of the runner-up on the other half
        p = shrink.prob_ahead(pm[best], pv[best], pm[second], pv[second], vb[best] + vb[second])
        calib.append(pd.DataFrame({"p": p[use], "ahead": (yb[best] > yb[second])[use]}))
    out = pd.DataFrame(rows).mean().to_dict()
    c = pd.concat(calib)
    bins = pd.cut(c.p, [0.5, 0.6, 0.7, 0.8, 0.9, 1.0], include_lowest=True)
    table = c.groupby(bins, observed=True).agg(predicted=("p", "mean"), observed=("ahead", "mean"), share=("p", "size"))
    table["share"] = table.share / len(c)
    out["calibration"] = [{"bin": str(i), **{k: float(v) for k, v in r.items()}} for i, r in table.iterrows()]
    return out


def rule_on_full_tests(pk, tau):
    """Apply the rule to each full test: ship the best arm if it is ahead of the runner-up with enough certainty."""
    t = pk.t.values
    y, v = shrink.log_odds(pk.clicks.values, pk.impressions.values)
    d, k = shrink.center(y, t)
    pm, pv = shrink.posterior(d, v, tau)
    best, second = top_two(pm, t)
    p = shrink.prob_ahead(pm[best], pv[best], pm[second], pv[second])
    naive = d[best] - rest_mean(d, t, best)
    shrunk = pm[best] - rest_mean(pm, t, best)
    ship = p >= SHIP_AT
    return {
        "tests": int(len(best)),
        "ship_threshold": SHIP_AT,
        "share_with_clear_winner": float(ship.mean()),
        "share_above_0.80": float((p >= 0.80).mean()),
        "median_probability_best_is_ahead": float(np.median(p)),
        "median_measured_lift": float(np.median(np.expm1(naive))),
        "median_expected_lift": float(np.median(np.expm1(shrunk))),
        "median_expected_lift_when_shipping": float(np.median(np.expm1(shrunk[ship]))),
        "median_measured_lift_when_shipping": float(np.median(np.expm1(naive[ship]))),
        "median_weight_on_data": float(np.median(tau ** 2 / (tau ** 2 + v))),
    }


def main(fit_path, apply_path):
    rng = np.random.default_rng(SEED)
    fit = clean_arms(fit_path)
    y, v = shrink.log_odds(fit.clicks.values, fit.impressions.values)
    d, k = shrink.center(y, fit.t.values)
    tau = shrink.fit_tau(d, v, k)

    pk = clean_arms(apply_path)
    S = {"fit_file": os.path.basename(fit_path), "apply_file": os.path.basename(apply_path),
         "tau": tau, "typical_gap_between_headlines": float(np.expm1(tau)),
         "holdout": holdout_check(pk, tau, rng), "rule": rule_on_full_tests(pk, tau)}
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(os.path.join(HERE, "results", "ship_rule.json"), "w") as f:
        json.dump(S, f, indent=2)
    print(json.dumps(S, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
