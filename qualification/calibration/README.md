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
Signed errors cannot cancel. Inject a perturbed allocation with unchanged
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
consumption total. The separate full archive protocol below adds checks for national stock totals.

## Bounded source replay

The same authors published [version 0.0.2 on 11 February 2026](https://zenodo.org/records/18610477).
The importer selects the [February ZIP](https://zenodo.org/api/records/18610477/files/data_eurostat_2026_02_11.zip/content)
in a record with three vintages. This check uses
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
This initial comparison covered only range bytes. The subsequent whole-file
check below also verified all three extracted tables byte for byte.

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
order. This bounded test covers the selected annual cells. The later full archive
experiment extends its coverage. No source-to-release comparison can
attribute the publication to an exact source commit.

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
same inputs and must not be added as independent source coverage. The
full archive reconstruction is an independent experiment below. Neither
experiment establishes real-time forecast performance.

## Full archive protocol

### Inputs and scope fixed before execution

Use the same February 11 archive, strict byte count 1,025,923,434 and
published MD5 `ac6467f8b00924a5a918257d98582a71`. Verify the SHA-256 pin
before opening the ZIP. The operator owns the immutable input. Work in a
fresh private directory, check the exact inventory and reject unsafe member
types, unexpected paths, duplicate names and excessive expansion. Read only
the 34 requested Parquet members, checking each CRC, size and digest.
Leave the 33 parallel TSV entries compressed. The ZIP itself is the
preserved raw snapshot. Do not mix derived tables with that snapshot.

The exact [CalibrateBeforeIT 0.1.0 source](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/tree/66a442a01763d4b1a860d85441df26e1270ff972)
contains AGPLv3 text. Use only its reviewed offline import functions in
the restricted research profile. No remote access, user scripts, package
installation, plotting, automatic data download or public service is
in scope. The native imports require BeforeIT, CSV, DataFrames, Dates,
Downloads, DuckDB and its binary, Interpolations, JLD2, QuackIO, StatsBase,
Tables and p7zip_jll. Upstream development scripts additionally import
Revise and Pkg and the project lists Plots. The offline package set includes the imports
used for calibration and leaves the development project inactive.

For France, Italy and EA19 reproduce the four FIGARO partition combination,
the annual and quarterly unemployment history merge and four business
demography and enterprise classification conversions. Use 1996–2024
history, the national FIGARO calendar and 62 industries. The pinned
snapshot lacks `irt_st_m.parquet`, required by the additional non-euro
monthly rate gap fill in the [later preprocessing script](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/02_preprocess_raw_eurostat_tables.jl).
The [importer](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/src/import_data.jl)
uses the EA quarterly IRT_M3 series for all three requested histories.
Validate the 116 quarterly keys and their finite values directly. Do
not invent the absent non-euro series.

Predeclare comparison to the released country bundles at 2019Q4, including
the original 11 reference digests, the 62 by 62 intermediate matrix, sector
compensation, initial stocks, industry employment and the original five
quarterly ledger controls. Keep the 1e-7 accounting tolerance. Re-estimate
parameters at 1:10,000 and 1:1,000. Run seed 1729 for four quarters.
Report separate reconstructed and publication paths and their deviations.
A mismatch must remain visible. Distinguish a valid new calibration from
replication of the previously published history. Do not publish raw records
or individual agents.

### Additional independent whole-archive controls

Using DuckDB 2.0.0, sum 2019 intermediate purchases over 50 origin
codes per supplier–user cell, ordered by user then supplier. Check
62 × 62 cells per country and four vectors of 62 entries for compensation,
product taxes, production taxes and operating surplus. Compare national
N11N and N111N totals to sums over the allocated industries. Use the same
nearest-euro convention as the annual monetary reference vectors.
For A01 agriculture, reconstruct the 2010–2023 holdings series by exact
rational piecewise linear interpolation and boundary extrapolation of
survey counts, rounded to the nearest integer with even ties and floored
at one. Require exact agreement with the published synthetic firm counts
for that sector. Tests cover extrapolation, rounding and insufficient
data. An accounting pass alone cannot establish that imputation matches.

### Complete acquisition and independent processing

On 31 December 2026 one bounded HTTPS transfer of the entire archive
succeeded. The byte count and published MD5 matched. SHA-256 was
`5adf593e9e9265e97e251d7afce132038181814c83c3a7d0e828d0e4ca0ba39b`.
The [reader](snapshot.py) accepted one directory, 33 TSV and 34 Parquet
members, totaling 3,757,596,935 uncompressed bytes. Only 585,810,414
Parquet bytes were materialized. Each stream passed CRC and the SHA-256
manifest [raw_checksums.tsv](raw_checksums.tsv) records its identity.
The three earlier bounded Parquet files matched those produced from the
whole ZIP byte for byte. No input tables or individual records are in
the repository. Eurostat and the publication authors bear no responsibility
for these transformations or interpretations.

Reproduce the additional independent comparisons with the same operator
environment. The archive is a separately approved read-only file and
the temporary directory needs 586 MB plus DuckDB workspace. The operator
path uses one thread, a 256 MB DuckDB memory limit and disables database
extension autoloading and installation.

```sh
uv run --no-project --python "$GALADRIL_PYTHON" python -m unittest test_archive test_source test_national
uv run --no-project --python "$GALADRIL_PYTHON" python national.py "$ARCHIVE" > "$WORK/national.tsv"
cmp national.tsv "$WORK/national.tsv"
```

The four FIGARO partitions cover 2010–2013, 2014–2017, 2018–2021 and
2022–2023. They contain 154,849,800 records in total. The 2019 slice
contained 192,200 nonmissing intermediate observations per destination,
50 distinct origins per sector pair. French and Italian national fixed
asset totals were 8,009,216.5 and 5,901,119.9 million euros, including
4,692,064.4 and 2,794,318.1 million euros of dwellings respectively.
The source contained 116 unique nonmissing EA IRT_M3 quarters from
1996Q1 through 2024Q4 inclusive.

The farm survey supplied France with 2010, 2013, 2016, 2020 and 2023
observations. The Italian 2023 observation was missing, leaving the first
four dates. Over 2010–2023 that gives nine interpolated French years,
seven interpolated Italian years and three extrapolated Italian years.
The source measures holdings. Replacing A01 firm counts with holdings is
a calibration choice. The survey cannot count distinct legal entities. Preserve
the original missingness and do not treat estimated years as observed.
The independent [national digest file](national.tsv) has SHA-256
`f398a1824260f7fd667434e5fb29f21482c12f61cc90cbd4cbb7d6e6bc8c68b9`.

Run `//qualification/calibration:test_archive` for header and admission
controls, `//qualification/calibration:replay` for the independent source
comparisons and `//qualification/calibration:raw` for native reconstruction.
The last target uses [the separate lock](../julia/calibrate.lock.json) and
isolated Julia runtime. It disables extension autoloading and installation
on the shared preprocessing connection. Upstream methods create additional
connections internally. The offline action boundary is essential. The
raw ZIP, runtime, native libraries and package closure are test inputs
only. A 900-second process limit covers Julia after input verification.

### Rejected agricultural hypothesis

The [initial extended comparison](https://app.buildbuddy.io/invocation/c87b1b39-582e-472f-bb77-f1c6b667a102)
failed in 86.1 seconds. All seven French financial and FIGARO comparisons
passed. The exact 14-year A01 firm vector **did not match** the linearly
interpolated farm survey. The initial test stopped before Italy. The
survey remains a separate strict manual hypothesis under
`//qualification/calibration:farm_survey`, with exactly the original
binary64 equality. A failure there must remain visible. The replay target
checks the other predeclared controls and reports both agricultural
comparisons. It cannot certify use of the survey.

A reason to test a different explanation emerged after the rejection.
In the pinned source [extract_years](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/src/utils.jl)
parses business years as Int64. The farm survey Parquet column is VARCHAR.
The [importer's lookup](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/src/import_calibration_data.jl#L337-L436)
compares those years without normalizing the key types. Thus a string such
as "2019" cannot match the integer 2019. The interpolation branch requires
at least two matched years. Both structural business sources lacked direct
A01 firm rows for these countries and years. The same importer includes a
fallback that divides agricultural employees by five, rounds to nearest
with even ties and floors at one.

The post hoc test `//qualification/calibration:farm_fallback` independently
requires that fallback in all 28 country-years and runs the same financial
checks. Both hypotheses are computed from the same publication, without
changing a cell. The observed survey dates and their interpolated values
describe the intended survey method. Agreement with a fallback by itself
cannot establish which
upstream source revision created the publication.

### Observed whole-archive comparisons

[BuildBuddy 53e2afba](https://app.buildbuddy.io/invocation/53e2afba-883a-4b60-adbb-ed75160ab78c)
passed the archive controls (cached), financial replay (68.6 seconds) and
employee fallback test (91.2 seconds). The additional 14 monetary vector
checks matched at the declared nearest-euro resolution. They cover
7,688 intermediate cells, 496 component cells and four national asset
totals. Both countries' full 14-year survey digests differed from the
published vector. Both employee fallback vectors matched **14 of 14**
years exactly, with maximum absolute error zero. These observations were
available in the same execution. The separate strict manual survey
target preserves the falsified hypothesis and is not included in the
three passing targets.

| Country | Years checked | A01 employees ÷ 5 in 2019 | Survey interpolation in 2019 | Survey / employee estimate |
| --- | ---: | ---: | ---: | ---: |
| FR | 14 | 62,580 | 817,242 | 13.06 |
| IT | 14 | 79,440 | 2,268,650 | 28.56 |

Only the employee series matches the publication. The ratios compare
two different measurement concepts and cannot identify the correct number
of firms. A holding can rely on family labor. The employee proxy
assumes five paid employees. Neither proxy measures a firm register.
The survey mismatch is an important limitation for the size distribution
and concentration of the agriculture sector. The precision of an aggregate
accounting identity cannot resolve it. The native profile retains the original observations,
lookup keys and fallback rules.

### Protocol for the independent industry count audit

The A01 finding motivates a post hoc, separate test of all 1,736 national
industry-year counts. Use the same February archive and retain the original
financial replay and strict survey rejection. Rebuild the 62-industry panel
for France and Italy over 2010–2023. Take direct structural business counts
where available, otherwise aggregate nonoverlapping detailed codes to
NACE64. Use business demography with total legal forms for K64–K66,
P, Q86, Q87_Q88, R90-R92, R93 and S94–S96. The two older sources cover
2010–2020 and the newer sources cover 2021–2023 in the selected window.
Follow the actual employee-based A01 branch under test.

Retain directly observed or aggregated values. Where at least four annual
observations are available, interpolate internal gaps and extrapolate
outside that interval using the nearest two observations, rounding nearest
with even ties and flooring at one. Where fewer observations exist, retain
observed entries and fill only missing years with the importer's sector
employee proxy. Compare all 28 country-year vectors of 62 counts to the
publication exactly. Do not repair mismatches by changing inputs. Preserve
each location and method in a derived mask, without the underlying count.
A match establishes consistency with this algorithm. The assumptions and
actual enterprise populations still require independent evidence.

### Reproducing the source-method masks

With a new empty directory `$DERIVED` and the operator environment above,
write the method mask and vector hashes to that directory.

```sh
uv run --no-project --python "$GALADRIL_PYTHON" python -m unittest test_business
uv run --no-project --python "$GALADRIL_PYTHON" python business.py "$ARCHIVE" "$DERIVED"
cmp business_mask.tsv "$DERIVED/business_mask.tsv"
cmp business.tsv "$DERIVED/business.tsv"
```

Two operator runs reproduced both files byte for byte. Run
`//qualification/calibration:business` to compare each annual vector
against the separate published JLD2 bundle. This is separate from the
native importer. The [method file](business_mask.tsv) lists country,
NACE64 code and a 14-character series ordered 2010 through 2023.
O indicates an available count after classification, including
aggregates of finer codes. I indicates interpolation inside the
observed interval and E extrapolation outside it. F marks use of the
employee-count proxy. The ratio is five for A01 and A02, three for A03,
50 for K64, 20 for K65, 15 for K66 and ten elsewhere. SAL_DC is measured
in thousands and converted to persons first. Three or fewer observed
annual counts trigger the employee fallback only at missing dates.

| Country | Source O | Interpolated I | Extrapolated E | Employee proxy F | Total | Proxy cells in 2019 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FR | 793 | 4 | 4 | 67 | 868 | 5 |
| IT | 784 | 3 | 0 | 81 | 868 | 6 |

Of 1,736 business cells, 159 (9.16%) depend on a replacement in this
reconstruction. Most are employee proxies. In 2019 both countries use
proxies for A01, A02, A03, K64 and O. Italy additionally uses one for
S94. Cross-industry differences in model density can therefore reflect
the assumed employee-to-firm ratios. O records coverage at the target
classification and cannot prove completeness of every finer activity.
The [annual vector digests](business.tsv) bind 62 ordered binary64
counts per row. They do not authenticate the provenance of each
individual observation.

[BuildBuddy 2576349b](https://app.buildbuddy.io/invocation/2576349b-3cc1-41aa-85a7-b66889c8fb8c)
passed the independent business comparison in 94.7 seconds. All 28
country-year vectors matched exactly, covering all 1,736 sector counts.
This strengthens evidence for the employee fallback. The original survey
hypothesis remains rejected. The method mask is reconstructed from the
source tables. The publication does not include that mask.

### Native reconstruction and runtime limit

The [unprojected run](https://app.buildbuddy.io/invocation/3bc582e5-f5db-4f85-902a-9b5388766d51)
reached the 900-second Julia subprocess limit and failed in 909.5 seconds.
It completed the four-part FIGARO combination, merged unemployment
histories and reported three classification outputs. The two demography
outputs had 3,288,480 and 1,365,984 rows. Historical structural business
statistics yielded 1,276,704 rows. No completion record appeared for
`sbs_ovw_act` or either country. No national result was accepted from
this attempt. The original `//qualification/calibration:raw` profile
retains all input rows. The runner now flushes progress at each stage.

The additional `//qualification/calibration:raw_projected` profile uses
the same time limit, the entire verified archive, all FIGARO rows, all
national and area histories, the same native source revision and unchanged
accounting gates. It limits work in the four precursor business files
only. The [upstream importer](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/src/import_calibration_data.jl#L281-L338)
selects national firm observations by geography, indicator, legal form
for demography and year. The [classification converter](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/src/r2_to_nace64_conversion.jl)
also uses global code membership and independent dimension sets.

The [projection](projection.jl) retains all years and all activity codes
for both French and Italian selected indicators, including null values
and duplicates. It additionally keeps the first physical record witnessing
each distinct geography, year, NACE code, indicator and legal form. The
selection is a union of original row positions. It creates no synthetic
records. Before classification, require empty multiset differences in
both directions for selected rows and exact equality for every distinct
dimension domain. Thus the original year ordering, direct-code membership
and Cartesian grids remain available. No other country's values contribute
to these two national firm series. All source tables used to compute
multinational capital profiles are outside this projection.

The independent DuckDB 2.0.0 check on the whole archive gave the following
counts. Both multiset comparisons and all dimension checks passed.

| File | Indicator | Original | Required FR/IT | Including witnesses |
| --- | --- | ---: | ---: | ---: |
| bd_9ac_l_form_r2 | V11910, TOTAL | 7,305,495 | 6,545 | 6,815 |
| bd_l_form | ENT_NR, TOTAL | 2,838,321 | 2,376 | 2,569 |
| sbs_na_sca_r2 | V11110 | 1,897,552 | 3,008 | 3,201 |
| sbs_ovw_act | ENT_NR | 5,179,116 | 7,240 | 8,245 |

The four-file projection supports the stated FR/IT workload only.
Retaining dimension witnesses does not preserve unrelated country values.
Do not reuse the intermediate tables for another geography, a different
indicator, a changed source revision or a broader enterprise study.

### Projected native results

[BuildBuddy e40c20d0](https://app.buildbuddy.io/invocation/e40c20d0-202a-4b85-88da-80d7763127f9)
passed both the archive tests and the projected reconstruction. The latter
took 169.2 seconds. It completed all four conversions, including 428,544
rows for `sbs_ovw_act`, and rebuilt both countries from the pinned archive.

For each country, all 868 annual employment cells and 868 firm counts
for 2010–2023 matched the release exactly, as did the 116 quarterly real
GDP observations for 1996–2024. The 11 reference digests passed. The
2019 intermediate matrices, compensation, taxes, operating surplus, trade,
wages, employees and dwellings matched exactly. The largest absolute
differences for capital consumption were 1.46e-11 in France and 7.28e-12
in Italy. For fixed assets they were 8.73e-11 and 1.16e-10 respectively.
No reported input exceeded `1e-8 + 1e-12 * abs(reference)`. These counts
are diagnostics on selected fields. They leave other fields and fitted
parameters untested for equality.

Two upstream diagnostics matter for interpretation.

* Both countries lack annual `nasa_10_f_bs.parquet`. The
  [importer](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/src/import_calibration_data.jl#L88-L113)
  warned and omitted the consolidated to unconsolidated F4 loan ratio.
  [BeforeIT](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/utils/calibration.jl#L198-L200)
  consequently retains quarterly unconsolidated corporate loans from
  `nasq_10_f_bs`, including intra-sector lending. The size of the
  consolidation adjustment remains unknown.
* The [firm warning](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/src/import_calibration_data.jl#L402-L409)
  reports N80-N82 for both countries and R93 for Italy. It looks up
  compact matrix positions as original classification IDs. After omitting
  L68A, positions 54 and 60 correspond to O and S94, whose original IDs
  are 55 and 61. The independent proxy mask above uses the matrix order.

Both runs in each pair used the same Julia environment, seed 1729 and
2019Q4 origin. The table gives real GDP four simulated quarters later
in model units. Release means a fresh run using the published input
bundle. The deviation is 100 × (rebuilt / release − 1).

| Country | Scale | Firms in each | Rebuilt | Release | Deviation |
| --- | ---: | ---: | ---: | ---: | ---: |
| FR | 1:10,000 | 470 | 609,886.25 | 608,320.44 | +0.257% |
| FR | 1:1,000 | 4,569 | 613,965.07 | 616,975.25 | −0.488% |
| IT | 1:10,000 | 467 | 455,214.20 | 453,848.07 | +0.301% |
| IT | 1:1,000 | 4,537 | 447,200.48 | 451,028.27 | −0.849% |

At initialization the largest relative GDP difference was 3.34e-16 or
less. Across all rebuilt paths the largest absolute accounting residual
was 2.79e-8 or less, below the original 1e-7 limit. **The simulated paths
diverged.** The largest absolute GDP deviation was 1.445% in Italy at
1:1,000 in the second quarter. Even the fresh release runs at 1:1,000
differ from the separate [standard profile](../abm/README.md) paths.
Use within-run comparisons. The experiment cannot isolate the effects
of missing consolidation data, numerical differences, runtime settings
or discrete agent matching. It establishes accounting consistency for
this workload and leaves trajectory replication unresolved.
