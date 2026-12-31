# Dynare quarterly linear import

## Protocol fixed before execution

Use the official Dynare preprocessor (JuliaBinaryWrappers 7.0.0+0)
in a deny-default sandbox, without Octave, MATLAB or user callbacks.
Take the full Smets–Wouters (2007) replication from Johannes Pfeifer,
revision 26c21f79e4c6a6b19b18e6330edc5b23489907a4, as external input.
Preserve estimation and calibration evidence. Never infer missing parameters.
Test the supported structural fragment with explicit calibration overrides
where required. Reject unconsumed behavior for whole-model conversions.

Require agreement between symbolic Dynare dynamic derivatives and an
independent affine lowering within 1e-9 absolute per element. Require
stationary residuals and policy residuals below 1e-8, strict stability
and determinacy. Check a second, hand-derived example against exact
transition, impact, stationary point, forecasts and shock responses over
eight quarters within 1e-9. Roundtrip through the real preprocessor.
Require GOL compiler acceptance of the emitted scientific plan separately.
A successful differential against Dynare's derivatives does not establish
agreement with Octave policy functions or empirical forecast performance.

## Additional differential protocol, before the independent solve

For the initial-estimate replication, evaluate the full-precision symbolic
residuals from dynamic.json at zero to check intercepts, including model
measurements. Use all sparse named derivative entries to build an independent
finite-horizon recursion with zero terminal deviation. Require convergence
of its transition matrix below 1e-13 in at most 4096 iterations and agreement
with ordered QZ within 1e-8 (maximum absolute error across steady levels,
transition, impact, all eight-quarter one-standard-deviation IRFs and
eight-quarter forecasts from steady state plus 0.01 in each state).
No inference about estimated posteriors, live forecasting or the proprietary
MATLAB runtime follows from this structural comparison.

## Provenance and boundaries

