"""Empirical Bayes shrinkage of the arms of a test.

Each arm's click rate is put on the log-odds scale and measured against the
average of its test. The true gaps between headlines are taken to be normal with
standard deviation tau, which is estimated from many past tests. An arm's
measured gap is then pulled toward zero, more strongly when the arm has little
traffic. The pull is what corrects the winner's curse.
"""
import numpy as np
from scipy import optimize, stats as sps


def log_odds(clicks, impressions):
    """Log-odds of the click rate and its sampling variance (0.5 added to avoid zeros)."""
    c = np.asarray(clicks, dtype=float)
    n = np.asarray(impressions, dtype=float)
    y = np.log((c + 0.5) / (n - c + 0.5))
    v = 1.0 / (c + 0.5) + 1.0 / (n - c + 0.5)
    return y, v


def center(y, test):
    """Each arm's gap to the plain average of its test. `test` holds integer codes 0..T-1."""
    k = np.bincount(test)
    mean = np.bincount(test, weights=y) / k
    return y - mean[test], k[test]


def fit_tau(d, v, k):
    """Maximum likelihood estimate of tau from centered gaps d with sampling variances v."""
    shrink = 1.0 - 1.0 / k            # centering removes one arm's worth of variance

    def neg_loglik(log_tau):
        s2 = (np.exp(2 * log_tau) + v) * shrink
        return 0.5 * np.sum(np.log(s2) + d ** 2 / s2)

    res = optimize.minimize_scalar(neg_loglik, bounds=(-6, 2), method="bounded")
    return float(np.exp(res.x))


def posterior(d, v, tau):
    """Posterior mean and variance of each arm's true gap."""
    w = tau ** 2 / (tau ** 2 + v)
    return w * d, w * v


def prob_ahead(mean_a, var_a, mean_b, var_b, extra_var=0.0):
    """Probability that arm a is ahead of arm b. `extra_var` adds the noise of a new measurement."""
    return sps.norm.cdf((mean_a - mean_b) / np.sqrt(var_a + var_b + extra_var))
