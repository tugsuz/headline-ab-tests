# What 22,741 headline A/B tests say about running A/B tests

Upworthy, a U.S. media site, ran a randomized test for every article it published between 2013 and 2015. Each visitor was shown one of several headline and image bundles, and the site recorded how many visitors clicked. The results of all these tests are public as the Upworthy Research Archive (Matias, Munger, Aubin Le Quere and Ebersole, 2021): 32,487 tests, about 150,000 arms and 538 million visitors.

This project uses the archive to answer the questions a team has to answer before it can trust its own experiments.

**Project page with moving figures: <https://tugsuz.github.io/headline-ab-tests/>**

![Sixty A/A tests checked ten times: the share stopped at the first p below 0.05 climbs from 5 to 19 percent](figures/peeking.gif)

## Recommendations

If this were my team's testing program, I would change five things. Each one follows from a number in the results below.

| Decision | Why | Cost |
|---|---|---|
| Run a sample ratio check on every test and a weekly alarm on the failure rate. Do not read results from a test that fails. | 15.5 percent of tests had a broken split. The weekly alarm fires in all 29 faulty weeks and in 1 of the other 90. | One query. One false alarm in 90 clean weeks. |
| Test two headlines, not four, unless a large difference is expected. | With four arms a typical test detects only a 66 percent lift. The same traffic in two arms detects 46 percent. | Fewer ideas tried per article. |
| Do not use single tests to learn about small effects. Pool them. | A 10 percent lift needs 134,000 visitors per arm, the traffic of about 21 typical tests. | Questions like "do questions in headlines help" need a planned set of tests, not one. |
| Fix the number of looks before the test starts. With 10 looks, stop only at \|z\| > 2.51. | Stopping at the first p < 0.05 over 10 looks gives 19 percent false positives. | A test that looks once needs a little less traffic for the same power. |
| Ship the winner, but plan on less than half of its measured lead. The shipping rule below gives the expected lift for each test. | The winner is still ahead on held-out traffic in 72 percent of tests, but keeps only 43 percent of its lead. | Traffic forecasts built on measured wins come down. |

One thing should stay as it is: editors already picked the best arm in 72 percent of tests. The problem was not that people ignored the tests. It was what the tests could and could not show.

