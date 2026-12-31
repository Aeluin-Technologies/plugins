# Lifetime and public finance reference calculations

## Protocol before evaluation

This optional, offline qualification uses two distinct upstream calculations.

1. [OG-Core 0.25.4](https://github.com/PSLmodels/OG-Core/blob/v0.25.4/ogcore/fiscal.py).
   Compare all six stationary debt quantities for 64 seeded cases, including
   the balanced-budget closure. Also compare eight annual debt transitions
   against `project_debt` at constant growth. Normalize detrended output to
   one. Set interest pass-through to one, premia to zero, and retain an
   interior path without a binding interest floor. Convert each primary
   surplus from opening to closing output units by dividing by 1+growth.
   Include OG-Core's last endogenous spending year in the comparison.
   Test domestic plus foreign holdings and terminal target attainment.
2. [CasADi 3.8.2](https://web.casadi.org/docs/). Rebuild individual lifetime
   welfare in SX and differentiate twice with respect to private saving at
   fixed prices. Given aggregate saving, compute the competitive marginal
   product, annuity return and PAYG benefit. Solve market consistency by
   bracketing saving with endogenous prices in the outer loop, holding
   prices fixed for the individual's derivative. Compare all next capital
   stocks to `project_generations` across persistent tax reforms and
   survival scenarios. Require negative individual curvature and absolute
   Euler derivative below 1e-9. A generation is not a year.

All comparisons use absolute tolerance 1e-10, zero relative tolerance.
Reject nonfinite arrays, incompatible versions and altered OG-Core source.
Keep failures in the record. Inputs are synthetic. Neither comparison is
a calibration, an empirical forecast or validation of a national model.

## Reproduction and scope

From the repository root on macOS ARM64 CPython 3.13, choose a private
temporary directory. The hash file pins the direct artifacts from
[OG-Core](https://pypi.org/project/ogcore/0.25.4/) and
[CasADi](https://pypi.org/project/casadi/3.8.2/) plus the NumPy and Pydantic
imports used by the economics code. Use no-deps deliberately, because
the sole OG-Core module used here imports only NumPy. Its immutable source
is located through package metadata and verified before loading.
OG-Core's initializer eagerly imports plotting, simulation and distributed
components. This profile cannot run its full model or Specifications.
No arbitrary model file, code or expression is accepted.

```sh
work=$(mktemp -d)
uv venv --python 3.13 "$work/venv"
uv pip install --python "$work/venv/bin/python" --no-deps --only-binary=:all: --require-hashes -r qualification/lifetime/requirements-macos-arm64.txt
PYTHONPATH="$PWD/plugins/economics/src" uv run --offline --no-project --python "$work/venv/bin/python" python qualification/lifetime/reference.py
```

The OG-Core wheel carries the CC0 1.0 dedication and CasADi's header
and wheel metadata specify LGPL-3.0-or-later. The latter includes native
libraries with separate terms (see `casadi/include/licenses` in the
wheel). The experiment loads the symbolic core and no optimization
plugin. There is no binary or model redistribution. These pins do not
clear the wheel's full dependency set for distribution or production,
and process isolation alone does not establish licensing independence.

## Local evidence and negative result

The four tests passed on CPython 3.13.15, macOS 26.6.2 arm64, in
a separate hash-pinned uv environment. The earlier networks study
used a numeric fixture. This separate experiment executed the actual
OG-Core fiscal module (SHA-256
`933305f1a297500c09190f7a954c0895a1e140a763dbbf4f8c1ed80d69e7c794`).

| Computation | Cases | Maximum absolute difference |
| --- | ---: | ---: |
| OG-Core get_D_ss against steady_debt, seed 44470 | 64 × 6 quantities | 0 |
| OG-Core D_G_path against project_debt | 3 × 8 years | 7.78e-16 or less |
| CasADi household capital against project_generations | 9 × 8 generations | 1.87e-14 or less |

Debt starts at .90 and targets .85. Revenue is .21 and purchases .20
before the last year. Interest rises from .022 to .036. At annual growth
−1%, 0% and 2.5% the final purchase shares are −.07922435, .00834914 and
.20156188 respectively. **Reject the first scenario for nonnegative
purchases.** It agrees numerically because the debt recurrence accepts
the implied surplus. OG-Core sets the last spending level. Feeding it
back to the plugin tests the debt law only, without an independent
check of the policy closure. No OG-Core SS or TPI equilibrium was run.

For survival .60, .85 or 1.00 and payroll taxes 0, .10 or .30 after
two generations with .10, the maximum absolute individual marginal
utility residual was below 8.81e-13. Initial capital is .25, capital
share .33, discount .80, workers one and efficiency growth 1% per
generation. Price-taking individual curvature was negative at evaluated
points. CasADi differentiated the objective, while a bounded Python
bisection solved the scalar condition. This does not qualify a general
CasADi nonlinear program or establish uniqueness in other models.
