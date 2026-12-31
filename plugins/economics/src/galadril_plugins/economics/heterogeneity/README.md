# Household heterogeneity and fiscal transmission

## Protocol registered before numerical runs

Exercise a temporary 100 bp surcharge for one quarter, initially unanticipated,
followed by 19 quarters of zero additional taxation. The experiment is synthetic,
with quarterly real output and aggregate earnings both one in steady state.
No country estimation, welfare ranking or external-engine reproduction is implied.
Compare consumption, output and inflation in fractional units at impact.
Check the full goods residual below 1e-9, stationary distribution drift below
1e-11, no-shock invariance, one-period analytical RANK/TANK solutions, sensitivity
to the hand-to-mouth share, asset grid, horizon and monetary lower bound,
plus agreement between the local implicit derivative and a small nonlinear shock.
Reject singular or unconverged solutions. Record negative outcomes.
Only compare models admitting the same policy mechanism as direct alternatives.
A lump-sum or government spending comparator is contextual.

## Model

The synthetic source projects law.core 0.8.0 Provision and NormativeVersion.
Their labels remain LegalData. The law ontology contains no tax-rate field.
A reviewed interpretation binds a specific version and provision to the
resident quarterly earnings base, exempting capital income and nonresidents.
No text evaluator, automatic legal determination or transfer authority.
The spending response is a scenario assumption. Aggregate real wages are
predetermined. Unexpected output accrues as profits. Taxes fund purchases
one for one. The short-run Phillips curve and policy feedback are stylized.
Terminal output and inflation gaps are zero. Rates are quarterly deviations.

RANK uses the first-order log utility Euler equation. TANK assigns a share
of wage earners to consume disposable earnings and allocates all residual
profits to savers. HANK uses a discrete portfolio Bellman problem with log
utility, type-I extreme value taste shocks, persistent idiosyncratic
earnings and a borrowing floor. Illiquid claims provide utility services
and can be rebalanced only at random opportunities. Both claims are
indexed, perfect substitutes for the issuer, supplied elastically in each
form at fixed aggregate principal. Uniform lump-sum levies pay existing
real interest. Profits are uniform in HANK. One extra backward step prices
the final period's saving. An invariant continuation approximates the tail.
Finite-horizon solutions need not establish infinite-horizon determinacy.

## References and provenance

- [Kaplan, Moll and Violante](https://www.nber.org/papers/w21897) motivate
  liquidity segmentation. These are original teaching specifications.
- [Auclert et al. and SSJ](https://github.com/shade-econ/sequence-jacobian)
  motivate separately differentiable household and aggregate blocks.
  Here the Jacobian uses finite differences over dated shocks.
- [Econpizza](https://github.com/gboehl/econpizza) uses JAX differentiation
  for nonlinear perfect foresight. The local solver does not use JAX.
  Both external runtimes are restricted to optional reference tests.
  No replication code, data or weights are redistributed.

## Supplemental protocol for historical survey moments

[ECB Working Paper 2170, Figure 7](https://www.ecb.europa.eu/pub/pdf/scpwps/ecb.wp2170.en.pdf#page=24)
reports second-wave HFCS euro area shares of 10.7% poor and 13.3% wealthy
hand-to-mouth households. Only these two rounded aggregate statistics
are used. No survey records, figures or code are included. Treat 24% as
an alternative TANK share. In two-asset HANK classify liquid balances at
most one sixth of quarterly earnings (half a month), splitting at zero
illiquid assets. Borrowing and mortgage debt are absent. An initial
diagnostic found model shares of 13.83% and 18.18% on the 9-point grid.
Before fitting, fix equal weights, point counts 7, 9 and 13, discount
factors {0.96, 0.97, 0.98, 0.99} and services {0.02, 0.03, 0.04, 0.045}.
Choose the minimum sum of squared share errors on each grid separately.
Report fitted impact and both moment residuals. This is a sensitivity
experiment using historical aggregates. The moments do not identify
preferences or validate a fiscal multiplier.

## Local evidence

Reproduce the 20-quarter experiment with Python 3.13 and NumPy 2.5.4.

```python
from datetime import date
from galadril_plugins.economics.heterogeneity import (
    Family,
    fit_hfcs,
    propose_reform,
    simulate,
    synthetic_rule,
)

policy = propose_reform(synthetic_rule(), date(2027, 1, 1), 20)
for family in Family:
    path = simulate(family, policy.levy)
    print(family, path.output[0], path.consumption[0], path.inflation[0])
for points in (7, 9, 13):
    fit = fit_hfcs(points)
    print(fit, simulate(Family.HANK_TWO, policy.levy, fit.params).output[0])
```

| Default specification | Output | Consumption | Inflation | Low earnings consumption | High earnings consumption |
| --- | ---: | ---: | ---: | ---: | ---: |
| RANK | .00729927 | −.00270073 | .00058394 | — | — |
| TANK | .00523982 | −.00476018 | .00041919 | — | — |
| HANK one | .00789696 | −.00210304 | .00063427 | .00024311 | −.00444919 |
| HANK two | .00779959 | −.00220041 | .00061120 | −.00026783 | −.00413299 |

All impacts above are deviations from a stationary baseline, with output
and consumption divided by baseline per-capita output. Each earnings
class has mass one half. Group means condition on current earnings,
not a fixed cohort. The implicit derivative for an anticipated second
quarter shock matches the nonlinear response divided by 1e-5 to within
2.1e-6 over four quarters. Largest observed 20-quarter absolute goods
residual was below 9e-15. Extending 20 to 40 quarters changed either
HANK impact by less than 1e-9. A 24% TANK constrained share gives .00593194.

**Negative evidence.** The one-asset low-earner impact changes from
+.00062531 at seven liquid points to −.00008964 at thirteen. Portfolio
choice sets affect inclusive values. Neither the distributional sign nor
a numerical ranking of models is robustly established. Median earnings,
aggregate profits, adjustment frequency and the real rate path are
assumptions or equilibrium outcomes within the exercise.

| Points | Discount | Services | Poor residual (pp) | Wealthy residual (pp) | Fitted HANK two output |
| --- | ---: | ---: | ---: | ---: | ---: |
| 7 | .99 | .02 | −.385 | +2.689 | .00734873 |
| 9 | .98 | .03 | −.959 | +1.516 | .00744116 |
| 13 | .99 | .02 | −1.215 | +1.713 | .00716550 |

Two fits reach the parameter search boundary. The fitted shares describe
an earnings-dependent threshold. The response field `no_liquid_assets`
instead counts exactly zero end-of-quarter balances.

For context, the sibling QPM's first member under one discretionary
point each of purchases and lump-sum taxes returned +.773089 pp output
and −.080422 pp consumption, with +.309236 pp automatic taxes. Distinct
tax incidence and open-economy flows preclude direct equivalence.
The team's SW03 route only exposes the expenditure shock, while BeforeIT
v0.6.0's income tax also includes capital. Neither implements the scoped
rule. No common three-way comparison is admissible on these routes.

The local routines are independent implementations. The optional
`//qualification/households:reference` target pins sequence-jacobian
1.0.0 and Econpizza 0.6.10 separately from the production package.
See `qualification/households/README.md` in the plugins repository for
the comparison scope and execution evidence. No cross-engine speed
comparison, live law authorization or country forecast is established.
