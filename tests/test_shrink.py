import numpy as np

from abtests import shrink


def simulate(tau, tests=4000, arms=4, n=3000, base=0.015, seed=0):
    rng = np.random.default_rng(seed)
    t = np.repeat(np.arange(tests), arms)
    gap = rng.normal(0, tau, tests * arms)
    rate = 1 / (1 + np.exp(-(np.log(base / (1 - base)) + gap)))
    clicks = rng.binomial(n, rate)
    return t, gap, clicks, np.full(tests * arms, n)


def test_fit_tau_recovers_the_spread():
    t, _, clicks, n = simulate(tau=0.25)
    y, v = shrink.log_odds(clicks, n)
    d, k = shrink.center(y, t)
    assert abs(shrink.fit_tau(d, v, k) - 0.25) < 0.02


def test_fit_tau_is_near_zero_without_true_gaps():
    t, _, clicks, n = simulate(tau=0.0, seed=1)
    y, v = shrink.log_odds(clicks, n)
    d, k = shrink.center(y, t)
    assert shrink.fit_tau(d, v, k) < 0.03


def test_posterior_pulls_noisy_arms_harder():
    d = np.array([0.4, 0.4])
    v = np.array([0.01, 0.16])
    mean, var = shrink.posterior(d, v, tau=0.2)
    assert np.allclose(mean, [0.32, 0.08]) and np.allclose(var, [0.008, 0.032])


def test_shrunk_gap_of_the_winner_is_unbiased():
    t, gap, clicks, n = simulate(tau=0.25, seed=2)
    y, v = shrink.log_odds(clicks, n)
    d, k = shrink.center(y, t)
    mean, _ = shrink.posterior(d, v, 0.25)
    true_d, _ = shrink.center(gap, t)
    best = np.array([i * 4 + np.argmax(d[i * 4:i * 4 + 4]) for i in range(4000)])
    assert d[best].mean() - true_d[best].mean() > 0.05          # raw gap overstates
    assert abs(mean[best].mean() - true_d[best].mean()) < 0.015  # shrunk gap does not


def test_prob_ahead():
    assert shrink.prob_ahead(0.0, 1.0, 0.0, 1.0) == 0.5
    assert abs(shrink.prob_ahead(0.3, 0.01, 0.0, 0.01) - 0.983) < 0.001
    assert shrink.prob_ahead(0.3, 0.01, 0.0, 0.01, extra_var=1.0) < 0.62
