# ALFRED US real GDP revisions

Prospective protocol. Use 2024Q1 through Q4 US real GDP (GDPC1)
advance estimates and the third estimate for each quarter. Compare
within-vintage growth using the two consecutive quarterly levels in
each vintage. Use 100 × (current / previous − 1), without annualizing.
For each target report later minus first growth in percentage points,
and expanding signed mean revision, mean absolute revision and RMS
revision. Require exact dated series headers, matched target and
predecessor, and both releases in the declared sequence. Never substitute
a current FRED download. Retain gaps explicitly. Require four pairs
for complete coverage. Treat the results as descriptive and avoid
claims of forecast accuracy or revision finality.

## Provenance and reproducibility

Source: US Bureau of Economic Analysis, [Real Gross Domestic Product,
GDPC1](https://alfred.stlouisfed.org/series?seid=GDPC1), retrieved via
ALFRED, Federal Reserve Bank of St. Louis. Levels are billions of chained
2017 dollars at seasonally adjusted annual rates. Growth below uses
the nonannualized quarterly ratio and therefore differs from the BEA
annualized headline. The BEA publication schedules for
[2024](https://www.bea.gov/sites/default/files/2023-12/gdp3q23_3rd.pdf#page=5)
and [2025](https://www.bea.gov/sites/default/files/2024-12/gdp3q24-3rd.pdf#page=5)
identify the release roles independently of the ALFRED header. The
vintage is a calendar date, with no intraday availability claim.

Each date links to the public CSV request used, without an API key or
sign-in. Capture times below are UTC on 2026-12-30. These URLs are
graph exports and may change. The script runs offline on the exact
files recorded in [sources.sha256](sources.sha256), independently of
service availability. No source CSVs are redistributed. Derived
calculations are ours. See the [St. Louis Fed terms](https://fred.stlouisfed.org/legal/terms.php)
before reusing third-party content.

| Target | Advance | Acquired | Third | Acquired |
| --- | --- | --- | --- | --- |
| 2024Q1 | [2024-04-25](https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=GDPC1&vintage_date=2024-04-25) | 23:27:57 | [2024-06-27](https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=GDPC1&vintage_date=2024-06-27) | 23:28:05 |
| 2024Q2 | [2024-07-25](https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=GDPC1&vintage_date=2024-07-25) | 23:28:16 | [2024-09-26](https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=GDPC1&vintage_date=2024-09-26) | 23:28:24 |
| 2024Q3 | [2024-10-30](https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=GDPC1&vintage_date=2024-10-30) | 23:28:35 | [2024-12-19](https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=GDPC1&vintage_date=2024-12-19) | 23:28:43 |
| 2024Q4 | [2025-01-30](https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=GDPC1&vintage_date=2025-01-30) | 23:28:54 | [2025-03-27](https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=GDPC1&vintage_date=2025-03-27) | 23:29:02 |

Store the eight originals as YYYY-MM-DD.csv under ALFRED_DIR outside
the repository. Run from this directory with Python 3.13.

```sh
uv run --no-project --python 3.13 test_study.py
uv run --no-project --python 3.13 study.py "$ALFRED_DIR"
```

## Results

All four release pairs matched. The first three numeric columns show
the two growth rates (%) and their difference (percentage points).
The last three report expanding revision metrics in percentage points.

| Quarter | Advance | Third | Revision | Mean | Mean absolute | RMS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2024Q1 | 0.3951 | 0.3505 | −0.0446 | −0.0446 | 0.0446 | 0.0446 |
| 2024Q2 | 0.7030 | 0.7390 | 0.0360 | −0.0043 | 0.0403 | 0.0405 |
| 2024Q3 | 0.6990 | 0.7595 | 0.0605 | 0.0173 | 0.0470 | 0.0481 |
| 2024Q4 | 0.5582 | 0.6071 | 0.0489 | 0.0252 | 0.0475 | 0.0483 |

The Q2 pair straddles the [annual update](https://www.bea.gov/index.php/news/2024/gross-domestic-product-third-estimate-corporate-profits-revised-estimate-and-gdp-0), so revisions to earlier
quarters can also affect the denominator. This four-quarter US study
cannot establish a stable revision process for other periods or countries.
