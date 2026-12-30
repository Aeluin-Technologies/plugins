# Optional gEconpy replication protocol

Run only on the Linux x86-64 isolated BuildBuddy test worker with the
dedicated gecon_pip hub and no network. Use Python 3.13 and the hashes in
requirements.txt. This worker accepts two generated GCN programs only.
Do not load user-authored files. All caches and models are test-local.
Do not distribute the worker or add the engine to the economics wheel.

## Acceptance criteria before execution

1. Check version 2.5.1, parse both optimization problems, keep the unit
   marginal-cost variable, and reject a nonsquare system.
2. Require the candidate to gain exactly two variables and equations
   (fuel choice and price process). Verify the fuel FOC independently of
   labels by requiring an equation that vanishes for two distinct feasible
   factor-price combinations and fails when the import expense doubles.
3. At unit TFP and price, evaluate every derived equation on the analytic
   allocation, including the Euler condition across dates. Require maximum
   absolute residual under 1e-8. Require the engine's declared steady state
   to agree with the analytical allocation within the same tolerance.
4. Redifferentiate after changing only the candidate's cost objective to
   charge the fuel expense twice. The original allocation must then fail
   the changed fuel optimality condition by more than 1e-3.

This is a symbolic and deterministic steady-state replication. No
posterior, empirical data, or cross-country evidence is implied.

## Provenance and isolation

[PyPI version metadata](https://pypi.org/pypi/geconpy/2.5.1/json)
pins the Python-only wheel to SHA-256
`48338c56175d176750c8b26a3c847d357f6afefba87371a54ba0a24d84064b34`.
The inspected wheel contains the GNU GPL version 3 text in
`geconpy-2.5.1.dist-info/licenses/LICENSE`. Its example models are unused.
There is no redistribution clearance for this engine, its bundled models
or the transitive dependency set. Research isolation alone does not grant
one. The isolated test uses our own generated constraints and objective,
without an external calibration or observation file.

The Python 3.13 Linux x86-64 lock contains 63 exact distribution versions
with SHA-256 alternatives. Regenerate with the command in its header and
review every change before fetching binaries. The separate Bazel hub
accepts wheels only. The test target links the standard-library energy
primitives directly to avoid importing the general plugin dependency graph.
The engine uses FAST_COMPILE and CPU binary64. The worker's test directory
contains all writable caches and the short-lived GCN files. Network denial
must also be enforced by the remote execution environment. A test tag alone
does not certify enforcement.

Run the manual target `//qualification/gecon:replication` with the repository's
BuildBuddy configuration and Linux x86-64 target platform. No engine import
is required for the economics installation or its unit tests. The program
compares residuals via symbolic substitution and requests the analytical
steady state through the engine. A supplied steady state is a check of
interoperability, not an independent numerical root search.

The test installs a [CPython audit hook](https://docs.python.org/3.13/library/sys.html#sys.addaudithook)
before the scientific import to reject audited connection, transmission
and DNS calls. It exercises the hook using a synthetic audit event without
opening a socket. This diagnoses unintended Python network calls. Native
code and child processes still require the external worker boundary.

## Replication evidence

The initial BuildBuddy profile failed before model evaluation. ArviZ
Stats 1.4.0 suppressed a missing optional dependency and ArviZ Plots
could not import ecdf. Explicit runfiles for the locked xarray integration
and a direct import probe resolved the failure.

BuildBuddy invocation `3b296d3d-28c7-49cf-bad3-b4eb2a9e95d4` passed the
manual target with the following values.

| Quantity | Baseline | Imported energy |
| --- | ---: | ---: |
| Equations / variables | 11 / 11 | 13 / 13 |
| Maximum absolute residual | 8.882e-16 | 4.441e-16 |
| Maximum supplied steady-state difference | 0 | 0 |
| Derived fuel conditions | 0 | 1 |
| Absolute fuel residual after objective intervention | inapplicable | 1 |

The engine evaluated the steady-state identities supplied in the program.
Only the fuel equation was checked at a second price. The intervened
objective is recompiled, and the changed FOC is evaluated at the prior
allocation. This does not solve a new distorted equilibrium. PyTensor
reported that it ignored the device flag, which was subsequently removed.
The run did not independently verify infrastructure network policies.
