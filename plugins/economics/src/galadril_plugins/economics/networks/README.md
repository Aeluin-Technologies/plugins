# Domestic production networks and long-run scenarios

## Acceptance protocol (set before simulation)

* France, annual 2023, current basic prices in millions of euros. Recover
  gross output from all uses of French output across all 50 destinations.
  Admit all 64 supplier rows only when the industry-use cells are complete,
  including explicit zeroes. Aggregate by NACE section. Exclude U only after
  checking it contributes nothing. Require nonnegative domestic interindustry
  flows and strictly positive leakage from each user column. Shock section D
  final demand by +1 million euros. Require nonnegative responses, direct
  plus indirect effects summing to total, and maximum equation residual
  below 1e-10 M EUR. Compare against geometric series on generated productive
  systems (seed 9026), and an independent linear solve for France.
* Annual debt. Apply a constant nominal 3% effective interest rate, nominal
  2.5% GDP growth, primary surplus of 0.5% of GDP and zero stock-flow
  adjustments for 30 years from the French 2024 debt ratio. Compare to
  the geometric solution within 1e-12 and increase interest by one point.
  Test the stationary fiscal decomposition against OG-Core v0.25.4
  test_get_D_ss, absolute tolerance 1e-8 for rounded fixture data.
* SIM. Compare first-period output to the published sfcr example within
  0.05, check private and public balances cancel within 1e-10 and test
  convergence to purchases divided by the tax rate at 200 periods.
* Two-period overlapping generations. Check resource clearing, Euler
  condition, pension balance and response to a higher payroll tax.
  Compare stationary capital to its closed form within 1e-10.
  Reject infeasible, nonfinite or unbounded inputs and nonconvergence.
* These tests cover accounting and numerical properties. No out-of-sample
  prediction, causal identification, welfare ranking or policy recommendation
  follows. Retain the assumptions and any failure alongside the result.

## Supplemental protocol before demographic projection

For France in 2025–2055 compare the EUROPOP2023 baseline and no-migration
variants at fixed 75% employment among 20–64s and 50% average pension to
average wage. Require an initial real output index of 100, annual PAYG
revenues equal to pensions per working-age person within 1e-12 average
wages and an index ratio of 1.01^30 when comparing annual productivity
growth of 1% with zero on otherwise identical paths. Preserve the observed
ordering of variants whatever the sign. Reject infeasible payroll shares.

## Provenance and replay

