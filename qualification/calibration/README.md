# Independent replay of CalibrateBeforeIT transformations

Use `//qualification/calibration:replay` on BuildBuddy Linux x86_64.
This offline test uses the same content-pinned BeforeIT environment,
French and Italian publication objects as the [national experiment](../abm/README.md).
The [audited importer](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/src/import_calibration_data.jl)
is a specification reference. The test independently recomputes selected
transformations without loading CalibrateBeforeIT code. The underlying
country objects are from Oliver Reiter, Steven Hoekstra, Adriano Meligrana
and Aldo Glielmo, [EuroStat Tables for BeforeIT Calibration](https://doi.org/10.5281/zenodo.18698434),
19 February 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Inputs are unmodified. Diagnostics are derived. Review original Eurostat
and third-party reuse terms before redistribution.

## Protocol before execution

Use 2019, the last annual observation at the national experiment's origin.
Select by calendar and compare all 62 sectors in their published order.
Compute sector output from the column sums of the FIGARO intermediate
matrix plus product taxes, production taxes, compensation and operating
surplus. This importer step precedes the simulation's product tax reset.
Reconstruct each allocation by scalar sector arithmetic with 128-bit
BigFloat accumulation. Require positive denominators, finite records and
agreement per cell to absolute 1e-8 plus relative 1e-12 in published units.
Signed errors cannot cancel. Inject a swapped allocation with unchanged
total, invalid denominators, missing dimensions and nonfinite values.

* For France multiply output by the published 20-country consumption of
  fixed capital to output ratio, then normalize to national consumption.
  For Italy use the domestic industry ratio without normalization.
* For both countries multiply output by the seven-country non-dwelling
  assets to output ratio, normalizing to national non-dwelling assets.
  Place the entire dwelling stock in row 44. Verify the non-dwelling,
  dwelling and combined vectors separately.
* Estimate the cost of the missing D11 wage rule by withholding one
  sector at a time and using all remaining sectors' aggregate wages
  divided by their aggregate compensation. For SAL_DC withhold the
  employee count and use the 100-person constant. Report mean absolute
  error and total absolute error divided by the sum of absolute reference
  values. Count entries consistent with each fallback. An equality is
  insufficient to identify historical imputation. Check conversion of
  observed thousands of people and the distinction between zero and a
  missing cell with controlled examples.

National totals for allocated fields are recovered from the published
sector vectors because the importer overwrites those totals. These tests
verify relative allocations, the Italian level calculation and sector
alignment. The raw comparison below separately checks the French capital
consumption total. National stock totals and the original N11N and N111N
asset series remain unverified.

## Bounded source replay

The same authors published [version 0.0.2 on 11 February 2026](https://zenodo.org/records/18610477).
The importer specifies the [February ZIP](https://zenodo.org/api/records/18610477/files/data_eurostat_2026_02_11.zip/content)
rather than either of the older vintages in that record. This check uses
Eurostat's annual national accounts under the reuse conditions of the
source record and the underlying statistics. The repository retains only
derived vector digests. Nothing here authorizes redistribution or live
acquisition by a plugin.

On 30 December 2026 the first ZIP directory and metadata requests returned
HTTP 429. A delayed range retry returned HTTP 206 with a total archive
length of 1,025,923,434 bytes. The last 65,557 bytes contained the directory
of 68 members. Its captured tail SHA-256 was
`94423e68cd646be9a762e852a477ab80f284cd0091e4e747c267eef0d0fee108`.
Only three ZIP members were then read. All byte ranges are inclusive.
Require status 206, the specified content range and total size, and bound
the response to the requested length. Keep the slices outside the repository.

| Local slice | First byte | Last byte | Inflated Parquet bytes | ZIP CRC32 |
| --- | ---: | ---: | ---: | --- |
| nace64.slice | 78261480 | 78265250 | 5413 | 6bfc9e0b |
| nama_10_a64.slice | 497695675 | 533861093 | 43875181 | bea16b3b |
| nama_10_a64_e.slice | 846796672 | 851064856 | 5216423 | a025ce1a |

The 40,437,375 member bytes include local ZIP headers. The [operator
script](source.py) checks captured SHA-256 pins, exact member names,
DEFLATE output limits and CRC before reading the three private files.
Only the range bytes were verified. No complete ZIP checksum was computed.
The record's whole-archive MD5 cannot authenticate individual ranges.

With the approved Galadril Python 3.13 environment including DuckDB 2.0.0,
run from this directory. The operator path is independent of the offline
Bazel action. No network calls, archive path extraction or plugin credentials
are used by either replay.

```sh
uv run --no-project --python "$GALADRIL_PYTHON" python test_source.py
uv run --no-project --python "$GALADRIL_PYTHON" python source.py "$SLICES" > "$WORK/reference.tsv"
cmp source.tsv "$WORK/reference.tsv"
```

The operator replay reproduced `source.tsv` byte for byte with SHA-256
`a376ce211cd865758c6dabeb30557cb60dc60dd3c980dcf22e8e95033d131c93`.
The two local tests check rejection of a truncated, substituted and oversized
member, order sensitivity and rounding.

Select annual 2019 rows in the NACE64 lookup excluding T, U and L68A.
Sort by NACE code. All 62 French and all 62 Italian sectors had both D11
in current million euros and SAL_DC in thousands of persons. Thus **zero
of 248 labor cells were missing**. There is no evidence for applying either
fallback to these cells. The controlled holdouts measure hypothetical
error, separate from the direct comparison. Duplicate and missing required
cells stop the replay.

Hash each ordered wage vector and each employment vector after multiplying
employment by 1,000 as little-endian binary64 values. Independently sum
output (P1) and consumption of fixed capital (P51C) in the exact reference
groups listed in `source.py`. Check the 20-country P1 and P51C vectors for
France, the domestic P1 and P51C vectors for Italy, the seven-country P1
vector in both bundles and the French national P51C total. For those
monetary aggregates compare SHA-256 over signed little-endian 64-bit integers
rounded to the nearest euro to avoid sensitivity to floating-point summation
order. Only these selected annual data can be checked against the source
snapshot. The raw FIGARO matrix, national stock tables, other dates and
the attribution of publication to an exact source commit remain open.

## Allocation and holdout results

[BuildBuddy ed598c7f](https://app.buildbuddy.io/invocation/ed598c7f-5a88-4042-82d5-5a7d605b8543)
passed the allocation and holdout checks in 151.7 seconds. Across eight
62-sector vectors (496 component comparisons), the maximum absolute
difference was 3.8335e-10 million euros. The components overlap because
fixed assets are also checked separately by dwelling status.

| Country | Model output | Consumption of fixed capital | Non-dwelling assets | Dwellings | Maximum capital consumption discrepancy |
| --- | ---: | ---: | ---: | ---: | ---: |
| FR | 4,348,557.571 | 422,602.200 | 3,317,152.100 | 4,692,064.400 | 7.5910e-12 |
| IT | 3,393,000.142 | 331,042.485 | 3,106,801.800 | 2,794,318.100 | 4.9635e-12 |

Levels are in million euros. Model output includes intermediate sales.
Wage errors below are in million euros and employment errors in persons.

| Country | Held-out field | Mean absolute error | Sum of absolute errors / sum of levels |
| --- | --- | ---: | ---: |
| FR | D11 | 877.959 | 5.980% |
| IT | D11 | 310.548 | 3.761% |
| FR | SAL_DC | 412,179.032 | 99.976% |
| IT | SAL_DC | 286,548.387 | 99.965% |

None of the 248 withheld values matched the relevant replacement within
tolerance. The 100-person fallback is especially poor as an estimator for
a randomly withheld sector. Missingness could concentrate in small or
confidential industries. This exercise cannot estimate actual bias in
such industries or justify using a replacement when a value is available.

## Differential against source tables

[BuildBuddy af474be0](https://app.buildbuddy.io/invocation/af474be0-3860-49d9-8f99-20304956758e)
passed the extended replay in 84.7 seconds. All 16 controls and all 11
source comparisons passed, six for France and five for Italy. There are
ten distinct commitments because the same seven-country output profile
is checked in both bundles.

| Source measurement | Distinct values | Match |
| --- | ---: | --- |
| FR and IT wages and converted employee counts | 248 | Exact binary64 |
| French national P51C | 1 | Nearest euro |
| 20-country P1 and P51C used by France | 124 | Nearest euro |
| Italian domestic P1 and P51C | 124 | Nearest euro |
| Seven-country P1 used in both asset allocations | 62 | Nearest euro |

This links 559 distinct annual reference values to the publication under
the declared transformations. The allocation comparisons use some of the
same inputs and must not be added as independent source coverage. No
full CalibrateBeforeIT execution, reconstruction of the complete archive
or real-time vintage validation follows from these results.
