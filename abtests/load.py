"""Read the Upworthy Research Archive files and build the test-level table with SQL."""
import os

import duckdb
import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = ["clickability_test_id", "created_at", "headline", "eyecatcher_id", "impressions", "clicks", "winner", "problem"]
# The archive's authors report a likely randomization problem for every test in this window.
PROBLEM_START, PROBLEM_END = "2013-06-25", "2014-01-10"


def read_packages(path):
    """One row per arm. The flag for a likely randomization problem has had two names in the archive."""
    df = pd.read_csv(path, low_memory=False)
    # Timestamps come with and without fractions of a second. Keep them to the second.
    df["created_at"] = pd.to_datetime(df["created_at"].astype(str).str.slice(0, 19), errors="coerce")
    for name in ("randomization_imbalance_risk", "randomization_imbalace_risk"):
        if "problem" not in df.columns and name in df.columns:
            df = df.rename(columns={name: "problem"})
    if "problem" not in df.columns:
        # The 2020 files have no flag column, so the flag is built from the documented dates.
        day = df["created_at"].dt.normalize()
        df["problem"] = ((day >= PROBLEM_START) & (day <= PROBLEM_END)).astype(int)
    df["problem"] = pd.to_numeric(df["problem"], errors="coerce").fillna(0).astype(int)
    df = df[[c for c in KEEP if c in df.columns]].dropna(subset=["clickability_test_id", "impressions", "clicks"])
    df = df[df.impressions > 0].copy()
    df["impressions"] = df.impressions.astype("int64")
    df["clicks"] = df.clicks.astype("int64").clip(upper=df.impressions)
    if "winner" in df.columns:
        df["winner"] = df.winner.astype(str).str.lower().isin(["true", "1", "1.0"]).astype(int)
    else:
        df["winner"] = 0
    return df.reset_index(drop=True)


def test_table(packages):
    """Run sql/tests.sql on the arm-level table."""
    con = duckdb.connect()
    con.register("packages", packages)
    sql = open(os.path.join(HERE, "sql", "tests.sql")).read()
    return con.execute(sql).df()
