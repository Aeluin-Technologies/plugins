# BIS-MS static input audit

## Protocol before evaluation

Read only the exact pinned US 2019 BEA use table and BIS mapping. Reject
digest drift before parsing. Check 71 detailed industry columns against
the published total intermediate, value added and output rows. Record the
largest absolute differences. Use an upper rounding bound of 37 million
USD for 73 intermediate components, 2 million for three primary components
and 1.5 million for the sum of two totals, allowing half a printed unit
for each component and total. No balancing adjustment.

Apply the BEA aggregation of the BIS code to 20 industries. Verify row and
column order, exact preservation of included flows, the first sector labor
share by direct two-industry calculation and closure within 1e-12 of every
intermediate supplier column, labor plus capital shares, value-added plus
intermediate shares and the three final use weight vectors and aggregate
shares. Report the effect of the source's positive offsets. Reject missing
or negative normalized input weights and nonpositive denominators.

## Supplemental CES test protocol

Use the coefficient 0.4 for intermediate substitution and 0.9 for
investment and government demand in the upstream model-2 specification.
Hold quantities and all but manufacturing prices fixed. Raise that
supplier price from one to 1.01, measuring only conditional unit costs.
Check exact expenditure recovery for every bundle to 1e-12 and verify
Shephard's lemma against central finite differences (step 1e-5, tolerance
1e-8). Require unit cost at equal prices to equal their common level.
This is a numerical perturbation for block verification, with no
market-clearing or causal interpretation.

## Replication inputs and rights

