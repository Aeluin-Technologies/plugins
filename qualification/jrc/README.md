# JRC policy references

## Protocol before numerical verification

* Use the English GM3-EMU paper for France, figures 4 and 5, with
  the first and fourth plotted quarters distinguished. Read the nine
  French series in each figure from the underlying PDF coordinate data.
  Confirm the France legend, all 40 dates per panel, the x grid within
  0.01 plotting unit, and axis bounds. Require positive GDP impact below
  1% and negative consumption and investment responses for the fiscal
  experiment. For the easing require positive GDP, consumption, investment
  and hours and a fall in the real rate and trade balance on impact.
  This is numerical recovery of published reference paths, without
  solving the model or interpreting a chart as parameter estimates.
* Independently calculate QUEST III monetary, fiscal and balanced-growth
  steady-state quantities from the Euro Area distribution. Compare with
  the archived Dynare log at half a unit of the last printed decimal
  or 1e-12, whichever is larger. Check the Taylor fixed point, Fisher
  equation and log debt target separately. Neither external code nor
  native serialized estimation data may be executed or loaded.
* Reject wrong digests and truncated required ranges before decoding.
  Retain negative findings. No author programs, raw observations,
  graphics or full reference paths are redistributed.

Two supplemental diagnostics are separate from steady-state matching.
Count published QUEST generalized eigenvalues with modulus above one,
including infinite eigenvalues, and compare the count with the reported
number of forward variables. Recompute finite moduli from rounded real and
imaginary parts with 0.001 relative tolerance. Check the GM common policy
rule at target and a 1 pp annualized innovation holding aggregates fixed.

## Exactly which editions

