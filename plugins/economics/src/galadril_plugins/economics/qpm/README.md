# Quarterly monetary models

## Acceptance protocol

Freeze the following before experiments. Use float64, quarterly periods,
percentage log gaps and annualized percentage point price and rate deviations.
Treat shocks as news known from the first period. Require an admissible zero
steady state, no roots within 1e-7 of the unit circle, exactly one explosive
root per jump variable, a full rank projection and absolute economic residuals
below 1e-9. Check the impact of a 25 bp policy innovation against a closed-form
New Keynesian solution. Require a second-quarter contraction in the baseline
quarterly projection model (QPM). Test linearity, forecast extension and policy
sensitivity. Reject ambiguous equilibria. For the monetary union check bilateral
market clearing, GDP and fiscal identities, a balanced purchases/tax impulse
of 1 pp of baseline quarterly GDP and decay of temporary shocks.

For Eurostat EA20 and France measure 1 and 4 quarter log real GDP forecast
errors over targets 2015Q1–2024Q4, including 2020–21 separately. Estimate a
one-sided log linear trend over the 40 quarters through each forecast
origin. Compare the QPM gap forecast conditional on the last GDP gap and
neutral initial inflation and rates to persistence of that gap on the same
trend. Report bias, MAE and RMSE in log percent. Require lower MAE and RMSE
at both horizons before considering expansion of the experiment. Revised
data only support a retrospective test, never a real-time claim.

## Equilibria and units

```python
from galadril_plugins.economics.qpm import (
    Budget,
    Shock,
    monetary_union,
    new_keynesian,
    quarterly_projection,
)

innovations = (Shock(policy=0.25),) + (Shock(),) * 19
nk = new_keynesian(innovations)
qpm = quarterly_projection(innovations)
union = monetary_union((Budget(purchases=1, taxes=1),) + (Budget(),) * 199)
```

The functions are deterministic, operate on validated quarterly scenarios
of up to 400 periods, and perform no I/O. Inputs and returned trajectories
are immutable. Supply **innovations** to a feedback rule, so realized
interest-rate movements generally differ from policy shocks. The following
equations use x for output gap, p for inflation, i for the nominal rate,
r for the ex ante real rate, d for demand, s for supply and u for policy
innovations. Signs on dates indicate leads and lags. All leads are
perfect-foresight expectations.

```text
New Keynesian baseline
  x = x(+1) - (i - p(+1))/(4 σ) + d
  p = β p(+1) + 4 κ x + s
  i = φπ p + φx x + u

Closed economy QPM baseline
  x = .1 x(+1) + .85 x(-1) - .1 r(-1) + d
  p = .2 p(+4) + .8 p(-1) + .3 x(-1) + s
  i = .5 i(-1) + .5 [mean(p[-3..0]) + 2 mean(p[1..4]) + .5 x] + u
  r = i - p(+1)
```

