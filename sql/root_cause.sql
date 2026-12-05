-- Root cause of a click rate alarm: split the alarm week and its baseline (the eight weeks
-- before) into tests that pass and tests that fail the sample ratio check.
-- `packages` is the arm-level table. `srm` is the output of weekly_srm.sql with the 0/1 column
-- `srm_fail`. `alarm_week` is a one-row table with the Monday of the alarm week.
WITH labelled AS (
    SELECT
        CASE WHEN DATE_TRUNC('week', p.created_at) = a.week THEN 'alarm week' ELSE 'baseline' END AS period,
        s.srm_fail,
        p.clickability_test_id AS test_id,
        p.impressions,
        p.clicks
    FROM packages p
    JOIN srm s ON s.test_id = p.clickability_test_id
    CROSS JOIN alarm_week a
    WHERE p.impressions > 0
      AND DATE_TRUNC('week', p.created_at) >= a.week - INTERVAL 56 DAY
      AND DATE_TRUNC('week', p.created_at) <= a.week
)
SELECT
    period,
    srm_fail,
    COUNT(DISTINCT test_id)                                             AS tests,
    SUM(impressions)                                                    AS viewers,
    SUM(clicks)                                                         AS clicks,
    SUM(clicks) * 1.0 / SUM(impressions)                                AS ctr,
    SUM(impressions) * 1.0 / SUM(SUM(impressions)) OVER (PARTITION BY period) AS viewer_share,
    COUNT(*) * 1.0 / COUNT(DISTINCT test_id)                            AS arms_per_test,
    MEDIAN(impressions)                                                 AS median_viewers_per_arm
FROM labelled
GROUP BY period, srm_fail
ORDER BY period, srm_fail;
