import numpy as np
import pandas as pd

import predict_winner as pw


def arms():
    return pd.DataFrame({
        "clickability_test_id": ["t1", "t1", "t1", "t2", "t2"],
        "eyecatcher_id": ["img1", "img1", "img2", "img3", "img3"],
        "headline": ["Short one", "A much longer headline with 7 words?", "Short one", "Same", "Same"],
        "clicks": [10, 30, 20, 5, 9],
        "impressions": [1000, 1000, 1000, 500, 500],
    })


def test_pairs_share_the_image_and_differ_in_headline():
    pairs = pw.make_pairs(arms(), np.random.default_rng(0))
    assert len(pairs) == 1                                   # t1 img1 only; t2 has the same headline twice
    row = pairs.iloc[0]
    longer_is_a = row.headline_a.startswith("A much")
    assert row.a_wins == int(longer_is_a)                    # the longer headline has 30 clicks against 10
    assert (row.log_ratio > 0) == longer_is_a


def test_hand_features():
    f = dict(zip(pw.HAND, pw.hand_features(["This Is Why YOU Need 3 Things: \"Wow!\" Really?"])[0]))
    assert f["words"] == 9 and f["has_number"] == 1 and f["has_question_mark"] == 1
    assert f["has_exclamation_mark"] == 1 and f["has_quote"] == 1 and f["has_colon"] == 1
    assert f["speaks_to_reader"] == 1 and f["starts_with_this_or_these"] == 1 and f["capital_words"] == 1


def test_design_is_antisymmetric():
    pairs = pd.DataFrame({"headline_a": ["One two three", "Why?"] * 30, "headline_b": ["Why?", "One two three"] * 30})
    hand, full, vec, scale = pw.design(pairs, min_df=1)
    assert np.allclose(hand[0], -hand[1])
    assert abs(full[0] + full[1]).sum() < 1e-9