* [JRC GM portal](https://joint-research-centre.ec.europa.eu/scientific-activities/macroeconomic-monitoring-fiscal-surveillance-forecasting-and-nowcasting/global-multi-country-model_en)
  describes an individual member state, remainder of the euro area
  and world configuration. The linked [Cardani et al. COVID replication](https://ec.europa.eu/assets/jrc/macroeconomics/Replic_EER.zip)
  has HTTP Content-Length 2,688,989,116. Its bounded prefix contains
  `Replic_EER/Estimation/COVIDest/gemc.mod`. The expanded Dynare source
  has EA, US and RoW suffixes and no FR suffix. This edition cannot
  stand in for GM3-EMU France. Neither the central directory nor the
  full archive was retrieved. Other editions elsewhere are possible.
* For France use Albonico et al., *The Global Multi-country Model (GM):
  An Estimated DSGE Model for the Euro Area Countries*, European Union
  2017, [JRC109218](https://publications.jrc.ec.europa.eu/repository/handle/JRC109218),
  [DOI](https://doi.org/10.2760/901714). A temporary-unavailability page
  prevented retrieval through the JRC record. The [EconStor PDF](https://www.econstor.eu/bitstream/10419/202288/1/jrc-wpef201710.pdf)
  includes a cover page, which matters for reproducing the exact offsets.
  This was the numeric source for figures 4 and 5. No matching reviewed
  estimation project or posterior draws were established for France.
* [JRC QUEST portal](https://joint-research-centre.ec.europa.eu/scientific-activities/macroeconomic-monitoring-fiscal-surveillance-forecasting-and-nowcasting/quest-iii-macroeconomic-model_en)
  links the [QUEST III euro-area distribution](https://joint-research-centre.ec.europa.eu/document/download/5e70d8be-9957-460b-a112-952fa460bcfa_en?filename=quest1_distrib.zip).
  The model header credits Ratto, Roeger and in 't Veld. Its
  `quest1.mod`, `quest1_SteadyState.m` and `quest1.log` are accessible
  before the first 72,101 bytes end. The steady-state procedure evaluates
  dynamically assembled parameter assignments in MATLAB. The estimation
  path also loads modes, means, previous results and draws. None of that
  code was run. HTTP transfers repeatedly stopped during the later
  `quest1_results.mat` entry. Three independent prefix reads matched.
  No complete archive digest or full posterior replication is claimed.
  The [separate US/RoW download](https://joint-research-centre.ec.europa.eu/document/download/f78b9b5c-5026-40f9-8b82-2bc9de66b8f1_en?filename=2010_10_07_us_row_ihccc0_stationarize_distrib.zip)
  contains `quest3hlmr.dyn`, an independent steady-state procedure,
  priors and mode data. It was excluded from euro-area replication.

## Offline recipe

Use the repository Python 3.13 environment. The script uses only the
standard library. Supply authorized local copies in the indicated order.
For the two ZIP files only the bounded initial segments are required.
If a server ignores range requests, enforce the byte cap at the reader.
No archive extraction to disk, MATLAB, external compiler or network
access occurs during replay.

```sh
uv run --no-project --python 3.13 --offline test_replication.py
uv run --no-project --python 3.13 --offline replication.py Replic_EER.zip quest1_distrib.zip jrc-wpef201710.pdf
```

| Input | Bytes hashed from offset zero | SHA-256 |
| --- | ---: | --- |
| Replic_EER.zip | 1854899 | `50f4c45290f184b7175925bded460f3882e16b2cd8d6de2d7035327f115e04ec` |
| quest1_distrib.zip | 72101 | `5f60ba54b7789e29f0332c136c594ada2e438ac9c5cdb0f4b6172756376fc16b` |
| GM3-EMU PDF | 2862328 (complete) | `20153f672f9c3c5358b2bf74a8179ce67290ad3843aa7e727231d134beda7a02` |

## Numerical findings

**QUEST.** The quarterly discount factor .996 implies a real rate
of 0.0040160643. Adding target inflation .005 gives a nominal rate
of 0.0090160643. In the zero-gap steady state these satisfy equations
21 and 25. Debt is 2.4 quarterly GDP units. The log debt ratio is
0.8754687374. Real growth is .003 and population growth .00113377677398.
The production identity with labor share .52 and public capital exponent
.10 implies TFP growth .0024230769 with no relative investment trend.
Across all 13 quantities the largest absolute discrepancy was
2.63e−7 (rounded log debt). We also cap absolute rounding allowances
at 5e−7 for coarsely printed numbers. Of the 68 displayed roots,
55 are stable, nine finite roots exceed one and four are infinite.
This agrees with 13 forward variables. The archived rank decision has
not been independently established from the original Jacobian.

**France.** The PDF streams beginning at offsets 535488 and 546272
contain the paths. The FR legend identifies the second color. For each
of nine panels we invert the 630-unit vertical coordinate span using its
own axis limits. All 720 points had the expected time grid. Values below
are approximate readings of the published vector graphics. The horizontal
axis begins at zero and the first plotted value is at one.

| Experiment | Quarter | GDP % | Consumption % | Investment % | Hours % | Trade balance / GDP pp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Public purchases | 1 | 0.582 | −0.161 | −0.360 | 0.304 | −0.289 |
| Public purchases | 4 | 0.314 | −0.545 | −0.645 | 0.294 | −0.261 |
| EA monetary easing | 1 | 0.273 | 0.099 | 0.744 | 0.140 | −0.020 |
| EA monetary easing | 4 | 0.169 | 0.205 | 0.522 | 0.113 | −0.068 |

Section 4.3 describes temporary expansionary shocks of 1% and a 1 pp
annualized policy easing. The checks passed. The fiscal real-rate series
starts below zero (−0.053 in plot units) before turning positive by the
fourth quarter, so the narrative rise in interest rates should not be
imposed as an impact sign. No new fiscal multiplier is estimated.

The independently implemented `area_rate` follows equation 15 and
Table 1. It compares current and prior four-quarter sums of VAT-adjusted
consumer prices and the prior four-quarter output sum with corresponding
potential output. Holding both aggregate gaps fixed at zero, reducing the
quarterly innovation by .0025 lowers the quarterly rate from .005 to
.0025. This conditional rule check cannot reproduce a general equilibrium
response. A complete run needs the France/REA/world system, the data
vintage, posterior and shock conventions and the matching solver.

## Rights and scope

The paper credits © European Union 2017 and states a reuse condition of
attribution and preservation of meaning. EconStor's wrapper describes
scholarly and personal access and separate open-license conditions. The
brief numerical readings above are attributed to the paper. Neither its
artwork nor the document is bundled. Rights to programs, third-party data
and generated results require separate checks. No redistribution clearance
for either program or dataset was established in the inspected ranges.
Do not infer software or third-party licenses from the report's notice.
