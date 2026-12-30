# Optional reference engines

## Protocol before evaluation

Run the manual `//qualification/households:reference` test only on
BuildBuddy Linux x86_64 CPU workers, separately from the production
economics wheel. No external model source or user-supplied expression
is accepted. No runtime network, tenant data, model downloads, GPU
placement or hosted service is required. Econpizza compiles Python
from equations, so the sole allowed model is the literal specification
in this reviewed test. Do not expose that compiler as an input parser.

- [Sequence-Jacobian](https://github.com/shade-econ/sequence-jacobian)
  1.0.0. Solve the entire eight-by-eight local output derivative with
  respect to a levy. Compare to the plugin's implicit derivative around
  the interior steady state. RANK and TANK use independent SSJ simple
  blocks. For each HANK variant share the stationary household Bellman
  block, differentiate its three inputs separately and let SSJ connect
  prices, goods clearing and expectations. This checks composition and
  the aggregate solve. It does not independently validate the micro solver.
- [Econpizza](https://github.com/gboehl/econpizza) 0.6.10. Solve the same
  RANK and TANK equations using JAX derivatives and the stacking solver
  over eight quarters. Compare every output, consumption, inflation and
  rate date at +1 and −2 percentage points of earnings, the latter with
  the quarterly rate floor at −0.001. Confirm the constraint binds. The
  initialization and terminal steady-state rows are not observations.
- Fail on version mismatch, solver failure, nonfinite results, wrong shape,
  or absolute discrepancies over 2e-7 for HANK derivatives and 1e-9
  otherwise. No relative tolerance. All variables are gaps in steady-state
  GDP units or quarterly rate deviations. These are structural, synthetic
  cross-checks, with no speed or empirical-accuracy claim.

The direct wheels are MIT-licensed per their respective distribution
metadata and license files. The dedicated lock includes JAX CPU, Numba
and transitive libraries. It is not approval for redistribution.
Generate from this directory using
`uv pip compile --no-config --python-platform x86_64-manylinux_2_28 --python-version 3.13 --only-binary=:all: --generate-hashes --no-emit-index-url --no-header requirements.in -o requirements.txt`.
SSJ imports Numba without declaring it. The shared NumPy and SciPy pins
match the plugin environment.

## Execution record

BuildBuddy invocation `fa454491-e70a-42e0-b932-69573071cc79` passed the four Econpizza
subcases. Maximum absolute differences were 6.38e-15 and 3.24e-15
for RANK, 2.91e-15 and 1.38e-15 for TANK, respectively for the surcharge
and relief. Econpizza emitted a temporary-file ResourceWarning.
The combined test failed. The tax-only SSJ Jacobian omitted the
Phillips residual from the right-hand side because no path led to it
at fixed endogenous variables. Its dimensions were 16 versus 24 rows
for RANK/TANK and 8 versus 16 for HANK. The revised solve computes
markup and policy shock columns alongside tax to retain all residuals.
Their levels remain zero and only the tax column enters the comparison.

[BuildBuddy invocation 1d5110de-7194-4a29-befd-c1e3bfc7cc90](https://app.buildbuddy.io/invocation/1d5110de-7194-4a29-befd-c1e3bfc7cc90)
passed the revised reference target in 8.6 seconds. The four Econpizza
discrepancies were unchanged. Maximum absolute differences across all
64 entries of the SSJ output Jacobian were 1.11e-16 for RANK, 2.22e-16
for TANK, 8.98e-10 for one-asset HANK and 5.58e-10 for two-asset HANK.
These are rounded diagnostics. The test compares unrounded values.

The SSJ results cover the local equilibrium derivative at a slack policy
floor. They provide no independent solution of the heterogeneous household
optimization problem. The binding floor was tested on Econpizza only
for RANK and TANK. No external HANK nonlinear path or estimation was
qualified. The elapsed time includes both engines and the test harness.
