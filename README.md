# What 22,741 headline A/B tests say about running A/B tests

Upworthy, a U.S. media site, ran a randomized test for every article it published between 2013 and 2015. Each visitor was shown one of several headline and image bundles, and the site recorded how many visitors clicked. The results of all these tests are public as the Upworthy Research Archive (Matias, Munger, Aubin Le Quere and Ebersole, 2021): 32,487 tests, about 150,000 arms and 538 million visitors.

This project uses the archive to answer the questions a team has to answer before it can trust its own experiments.

| Question | What is done | Where |
|---|---|---|
| Was the traffic split as designed? | A sample ratio mismatch check on every test: a chi-square test that the arms got equal shares of visitors | `abtests/stats.py`, `srm_p_value` |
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
4. **Checking early is expensive.** If a test with no true difference is checked 10 times and stopped at the first significant result, it gives a false positive 19 percent of the time, not 5. With 20 checks it is 24 percent. A threshold of |z| > 2.51 at each of 10 checks brings the rate back to 5 percent.
5. **Less than half of a winner's lead is real.** On the half of the traffic used to pick it, the winning headline leads the other arms by 49 percent (median). On the other half the same headline leads by 21 percent, so 43 percent of the measured lead survives. The winner is still ahead in 72 percent of the tests. Each half has half the traffic of the full test, so the full test overstates a little less than this.
6. **The editors mostly followed the data.** When they picked one headline, it was the arm with the highest click rate in 72 percent of the tests. A random pick would be right in 24 percent.

![Summary](figures/summary.png)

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

The script writes `results/summary.json`, `results/tests.csv` and `figures/summary.png`. The test-level table is built with SQL (`sql/tests.sql`, run with DuckDB).

## Reference

Matias, J. N., K. Munger, M. Aubin Le Quere and C. Ebersole (2021). The Upworthy Research Archive, a time series of 32,487 experiments in U.S. media. Scientific Data 8, 195.
