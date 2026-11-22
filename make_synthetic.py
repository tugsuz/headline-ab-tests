"""Make a small synthetic file with the columns of the archive, to try the code without a download.

The numbers it gives mean nothing. True click rates come from a Beta distribution, most tests have
arms with almost the same rate, and one test in five gets an uneven split of viewers.
Usage: python3 make_synthetic.py            (writes data/synthetic-packages.csv)
"""
import os

import numpy as np
import pandas as pd


def make(n_tests=3000, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    start = pd.Timestamp("2013-01-24")
    for t in range(n_tests):
        arms = int(rng.choice([2, 3, 4, 5, 6], p=[0.2, 0.2, 0.35, 0.15, 0.1]))
        base = rng.beta(4, 260)
        rates = np.clip(base * np.exp(rng.normal(0, 0.12, arms)), 1e-4, 0.5)
        total = int(rng.lognormal(9.3, 0.5)) * arms
        bad = rng.random() < 0.2
        shares = rng.dirichlet(np.full(arms, 30.0)) if bad else np.full(arms, 1 / arms)
        n = rng.multinomial(total, shares)
        for a in range(arms):
            if n[a] == 0:
                continue
            rows.append({"clickability_test_id": f"t{t:05d}", "created_at": start + pd.Timedelta(hours=6 * t),
                         "headline": f"headline {t}-{a}", "eyecatcher_id": f"img{t}", "impressions": int(n[a]),
                         "clicks": int(rng.binomial(n[a], rates[a])), "problem": int(bad)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "synthetic-packages.csv")
    make().to_csv(out, index=False)
    print("wrote", out)