* The [Dynare manual](https://www.dynare.org/manual/running-dynare.html)
  describes parse, check, transform and compute. A local two-equation example
  was run at each stage using `onlyjson`. Parse precedes checks. Transform
  exposes the original and the transformed representation. The first three
  stages were also exercised with `jsonstdout`, which mixed progress output
  and marked JSON. Consume the fixed files from `json=compute onlyjson` in a
  fresh workspace instead. The observed 7.0.0 files under
  `model/model/json/` for `model.mod` are `modfile-original.json`,
  `modfile.json` and `dynamic.json`. Additional outputs are outside the
  supported profile. In particular two parameter derivative files contained
  invalid JSON on the external replication. No parameter derivatives are used.
* [JuliaBinaryWrappers 7.0.0+0](https://github.com/JuliaBinaryWrappers/DynarePreprocessor_jll.jl/tree/DynarePreprocessor-v7.0.0%2B0)
  builds the [official preprocessor](https://git.dynare.org/Dynare/preprocessor)
  at `e4ba46115a6d896b1cdec043bd5612628f7c43a5`. Verified macOS arm64
  cxx11 archive SHA-256 `807482e9f01a142a8106958feedd6430557996939e636370e8b8815636934ec0`
  and [CompilerSupportLibraries 1.4.1](https://github.com/JuliaBinaryWrappers/CompilerSupportLibraries_jll.jl)
  arm64 archive `1ffe64789320a385d76d280080caf408bff319bb35165d7f0fc5fe58fa80c40a`.
  Verified the Linux glibc x86_64 cxx11 archive
  `efea2bf68a84f472a1189cc7d432923ae31341f94be4ac820eebebf4ea0aab40`
  and its binary digest, without running that build. See `evidence.PINS`.
  No executable, support libraries, image or external replication is bundled.
* The [Smets–Wouters US replication](https://github.com/JohannesPfeifer/DSGE_mod/blob/26c21f79e4c6a6b19b18e6330edc5b23489907a4/Smets_Wouters_2007/Smets_Wouters_2007.mod)
  is GPL-3.0-or-later per its header. The preprocessor ships GPL v3 text.
  Keep the source, native output and derived models private. Separate review
  of source obligations, derivative status, GCC runtime and support libraries,
  data, estimators, mode files and any combined image is required before
  redistribution. Process isolation makes no licensing determination.
* [dyno.py](https://pypi.org/project/dynopy/) describes first-order and
  stacked-time solves with .mod imports. [dsgelab](https://pypi.org/project/dsgelab/)
  reports Octave and MMB comparisons and higher-order methods.
  These are candidate external comparators. No third-party solver claims,
  dynamic code generation or automatic model downloads are trusted here.
  See also [Dynare.jl](https://github.com/DynareJulia/Dynare.jl) and the
  [MMB](https://www.macromodelbase.com/). The separate [euro-area exercise](../dsge/README.md)
  uses a different year, jurisdiction and rule. Its extended leads and lags
  and variance declarations exceed this importer profile.

## Controlled use

1. The [private acquisition adapter](../acquisition/README.md) serves opaque
   bytes. From a single host-authorized snapshot use
   `Acquisition.capture(mod_bytes, (("parameters.inc", include_bytes),))`,
   omitting companions for a standalone source. Preserve up to 64 flat
   files and 8 MiB total, including uninterpreted instructions, macros and
   data. No path, URL, credential, tool or callback is accepted in the input.
2. Only inside a separately approved isolated Linux x86_64 guest may a
   supervisor invoke `guest.preprocess(capture)`. It runs a pinned absolute
   executable with fixed arguments, empty private work area, restricted
   environment and 15 second process timeout. This is a guest adapter,
   **not a sandbox**. Require a sealed read-only image, no credentials,
   no network, no host mounts, no further child execution, resource limits,
   per-tenant isolation, output authentication and destruction on timeout,
   cancellation or completion. Only flat named .inc files and explicit
   top-level includes are supported. Other macros and embedded CLI options
   stay in acquisition only. Never invoke generated MATLAB or Octave code.
   No auto-registration, image deployment or live service permission follows.
3. For an independently obtained compute response, construct
   `Evidence(capture, source_digest, executable_sha256, original, transformed, dynamic)`.
   Recheck each producer and file hash against the approved response before
   import. The local SHA checks detect mismatches but do not authenticate the
   producer. Keep all raw evidence and returned recipes under the same access
   restrictions. Each native JSON file is bounded to 1 MiB. Smaller transport
   frames still apply to actual service invocations.
4. `import_model(evidence)` admits quarterly affine systems, scalar normalized
   variables, one lead and lag, first-order IRFs, independent positive shock
   scales and no active instructions. Units and frequency are profile assumptions
   to check externally. Auxiliary variables, correlated shocks, nonlinear
   terms, unknown statements, unrecognized metadata, unsupported simulation
   options and inconsistent Jacobians or intercepts fail. Symbolic strings
   use a bounded arithmetic whitelist. No model code is evaluated.
5. The US replication requires explicit `sw2007_initial=True` and exact source
   SHA-256 `cd2790c33f253d6b8e6205423935642bf9b103a9217bfa261eb75b55be5de9c8`.
   Use the initial values in estimated_params for estimated parameters and
   shock standard deviations, retaining fixed calibrations. In particular
   the eb and eqs scales differ from the shocks block. Preserve the native
   cbeta assignment, priors, measurement mapping, steady-state program,
   estimation and shock decomposition only in evidence. The data and mode
   files were neither acquired nor executed. The default profile rejected
   this file. No full estimation or original Octave or MATLAB run is claimed.
6. Supply `qualify(model, plugin_digest, history_digest, compile_effective)`
   with a trusted host callback to GOL's `science_compile --effective` over
   private pipes. Verify all GOLM obligations at actual effects. A single
   simultaneous action represents residuals R as x = x − R. A separate
   action materializes seven terminal measurements for this replication.
   No control or symbol is dropped to meet the combined action limit.
   The adapter checks exact materialized coefficients and timetable, then
   solves the equations in compiler order with the shared DSGE QZ solver.
   `solve(model)` is an offline reference path without GOL authorization.
   `compare(policy)` independently solves the original Dynare dynamic file.
   The two paths share calibrations and scalar arithmetic.
7. `export_model(model)` emits only the calibrated linear structure and
   supported shocks and simulation settings. The parameterization, priors,
   native code, includes and original tags remain available separately.
   Preserve the returned qualification bytes, fingerprint, losses, diagnostics
   and policy privately. Publication, revocation and release require fresh
   host authorization and all scientific and licensing gates.

## Local observations

Reviewed files ran through the pinned macOS executable in a deny-default
sandbox with isolated writes, no network and no model execution. The Linux
image, private guest transport, deployment, Bronze path and production
publication were not exercised. Python 3.13, NumPy 2.5.4, SciPy 1.18.1 and
Pydantic 2.14.1 were used. The compute outputs for the US case had SHA-256

| File | Digest |
| --- | --- |
| modfile-original.json | `c6b0dc74d7b26390c089794d6d49e09a1527dc0a3d688e95cd38f959f2ed2fa8` |
| modfile.json | `b66f61f2fa81c98ee3213e86bc5b1d67927332d416896285f0e256c473dfcae8` |
| dynamic.json | `665d24177d96713397a2d7298666f633fd42581e9c63700f584f451acd756fa2` |

The first 40-equation GOL attempt exceeded 64 combined ports. Separating
observations gave the order economics.dynare then economics.measure.
The first numeric export failed because Dynare 7 rounded a constant
2.7764350453172209 to 2.77644 in the AST. Named initializations preserved
the original precision. The early GOL compiler also rounded some coefficients
by one binary64 ULP. With roundtrip float parsing the adapter accepts exact
values. Direct reimport through Dynare after export produced identical
stationary points and rules for the two-equation and US cases. The benchmark
with a separate declaration include produced the same policy and a different
fingerprint. A nonlinear product and an unstable AR(1) with persistence 1.04
were separately preprocessed and correctly rejected downstream.

The compiled 40-variable, seven-shock system had maximum Dynare Jacobian
discrepancy 2.67e-15, spectral radius 0.993, stationary residual zero and
policy residual 4.16e-14. The independent recursion converged in 665 steps.

| Quantity | Maximum absolute difference vs compiled QZ |
| --- | ---: |
| Steady levels | 0 |
| Transition | 2.13e-12 |
| Impact | 2.15e-12 |
| IRFs | 5.87e-12 |
| Conditional forecast | 9.53e-14 |

The local compiler SHA-256 was
`86e4e6be6c72e64d39efeba306bd0558145db38703ba511fc4740151d72ef157`.
The qualification used a source pin in place of a deployable artifact.
Hash the concatenation of each economics-relative UTF-8 path, NUL and raw
SHA-256 of its file, sorted dynare/*.py then dsge/equilibrium.py.
This gave `32abc6f6c2aeb1930470e60e3977ab9c1a7149ee02868373fc1819900e394f48`.
The zero-history map uses sorted compact JSON with 0.0 for each endogenous
name, SHA-256 `3ef5cd2e17ccfa296c1d78021c62051bb5dbf68c8463d8b14f5d2ee70752c234`.
The local GOL fingerprint was
`89dfe08020f907b1d858565ef2c92701007a9f692763b7eb70a85563d1c8aa48`.
These observations refer to this run only.

Ten direct tests include 32 generated calibrations with seed 9026. The
checked-in JSON is from our own two-equation source. Five local mutations
were detected by assertions on capture provenance, include admission,
Jacobian tolerance, shock scaling and comparative tolerance. Direct
coverage.py 7.17.0 reported 88% combined statement and branch coverage.
The Linux guest success path and external replication are not fixtures in
the ordinary suite. These checks do not replace Bazel gates or attest
production isolation.
