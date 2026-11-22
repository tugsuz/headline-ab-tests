"""Statistics for A/B tests on click-through rates.

Every function works on counts: impressions (viewers assigned to an arm) and clicks.
Plain numpy and scipy, so each step can be read and checked.
"""
import numpy as np
from scipy import stats


def rate_diff_test(c1, n1, c2, n2):
    """Two-sided z-test for the difference of two click rates (pooled variance under the null).

    Returns (difference of rates, z, p value).
    """
    p1, p2 = c1 / n1, c2 / n2
    pool = (c1 + c2) / (n1 + n2)
    se = np.sqrt(pool * (1 - pool) * (1 / n1 + 1 / n2))
    z = np.where(se > 0, (p1 - p2) / np.where(se > 0, se, 1), 0.0)
    return p1 - p2, z, 2 * stats.norm.sf(np.abs(z))


def diff_ci(c1, n1, c2, n2, level=0.95):
    """Confidence interval for the difference of two click rates (unpooled variance)."""
    p1, p2 = c1 / n1, c2 / n2
    se = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    q = stats.norm.ppf(0.5 + level / 2)
    return p1 - p2 - q * se, p1 - p2 + q * se


def minimum_detectable_effect(base_rate, n_per_arm, alpha=0.05, power=0.80):
    """Smallest absolute difference in click rate that a two-arm test finds with the given power."""
    q = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    return q * np.sqrt(2 * base_rate * (1 - base_rate) / n_per_arm)


def sample_size_per_arm(base_rate, effect, alpha=0.05, power=0.80):
    """Viewers needed in each arm to find an absolute difference `effect` with the given power."""
    q = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    return int(np.ceil(2 * base_rate * (1 - base_rate) * (q / effect) ** 2))


def benjamini_hochberg(p, q=0.05):
    """Boolean array: which hypotheses are rejected when the false discovery rate is held at q."""
    p = np.asarray(p, dtype=float)
    order = np.argsort(p)
    m = len(p)
    passed = p[order] <= q * (np.arange(1, m + 1) / m)
    out = np.zeros(m, dtype=bool)
    if passed.any():
        out[order[: np.max(np.nonzero(passed)[0]) + 1]] = True
    return out


def srm_p_value(impressions):
    """Sample ratio mismatch: chi-square test that the arms of one test got equal shares of viewers.

    A very small p value means the split is not what random assignment with equal shares gives,
    so the test's result should not be trusted.
    """
    n = np.asarray(impressions, dtype=float)
    expected = n.sum() / len(n)
    chi2 = ((n - expected) ** 2 / expected).sum()
    return stats.chi2.sf(chi2, len(n) - 1)


def split_in_two(clicks, impressions, rng):
    """Split each arm at random into two halves.

    Only totals are known, not single viewers. Given K clicks among N viewers, the number of clicks
    in a random half of the viewers is hypergeometric. So the two halves are two independent looks
    at the same arm, which is what a replication of the test would give.
    Returns (clicks_a, n_a, clicks_b, n_b).
    """
    clicks = np.asarray(clicks, dtype=np.int64)
    n = np.asarray(impressions, dtype=np.int64)
    n_a = n // 2
    c_a = rng.hypergeometric(clicks, n - clicks, n_a)
    return c_a, n_a, clicks - c_a, n - n_a


def peeking_error_rate(base_rate, n_per_arm, looks, sims, rng, z_crit=None):
    """False positive rate of a two-arm A/A test that is checked `looks` times.

    Both arms have the same true rate, so every "significant" result is a false positive.
    The test stops at the first look where |z| is above z_crit (default: 1.96 at every look).
    """
    z_crit = stats.norm.ppf(0.975) if z_crit is None else z_crit
    step = max(n_per_arm // looks, 1)
    inc = rng.binomial(step, base_rate, size=(sims, looks, 2))
    c = inc.cumsum(axis=1)
    n = step * np.arange(1, looks + 1)
    _, z, _ = rate_diff_test(c[:, :, 0], n[None, :], c[:, :, 1], n[None, :])
    return float((np.abs(z) > z_crit).any(axis=1).mean())


def constant_boundary(base_rate, n_per_arm, looks, sims, rng, alpha=0.05):
    """A fixed |z| threshold for every look that keeps the overall false positive rate at alpha.

    Found by simulation under the null (a Pocock-type boundary).
    """
    step = max(n_per_arm // looks, 1)
    inc = rng.binomial(step, base_rate, size=(sims, looks, 2))
    c = inc.cumsum(axis=1)
    n = step * np.arange(1, looks + 1)
    _, z, _ = rate_diff_test(c[:, :, 0], n[None, :], c[:, :, 1], n[None, :])
    return float(np.quantile(np.abs(z).max(axis=1), 1 - alpha))
