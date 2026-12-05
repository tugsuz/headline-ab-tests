import numpy as np
import pandas as pd

from monitor import weekly_table


def make_weeks(n_weeks=30, bad=range(10, 16), tests_per_week=40, seed=5):
    """Synthetic arm-level table: equal splits everywhere except in the bad weeks."""
    rng = np.random.default_rng(seed)
    rows = []
    start = pd.Timestamp("2014-01-06")          # a Monday
    for w in range(n_weeks):
        for t in range(tests_per_week):
            shares = [0.5, 0.5] if w not in bad or t % 2 else [0.6, 0.4]
            n = rng.multinomial(8000, shares)
            for a in range(2):
                rows.append({"clickability_test_id": f"w{w}t{t}", "created_at": start + pd.Timedelta(days=7 * w, hours=t),
                             "impressions": int(n[a]), "clicks": int(rng.binomial(n[a], 0.02))})
    return pd.DataFrame(rows)


def test_one_row_per_week_and_window_functions():
    weekly, srm = weekly_table(make_weeks())
    assert len(weekly) == 30 and len(srm) == 30 * 40
    assert weekly.tests.eq(40).all()
    # week-over-week change must equal this week's rate over last week's, minus one
    expected = weekly.ctr / weekly.ctr.shift(1) - 1
    assert np.allclose(weekly.ctr_change_wow[1:], expected[1:])
    # the baseline of week 9 is the plain average of weeks 1 to 8
    assert np.isclose(weekly.ctr_baseline[8], weekly.ctr[0:8].mean())


def test_sample_ratio_alarm_fires_only_in_bad_weeks():
    weekly, _ = weekly_table(make_weeks())
    assert weekly.srm_alarm[10:16].all()
    assert not weekly.srm_alarm[:10].any() and not weekly.srm_alarm[16:].any()


def test_one_bad_test_in_a_thin_week_is_not_an_alarm():
    weekly, _ = weekly_table(make_weeks(n_weeks=3, bad=[1], tests_per_week=4))
    assert not weekly.srm_alarm.any()


def test_mix_and_rate_add_up_to_the_change():
    from root_cause import mix_and_rate
    groups = pd.DataFrame({
        "period": ["baseline", "baseline", "alarm week", "alarm week"],
        "srm_fail": [0, 1, 0, 1],
        "viewer_share": [0.9, 0.1, 0.4, 0.6],
        "ctr": [0.016, 0.012, 0.028, 0.027],
    })
    mix, rate = mix_and_rate(groups)
    before = 0.9 * 0.016 + 0.1 * 0.012
    after = 0.4 * 0.028 + 0.6 * 0.027
    assert np.isclose(mix + rate, after - before)
    # viewers moved to the group with the lower baseline rate, so the mix part is negative
    assert mix < 0 < rate


def test_root_cause_runs_on_a_week_with_a_jump():
    from root_cause import analyse
    df = make_weeks()
    late = df.created_at >= pd.Timestamp("2014-01-06") + pd.Timedelta(days=7 * 12)
    rng = np.random.default_rng(1)
    df.loc[late, "clicks"] = rng.binomial(df.loc[late, "impressions"], 0.05)
    _, groups, out = analyse(df)
    assert out is not None and out["ctr_alarm_week"] > out["ctr_baseline"]
    assert np.isclose(out["mix_part"] + out["rate_part"], out["change"])
