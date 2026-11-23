"""Can the text of a headline predict which headline wins?

    python3 predict_winner.py data/upworthy-archive-exploratory-packages-03.12.2020.csv \
                              data/upworthy-archive-confirmatory-packages-03.12.2020.csv

Unit: a pair of arms in the same test with the same image and different headlines,
so the only thing that differs is the headline. The label says which of the two had
the higher click rate. Models are trained on the first file and scored on the second.
"""
import json
import os
import re
import sys
import warnings

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegressionCV
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

from abtests import stats
from abtests.load import read_packages, test_table

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20261122
SRM_LEVEL = 0.001
CLEAR_Z = 2.0
warnings.filterwarnings("ignore", category=FutureWarning)

HAND = {
    "words": lambda h: len(h.split()),
    "characters": len,
    "has_number": lambda h: int(bool(re.search(r"\d", h))),
    "has_question_mark": lambda h: int("?" in h),
    "has_exclamation_mark": lambda h: int("!" in h),
    "has_quote": lambda h: int(bool(re.search(r"[\"“”]|(^|\s)'", h))),
    "has_colon": lambda h: int(":" in h),
    "speaks_to_reader": lambda h: int(bool(re.search(r"\b(you|your|you're)\b", h, re.I))),
    "first_person": lambda h: int(bool(re.search(r"\b(i|i'm|my|me|we|our)\b", h, re.I))),
    "starts_with_this_or_these": lambda h: int(bool(re.match(r"\s*(this|these|here)\b", h, re.I))),
    "capital_words": lambda h: sum(w.isupper() and len(w) > 1 for w in h.split()),
    "sentences": lambda h: len([s for s in re.split(r"[.!?]+", h) if s.strip()]),
}


def clean_arms(path):
    pk = read_packages(path)
    tests = test_table(pk)
    srm = pk.groupby("clickability_test_id").impressions.apply(stats.srm_p_value)
    keep = tests.test_id[(tests.flagged == 0) & (tests.test_id.map(srm) >= SRM_LEVEL)]
    pk = pk[pk.clickability_test_id.isin(keep)].dropna(subset=["headline", "eyecatcher_id"])
    return pk.assign(headline=pk.headline.astype(str).str.strip())


def make_pairs(pk, rng):
    """All pairs of arms in one test that share the image and differ in the headline."""
    a = pk.reset_index(drop=True).reset_index().rename(columns={"index": "row"})
    cols = ["row", "clickability_test_id", "eyecatcher_id", "headline", "clicks", "impressions"]
    m = a[cols].merge(a[cols], on=["clickability_test_id", "eyecatcher_id"], suffixes=("_a", "_b"))
    m = m[(m.row_a < m.row_b) & (m.headline_a != m.headline_b)].reset_index(drop=True)
    flip = rng.random(len(m)) < 0.5                       # random order, so that the label is balanced
    for c in ("headline", "clicks", "impressions"):
        x, y = m[f"{c}_a"].values.copy(), m[f"{c}_b"].values.copy()
        m[f"{c}_a"], m[f"{c}_b"] = np.where(flip, y, x), np.where(flip, x, y)
    ra, rb = m.clicks_a / m.impressions_a, m.clicks_b / m.impressions_b
    m = m[ra != rb].reset_index(drop=True)
    diff, z, _ = stats.rate_diff_test(m.clicks_a.values, m.impressions_a.values,
                                      m.clicks_b.values, m.impressions_b.values)
    return m.assign(a_wins=(diff > 0).astype(int), z=np.abs(z),
                    log_ratio=np.log((m.clicks_a + 0.5) / m.impressions_a) - np.log((m.clicks_b + 0.5) / m.impressions_b))


def hand_features(headlines):
    return np.array([[f(h) for f in HAND.values()] for h in headlines], dtype=float)


def design(pairs, vec=None, scale=None, min_df=25):
    """Features of headline a minus features of headline b."""
    hand = hand_features(pairs.headline_a) - hand_features(pairs.headline_b)
    if scale is None:
        scale = hand.std(axis=0) + 1e-9
    hand = hand / scale
    if vec is None:
        vec = CountVectorizer(ngram_range=(1, 2), min_df=min_df, binary=True, lowercase=True,
                              token_pattern=r"[A-Za-z0-9']+")
        vec.fit(pd.concat([pairs.headline_a, pairs.headline_b]).unique())
    words = vec.transform(pairs.headline_a) - vec.transform(pairs.headline_b)
    return hand, sparse.hstack([sparse.csr_matrix(hand), words]).tocsr(), vec, scale


def fit(X, y, groups):
    """Logistic regression without intercept. The penalty is chosen by cross-validation over tests."""
    cv = list(GroupKFold(n_splits=5).split(X, y, groups))
    model = LogisticRegressionCV(Cs=np.logspace(-4, 0, 9), cv=cv, fit_intercept=False,
                                 scoring="neg_log_loss", max_iter=2000)
    return model.fit(X, y)


