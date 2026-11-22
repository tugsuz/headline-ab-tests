import numpy as np

from abtests import stats


def test_ztest_size_under_null():
    rng = np.random.default_rng(1)
    c1, c2 = rng.binomial(5000, 0.02, 4000), rng.binomial(5000, 0.02, 4000)
    _, _, p = stats.rate_diff_test(c1, 5000, c2, 5000)
    assert 0.035 < (p < 0.05).mean() < 0.065


def test_mde_and_sample_size_agree():
    n = stats.sample_size_per_arm(0.02, 0.002)
    assert abs(stats.minimum_detectable_effect(0.02, n) - 0.002) < 1e-5


def test_power_at_mde():
    rng = np.random.default_rng(2)
    n, base = 20000, 0.02
    d = stats.minimum_detectable_effect(base, n)
    c1, c2 = rng.binomial(n, base + d, 4000), rng.binomial(n, base, 4000)
    _, _, p = stats.rate_diff_test(c1, n, c2, n)
    assert 0.76 < (p < 0.05).mean() < 0.86


def test_benjamini_hochberg():
    p = np.array([0.001, 0.008, 0.039, 0.041, 0.2, 0.9])
    assert stats.benjamini_hochberg(p, 0.05).tolist() == [True, True, False, False, False, False]


def test_srm():
    assert stats.srm_p_value([5000, 5050, 4950]) > 0.05
    assert stats.srm_p_value([5000, 6000]) < 1e-6


def test_split_keeps_totals_and_rates():
    rng = np.random.default_rng(3)
    n = np.full(2000, 4001)
    c = rng.binomial(n, 0.03)
    ca, na, cb, nb = stats.split_in_two(c, n, rng)
    assert (ca + cb == c).all() and (na + nb == n).all()
    assert abs(ca.sum() / na.sum() - cb.sum() / nb.sum()) < 0.002


def test_peeking_inflates_and_boundary_fixes():
    rng = np.random.default_rng(4)
    assert stats.peeking_error_rate(0.02, 20000, 10, 4000, rng) > 0.12
    z = stats.constant_boundary(0.02, 20000, 10, 8000, rng)
    assert 0.03 < stats.peeking_error_rate(0.02, 20000, 10, 8000, rng, z_crit=z) < 0.07
