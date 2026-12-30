# Two-sector household experiment

## Protocol before evaluation

Use the existing synthetic two-asset economy with equal earnings-state masses.
Label the two outputs staples and services. Raise resident earnings taxes by
one point of baseline GDP in quarter one, with seven zero quarters after.
Compare spending the proceeds entirely in each sector. Report both quantity
gaps, CPI inflation, the relative price and consumption by current income.
Repeat at 16 quarters and on 7- and 13-point liquid grids. Check each goods
residual below 1e-9, accounting, invariance to exchanging sector labels,
the zero path, and the aggregate HANK limit when both Phillips slopes are
0.08. Reject invalid shares, shocks and ill-conditioned or failed solves.
Keep failures in the record. No empirical sector calibration is claimed.

## Equations and conventions

All dates are quarterly. Domestic firms meet demand in each sector.
A household in earnings state h spends a fixed fraction a_h on staples.
A normalized Cobb-Douglas basket within log utility yields this split.
Conditional on exogenous earnings transitions, the relative-price term is
additively separable and independent of portfolio choices. The existing
Bellman step therefore optimizes CPI-deflated spending. Its state-specific
continuation value omits price-only constants. Government purchases in each
sector are fixed fractions of current levy receipts. Earnings and debt are
CPI-indexed and all residual real income accrues uniformly as profits.

Let c_h be steady mean spending in state h and dc_h its change. The steady
staples weight is w = sum_h(a_h c_h)/2. Denote sector quantity changes
valued at baseline prices by x and z. Sector inflation satisfies
pi1 = .96 pi1_next + k1 x / w and pi2 = .96 pi2_next + k2 z / (1-w).
Both terminal inflation gaps vanish. The relative log price q starts at
zero before the first quarter and accumulates pi1 - pi2. The CPI inflation
gap is w pi1 + (1-w) pi2. The first-order budget identities imply

    x = sum_h(a_h dc_h)/2 + g levy - w (1-w) q
    z = sum_h((1-a_h) dc_h)/2 + (1-g) levy + w (1-w) q

Thus the relative price affects the composition of real demand without a
second aggregate inflation charge. The common policy rule responds to CPI
inflation and x+z. Expected CPI inflation determines real debt returns.
CPI-deflated output x+z feeds the household profit term. The solver clears
all 2T quantity equations jointly. At equal slopes aggregate inflation
obeys the scalar Phillips recursion independently of composition.

This combines nonlinear household decisions with local linear sector
accounting. It omits input-output linkages, sectoral labor mobility,
endogenous earnings transitions, investment, separate equity claims and
imports. Conditional spending gaps are neither welfare nor cost-of-living
adjusted income-group quantity changes. A terminal price distortion can
persist. No infinite-horizon uniqueness or cross-engine validation follows.

## Local evidence

Run `simulate_sectors((0.01,) + (0.0,) * 7, SectorMix(public_share=g))`
from `galadril_plugins.economics.heterogeneity.sectors` with g equal
to zero then one. Defaults are household staples shares .65 and .35,
slopes .14 and .05, and the original two-asset parameters. The steady
staples weight is .460020. Use `Parameters(liquid_points=n)` as the
third argument for sensitivity.

| Public purchases | Staples x | Services z | CPI inflation | Relative price | Low spending | High spending |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Services | −.00048635 | .00855754 | .00037917 | −.00076722 | −.00001231 | −.00384530 |
| Staples | .00842581 | −.00109437 | .00102164 | .00214942 | −.00070851 | −.00462860 |

The steeper staples curve transmits a larger CPI change. The common rate
and both spending responses consequently depend on purchase composition.
At 16 quarters impact aggregate gaps were .00807249 and .00732932,
respectively. Across both cases and all prescribed runs the maximum
absolute sector residual stayed below 6e-16 on local NumPy 2.5.4.

**Negative evidence.** With public purchases in services, spending by
low earners rises .00024891 at seven liquid points but falls .00025021
at thirteen. Its direction is unresolved. A five-point levy spent entirely
on staples with both household shares .20 fails the local approximation
guard. The solver rejects a Newton step exceeding 20% of either sector's
steady size, condition numbers at least 1e9 and failure to clear within
16 evaluations of the main loop. A rejected path does not prove that no
equilibrium exists.