def score(p, pairs):
    """Accuracy, AUC and the click rate gained by following the model without running the test."""
    y = pairs.a_wins.values
    pick_a = p > 0.5
    clear = pairs.z.values > CLEAR_Z
    gain = np.where(pick_a, 1, -1) * pairs.log_ratio.values / 2     # chosen headline against the pair's average
    return {"accuracy": float((pick_a == (y == 1)).mean()), "auc": float(roc_auc_score(y, p)),
            "accuracy_clear_pairs": float((pick_a == (y == 1))[clear].mean()),
            "lift_from_following_model": float(np.expm1(gain.mean()))}


def half_test_benchmark(pk, pairs_index, rng, reps=10):
    """How well half of a test's traffic predicts the other half. A benchmark for the text model."""
    out = []
    for _ in range(reps):
        ca, na, cb, nb = stats.split_in_two(pk.clicks.values, pk.impressions.values, rng)
        i, j = pairs_index
        ok = (na[i] > 0) & (na[j] > 0) & (nb[i] > 0) & (nb[j] > 0)
        da = ca[i] / np.maximum(na[i], 1) - ca[j] / np.maximum(na[j], 1)
        db = cb[i] / np.maximum(nb[i], 1) - cb[j] / np.maximum(nb[j], 1)
        ok &= (da != 0) & (db != 0)
        lr = np.log((cb[i] + 0.5) / np.maximum(nb[i], 1)) - np.log((cb[j] + 0.5) / np.maximum(nb[j], 1))
        out.append({"accuracy": float(((da > 0) == (db > 0))[ok].mean()),
                    "lift_from_following_half_test": float(np.expm1((np.sign(da) * lr / 2)[ok].mean()))})
    return pd.DataFrame(out).mean().to_dict()


def pair_rows(pk):
    a = pk.reset_index(drop=True).reset_index().rename(columns={"index": "row"})
    cols = ["row", "clickability_test_id", "eyecatcher_id", "headline"]
    m = a[cols].merge(a[cols], on=["clickability_test_id", "eyecatcher_id"], suffixes=("_a", "_b"))
    m = m[(m.row_a < m.row_b) & (m.headline_a != m.headline_b)]
    return m.row_a.values, m.row_b.values


def main(train_path, test_path):
    rng = np.random.default_rng(SEED)
    train_arms, test_arms = clean_arms(train_path), clean_arms(test_path)
    train, test = make_pairs(train_arms, rng), make_pairs(test_arms, rng)
    hand_tr, full_tr, vec, scale = design(train)
    hand_te, full_te, _, _ = design(test, vec, scale)
    groups = pd.factorize(train.clickability_test_id)[0]

    S = {"train_file": os.path.basename(train_path), "test_file": os.path.basename(test_path),
         "train_pairs": int(len(train)), "test_pairs": int(len(test)),
         "test_tests": int(test.clickability_test_id.nunique()),
         "share_clear_pairs": float((test.z > CLEAR_Z).mean()),
         "ngram_features": int(len(vec.vocabulary_)), "models": {}}

    la, lb = test.headline_a.str.len().values, test.headline_b.str.len().values
    longer = np.where(la == lb, 0.5, (la > lb).astype(float))
    S["models"]["pick_the_longer_headline"] = score(np.clip(longer, 0.01, 0.99) + rng.normal(0, 1e-6, len(test)), test)

    m_hand = fit(hand_tr, train.a_wins.values, groups)
    S["models"]["12_hand_made_features"] = score(m_hand.predict_proba(hand_te)[:, 1], test)
    S["hand_feature_weights"] = dict(sorted(
        ((k, float(w)) for k, w in zip(HAND, m_hand.coef_[0])), key=lambda kv: -abs(kv[1])))

    m_full = fit(full_tr, train.a_wins.values, groups)
    p_full = m_full.predict_proba(full_te)[:, 1]
    S["models"]["hand_made_features_and_words"] = score(p_full, test)
    # 95 percent interval for the accuracy, resampling whole tests because pairs in a test are related
    right = ((p_full > 0.5) == (test.a_wins.values == 1)).astype(float)
    g = pd.factorize(test.clickability_test_id)[0]
    hits, size = np.bincount(g, weights=right), np.bincount(g)
    draws = rng.integers(0, len(size), (1000, len(size)))
    acc = hits[draws].sum(axis=1) / size[draws].sum(axis=1)
    S["models"]["hand_made_features_and_words"]["accuracy_interval_95"] = [float(x) for x in np.quantile(acc, [0.025, 0.975])]
    names = np.array(vec.get_feature_names_out())
    w = m_full.coef_[0][len(HAND):]
    S["words_that_help"] = [str(x) for x in names[np.argsort(-w)[:12]]]
    S["words_that_hurt"] = [str(x) for x in names[np.argsort(w)[:12]]]

    S["benchmark_half_of_the_test"] = half_test_benchmark(test_arms.reset_index(drop=True), pair_rows(test_arms), rng)

    with open(os.path.join(HERE, "results", "predict_winner.json"), "w") as f:
        json.dump(S, f, indent=2)
    print(json.dumps(S, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
