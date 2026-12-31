# Imported energy in a competitive stochastic growth economy

## Qualification protocol defined before running

Use normalized quarterly gross production and an imported input priced in
output goods per energy unit. Full depreciation, iid log TFP, an exogenous
stationary AR(1) log price, independent Gaussian innovations, no inventories
or transfers and flexible prices are deliberately restrictive. GDP alone is
ineligible. No national accounts series is mapped to gross output here.

1. With seed 9026 draw 200 feasible parameter and shock combinations.
   Require absolute production, resources, zero profits, intratemporal,
   Euler, dual cost and factor demand residuals below 1e-10. Verify the
   steady fixed point, saddle path, price elasticity and continuity as the
   import share vanishes. Reject a duplicated import expense.
2. Seed 12671, 320 observations from the candidate, alpha .33, eta .10,
   beta .99, chi 2, log TFP sd .01, log price persistence .8 and innovation
   sd .08. Fit once through observation 240. Require interior estimates,
   full regressor rank, alpha within .10 and eta within .03 of truth.
   Freeze parameters. Forecast log output one quarter ahead from each
   preceding observation, integrating over the unobserved price. Compare
   bias, MAE, RMSE, Gaussian CRPS and 90% coverage to the nested RBC and
   persistence with Gaussian changes fitted in sample. Require lower MAE
   and RMSE than both for a positive forecast result. Report failures.
3. Compile both inputs through the GOL science compiler. Require different
   digests and rejection of an unauthorized replacement. Separately compare
   generated GCN constraints. External engine parity requires execution
   against a reviewed locked distribution and equilibrium comparisons.

Passing these synthetic checks establishes neither country calibration nor
empirical identification under measurement error, endogenous prices or
serially correlated productivity.

## Derivation and units

The household maximizes discounted log consumption plus chi times log
leisure. The time endowment is one. Capital K is chosen at the end of
the quarter, entirely replacing depreciated capital. The firm buys
imported fuel E at real price P. Let a denote alpha, h denote eta and
b = 1 - a - h. Gross production is

    Y = A K[-1]^a L^b E^h

At h = 0 omit the energy factor and market. Cost minimization at marginal
cost m implies r K[-1] = m a Y, w L = m b Y and P E = m h Y for active
inputs. The unit cost is (r/a)^a (w/b)^b (P/h)^h / A with inactive factors
omitted. It equals one in competitive equilibrium, though a price increase
raises marginal cost at fixed wages and rents. Factor income is net of
imports, so the household and aggregate budgets reduce to the same equation

    C + K = w L + r K[-1] = Y - P E

Subtracting the import bill again would violate resources. Intratemporal
optimality requires w (1 - L) = chi C. The Euler equation is
1/C = beta E_t[r[1]/C[1]]. With constant savings s = K/Y, future output
cancels from r[1]/C[1], giving s = beta a. Hence

    L = b / (b + chi (1 - h - s))
    log Y = (log A + a log K[-1] + b log L + h log(h/P)) / (1 - h)

The last term vanishes at zero imports. With positive shares and beta
strictly between zero and one, the normalized deterministic steady state
has K = K'(1)^(1/(1-g)), g = a/(1-h) < 1. In logs the simultaneous
production and energy-demand block has determinant 1-h. The remaining
policy equations are triangular given capital and shocks. Linearizing
s_t/(1-h-s_t) = beta a E_t[1/(1-h-s_[t+1])] gives the single forward root
(1-h)/(beta a) > 1 for the investment share. With one predetermined capital
stock and one jump variable, this gives the local saddle path. The stable
exogenous price process adds a predetermined state. Discounted terminal
wealth tends to zero since K/C is constant.

## Estimation and equivalent representations

Conditional on the initial observation, log output follows an ARX with
lag slope g and contemporaneous price coefficient d = -h/(1-h). Centered
least squares with a projected price residual estimates the interior
Gaussian optimum. Invert h = -d/(1-d), a = g(1-h). Recover TFP location
from the constant and multiply residual sd by 1-h. Preferences remain
calibrated. Constant prices, rank deficiency, nonstationarity, degenerate
innovations or an inadmissible optimum stop estimation. Price innovations
are independent of TFP by assumption. Forecast uncertainty sums squared
impulse responses and excludes parameter uncertainty.

The energy proposal supplies log prices and a pinned synthetic contributor.
The host expands its production point with the changed factor and resource
equations and exports the contribution as a pure formula. The GOL input
contains the reduced equilibrium policy conditional on observed price and
TFP, expressed in normalized scalars. GOL controls substitution, effective
dependencies and obligations. Structural solution and estimation remain
in Python. The returned bytes require independent host compilation,
authorization and binding of history, model parameters and solver artifact.
Neither the SHA-256 syntax check nor a local run authenticates a plugin.

```python
from galadril_plugins.economics.energy import ImportedEnergy, case, experiment

y, p = experiment()
# Compiler test pins only. Production pins and data identity come from the host.
study = case(y, ImportedEnergy(p, "c" * 64), 240, "a" * 64, "b" * 64)
path = study.comparison.forecast(y[239], p[239], 20)
```

