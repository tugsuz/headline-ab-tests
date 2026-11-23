-- Weekly monitoring table: click-through rate, its change from the week before, a rolling
-- baseline from the eight weeks before, and the share of tests that fail the sample ratio check.
-- `packages` is the arm-level archive table. `srm` is the output of weekly_srm.sql with a
-- 0/1 column `srm_fail` added (chi-square p value below the alarm level).
WITH weekly AS (
    SELECT
        DATE_TRUNC('week', created_at)              AS week,
        COUNT(DISTINCT clickability_test_id)        AS tests,
        COUNT(*)                                    AS arms,
        SUM(impressions)                            AS viewers,
        SUM(clicks)                                 AS clicks,
        SUM(clicks) * 1.0 / SUM(impressions)        AS ctr
    FROM packages
    WHERE impressions > 0
    GROUP BY 1
),
srm_weekly AS (
    SELECT week, AVG(srm_fail) AS srm_fail_share, SUM(srm_fail) AS srm_fail_tests
    FROM srm
    GROUP BY 1
),
with_baseline AS (
    SELECT
        w.*,
        s.srm_fail_share,
        s.srm_fail_tests,
        LAG(w.ctr) OVER (ORDER BY w.week)                                              AS ctr_prev_week,
        AVG(w.ctr)         OVER (ORDER BY w.week ROWS BETWEEN 8 PRECEDING AND 1 PRECEDING) AS ctr_baseline,
        STDDEV_SAMP(w.ctr) OVER (ORDER BY w.week ROWS BETWEEN 8 PRECEDING AND 1 PRECEDING) AS ctr_baseline_sd,
        COUNT(*)           OVER (ORDER BY w.week ROWS BETWEEN 8 PRECEDING AND 1 PRECEDING) AS baseline_weeks
    FROM weekly w
    LEFT JOIN srm_weekly s USING (week)
)
SELECT
    week, tests, arms, viewers, clicks, ctr,
    ctr / ctr_prev_week - 1                                   AS ctr_change_wow,
    ctr_baseline,
    (ctr - ctr_baseline) / NULLIF(ctr_baseline_sd, 0)         AS ctr_z,
    baseline_weeks,
    srm_fail_share,
    srm_fail_tests,
    ROW_NUMBER() OVER (ORDER BY week)                         AS week_number
FROM with_baseline
ORDER BY week;