| Question | What is done | Where |
|---|---|---|
| Was the traffic split as designed? | A sample ratio mismatch check on every test: a chi-square test that the arms got equal shares of visitors (the archive's tests were designed with equal shares) | `abtests/stats.py`, `srm_p_value` |
| How often do headlines really differ? | One omnibus test per experiment, then a false discovery rate correction across all experiments, next to the naive "best against worst" comparison | `run_all.py`, step 3 |
| What can a typical test detect? | Minimum detectable effect at 80 percent power for the median test, and the sample a 10 percent lift would need | `abtests/stats.py`, `minimum_detectable_effect` |
| What happens if a running test is checked every day? | A/A simulations at the archive's traffic and click rates: the false positive rate by number of looks, and a boundary that brings it back to 5 percent | `abtests/stats.py`, `peeking_error_rate`, `constant_boundary` |
| How much of the winner's lead is real? | Each test is split at random into two halves. The winner is picked on one half and measured on the other | `run_all.py`, `winners_curse` |

The last point needs a word. The archive has totals for each arm, not single visitors. Given K clicks among N visitors, the clicks in a random half of the visitors follow a hypergeometric distribution. So an arm can be split into two independent halves without the visitor-level data. The half that picks the winner overstates its lead, because the winner is partly the arm that was lucky. The other half shows the lead that remains.

## Results

From the confirmatory file: 22,741 tests, 105,549 arms and 377 million visitors. The typical test has 4 arms, about 3,100 visitors in each arm and a click rate of 1.2 percent.

1. **One test in six had a broken traffic split.** The sample ratio check raises an alarm for 15.5 percent of the tests. Almost all of them fall between June 2013 and January 2014. This is the period for which the archive's authors report a randomization problem, and the check finds it without being told the dates: 70 percent of the tests in that window fail, against 0.5 percent outside it. The 17,741 tests that pass are used below.
2. **About a third of the tests show a real difference between headlines.** Comparing the best arm with the worst arm calls 68 percent of the tests significant, which counts luck as signal. One test per experiment gives 45 percent, and 36 percent remain when the false discovery rate is held at 5 percent.
3. **The tests were too small for small effects.** With 3,100 visitors in an arm, a test finds a difference only if one headline lifts the click rate by about 66 percent. Finding a 10 percent lift would need about 134,000 visitors in each arm, 43 times as many.
4. **Checking early is expensive.** If a test with no true difference is checked 10 times and stopped at the first significant result, it gives a false positive 19 percent of the time, not 5. With 20 checks it is 24 percent. A threshold of |z| > 2.51 at each of 10 checks brings the rate back to 5 percent. The threshold is found by simulation at the archive's traffic and click rate. For large samples the same simulation gives 2.56, the textbook Pocock value. With about 36 clicks per arm the counts are lumpy, which lowers it a little.
5. **Less than half of a winner's lead is real.** On the half of the traffic used to pick it, the winning headline leads the other arms by 49 percent (median). On the other half the same headline leads by 21 percent, so 43 percent of the measured lead survives. The winner is still ahead in 72 percent of the tests. Each half has half the traffic of the full test, so the full test overstates a little less than this.
6. **The editors mostly followed the data.** When they picked one headline, it was the arm with the highest click rate in 72 percent of the tests. A random pick would be right in 24 percent.

![Summary](figures/summary.png)

## Monitoring in SQL

`monitor.py` builds a weekly monitoring table with two SQL files run in DuckDB (`sql/weekly_srm.sql`, `sql/weekly_metrics.sql`). The queries use window functions for each test's expected split, the week-over-week change in click-through rate, and a rolling baseline from the eight weeks before.

Two alarms run on the table. Their thresholds were set on the exploratory file and applied unchanged to the confirmatory file.

- **Sample ratio alarm:** more than 5 percent of a week's tests, and at least 3 tests, fail the sample ratio check.
- **Click rate alarm:** the week's click-through rate is more than 3 standard deviations from the average of the eight weeks before.

Results on the confirmatory file, 119 weeks:

- The sample ratio alarm fires in all 29 weeks of the period the archive's authors report as faulty, starting in its first week. It fires in 1 of the other 90 weeks.
- The click rate alarm fires in 3 weeks. One of them is the first full week of the faulty period, when the click-through rate was 2.8 percent against an average of 1.6 percent over the eight weeks before.
- Click-through rate is 2.3 percent in the faulty weeks and 1.3 percent in the others. A team watching only the click rate would have seen a jump and no cause. The next section checks whether the broken split is that cause. It is not.

![The weekly sample ratio alarm fires in all 29 faulty weeks and in 1 of the other 90](figures/monitoring.gif)

![Monitoring](figures/monitoring.png)

```
python3 monitor.py data/upworthy-archive-confirmatory-packages-03.12.2020.csv
```

## Metric anomaly: root cause

The click rate alarm fires in the week of 1 July 2013. The sample ratio alarm had started one week before. The easy reading is that the broken split caused the jump. `root_cause.py` checks that reading in four steps.

| Step | Question | What the data says |
|---|---|---|
| 1 | What is the alarm? | Click-through rate is 2.8 percent in the alarm week against 1.6 percent in the eight weeks before (3.7 standard deviations). |
| 2 | Did the kind of test change? | Arms per test did not move (3.9 and 3.9). The median arm got fewer viewers, about 2,700 against about 3,500. |
| 3 | Is the jump inside the tests with a broken split? | No. In the alarm week the tests that pass the sample ratio check have a click rate of 2.77 percent and the tests that fail have 2.77 percent. Of the 1.24 point change, 1.43 points come from higher rates inside both groups and minus 0.19 from viewers moving between the groups (`sql/root_cause.sql`). |
| 4 | Does the click rate move with the split? | Not in step with it. In the first week of the broken split the click rate fell to 1.3 percent, and it rose a week later. When the split was fixed, the share of failing tests went from 81 to 1 percent, and the click rate did not come back down (1.7 percent in the six weeks before, 2.2 percent in the six weeks after). |

**Finding.** The broken split did not cause the jump. Sound tests and broken tests moved together, so the change was in what all tests measured that week: the audience, or where the headlines were shown. The archive has no field for traffic source, so the data cannot say which. The two alarms caught two different events that began a week apart.

**What a team should do with this.** Keep both alarms, because each one sees something the other misses. Do not close a click rate alarm because a second alarm is ringing at the same time. And before blaming a known fault, check whether the healthy part of the system moved too. Here that check takes one query.

![Click-through rate and the share of tests failing the sample ratio check, around the day the split breaks and the day it is fixed](figures/root_cause.png)

```
python3 root_cause.py data/upworthy-archive-confirmatory-packages-03.12.2020.csv
```

## A shipping rule

`ship_rule.py` turns the winner's curse result into a rule that can be applied test by test. It uses empirical Bayes shrinkage (`abtests/shrink.py`): the spread of true gaps between headlines is estimated from past tests, and each arm's measured gap is pulled toward the average of its test, more strongly when the arm has little traffic. The spread was estimated on the exploratory file and applied unchanged to the confirmatory file.

The estimated spread says that headlines in one test typically differ by about 26 percent in click rate. For a typical arm the rule puts a weight of 67 percent on the measured gap and the rest on "no difference".

**Is the rule right?** Each test is split in two halves again. The rule sees one half and predicts the winner's lead on the other.

- The measured lead on the first half is 61 percent on average. The rule predicts 27 percent. The held-out half shows 27 percent.
- The rule also gives the chance that the winner is again ahead of the runner-up on new traffic. Predicted and observed chances are close, with the rule a few points too confident in the middle:

| Predicted chance | Share of tests | Predicted | Observed |
|---|---:|---:|---:|
| 0.5 to 0.6 | 52% | 54% | 54% |
| 0.6 to 0.7 | 27% | 64% | 62% |
| 0.7 to 0.8 | 13% | 74% | 71% |
| 0.8 to 0.9 | 6% | 84% | 81% |
| 0.9 to 1.0 | 2% | 94% | 93% |

- The rule is right on average but not for every size of effect. A regression of the held-out lead on the predicted lead has a slope of 1.26, where 1 would be exact. So the largest leads are pulled down too far. True headline effects have heavier tails than the normal spread the rule assumes.

**What the rule decides.** Applied to the 17,741 full tests, with "ship" meaning a 95 percent chance that the best arm beats the runner-up:

- 12 percent of the tests have a clear winner. At an 80 percent chance it is 35 percent. In the typical test the chance is 71 percent.
- The best arm's measured lift over the other arms is 44 percent (median). The expected lift is 27 percent.
- Among the tests that ship, the measured lift is 104 percent and the expected lift 67 percent.

For most tests the answer is "pick either of the top two". Picking the best arm is still the right call, since it costs nothing, but the number to carry into a forecast is the expected lift.

```
python3 ship_rule.py data/upworthy-archive-exploratory-packages-03.12.2020.csv data/upworthy-archive-confirmatory-packages-03.12.2020.csv
```

## Can the text predict the winner?

`predict_winner.py` asks whether a model could pick the better headline before any traffic is spent. The unit is a pair of arms in one test with the same image and different headlines, so only the headline differs. A logistic regression is trained on the exploratory file (17,332 pairs) and scored on the confirmatory file (83,984 pairs from 9,545 tests). Features are the differences between the two headlines: 12 hand-made ones (length, question mark, number and so on) and 1,022 words and word pairs. The penalty is chosen by cross-validation over whole tests.

| Model | Picks the better headline | In pairs with a clear difference | AUC | Click rate gained by following it |
|---|---:|---:|---:|---:|
| Pick the longer headline | 51.8% | 53.9% | 0.52 | 1.2% |
| 12 hand-made features | 54.3% | 59.2% | 0.56 | 2.8% |
| Hand-made features and words | 57.8% | 65.9% | 0.61 | 5.1% |
| Half of the test's own traffic | 67.9% | | | 12.4% |

- The best model is right in 57.8 percent of pairs (95 percent interval 57.3 to 58.2, resampling whole tests). A coin gives 50.
- Many pairs have no real difference, so no model can reach 100. Half of a test's own traffic agrees with the other half in only 68 percent of pairs. That is the fair benchmark.
- Following the model without any test would raise the click rate by 5 percent against a random pick. Running half the test raises it by 12 percent. So the text carries about 40 percent of what the test finds. A model can rank ideas before a test. It cannot replace the test.
- What the model learned is simple. Question marks hurt the most, then exclamation marks and colons. Numbers and longer headlines help.

```
python3 predict_winner.py data/upworthy-archive-exploratory-packages-03.12.2020.csv data/upworthy-archive-confirmatory-packages-03.12.2020.csv
```

## How the archive is used

The archive comes in parts so that results can be checked on data that was not used to design the analysis. The code was written and tried on the exploratory file. The numbers in this README come from the confirmatory file. Tests from the period for which the archive's authors report a likely randomization problem (25 June 2013 to 10 January 2014) are dropped, together with tests that fail the sample ratio check.

## How to run

```
pip install -r requirements.txt
python3 -m pytest -q                      # unit tests of the statistics
python3 make_synthetic.py                 # a small made-up file, to try the code
python3 run_all.py data/synthetic-packages.csv
```

For the real data, download the package files from https://osf.io/jd64p/ (folder `upworthy-archive-datasets`) into `data/`, then:

```
python3 run_all.py data/upworthy-archive-confirmatory-packages-03.12.2020.csv
```

The script writes `results/summary.json`, `results/tests.csv` and `figures/summary.png`. `python3 moving_figures.py` draws the two moving figures, and `python3 docs/build_page.py` rebuilds the project page from `results/`. The test-level table, the weekly monitoring table and the root cause split are built with SQL (`sql/`, run with DuckDB).

## Reference

Matias, J. N., K. Munger, M. Aubin Le Quere and C. Ebersole (2021). The Upworthy Research Archive, a time series of 32,487 experiments in U.S. media. Scientific Data 8, 195.

## License

Code: MIT, see `LICENSE`. The data keeps the licence of its source.