The first is a stylized Euler, Calvo Phillips and Taylor system with
σ = 1, β = .99, κ = .1, φπ = 1.5, φx = .5. The second follows
[Berg, Karam and Laxton, IMF WP 06/81](https://www.imf.org/external/pubs/ft/wp/2006/wp0681.pdf),
equations 1, 2 and a positive inflation-gap forecast rule based on 5.
We select a closed economy and combine illustrative transmission
coefficients from section V. We omit UIP, foreign demand and the separate
core and oil extensions. The calibration is illustrative. It does not
reproduce an IMF country forecast.

The QPM has six predetermined coordinates (last output gap, real and
nominal rates and three historical inflation observations) and five jumps
(current output gap plus inflation at dates 0 through 3). The NK model
has two jumps and no predetermined variables. The solver obtains left
eigenvectors of the transition matrix, solves the unstable coordinates
backwards under zero future innovations and projects on the jump block
at each date. Thus stable variables are free to decay past the last
reported date. A condition number above 1e8 or deficient jump rank is
rejected. Defective or poorly conditioned systems can fail this numerical
method even where more general Schur methods would succeed.

On Python 3.13.15 and NumPy 2.5.4 the 20-quarter example above gave
the following reproducible numerical diagnostics. Radii are respectively
the largest stable and smallest unstable moduli. Zero denotes an empty
stable block. The error includes the transition discrepancy and the
original equations.

| Model | Impact x | Impact p | Impact i | Second x | Radii | Max error |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| NK | −0.049020 | −0.019608 | 0.196078 | 0 | 0 / 1.13485 | 6.94e-18 |
| QPM | −0.002903 | −0.010600 | 0.209436 | −0.029034 | 0.91306 / 1.29719 | 2.29e-16 |

## Monetary union

Two members proxy France and the rest of the euro area in proportions
20/80 as in [Banque de France WP 883, figure 3.0.1](https://www.banque-france.fr/system/files/2023-01/wp883.pdf).
This is an original small semi-structural system. Its default parameters
are scenarios. It uses no estimated French fiscal multiplier. Each member
has an accelerator for investment, credit reacting to real rates and debt,
employment adjusting to productivity-adjusted output, energy pass-through
and an inflation equation. The common policy rate responds to current
weighted inflation and the weighted output gap. Local real rates use
lagged domestic inflation. The separate EA-BDF comparator uses lagged
area aggregates. A policy innovation feeds back to spending next quarter.
Productivity shocks are log percent. Energy shocks are annualized price
changes in pp. Fiscal purchases and discretionary taxes are in pp of
baseline quarterly GDP. Taxes reduce disposable income without a separate
labor substitution effect. This differs from a statutory labor tax shock.

Imports are proportional to output changes. Each member's imports are
its partner's exports, after conversion by GDP shares. A two-by-two solve
clears goods markets jointly with contemporaneous disposable income.
Debt changes by purchases plus interest less total taxes. Debt deviations
are in pp of quarterly GDP, while baseline debt ratios refer to annual GDP.
Multiplying annual rate deviations in pp by that ratio gives quarterly
interest in pp of quarterly GDP under full one-quarter repricing. There
is no external sector, debt maturity ladder or nominal valuation model.

The first exploratory calibration (income response .25, lagged employment
response .12, debt feedback .04) failed with spectral radius 1.00827.
Reducing the first two to .15 and .06 gave .97956 but left 0.000273 pp
of home output in quarter 200, above 0.0001. Raising debt feedback to .06
gave .96835 and 0.0000445 pp. This is stability tuning on the scenario,
not an independent validation. The balanced discretionary impulse raised
home output by 0.77309 pp and partner output by 0.04065 pp on impact.
Home consumption fell by 0.08042 pp and automatic revenue rose by 0.30924 pp.
The largest accounting discrepancy was 1.11e-16 pp.

## Revised-data experiment

[Eurostat NAMQ_10_GDP](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/namq_10_gdp/Q.CLV20_MEUR.SCA.B1GQ.FR+EA20?format=SDMX-CSV),
seasonally and calendar adjusted chain-linked GDP, captured 2026-12-30
22:44:55 UTC with SHA-256
`32f7ef3e057b29a8d69d7d48b38dac278fe86033783417af34a6af2dfd0db12c`.
The URL is mutable. No raw series is redistributed. Keep this snapshot
separate from vintage experiments. Historical EA20 composition is fixed.

For each target t and horizon h, pass exactly 40 consecutive levels through
t−h to `project_gdp(levels, h)` and use the last prediction. Benchmark
log GDP is the last observed log GDP plus h times the rolling OLS slope
on a linear trend. Score 100 times log forecast minus log actual. The
triples report bias, MAE and RMSE over 40 targets or the eight-quarter
2020–21 subset. Four-quarter errors overlap.

| Geography | Targets | h | QPM | Persistent gap |
| --- | --- | ---: | --- | --- |
| FR | 2015–24 | 1 | −.103 / 1.169 / 3.131 | −.077 / 1.165 / 3.214 |
| FR | 2015–24 | 4 | −.462 / 2.301 / 3.794 | −.311 / 2.222 / 4.465 |
| EA20 | 2015–24 | 1 | −.196 / 1.082 / 2.617 | −.129 / 1.045 / 2.677 |
| EA20 | 2015–24 | 4 | −1.120 / 2.660 / 3.626 | −.590 / 2.432 / 3.981 |
| FR | 2020–21 | 1 | .302 / 4.553 / 6.958 | .095 / 4.654 / 7.152 |
| FR | 2020–21 | 4 | 3.175 / 6.021 / 7.850 | 1.743 / 7.562 / 9.673 |
| EA20 | 2020–21 | 1 | .259 / 3.744 / 5.767 | .084 / 3.849 / 5.932 |
| EA20 | 2020–21 | 4 | 2.423 / 5.160 / 6.511 | 1.348 / 6.712 / 8.269 |

**Forecast acceptance failed.** Full-window RMSE improved in all four
comparisons but MAE worsened in all four. This is a point forecast test
with a reduced information set. It provides no distributional scores,
real-time release evidence, identification or parameter estimates.

## Institutional coverage

The following independently coded equations use published definitions.
They do not load or distribute third-party models, code or data.

* `ea_bdf_rate` implements WP 883 equation 52 in deviations with caller
  coefficients. The full STREAM/FR-BDF linkage, term structure, VAR
  expectations and exchange-rate system have not been estimated.
* `ecb_base_target` and `ecb_base_growth` implement
  [ECB-BASE WP 2315](https://www.ecb.europa.eu/pub/pdf/scpwps/ecb.wp2315~73e5b1c3cd.en.pdf)
  equations 5 and 7 using Table D.1. Retain the published rounded elasticities
  (sum 1.001). The caller must supply permanent resources, trend index and
  expected adjustment. The VAR and full polynomial adjustment-cost system
  remain unreplicated.
* `frbus_rates` evaluates RFFTAY and RFFINTAY with zero equation errors,
  checked against `pyfrbus/models/model.xml` in the
  [Federal Reserve February 2026 package](https://www.federalreserve.gov/econres/us-models-python.htm),
  SHA-256 `4db159a78d6a22fa361c25ea09f14dfdf119bb7d60c3c693c1568c16e606c265`.
  The archive's LICENSE declares the code public domain. Separate data
  terms, the full simulation environment and expectations closures remain
  unqualified. The archive was inspected without executing package code.

### Structural replication boundaries

| Reference | Missing mechanism or qualification |
| --- | --- |
| [NAWM II](https://www.ecb.europa.eu/pub/pdf/scpwps/ecb.wp2200.en.pdf) | The credit equation above does not solve intermediary balance sheets or the estimated open-economy financial block. |
| [EAGLE](https://www.ecb.europa.eu/pub/pdf/scpwps/ecbwp1195.pdf) | Four-region optimising households, wage setting, external prices and exchange rates are needed for comparable spillovers. |
| [QUEST III](https://joint-research-centre.ec.europa.eu/scientific-activities/macroeconomic-monitoring-fiscal-surveillance-forecasting-and-nowcasting/quest-iii-macroeconomic-model_en) | National Bayesian estimates and labor, goods and financial-market frictions have not been reproduced. |
| [JRC GM](https://joint-research-centre.ec.europa.eu/scientific-activities/macroeconomic-monitoring-fiscal-surveillance-forecasting-and-nowcasting/global-multi-country-model_en) | GM3-EMU for France also requires a rest-of-world region. No downloaded replication has passed version, license or solver checks here. |
| [ECB DREAM](https://www.ecb.europa.eu/press/key/date/2026/html/ecb.sp260522~f0f11a5f05.en.html) | The speech cites a 2026 mimeo. No executable revision was verified. Nonlinear transitions between steady states are outside this linear solution. |
| [BIS-MS](https://github.com/bis-med-it/BIS_Multisector_Model) | The official workflow specifies MATLAB, Optimization Toolbox and Dynare 5.5. Bilateral aggregate trade cannot identify sectoral input-output responses. |

[Snowdrop](https://joss.theoj.org/papers/10.21105/joss.08197)
is a candidate solver comparator. The paper describes YAML/Python input,
generalized Schur methods, ABLR/LBJ nonlinear solutions and likelihood
methods. Those are author reports. No revision was installed, linked or
redistributed here. Before use, verify code and example-model licenses
separately, review executable input paths, pin a sandboxed environment
and compare identical equations, horizons, initial states, shock timing
and boundary conditions. Require independent residual and determinacy
checks before accepting agreement. No parity is established for QPM,
DSGE, RBC or OLG.

## Supplemental ECB archive protocol

As a separate post-Eurostat test freeze the same QPM parameters. Use the
[ECB RTD moving-area quarterly real GDP archive](https://data-api.ecb.europa.eu/service/data/RTD/Q.S0.S.G_GDPM_TO_C.E?includeHistory=true&format=csvdata)
captured 2026-12-30 22:46:27 UTC, SHA-256
`96163b0f2e79d805606cf7fe7c89dfb2f15284543602382f214eb26f983da5bc`.
For decision quarters 2015Q1–2025Q4 inclusive use only provider-valid
observations through the final microsecond of that quarter in UTC.
Require the preceding 40 quarterly real GDP levels. Forecast quarterly
percentage growth (simple, no annualization) one and four steps after the
last input. Keep targets through 2025Q4. Reject any decision with archived
target GDP already present. Compare with last growth and an AR(1) fitted
to the same 39 changes. Score against growth computed when target GDP
first entered RTD, including that vintage's prior level. Report signed
bias, MAE and RMSE in pp, including 2020–21 separately. Require lower MAE
and RMSE than both controls at both horizons for a positive assessment.

### Archive results

Run `from galadril_plugins.economics.qpm.replay import replay` and
`replay(parse_rtd(payload))` using the sibling SDMX adapter. Group
comparisons by horizon and model, then by target regime. The origin label
is the last input quarter. The decision occurs one quarter later.
A missing 2022Q1 GDP reading at 2022Q2 quarter end excluded that decision
for both horizons. The triples are signed bias / MAE / RMSE in pp.

| Targets | h | n | QPM | Last growth | AR(1) |
| --- | ---: | ---: | --- | --- | --- |
| All | 1 | 43 | −.050 / .991 / 2.668 | .000 / 1.383 / 4.449 | −.895 / 1.734 / 6.742 |
| All | 4 | 40 | −.127 / 1.165 / 2.840 | −.010 / 1.690 / 3.981 | −11.802 / 12.814 / 74.977 |
| 2020–21 | 1 | 8 | .439 / 4.148 / 6.145 | −.013 / 6.767 / 10.307 | −5.119 / 8.489 / 15.623 |
| 2020–21 | 4 | 8 | .723 / 4.156 / 6.258 | −.421 / 7.229 / 8.842 | −58.852 / 63.148 / 167.653 |
| Remaining | 1 | 35 | −.162 / .269 / .345 | .003 / .152 / .186 | .071 / .190 / .236 |
| Remaining | 4 | 32 | −.339 / .417 / .543 | .093 / .305 / .509 | −.040 / .231 / .278 |

The aggregate comparison passed, driven by crisis observations. The
additional sensitivity check excluding 2020–21 reverses both comparisons.
The unconstrained AR(1) slope reached 2.494 after 2020Q2, generating an
economically impossible four-step forecast of −471.635%. We retain that
failure. These observations correspond to first visibility in the archive,
which may differ from original publication times. Composition, windows,
targets and controls differ from the revised Eurostat exercise. The evidence
does not warrant operational forecast selection.

## Local verification scope

The focused unittest module exercises the analytical NK impact, original
QPM equations under anticipated news, nonzero initial conditions, seed
9026 superposition, terminal extension, member exchange symmetry,
accounting, unstable parameter rejection and future revision invariance.
Thirteen cases passed with local Python branch-enabled coverage of 96%
for this package. This local diagnostic is independent of CI coverage.
Eight selected mutations on isolated source copies failed the focused
tests after adding a nonzero history test. Initially, reversing the
initial gap survived. Other mutations changed NK annualization, the IS
real-rate sign, the Fisher relation, trade weights, the debt identity,
the inertial rate coefficient and the archive cutoff. This targeted
exercise does not measure exhaustive mutation coverage.
