"""Run the whole analysis and write results/summary.json, results/*.csv and figures/*.png.

Usage:
  python3 run_all.py data/upworthy-archive-confirmatory-packages-03.12.2020.csv
  python3 run_all.py data/synthetic-packages.csv        (after python3 make_synthetic.py)
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats as sps

from abtests import stats
from abtests.load import HERE, read_packages, test_table

SRM_LEVEL = 0.001          # a usual threshold for a sample ratio mismatch alarm
SEED = 20261121


def chi2_any_difference(g):
    """Omnibus test of one experiment: do all arms have the same click rate?"""
    table = np.vstack([g.clicks.values, (g.impressions - g.clicks).values])
    if (table.sum(axis=1) == 0).any():
        return 1.0
    return sps.chi2_contingency(table, correction=False)[1]


def winners_curse(pk, rng, reps=20):
    """Pick the best arm on one random half of each test, then measure it on the other half."""
    out = []
    ids = pk.clickability_test_id.values
    for _ in range(reps):
        ca, na, cb, nb = stats.split_in_two(pk.clicks.values, pk.impressions.values, rng)
        d = pd.DataFrame({"t": ids, "ra": ca / np.maximum(na, 1), "rb": cb / np.maximum(nb, 1)})
        d["win"] = d.ra == d.groupby("t").ra.transform("max")
        d = d[d.groupby("t").win.transform("sum") == 1]                 # drop ties
        w = d[d.win].set_index("t")
        rest = d[~d.win].groupby("t")[["ra", "rb"]].mean()
        ok = (rest.ra > 0) & (rest.rb > 0)
        lift_a = (w.ra[ok] / rest.ra[ok] - 1)
        lift_b = (w.rb[ok] / rest.rb[ok] - 1)
        out.append({"lift_selection_half": lift_a.median(), "lift_holdout_half": lift_b.median(),
                    "winner_still_ahead": float((lift_b > 0).mean()), "tests": int(ok.sum())})
    return pd.DataFrame(out).mean().to_dict()


def main(path):
    rng = np.random.default_rng(SEED)
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "figures"), exist_ok=True)
    pk = read_packages(path)
    tests = test_table(pk)
    pk = pk[pk.clickability_test_id.isin(tests.test_id)]
    S = {"file": os.path.basename(path)}

    # 1. What is in the data
    S["overview"] = {"tests": int(len(tests)), "arms": int(len(pk)), "viewers": int(pk.impressions.sum()),
                     "median_arms_per_test": float(tests.arms.median()),
                     "median_viewers_per_arm": float(pk.impressions.median()),
                     "median_click_rate": float(tests.click_rate.median())}

    # 2. Sample ratio mismatch: was the split of viewers what random assignment gives?
    srm = pk.groupby("clickability_test_id").impressions.apply(stats.srm_p_value).rename("srm_p")
    tests = tests.merge(srm, left_on="test_id", right_index=True)
    tests["srm_alarm"] = tests.srm_p < SRM_LEVEL
    S["sample_ratio_mismatch"] = {"level": SRM_LEVEL, "share_of_tests_with_alarm": float(tests.srm_alarm.mean()),
                                  "share_flagged_by_archive": float((tests.flagged > 0).mean()),
                                  "alarm_share_among_flagged": float(tests.srm_alarm[tests.flagged > 0].mean()) if (tests.flagged > 0).any() else None,
                                  "alarm_share_among_not_flagged": float(tests.srm_alarm[tests.flagged == 0].mean())}
    clean_ids = tests.test_id[(~tests.srm_alarm) & (tests.flagged == 0)]
    clean = pk[pk.clickability_test_id.isin(clean_ids)]
    ct = tests[tests.test_id.isin(clean_ids)].copy()
    S["clean_tests"] = int(len(ct))

    # 3. How often is there a real difference between headlines?
    p_any = clean.groupby("clickability_test_id").apply(chi2_any_difference)
    best = clean.loc[clean.groupby("clickability_test_id").apply(lambda g: (g.clicks / g.impressions).idxmax())]
    worst = clean.loc[clean.groupby("clickability_test_id").apply(lambda g: (g.clicks / g.impressions).idxmin())]
    _, _, p_naive = stats.rate_diff_test(best.clicks.values, best.impressions.values, worst.clicks.values, worst.impressions.values)
    S["differences"] = {"share_best_vs_worst_below_0.05": float((p_naive < 0.05).mean()),
                        "share_omnibus_below_0.05": float((p_any < 0.05).mean()),
                        "share_omnibus_after_fdr_0.05": float(stats.benjamini_hochberg(p_any.values, 0.05).mean())}

    # 4. What can a typical test detect?
    n_arm, rate = int(clean.impressions.median()), float(ct.click_rate.median())
    mde = float(stats.minimum_detectable_effect(rate, n_arm))
    S["power"] = {"viewers_per_arm": n_arm, "click_rate": rate, "mde_absolute": mde, "mde_relative": mde / rate,
                  "viewers_per_arm_for_10pct_lift": stats.sample_size_per_arm(rate, 0.10 * rate)}

    # 5. Peeking: checking a running test many times
    looks = [1, 2, 5, 10, 20]
    naive = [stats.peeking_error_rate(rate, n_arm, k, 20000, rng) for k in looks]
    bound = stats.constant_boundary(rate, n_arm, 10, 20000, rng)
    S["peeking"] = {"looks": looks, "false_positive_rate": naive, "boundary_for_10_looks": bound,
                    "false_positive_rate_with_boundary": stats.peeking_error_rate(rate, n_arm, 10, 20000, rng, z_crit=bound)}

    # 6. Winner's curse: how much of the winning headline's lead is real?
    wc = winners_curse(clean, rng)
    wc["share_of_lift_that_survives"] = wc["lift_holdout_half"] / wc["lift_selection_half"]
    S["winners_curse"] = wc

    # 7. What the editors did: when they picked one headline, was it the one with the highest click rate?
    c = clean.assign(rate=clean.clicks / clean.impressions)
    c["top"] = c.rate == c.groupby("clickability_test_id").rate.transform("max")
    picked = c[c.groupby("clickability_test_id").winner.transform("sum") == 1]
    chosen = picked[picked.winner == 1]
    S["editor_choice"] = {"tests_with_one_pick": int(len(chosen)), "share_pick_is_top_arm": float(chosen.top.mean()) if len(chosen) else None,
                          "share_if_picked_at_random": float((1 / picked.groupby("clickability_test_id").size()).mean()) if len(chosen) else None}

    tests.to_csv(os.path.join(HERE, "results", "tests.csv"), index=False)
    json.dump(S, open(os.path.join(HERE, "results", "summary.json"), "w"), indent=2)

    fig, ax = plt.subplots(1, 3, figsize=(12, 3.6))
    m = tests.assign(month=pd.to_datetime(tests.started).dt.to_period("M")).groupby("month").srm_alarm.mean()
    ax[0].bar(range(len(m)), m.values, color="#4c72b0")
    ax[0].set_xticks(range(0, len(m), max(len(m) // 6, 1)))
    ax[0].set_xticklabels([str(x) for x in m.index[:: max(len(m) // 6, 1)]], rotation=30, fontsize=8)
    ax[0].set_title("Tests with an uneven split of viewers", fontsize=10)
    ax[0].set_ylabel("share of tests")
    ax[1].plot(looks, naive, marker="o", color="#c44e52")
    ax[1].axhline(0.05, color="grey", ls="--", lw=1)
    ax[1].set_title("False positives when a test is checked early", fontsize=10)
    ax[1].set_xlabel("number of looks")
    ax[1].set_ylabel("false positive rate")
    ax[2].bar(["half used\nto pick the winner", "other half"], [wc["lift_selection_half"], wc["lift_holdout_half"]], color=["#c44e52", "#55a868"])
    ax[2].set_title("Lead of the winning headline", fontsize=10)
    ax[2].set_ylabel("median lift over the other arms")
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "figures", "summary.png"), dpi=160)
    print(json.dumps(S, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