Burgert, Cornelli, Erik, Mojon, Rees and Rottner, [The BIS Multisector
Model](https://www.bis.org/publ/work1297.htm). Pin the authors'
[repository](https://github.com/bis-med-it/BIS_Multisector_Model/tree/0d27d79149f9c1fc1e2fc5d8a3d24088cd2f8935)
at `0d27d79149f9c1fc1e2fc5d8a3d24088cd2f8935`. The two inputs below
are in its `input/data/` directory.

| Workbook | Bytes | SHA-256 |
| --- | ---: | --- |
| [US_Input_Output_Detail_2019.xlsx](https://github.com/bis-med-it/BIS_Multisector_Model/blob/0d27d79149f9c1fc1e2fc5d8a3d24088cd2f8935/input/data/US_Input_Output_Detail_2019.xlsx) | 55985 | `47f5645561343a9048644a60aa930111a1dac4dba5557848deb9df24823b3d2a` |
| [IO_mapping.xlsx](https://github.com/bis-med-it/BIS_Multisector_Model/blob/0d27d79149f9c1fc1e2fc5d8a3d24088cd2f8935/input/data/IO_mapping.xlsx) | 91673 | `757b6a0dc89b7c0925024d35ad0af6c4646360c1fd6d05a4d3fd7490c0960bf6` |

The [README](https://github.com/bis-med-it/BIS_Multisector_Model/blob/0d27d79149f9c1fc1e2fc5d8a3d24088cd2f8935/README.md)
credits the US Bureau of Economic Analysis, *The Use of Commodities by
Industries*, accessed 27 September 2023. The repository has an Apache
2.0 [license](https://github.com/bis-med-it/BIS_Multisector_Model/blob/0d27d79149f9c1fc1e2fc5d8a3d24088cd2f8935/LICENSE).
It explicitly excludes third-party data from that grant. This directory
contains independent Python checks and aggregate findings only. It
provides no clearance for reusing the underlying workbooks elsewhere.

## Offline execution

From this directory, with authorized local workbook paths, use the
repository Python 3.13 environment. No extra libraries are required.

```sh
uv run --offline --no-project --python 3.13 test_replication.py
uv run --offline --no-project --python 3.13 replication.py US_Input_Output_Detail_2019.xlsx IO_mapping.xlsx
```

The script verifies both workbooks before accessing any ZIP entry.
It reads only bounded shared strings and selected sheet XML and never
evaluates formulas, macros or MATLAB. Reviewed source files at the pin:

* `input/progs/f_main_prepare_data.m` and `f_setup_bea.m` define the
  source range, classifications, positive offsets and final demand.
  We verify code order independently, allowing MATLAB's leading x on
  codes beginning with digits. Dashes count as zero. Scrap and
  noncomparable goods enter only the detailed reconciliation. The BIS
  mapping assigns changes in inventories to consumption. Its use of
  three domestic spending categories omits net exports.
* `utility/input_output_weights.m` normalizes intermediate inputs by
  purchasing industry. The labor denominator is compensation plus
  gross operating surplus, excluding taxes. The value-added denominator
  also includes the adjusted intermediate inputs.
* `utility/model_2_parameters.m` and `utility/calc_ss.m` specify the
  substitution elasticities and dual CES prices. With supplier weights
  w, prices p and elasticity s, unit cost is
  `P = (Σ w p^(1−s))^(1/(1−s))`. The conditional quantity of each
  supplier per bundle is `w (p/P)^(−s)`. The verification includes the
  consumption price index alongside investment, government and the
  twenty intermediate bundles.

## Results and limitations

The 71 industry reconciliation gave maximum absolute differences of
5, 1 and 1 million USD for intermediates, value added and output
respectively. These pass the stated rounding bounds. They are retained.
The BIS conventions add USD 400 million to aggregate intermediate flows
and USD 6 billion to the three final uses together. After these offsets:

| Quantity | Result |
| --- | ---: |
| Intermediate flows (million USD) | 16,142,745 |
| Consumption (million USD) | 14,446,125 |
| Investment (million USD) | 3,879,437 |
| Government demand (million USD) | 3,741,623 |
| Consumption / investment / government shares | 65.4643% / 17.5801% / 16.9556% |
| Agriculture labor share within factors | 33.6895% |
| Manufacturing value-added weight | 37.1615% |

All 64 weight vectors summed to one at reported precision. The
manufacturing price perturbation raised the manufacturing intermediate
unit cost by 0.531823%. Across 23 bundles and 460 supplier derivatives,
the maximum expenditure discrepancy was 2.22e−16 and the maximum
derivative error was 8.46e−11. These are checks on a conditional static
block. The adjusted spending sum is not official GDP.

The upstream `bis_multisector_model.log` records Dynare 5.5 with
18 sectors and 1,589 equations, a different dimension from this
20-sector BEA calibration. No matched native 20-sector equilibrium or
IRF was compared. Running the upstream workflow would require MATLAB,
Optimization Toolbox and Dynare 5.5. The separate ICIO exercise below
uses the French and euro area columns of the 2019 table.

## Supplemental ICIO 2025 edition protocol

Use the 2019 input-output snapshot in the same pinned BIS tree. Verify the
92,574,553-byte raw CSV and both previously pinned workbooks. Use the
BIS 20-member euro area list, including Croatia. Report France and this
fixed-area aggregate separately. Predefine these checks before comparing
quantities:

* Resolve each of the 50 sectors and six final uses for every destination,
  preserving suffixes containing underscores. Check the complete table
  dimensions and reject duplicate or unmapped production sectors.
* For all 1,000 destination-industry columns compare intermediate
  purchases across all 4,250 suppliers plus taxes less subsidies and
  value added against reported output. At four decimal places allow
  half a last digit per supplier and per printed aggregate, i.e. 0.21265
  table units. Never balance away a discrepancy.
* Aggregate to the 18 BIS sectors. Reconcile all intermediate flows
  before offsets, split by domestic versus external suppliers. For
  France, further distinguish the other 19 euro area members. Sum
  direct industry columns separately from the grouped uses and require
  exact agreement at source precision. Reconcile spending categories
  excluding inventory changes and direct purchases abroad.
* Apply the BIS offsets once per grouped cell, after country aggregation.
  Require normalized weights and imputed factor shares to close within
  1e-12. Apply the same CES checks as for the US. Report classification
  choices and any failed conditions separately.

## ICIO provenance and method

[OECD Inter-Country Input-Output Tables](https://www.oecd.org/en/data/datasets/inter-country-input-output-tables.html),
2025 edition, 2019 observations, as included in the
[BIS snapshot](https://github.com/bis-med-it/BIS_Multisector_Model/blob/0d27d79149f9c1fc1e2fc5d8a3d24088cd2f8935/input/data/ICIO2025edition_2019.csv).
Git blob `85a1fac1dda80661f42a75e37975d2b6dd5b6114`, SHA-256
`bde8e38f8f6308e609d1cc495657d4d9eb32d2b3556ee626980049bbddf51fbe`.
The CSV is outside this repository. OECD data terms apply independently
of the BIS code license. Use the same previously verified workbooks.
The offline script verifies the digest before streaming the 4,254 rows
and uses integral ten-thousandths for exact summation.

```sh
uv run --offline --no-project --python 3.13 test_icio.py
uv run --offline --no-project --python 3.13 icio.py ICIO2025edition_2019.csv US_Input_Output_Detail_2019.xlsx IO_mapping.xlsx
```

[The authors' ICIO preparation](https://github.com/bis-med-it/BIS_Multisector_Model/blob/0d27d79149f9c1fc1e2fc5d8a3d24088cd2f8935/input/progs/f_setup_oecd2025e.m)
pools suppliers across all origins. We retain origin sums as an additional
audit. The area uses the authors' fixed set including Croatia, irrespective
of historical membership. It includes France, so the two results cannot
be added. China and Mexico are split into their source economy blocks.
Production and consumption use the workbook's OECD2025E concordances.
Final consumption here includes households and NPISH. Investment uses
gross fixed capital formation and public demand uses government final
consumption. Changes in inventories and direct purchases abroad stay
outside these three baskets. After aggregation add one table unit per
intermediate cell and 100 per final-demand sector and category, totaling
324 and 5,400 respectively per calibration.

[The upstream factor allocation](https://github.com/bis-med-it/BIS_Multisector_Model/blob/0d27d79149f9c1fc1e2fc5d8a3d24088cd2f8935/input/progs/f_factor_shares.m)
uses US ratios. Pool US wholesale and retail compensation and operating
surplus before taking their ratio, aligning the MATLAB identifier with
the workbook label "Wholesale and retail". Management has no separate
OECD destination. The resulting factor composition is an imputation.
Reported gross output and value added below come from the original OECD
accounting rows. They differ in definition from domestic expenditure
plus intermediate sales in the simplified BIS model.

## ICIO evidence

The maximum absolute discrepancy among 1,000 detailed output columns was
0.0137 source units. Independent decimal sums on the 50 French production
columns, including the 19 manufacturing columns identified by their
`FRA_C` prefix, matched the grouped totals exactly. All normalized
vectors closed within tolerance.

| 2019 measure | France | Fixed EA20 |
| --- | ---: | ---: |
| Gross output (table units) | 4,883,986.1395 | 25,077,779.2539 |
| Value added (table units) | 2,428,441.3503 | 12,080,566.7896 |
| Intermediate purchases before offsets | 2,360,677.4471 | 12,574,240.9145 |
| Share sourced outside EA20 | 10.7281% | 14.0662% |
| Manufacturing value-added weight | 29.5288% | 31.1758% |
| Imputed labor share of value added | 56.8631% | 56.5403% |
| Adjusted consumption / investment / public shares | 51.6531% / 23.4860% / 24.8609% | 53.1177% / 23.6479% / 23.2344% |
| Manufacturing input cost change for +1% manufacturing supplier prices | +0.4509% | +0.4836% |

Of France's intermediate purchases, 80.9485% came from France and
8.3234% from the other 19 area members. These are direct flows before
the offsets. They do not measure indirect foreign value added or net
trade. The largest CES expenditure discrepancy was 2.22e−16 and the
largest finite-difference discrepancy was 1.12e−10 across the two
calibrations. This checks a static block only. There is no matched native
solver result, estimated shock transmission or dynamic policy validation.
