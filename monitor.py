"""Weekly monitoring of the test program, written in SQL and run with DuckDB.

Two alarms. Their thresholds were set on the exploratory file and then applied unchanged to the
confirmatory file:
  sample ratio alarm   more than 5 percent of a week's tests, and at least 3 tests, fail the
                       sample ratio check (a sound week should have about 0.1 percent)
  click rate alarm     the week's click-through rate is more than 3 standard deviations away
                       from the average of the eight weeks before

Usage:
  python3 monitor.py data/upworthy-archive-confirmatory-packages-03.12.2020.csv
Writes results/weekly.csv, results/monitoring.json and figures/monitoring.png.
"""
import json
import os
import sys

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from scipy import stats as sps

from abtests.load import HERE, PROBLEM_END, PROBLEM_START, read_packages

SRM_LEVEL = 0.001      # a test fails the sample ratio check below this p value
SRM_WEEK_SHARE = 0.05  # a week raises the alarm above this share of failing tests ...
SRM_MIN_FAILS = 3      # ... if at least this many tests fail (one bad test in a thin week is not an alarm)
CTR_Z = 3.0            # click rate alarm threshold, in baseline standard deviations
MIN_BASELINE = 6       # weeks of history needed before the click rate alarm can fire


def sql(name):
    return open(os.path.join(HERE, "sql", name)).read()


def weekly_table(packages):
    con = duckdb.connect()
    con.register("packages", packages)
    srm = con.execute(sql("weekly_srm.sql")).df()
    srm["srm_p"] = sps.chi2.sf(srm.chi2, srm.df)
    srm["srm_fail"] = (srm.srm_p < SRM_LEVEL).astype(int)
    con.register("srm", srm)
    weekly = con.execute(sql("weekly_metrics.sql")).df()
    weekly["srm_alarm"] = (weekly.srm_fail_share > SRM_WEEK_SHARE) & (weekly.srm_fail_tests >= SRM_MIN_FAILS)
    weekly["ctr_alarm"] = (weekly.ctr_z.abs() > CTR_Z) & (weekly.baseline_weeks >= MIN_BASELINE)
    # A week counts as faulty if it overlaps the period the archive's authors report.
    start = pd.to_datetime(weekly.week)
    weekly["reported_faulty"] = (start + pd.Timedelta(days=6) >= PROBLEM_START) & (start <= PROBLEM_END)
    return weekly, srm


def summary(weekly):
    bad, good = weekly[weekly.reported_faulty], weekly[~weekly.reported_faulty]
    first = weekly[weekly.srm_alarm].week.min()
    return {
        "weeks": int(len(weekly)),
        "reported_faulty_weeks": int(len(bad)),
        "srm_alarm_in_faulty_weeks": int(bad.srm_alarm.sum()),
        "srm_alarm_in_other_weeks": int(good.srm_alarm.sum()),
        "first_srm_alarm_week": None if pd.isna(first) else str(pd.Timestamp(first).date()),
        "reported_start": PROBLEM_START,
        "other_weeks": int(len(good)),
        "ctr_in_faulty_weeks": float(bad.clicks.sum() / bad.viewers.sum()) if len(bad) else None,
        "ctr_in_other_weeks": float(good.clicks.sum() / good.viewers.sum()),
        "ctr_alarm_weeks": int(weekly.ctr_alarm.sum()),
        "ctr_alarm_in_faulty_weeks": int(bad.ctr_alarm.sum()),
        "ctr_alarm_in_other_weeks": int(good.ctr_alarm.sum()),
        "median_weekly_ctr": float(weekly.ctr.median()),
        "largest_week_over_week_drop": float(weekly.ctr_change_wow.min()),
        "largest_week_over_week_rise": float(weekly.ctr_change_wow.max()),
    }


def chart(weekly, path):
    wk = pd.to_datetime(weekly.week)
    fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    ax[0].plot(wk, weekly.ctr * 100, color="#4c72b0", lw=1.5, label="weekly click-through rate")
    ax[0].plot(wk, weekly.ctr_baseline * 100, color="grey", lw=1, ls="--", label="average of the 8 weeks before")
    a = weekly[weekly.ctr_alarm]
    ax[0].scatter(pd.to_datetime(a.week), a.ctr * 100, color="#c44e52", zorder=3, label="click rate alarm")
    ax[0].set_ylabel("click-through rate, percent")
    ax[0].legend(fontsize=8, frameon=False)
    ax[1].bar(wk, weekly.srm_fail_share * 100, width=6, color=["#c44e52" if x else "#b0b0b0" for x in weekly.srm_alarm])
    ax[1].axhline(SRM_WEEK_SHARE * 100, color="black", lw=0.8, ls=":")
    ax[1].axvspan(pd.Timestamp(PROBLEM_START), pd.Timestamp(PROBLEM_END), color="#c44e52", alpha=0.08)
    ax[1].set_ylabel("tests failing the sample ratio check, percent")
    ax[1].set_title("Red bars: weeks with a sample ratio alarm. Shaded: the period the archive's authors report as faulty.", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=160)


def main(path):
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "figures"), exist_ok=True)
    weekly, _ = weekly_table(read_packages(path))
    out = summary(weekly)
    out["file"] = os.path.basename(path)
    weekly.to_csv(os.path.join(HERE, "results", "weekly.csv"), index=False)
    json.dump(out, open(os.path.join(HERE, "results", "monitoring.json"), "w"), indent=2)
    chart(weekly, os.path.join(HERE, "figures", "monitoring.png"))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
