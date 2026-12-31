# French gross production and imported fuel

**Reject the French calibration.** The primary import price coefficient
is positive. It implies a negative cost share in this model, and the
structural estimator correctly abstains. None of the three admissible
sensitivity fits improves RMSE against the corresponding baseline. The
positive synthetic experiment does not carry over to this French sample.

[Protocol v1](PROTOCOL.md) was written before reading the numeric levels
or fitting. Its SHA-256 is
`086549eba1aed4bd9a8e08d9b7db8561a796a487f01a0eab95ed5f3434a2bd30`.

## Data and scope

Source: Insee, [www.insee.fr, detailed quarterly national accounts for
2025-Q4](https://www.insee.fr/fr/statistiques/8682062), published 27 February
2026, base 2020. These figures are from the same publication, France,
CVS-CJO (seasonally and working-day adjusted). The [www.insee.fr
reuse terms](https://www.insee.fr/fr/information/2008466?page=copyright.htm)
specify Open Licence 2.0 unless otherwise stated. The CSV extracts six
series from the following tables. Ratios, model estimates, tests and
interpretations are our own. INSEE has not endorsed this exercise.

* [www.insee.fr, production by branch](https://www.insee.fr/fr/statistiques/8744471?sommaire=8682062)
  provides [volumes](https://www.insee.fr/fr/statistiques/fichier/8744471/t_prod_vol.xls)
  and [current values](https://www.insee.fr/fr/statistiques/fichier/8744471/t_prod_val.xls).
  Use the Niveaux sheet, column W, total gross production across branches.
  This includes intermediate production. No GDP or value-added series enters.
* [www.insee.fr, imports by product](https://www.insee.fr/fr/statistiques/8744469?sommaire=8682062)
  provides [volumes](https://www.insee.fr/fr/statistiques/fichier/8744469/t_imports_vol.xls)
  and [current values](https://www.insee.fr/fr/statistiques/fichier/8744469/t_imports_val.xls).
  In Niveaux, column F is C2 (coke and refined petroleum) and column C is
  DE (mining, energy, water and waste). Each category is used separately.

Rows 193 through 316 in all four workbooks give 1995-Q1 through 2025-Q4.
Column A supplies quarter labels. The six level columns are in billions
of euros, with volumes at previous-year prices chained to 2020. For
each product use log((import value / import volume) / (output value /
output volume)). This is a relative implicit deflator. It can change
with composition, as can the common output deflator. A demand shock may
affect both quantities and prices. The import series include uses other
than intermediate consumption. No valid exclusion restriction or price
instrument has been established. The near-unit lag slopes and implied
capital elasticities above 0.97 also warrant caution under full quarterly
depreciation. These estimates do not identify structural French shares.

## Reproduction

The [extractor](extract.py) pins each original workbook by SHA-256 before
opening it. Originals are separate from the repository. Download the four
linked files unchanged into a private directory and use an isolated Python
3.13 environment for extraction. The only reader is [xlrd 2.0.2 on
PyPI](https://pypi.org/project/xlrd/2.0.2/), BSD, no runtime dependencies.
Verify the wheel hash before placing it on the import path. The reader
extracts cached cell values and does not run Excel macros. The CSV uses
decimal round trips of the published binary64 cells. Its SHA-256 is
`876475cbcc43b7233dafdd40780ffb1bed631de62a3cfa5967b04e443d9cfea6`.

From the plugins repository root, with INPUT containing the downloaded
workbooks and wheel, and Python 3.13 already available, run

```sh
set -eu
wheel="$INPUT/xlrd-2.0.2-py2.py3-none-any.whl"
echo "ea762c3d29f4cca48d82df517b6d89fbce4db3107f9d78713e48cd321d5c9aa9  $wheel" | shasum -a 256 -c -
PYTHONPATH="$wheel" uv run --offline --no-project --python 3.13 python qualification/energy/extract.py "$INPUT" > "$INPUT/replay.csv"
cmp "$INPUT/replay.csv" qualification/energy/france.csv
```

The following offline replay needs only the repository sources and the
standard library. It has no dependency on xlrd, remote data or Excel.

```sh
export PYTHONPATH="$PWD/plugins/economics/src"
uv run --offline --no-project --python 3.13 python qualification/energy/replay.py
uv run --offline --no-project --python 3.13 python qualification/energy/test_replay.py
```

The corresponding BuildBuddy target is `//qualification/energy:test_replay`.
Tests cover altered bytes, date gaps, missing fields, invalid levels, unit
substitution, anchors for relative-price transformations, structural rejection
and independent slope recovery for the admitted cells.

## Fixed-vintage results

The first 100 rows end in 2019-Q4. All 24 later quarters enter the
one-step holdout, including the pandemic and energy crisis. The linear
trend in the sensitivity checks uses the training prefix only. Persistence
then applies to the detrended log series. Historical releases at each origin
were unavailable in these workbooks, so the results use revised information.

| Output | Import proxy | Lag slope | Price slope | Implied energy share |
| --- | --- | ---: | ---: | ---: |
| Log level | C2 | 0.984619 | +0.00007916 | rejected |
| Log level | DE | 0.994438 | -0.00352617 | 0.003514 |
| Detrended | C2 | 0.982275 | -0.00322925 | 0.003219 |
| Detrended | DE | 0.986261 | -0.00450473 | 0.004485 |

The paired estimator returns no scores for the rejected C2 level fit.
Baseline and persistence scores below are common within each transformation.
Bias is forecast minus actual. Errors and Gaussian CRPS are in log units.

| Output | Model | Bias | MAE | RMSE | CRPS | 90% coverage |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Log level | Baseline | -0.002310 | 0.018342 | 0.041852 | 0.016840 | 79.17% |
| Log level | DE | -0.002004 | 0.018457 | 0.041908 | 0.016915 | 79.17% |
| Log level | Persistence | -0.003763 | 0.019372 | 0.042240 | 0.017341 | 79.17% |
| Detrended | Baseline | 0.002266 | 0.017535 | 0.041509 | 0.016082 | 83.33% |
| Detrended | C2 | 0.000768 | 0.017451 | 0.041548 | 0.016153 | 83.33% |
| Detrended | DE | -0.000687 | 0.018008 | 0.041669 | 0.016568 | 83.33% |
| Detrended | Persistence | 0.000422 | 0.017778 | 0.042075 | 0.016422 | 79.17% |
