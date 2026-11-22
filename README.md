# What 32,000 headline A/B tests say about running A/B tests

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

## How the archive is used

The archive comes in parts so that results can be checked on data that was not used to design the analysis. The code was written and tried on the exploratory file. The numbers in this README come from the confirmatory file. Tests that the archive's authors flag for a likely randomization problem are dropped, together with tests that fail the sample ratio check.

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
