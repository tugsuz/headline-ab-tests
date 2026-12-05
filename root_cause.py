"""Root cause of the click rate alarm in the first full week of the faulty period.

The weekly table raises a click rate alarm in the week of 1 July 2013, one week after the
sample ratio alarm starts. The easy reading is that the broken split caused the jump. This
script checks that reading in four steps:
  1. the alarm itself
  2. did the kind of test change (arms per test, viewers per arm)?
  3. is the jump inside the tests with a broken split (sql/root_cause.sql)?
  4. does the click rate move when the split breaks, and when it is fixed?

Usage:
  python3 root_cause.py data/upworthy-archive-confirmatory-packages-03.12.2020.csv
Writes results/root_cause.json, results/root_cause_groups.csv and figures/root_cause.png.
"""
import json
import os
import sys

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from abtests.load import HERE, PROBLEM_END, PROBLEM_START, read_packages
from monitor import sql, weekly_table

WINDOW = 6   # weeks compared on each side of the day the split breaks and the day it is fixed


def split_groups(packages, srm, alarm_week):
    """Alarm week and baseline, each split into tests that pass and fail the sample ratio check."""
    con = duckdb.connect()
    con.register("packages", packages)
    con.register("srm", srm)
    con.register("alarm_week", pd.DataFrame({"week": [pd.Timestamp(alarm_week)]}))
    return con.execute(sql("root_cause.sql")).df()


def mix_and_rate(groups):
    """Split the change in the click rate into a mix part and a rate part.

    mix:  viewers moved between the two groups, at the baseline click rates
    rate: the click rate changed inside the groups, at the alarm week's viewer shares
    The two parts add up to the whole change.
    """
    b = groups[groups.period == "baseline"].set_index("srm_fail")
    a = groups[groups.period == "alarm week"].set_index("srm_fail")
    keys = sorted(set(b.index) | set(a.index))
    share0 = b.viewer_share.reindex(keys).fillna(0)
    share1 = a.viewer_share.reindex(keys).fillna(0)
    rate0 = b.ctr.reindex(keys)
    rate1 = a.ctr.reindex(keys)
    rate0 = rate0.fillna(rate1)     # a group missing in one period has no rate of its own there
    rate1 = rate1.fillna(rate0)
    mix = float(((share1 - share0) * rate0).sum())
    rate = float((share1 * (rate1 - rate0)).sum())
    return mix, rate


def around(weekly, day, weeks=WINDOW):
    """Click rate and share of failing tests in the weeks before and after a date."""
    wk = pd.to_datetime(weekly.week)
    cut = pd.Timestamp(day)
    before = weekly[(wk + pd.Timedelta(days=6) < cut)].tail(weeks)
    after = weekly[(wk > cut)].head(weeks)
    def one(d):
        if d.empty:
            return None
        return {"ctr": float(d.clicks.sum() / d.viewers.sum()),
                "srm_fail_share": float((d.srm_fail_share * d.tests).sum() / d.tests.sum()),
                "weeks": int(len(d))}
    return {"before": one(before), "after": one(after)}


def analyse(packages):
    weekly, srm = weekly_table(packages)
    alarms = weekly[weekly.ctr_alarm & weekly.reported_faulty]
    if alarms.empty:
        alarms = weekly[weekly.ctr_alarm]
    if alarms.empty:
        return weekly, None, None
    row = alarms.iloc[0]
    groups = split_groups(packages, srm, row.week)
    mix, rate = mix_and_rate(groups)
    base = groups[groups.period == "baseline"]
    alarm = groups[groups.period == "alarm week"]
    def total(d, col):
        return float((d[col] * d.viewers).sum() / d.viewers.sum())
    srm_weeks = weekly[weekly.srm_alarm & weekly.reported_faulty]
    if srm_weeks.empty:
        srm_weeks = weekly[weekly.srm_alarm]
    first_srm = srm_weeks.iloc[0] if len(srm_weeks) else None
    out = {
        "alarm_week": str(pd.Timestamp(row.week).date()),
        "ctr_alarm_week": float(row.ctr),
        "ctr_baseline": float(row.ctr_baseline),
        "ctr_z": float(row.ctr_z),
        "arms_per_test": {"baseline": float(base.tests.mul(base.arms_per_test).sum() / base.tests.sum()),
                          "alarm_week": float(alarm.tests.mul(alarm.arms_per_test).sum() / alarm.tests.sum())},
        "median_viewers_per_arm": {"baseline": total(base, "median_viewers_per_arm"),
                                   "alarm_week": total(alarm, "median_viewers_per_arm")},
        "change": float(alarm.clicks.sum() / alarm.viewers.sum() - base.clicks.sum() / base.viewers.sum()),
        "mix_part": mix,
        "rate_part": rate,
        "ctr_by_group": {f"{p}, {'fail' if f else 'pass'}": float(c)
                         for p, f, c in zip(groups.period, groups.srm_fail, groups.ctr)},
        "first_srm_alarm_week": None if first_srm is None else str(pd.Timestamp(first_srm.week).date()),
        "ctr_first_srm_alarm_week": None if first_srm is None else float(first_srm.ctr),
        "split_breaks": around(weekly, PROBLEM_START),
        "split_fixed": around(weekly, pd.Timestamp(PROBLEM_END) + pd.Timedelta(days=1)),
    }
    return weekly, groups, out


def chart(weekly, out, path):
    """Two dates, two rows: the click rate on top, the share of failing tests below."""
    wk = pd.to_datetime(weekly.week)
    fig, axes = plt.subplots(2, 2, figsize=(10, 5.2), sharex="col", sharey="row")
    for col, (day, title) in enumerate(((PROBLEM_START, "The split breaks (25 June 2013)"),
                                        (PROBLEM_END, "The split is fixed (10 January 2014)"))):
        cut = pd.Timestamp(day)
        d = weekly[(wk >= cut - pd.Timedelta(weeks=9)) & (wk <= cut + pd.Timedelta(weeks=9))]
        x = pd.to_datetime(d.week) + pd.Timedelta(days=3)     # middle of the week
        top, low = axes[0, col], axes[1, col]
        top.plot(x, d.ctr * 100, color="#4c72b0", lw=1.8, marker="o", ms=3)
        top.set_title(title, fontsize=10)
        low.bar(x, d.srm_fail_share * 100, width=6, color="#9a9a9a")
        for ax in (top, low):
            ax.axvline(cut, color="black", lw=0.8, ls=":")
            ax.spines[["top", "right"]].set_visible(False)
        low.tick_params(axis="x", labelrotation=30, labelsize=8)
    axes[0, 0].set_ylabel("click-through rate, percent")
    axes[0, 0].set_ylim(0, None)
    axes[1, 0].set_ylabel("tests failing the\nsample ratio check, percent")
    axes[1, 0].set_ylim(0, 100)
    fig.tight_layout()
    fig.savefig(path, dpi=160)


def main(path):
    weekly, groups, out = analyse(read_packages(path))
    if out is None:
        sys.exit("No click rate alarm in this file, so there is nothing to explain.")
    out["file"] = os.path.basename(path)
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "figures"), exist_ok=True)
    groups.to_csv(os.path.join(HERE, "results", "root_cause_groups.csv"), index=False)
    json.dump(out, open(os.path.join(HERE, "results", "root_cause.json"), "w"), indent=2)
    chart(weekly, out, os.path.join(HERE, "figures", "root_cause.png"))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
