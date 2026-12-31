# ECB structural model output checks

**Partial numerical reproduction.** The offline exercise checks a NAWM II
policy shock, aggregations of official impulse responses and EAGLE's
common monetary rule conditional on regional paths. Neither full model has
been solved here. No external model code was executed. Original decisions
are in [the protocol](PROTOCOL.md), SHA-256
`a0fdbfbae52d3029085130c79ef96df82b5853c60d17b68b212c6ffb48392c71`.
[Additional diagnostics](EXTENSION.md) were specified after the initial
benchmark. [Full numerical errors](results.txt) retain negative results.

## NAWM II

Source: Coenen, Karadi, Schmidt and Warne, [ECB Working Paper 2200](https://www.ecb.europa.eu/pub/pdf/scpwps/ecb.wp2200.en.pdf),
sections 2.2.6 and 5.1, Table 9, Figures 14–16. This is the original
2018 financial-sector specification. The 2025
[version 1.5 note](https://www.ecb.europa.eu/pub/pdf/scpwps/ecb.wp2200-annex3-nawm-II-version1_5~4e550d850b.en.pdf)
adds pandemic treatment, changes the policy rule and re-estimates the
model. Mixing its parameters with the 2018 figures would invalidate the
comparison.

The exercise solves the second-order purchase-stock process independently.
It normalizes a one-time innovation to the stated 11% of GDP peak. All
four simulated stock paths peak in quarter 8. The largest discrepancy
against 40 plotted quarters is 0.000824 percentage points. At market
values, 20% domestic bonds plus 80% investment loans reconcile with
reserves to 1.8e-15 pp under zero foreign purchases. This verifies the
scenario split only. It does not solve wholesale bank balance-sheet
constraints, net worth, lending rates, the exchange rate or private demand.
The pegged nominal-rate response stays within 0.000001 pp of zero for
eight quarters and departs by 0.02884 pp in quarter 9.

The following numbers are maximum discrepancies in percentage points
between annual calculations on chart paths and the paper's three-year
summaries. The tolerance is 0.01 pp per cell.

| Scenario | GDP | Deflator via annual mean prices | Passed primary cells | Deflator via mean annualized rates |
| --- | ---: | ---: | ---: | ---: |
| Standard response | 0.00478 | 0.01148 | 5/6 | 0.00341 |
| Eight-quarter peg | 0.00437 | 0.07818 | 4/6 | 0.00461 |
| Riskier investment bonds | 0.00338 | 0.01039 | 5/6 | 0.00305 |
| Standard UIP exchange-rate condition | 0.00474 | 0.00637 | 6/6 | 0.00447 |

GDP passed all twelve comparisons. The primary inflation convention
passed eight of twelve. Taking the mean of four annualized rates instead
passes all twelve, consistent with the paper's description of average
annual effects. The two calculations answer different questions when
inflation varies within a year. No alternative replaces the primary result.

## EAGLE

Source: Gomes, Jacquinot and Pisani, [ECB Working Paper 1195](https://www.ecb.europa.eu/pub/pdf/scpwps/ecbwp1195.pdf),
equations 71–74, Tables 2 and 7, section 4.1 and Figures 1a–b. This
four-region economy distinguishes two euro-area regions sharing the
monetary instrument from the US and rest of world. It separates household
types, tradables, nontradables, imports, price and wage adjustment,
country-specific fiscal instruments and an area-wide monetary authority.
The Home region is not relabelled France.

The plotted Home interest-rate change on impact is −1.037 pp. The two
regions' common nominal rates differ by at most 0.00016 pp. Home GDP
peaks at 0.710% at plotted quarter 5 and CPI inflation at 0.383 pp at
quarter 4. All four checks satisfy their bounds on plotted positions.
Position 1 is the baseline and position 2 is the first nonzero response.
Elapsed times from that response are three and two quarters. Hence the
quoted timing should not be read as a verified elapsed duration.

Using the rounded 7:16 GDP shares as proxies for regional size, the code
applies a first-order form of the common monetary rule with 0.87 inertia,
a 1.70 inflation coefficient inside the smoothing term and 0.10 on
quarterly output growth outside it. Exact firm and population masses are
not identified by rounded GDP shares. Using ordinary GDP percentage
deviation differences also approximates the growth ratio. For 38
post-impact points the test either conditions on the previous observed
policy rate or propagates from impact using only generated lagged rates.

| Interpretation of plotted CPI | One-step max error, pp | Recursive max error, pp |
| --- | ---: | ---: |
| Direct annual gap, primary | 0.04662 | 0.07497 |
| Trailing four annualized quarterly rates, secondary | 0.00548 | 0.01022 |

Both primary checks exceed 0.03 pp. The alternative passes. The caption
uses annualized inflation while the rule requires a four-quarter price
ratio. The result supports that interpretation but does not establish
the exact internal data definition. Neither calculation generates the
regional CPI or GDP responses endogenously.

## Executable materials and rights

The ECB [NAWM author catalogue](https://www.ecb.europa.eu/pub/research/authors/profiles/guenter-coenen.en.html)
links the paper and version notes. WP 2200 identifies MATLAB/YADA for
estimation and solution. The available older [WP 944 annex ZIP](https://www.ecb.europa.eu/pub/pdf/annex/ecbwp944-annexes.zip),
SHA-256 `2ee297e6fdcea1cd63fec574046783be5e9ce1cfeea995db3ca8654413632c7c`,
was inspected statically. Its 450 entries include YADA 1.60, AIM routines,
an An–Schorfheide example and GPL v3 text. That 2009 package does not
supply the NAWM II financial-sector model, its complete posterior-mode
input files or the experiment scripts. The presence of GPL text alone
does not clear third-party routines, MATLAB, datasets or model products.

The ECB [EAGLE page](https://www.ecb.europa.eu/pub/economic-research/macroeconomic-models/html/researcher_eagle.en.html)
and [author catalogue](https://www.ecb.europa.eu/pub/research/authors/profiles/pascal-jacquinot.en.html)
point to the paper. It reports perfect-foresight TROLL or Dynare
implementations. The inspected sources did not expose a matching
executable deck, precise unrounded calibration, simulation inputs and
terminal conditions or a machine-readable reference series. No claim is
made about unpublished files or other versions. Without these materials
the policy checks cannot qualify a complete institutional replication.

Both paper notices reserve reproduction and republication rights and
require explicit authorization for reprinting. The repository contains
our calculations, identifiers and checks, with no papers, figure files,
tabulated originals, model code from third parties or raw paths. Keep
the source documents and derived extracts private outside the checkout.
Software, model, data and publication rights require separate review
before any redistribution.

## Reproduction

Save WP 1195 as `eagle.pdf` and WP 2200 as `ecb.wp2200.pdf` in a private
directory named by ECB_DIR. UTC captures on 2026-12-31 completed at
00:42:19 and 00:41:59 respectively. [SHA-256 pins](sources.sha256)
cover both PDFs and all derived figure and table inputs. Only the two
original papers are needed. Preparation used existing Poppler 26.11.0
utilities on macOS. These are preparation tools, with no Python runtime
dependency. The recorded SVG files were reproduced byte-for-byte twice
locally despite fontconfig warnings. Different fonts, platforms or
Poppler builds may change output bytes. The offline checks reject drift.
Do not replace a pin without separately verifying geometry and source.

From the plugins repository with the two source PDFs already verified,
run the following commands.

```sh
(
  cd "$ECB_DIR" || exit 1
  for n in 52 53
  do
    pdftocairo -f "$n" -l "$n" -svg eagle.pdf "e$n.svg"
  done
  for n in 112 113 114
  do
    pdftocairo -f "$n" -l "$n" -svg ecb.wp2200.pdf "n$n.svg"
  done
  pdftotext -layout -f 95 -l 95 ecb.wp2200.pdf table.txt
)
uv run --no-project --python 3.13 python -m unittest qualification.ecb_structural.test_policy
uv run --no-project --python 3.13 python -m qualification.ecb_structural.policy "$ECB_DIR"
```

SVG coordinates are read as plain text with no XML evaluation. The
decoder uses figure-specific stroke order and tick coordinates. NAWM II
ordinates include the PDF affine transform, while EAGLE axes share a
local scale within each page. The quarterly grid is reconstructed by
linear interpolation only between adjacent vector vertices where the
renderer omits collinear points. These are approximate plotted values,
with no presumption of solver-level precision.