Submit each of study.baseline and study.candidate on stdin to GOL's
science_compile example. For a negative control change the point's
allowed contributor to economics while retaining energy.production.
The synthetic contributor is a logical extension in the fixture, without
a separately deployed plugin or permission to activate a revision.

The GCN export changes the firm's controls, cost objective, production
constraint, price process and steady-state equations before differentiation.
The [GCN syntax guide](https://geconpy.readthedocs.io/en/latest/user_guide/gcn_files/syntax.html)
describes the optimizer blocks. The [optional replication](../../../../../../qualification/gecon/README.md)
runs model_from_gcn on both programs and on a negative control that
doubles the import cost. On BuildBuddy, the baseline and energy
systems had 11 and 13 equations, respectively. All derived equations
evaluated at the deterministic allocation had absolute residuals below
9e-16. The additional fuel condition also held at a second price.
Charging twice moved its absolute residual to 1.0 at the original state.
The engine evaluated the supplied steady-state identities exactly at
these parameters. This check does not establish parity of stochastic
simulations, Jacobians or numerical root finders.
The [PyMC example](https://geconpy.readthedocs.io/en/stable/examples/estimation/fit_rbc_to_us_data.html)
uses statespace_from_gcn. Matching that likelihood requires explicit
priors, measurement mapping, identical initialization and shock units.
The emitted calibration has zero log shock means. It does not encode the
estimated nonzero intercepts or priors. [gEconpy 2.5.1](https://pypi.org/project/gEconpy/2.5.1/)
is a research target only. The [upstream license](https://github.com/jessegrabowski/gEconpy/blob/main/LICENSE)
is GPL v3. No engine, external model, example file or data was vendored.
Only the isolated research profile includes the engine. PyMC estimation,
external data calibration and redistribution remain unqualified.

## Local results

The seeded 200-case equilibrium checks passed. The paired synthetic fit
estimated a = 0.29487 and h = 0.09789. The baseline estimated a = 0.78584,
absorbing omitted persistent price dynamics. The log price AR coefficient
was 0.83808. One-quarter gross log-output results on the 80 withheld rows
were as follows.

| Model | Bias | MAE | RMSE | CRPS | Coverage 90% |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | -0.001172 | 0.012027 | 0.015177 | 0.008563 | 88.75% |
| Energy | 0.000322 | 0.011319 | 0.014335 | 0.008052 | 91.25% |
| Persistence | -0.000074 | 0.012894 | 0.016339 | 0.009161 | 90.00% |

Persistence had the smallest absolute bias. These scores are from a single
synthetic sample generated under the candidate's assumptions. They provide
no evidence of an advantage in France or the euro area. A real evaluation
needs aligned vintage gross output and import price deflators, release
availability, evidence on depreciation and an exogeneity assessment.
The local compiler admitted economics.solve alone and energy.production
followed by economics.solve for the candidate, with different fingerprints.
The unauthorized replacement failed with Conflict.

For an additional local differential check, the compiler's --effective
output was evaluated at 500 solved states per estimated model. With Python
Random seed 92127, draw initial capital, TFP and price independently from
uniform (0.1, 2.5), baseline first. Substitute each solved allocation
including period utility into every materialized right-hand side. Compare
to the corresponding left-hand side at 1e-10 absolute tolerance. The 4,000
baseline and 4,500 candidate checks had maximum deviations below 2e-15.
This diagnostic used test artifact pins and a one-off numeric oracle.
It is a tolerance test, without a claim about bitwise decimal replay.

A separate literal comparison initially detected a one-bit difference in
four baseline labor-share tokens and four candidate energy-share tokens.
After GOL enabled float_roundtrip, each effective literal matched the
binary64 representation of its corresponding input in this fixture and
the numerical tolerances still passed.

## Isolated proposal

The economics.energy binding accepts an object with no additional
parameters. The fields `model_artifact_sha256` and `contributor` carry the
lowercase SHA-256 digests of the economics and external energy artifacts.
Vision reserves the top-level `artifact` name for a separate binary
channel. Reject that field in this inline proposal in both directions.
The snapshot field is a UTF-8 JSON string, at most 131,072 characters,
containing 13 to 512 ordered rows. Each row is an array of the period
(e.g. "2025-Q4"), log real gross output, and log real import price, in that
order. Both values are finite and bounded between -100 and 100. The
series must be contiguous. The sha256 field covers the exact snapshot
bytes. The training prefix length train is at least 12 and must leave a
nonempty holdout. The clock fields acquired_at and as_of require explicit
offsets. The acquisition must follow the end of the last quarter and may
not be later than the cutoff.

The response carries the training origin, withheld count, input pins,
estimated energy share, and one-step scores. baseline_sha256 and
candidate_sha256 hash the exact proposed GOL input bytes. They do not
certify compilation, permission, data authenticity or publication. The
handler only compares one submitted snapshot. It cannot certify release
availability at each historical forecast origin or resolve artifact
provenance on behalf of the host.
