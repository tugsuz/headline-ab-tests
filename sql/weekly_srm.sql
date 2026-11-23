-- Sample ratio check, one row per test.
-- Under an equal split every arm expects the same number of viewers. The chi-square statistic
-- measures how far the arms are from that. Window functions give each arm its test's total and
-- arm count without a second query.
WITH arms AS (
    SELECT
        clickability_test_id                                        AS test_id,
        created_at,
        impressions,
        SUM(impressions) OVER (PARTITION BY clickability_test_id)   AS test_viewers,
        COUNT(*)         OVER (PARTITION BY clickability_test_id)   AS n_arms
    FROM packages
    WHERE impressions > 0
)
SELECT
    test_id,
    DATE_TRUNC('week', MIN(created_at))                             AS week,
    MAX(n_arms)                                                     AS n_arms,
    MAX(test_viewers)                                               AS viewers,
    SUM(POWER(impressions - test_viewers * 1.0 / n_arms, 2) / (test_viewers * 1.0 / n_arms)) AS chi2,
    MAX(n_arms) - 1                                                 AS df
FROM arms
GROUP BY test_id
HAVING MAX(n_arms) >= 2;