Source for all three derived extracts is Eurostat, accessed 2026-12-30 UTC
under its [statistical reuse policy](https://ec.europa.eu/eurostat/help/copyright-notice).
Figures are transformed by this plugin. Only French aggregates are included.
All are annual, with no seasonal adjustment dimension, imputations by us or
status flags in the responses. These are snapshots of mutable JSON-stat 2.0
endpoints. The timestamps below are dataset updates, not inferred dates of
first publication. No separate historical revision identifiers were supplied.
Use solely for conditional scenarios, never for a real-time forecast origin
before acquisition. Each SHA-256 covers the entire HTTP response body.

* [FIGARO naio_10_fcp_ii4](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/naio_10_fcp_ii4?c_orig=FR&time=2023)
  updated 2026-07-20T11:00:00+0200,
  `283d2922dd003f749dad215159ddc8149b3c2713761370e0d3f67821499ce47b`.
  [Metadata](https://ec.europa.eu/eurostat/cache/metadata/en/naio_10_fcp_esms.htm).
  The 2,891,320-byte capture has 220,800 populated industry cells. For
  supplier i in 0..63, use j in 0..68 and destination k in 0..49, its
  JSON-stat index is (70j+i)50+k. The other six supplier codes are
  value-added and adjustment rows outside the scope of this origin.
  The domestic block uses k=9 and j<64. Total output includes exports and
  all five final uses, including signed inventory changes. Group both axes
  by initial section letter. Section U has zero output and intermediate
  purchases. With the original capture check
  `replay_figaro(payload) == france_table()`. A different digest requires
  a fresh data and dimension review. The wheel contains the derived table
  and runs offline. No source authorization, HTTP reader or Bronze writer
  is added by these model functions.
* [Consolidated gross general government debt](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/gov_10dd_edpt1?geo=FR&sector=S13&na_item=GD&unit=PC_GDP&time=2024)
  updated 2026-10-21T11:00:00+0200,
  `d589909b9de520eb3dcf1e1c4fbf0a810957f081337969b4a77c1ffac8acd702`.
  The sole cell is 112.6 percent of GDP. Divide by 100 for the opening ratio.
* [EUROPOP2023 proj_23ndbi](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/proj_23ndbi?geo=FR)
  updated 2026-05-13T23:00:00+0200,
  `67d45d76805ab2ca7e2c3975b1728872b4a6db83c47f02e9160a086bb89b669c`.
  [Metadata](https://ec.europa.eu/eurostat/cache/metadata/en/proj_23n_esms.htm).
  These are projections even for elapsed years. Extract JSON-stat cells
  (6i+v)79+t for i = 4,15,10 (JAN, PC_Y20_64, OLDDEP3), v = 0,5
  (BSL, NMIGR), t = 3..33. The percentage series have rounding error.

## Equations, evidence and interpretation

Run `uv run --no-sync python -m unittest discover -s plugins/tests -p 'test_economics_networks.py'`
from the plugins repository with the economics wheel installed. The tests
include measured regression values, independent accounting checks and
nine reproducible generated networks. For a separate floating-point check
of the published unit scenario use the installed NumPy profile.

```python
import numpy as np
from galadril_plugins.economics.networks import france_table, france_scenario

table, scenario = france_table(), france_scenario()
matrix = np.eye(20) - np.array(table.flows) / np.array(table.output)
reference = np.linalg.solve(matrix, np.eye(20)[3])
np.testing.assert_allclose(
    scenario.response.output_change, reference, rtol=0, atol=1e-10
)
```

* `propagate` uses partial pivoting for the domestic Leontief system
  (I−A)x=d where Aij=Zij/Xj. The maximum absolute column sum is 0.601742,
  strictly below one, so the Neumann expansion converges. Condition number
  in the 2-norm was 2.048. French total output and domestic intermediate
  sales were 5,309,978.007 and 2,055,317.109 M EUR. The D35 unit shock
  added 1.960763 M EUR of gross output, including 1.744841 in D35.
  Maximum residual was 2.22e-16 M EUR, and maximum difference against
  NumPy was 2.08e-17 M EUR. Gross output includes intermediate sales.
  GDP, import feedback, substitution, supply curtailment and capacity
  constraints fall outside this fixed-coefficient calculation.
* `project_debt` uses b' = b(1+i)/(1+g) − surplus + adjustment. Its
  stabilizing surplus is b(i−g)/(1+g) + adjustment. In 2054 the ratio
  reaches 114.188% at 3% interest or 155.445% at 4%. These are separate
  deterministic sensitivities with no endogenous risk premium, rollover
  model or reaction function. They establish no solvency judgment.
* `france_pensions` sets the payroll share to OLDDEP3/100 times the
  replacement rate divided by employment. Contributors are JAN times
  PC_Y20_64/100 times employment. Real output scales with contributors
  and compounded labour productivity, indexed to 100 in each variant's
  own 2025 base. At 1% growth, the 2055 output indices were 128.900
  (baseline) and 122.726 (no migration). The corresponding balancing
  payroll shares were 36.333% and 37.267%. This stylized PAYG system
  assumes universal benefits from age 65 and no other funding.
  It does not reproduce French pension rules.
* `project_generations` is an original two-period OLG specification.
  With Y = K^a (AN)^(1−a), workers N, retirees R, payroll rate t and
  full depreciation, wages are (1−a)Y/N and pensions are t(1−a)Y/R.
  Survival p=R'/N and fair annuities give old-age capital income aY'/R'.
  Log utility and competitive pricing give saving per worker
  (1−t)wβp / [1+βp+t'(1−a)/a]. Next capital equals total saving.
  Substitution into the Euler and resource equations is checked at each
  step. At N=R=A=1, t=.1, a=.33 and β=.8 the capital map has elasticity
  .33 and converges from 1 to 0.1194521. The terminal environment closes
  the final saving decision. One step spans a generation. Annual EUROPOP
  ages are deliberately kept separate.
* `simulate_sim` is an independent analytical implementation of the
  Godley–Lavoie SIM benchmark described by [sfcr](https://joaomacalos.github.io/sfcr/).
  Y = (G + c₂H)/(1−c₁(1−t)), C = c₁(1−t)Y+c₂H, ΔH = G−tY.
  Firms pay all revenue in wages. Money is the only household asset
  and government liability. With initial money 0, G=20, t=.2, c₁=.6,
  c₂=.4 output was 38.4615 then approached 100. No R code is bundled.
* `steady_debt` independently reproduces the six-value stationary
  decomposition in [OG-Core v0.25.4](https://github.com/PSLmodels/OG-Core/tree/v0.25.4).
  We inspected [fiscal.py](https://github.com/PSLmodels/OG-Core/blob/v0.25.4/ogcore/fiscal.py)
  (`933305f1a297500c09190f7a954c0895a1e140a763dbbf4f8c1ed80d69e7c794`),
  [the numeric test fixture](https://github.com/PSLmodels/OG-Core/blob/v0.25.4/tests/test_fiscal.py)
  (`cd1deddadc520dd30a49d14888110d81621412e4ad134c3d1241edeae22ec4f9`)
  and the [CC0 1.0 dedication](https://github.com/PSLmodels/OG-Core/blob/v0.25.4/LICENSE)
  (`a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499`).
  The explicit 40% foreign share and .03 log productivity growth
  are consistent with the published fixture. Growth is (1+n)exp(g)−1.
  The six rounded values agreed within 1e-8. Resolving the complete
  default parameter file exceeded the download budget. This is a
  fixture comparison only. The OG-Core package and its transitive
  dependencies were neither installed nor executed. Full transition
  dynamics, calibration and dependency qualification remain open.

No external engine code, images or original raw captures are redistributed.
The independent models share no implicit state, time conversion or causal
links. All ratios in the Python API are fractions. Horizons are bounded to
200 steps and the domestic matrix to 128 sectors.

## Worker proposal

Call `galadril_plugins.economics.networks.proposals.propagate` with empty
parameters and a sparse map of signed changes to exogenous demand for French
output. This includes domestic final uses and exports. The following input
reproduces the unit shock in the acceptance protocol.

```json
{
  "area": "FR",
  "year": 2023,
  "unit": "MIO_EUR",
  "sha256": "283d2922dd003f749dad215159ddc8149b3c2713761370e0d3f67821499ce47b",
  "demand": {"D": 1}
}
```

The digest selects the reviewed extract bundled with the plugin. The worker
accepts no external matrix or URL. Raw-capture verification belongs to
`replay_figaro`. The request may supply 1–20 section keys A through T.
Unspecified changes are zero and at least one must be nonzero. Each change
is bounded in magnitude by the corresponding section's exogenous sales
(gross output less domestic intermediate sales, rounded to the source
precision of 0.001 M EUR). This scenario envelope prevents negative demand
levels and limits positive shocks to a doubling of the base.

`Impact` preserves the digest, area, year and unit. It reports direct,
indirect and total changes by section in A–T order, their aggregate gross
output change and the maximum equation residual. The scenario has no
publication authority. Run `test_economics_figaro.py` for JSON contract,
reference, signed superposition and invalid-input checks.
