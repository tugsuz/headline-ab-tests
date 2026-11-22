"""Read the Upworthy Research Archive files and build the test-level table with SQL."""
import os

import duckdb
import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = ["clickability_test_id", "created_at", "headline", "eyecatcher_id", "impressions", "clicks", "problem"]


def read_packages(path):
    """One row per arm. The flag for a likely randomization problem has had two names in the archive."""
    df = pd.read_csv(path, low_memory=False)
    for name in ("randomization_imbalance_risk", "randomization_imbalace_risk"):
        if "problem" not in df.columns and name in df.columns:
            df = df.rename(columns={name: "problem"})
    if "problem" not in df.columns:
        df["problem"] = 0
    df["problem"] = pd.to_numeric(df["problem"], errors="coerce").fillna(0).astype(int)
    df = df[[c for c in KEEP if c in df.columns]].dropna(subset=["clickability_test_id", "impressions", "clicks"])
    df = df[df.impressions > 0].copy()
    df["impressions"] = df.impressions.astype("int64")
    df["clicks"] = df.clicks.astype("int64").clip(upper=df.impressions)
    return df.reset_index(drop=True)


def test_table(packages):
    """Run sql/tests.sql on the arm-level table."""
    con = duckdb.connect()
    con.register("packages", packages)
    sql = open(os.path.join(HERE, "sql", "tests.sql")).read()
    return con.execute(sql).df()
