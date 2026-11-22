-- One row per test: how many arms, how many viewers, and the spread of click rates.
-- `packages` is the archive table: one row per arm (a headline and image bundle).
SELECT
    clickability_test_id                                   AS test_id,
    COUNT(*)                                               AS arms,
    SUM(impressions)                                       AS viewers,
    SUM(clicks)                                            AS clicks,
    SUM(clicks) * 1.0 / SUM(impressions)                   AS click_rate,
    MAX(clicks * 1.0 / impressions)                        AS best_rate,
    MIN(clicks * 1.0 / impressions)                        AS worst_rate,
    MIN(impressions)                                       AS smallest_arm,
    MAX(impressions)                                       AS largest_arm,
    MAX(problem)                                           AS flagged,
    MIN(created_at)                                        AS started
FROM packages
WHERE impressions > 0
GROUP BY clickability_test_id
HAVING COUNT(*) >= 2
ORDER BY started;
