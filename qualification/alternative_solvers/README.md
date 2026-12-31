# Alternative DSGE kernels

## Protocol registered before execution

Run only in manual offline test actions. No incoming Python, model language, pickle, result archive or third-party examples enter these kernels. Pin exact source and license bytes by Git commit and SHA-256, confirm numerical source parity against the associated release wheels, and verify the assembled test module before import. Test rejection of changed bytes and nonfinite or malformed outputs. Qualification applies to the selected mathematical functions alone.

1. For income x with persistence 0.8, shock coefficient 0.01 and demand y satisfying (1+c)y = 0.6 E[y(+1)] + x, use costs c = 0 and 0.25. Require the plugin, dyno.py time iteration, dsgelab Klein and Dolo ordered QZ to match the first 20 analytical demands 0.01 × 0.8^t / (1+c−0.48), starting at impact. Require dsgelab to reject the unit-root variant. Check whether Dolo's reported eigenvalue magnitudes recover a pure two-dimensional rotation scaled by 0.8. Retain any discrepancy as a limitation on reuse.
2. Run the existing pinned US Smets–Wouters 2007 initial-estimate replication through the official Dynare preprocessor in compute-only mode. Pass its validated affine rows to the economics solver. Compare against dyno.py time iteration with a maximum of 4096 steps and tolerance 1e-13, and dsgelab's Klein solver on a lag-companion pencil. Independently recover the surprise impact from each policy matrix and compare transitions, impacts and all eight-quarter responses for all 40 variables and seven shocks. Require maximum absolute errors below 1e-8, strict stationarity and finite values. This prior US replication is distinct from the 2003 euro-area model. No empirical forecasts or new estimation are implied.
3. For PyDSGE check the binding-duration search on a prescribed shadow path 1 + x × 0.8^t, with a zero floor and no endogenous rate feedback. Test immediate binding, no binding and a spell extending past the search horizon. Require exact agreement with a direct scalar crossing oracle or explicit nonzero failure flags. This cannot validate the full complementarity problem.

Use 1e-8 absolute error for all positive numerical comparisons. Record rejection or failure separately from passing results.

## Source review and integration decision

The test targets use the existing Python 3.13, NumPy and SciPy environment. Run `//qualification/alternative_solvers:test_source` for rejection checks and `//qualification/alternative_solvers:replication` explicitly on Linux x86-64 with `--test_output=all` for the differential. Only the latter needs the external files. [The test repository rule](repositories.bzl) names each commit, inclusive source lines and SHA-256 for the complete file and license. A separate digest covers the generated 21,162-byte module, which includes all four notices. The selected Python source files and licenses matched their release wheels byte for byte during review. Wheels were inspected as archives without running installers. The build downloads from the pinned repositories and does not require the wheels.

| Release and license | Numerical evidence sought | Gate for broader use |
| --- | --- | --- |
| [dsgelab 1.0.0](https://pypi.org/project/dsgelab/1.0.0/) · MIT | [Klein solver and shock loading](https://github.com/GustavoHM/dsgelab/blob/eefaf9e4e94d070bc05642526f0f8987389787fd/src/dsgelab/klein.py#L83) for state and jump systems. No derivative routines. | Python ≥3.11, NumPy ≥1.24 and SciPy ≥1.10 fit the numerical environment. Its [optional symbolic importer](https://github.com/GustavoHM/dsgelab/blob/eefaf9e4e94d070bc05642526f0f8987389787fd/src/dsgelab/dynare.py#L1) needs SymPy, translates lags and shocks into auxiliary states, refuses includes and external functions, and skips simulation, estimation and MATLAB commands. A model import cannot establish script equivalence. |
| [dyno.py, distributed as dynopy 0.1.15](https://pypi.org/project/dynopy/0.1.15/) · BSD-3-Clause | [Time iteration](https://github.com/EconForge/dyno.py/blob/a089b0e9e8c01d1976d1a5b43d28f49e5f44fd1c/src/dyno/solver.py#L253) with its own exception and NumPy solve. The generated module postpones annotation evaluation. | Python 3.12–3.14 fits. The full parser, templating and display stack remains outside the lock. [DynareModel emulation](https://github.com/EconForge/dyno.py/blob/a089b0e9e8c01d1976d1a5b43d28f49e5f44fd1c/src/dyno/dynare/model.py#L36) depends on the optional Python preprocessor binding. Neither that route nor DynoModel's own import was run. Convergence alone cannot establish determinacy. |
| [Dolo 0.4.9.20](https://pypi.org/project/dolo/0.4.9.20/) · BSD-2-Clause | [Ordered real QZ helper](https://github.com/EconForge/dolo/blob/d782336b92e510d2b025878159f852e08f3c96a5/dolo/numeric/extern/qz.py#L8) on a pair of scalar roots and a complex conjugate pair. | Full release requires Python ≥3.9 and <3.12, pandas <2 and xarray <2023. Only this helper runs outside the declared interpreter range. No Dolo YAML model, perturbation or global method was run. |
| [PyDSGE 0.2.6](https://pypi.org/project/pydsge/0.2.6/) · MIT | [Binding search](https://github.com/gboehl/pydsge/blob/eae6d6d977e890ace13058961f731251b3376484/pydsge/engine.py#L268) on supplied coefficients. The three functions retain their bodies and omit Numba decorators. | No Python range declared in wheel metadata. Numba, grgrlib, emcwrap, econsieve and the remaining closure lack a reviewed full lock here. [The parser](https://github.com/gboehl/pydsge/blob/eae6d6d977e890ace13058961f731251b3376484/pydsge/parser.py#L577) includes pickle loading and expression evaluation. Keep external archives and model text away from these paths. No JIT, endogenous regime solution, estimation or package import was run. |

For the US model let L, C, F and D denote lag, current, expected lead and innovation coefficients. The companion state is the stacked pair of lagged and current variables. The Klein pencil uses left blocks `[[I,0],[0,F]]` and right blocks `[[0,I],[-L,-C]]`. State transition and jump loading must agree. Time iteration instead solves `F P² + C P + L = 0` directly. Both use the same test adapter for surprise impacts, solving `(C + F P) H = -D`. Only the synthetic example exercises dsgelab's own shock loading. This distinguishes solver agreement from a second test of translation or shock conventions. The comparison shares the [plugin's official preprocessing and model admission](../../plugins/economics/src/galadril_plugins/economics/dynare/README.md). It does not execute Dynare's MATLAB or Octave solver.

The [Pfeifer SW07 replication](https://github.com/JohannesPfeifer/DSGE_mod/blob/26c21f79e4c6a6b19b18e6330edc5b23489907a4/Smets_Wouters_2007/Smets_Wouters_2007.mod) declares GPL-3.0-or-later. Dynare ships GPL v3 text. The model and preprocessor stay in external test inputs. Neither those files, generated equations, numerical excerpts nor fitted data enter the plugin wheel. Distribution of source, binaries or generated artifacts requires separate review of applicable notices, terms and source obligations. Results use synthetic inputs and public replication coefficients only. They convey no right to reuse observations or confidential vintages.

### Review archive identities

Each archive below was used only for source comparison. The hashes identify what was inspected independently of the runtime source lock.

```text
eb7e960d0d73c4f35f4b06c92b7f105739fc56b1bf2e74297e8ec913d67ce332  dolo-0.4.9.20-py3-none-any.whl
aef8851167b7e17fc0b2b3f0ae392619cb293d14c895a84c84926614371052e8  dsgelab-1.0.0-py3-none-any.whl
4b9a3a1a02856e4ee31ba13318200e48b1d422e81f7755bca9c97c6e8ffcdd4f  dynopy-0.1.15-py3-none-any.whl
e5719514b2d0aa6f1c0d4838da7c893d9ba1f74d902a9d4ae50620e28bc1c717  pydsge-0.2.6-py3-none-any.whl
```

## Results

BuildBuddy invocation `b03d5154-3cbc-4fd2-ae97-69e59c60714c` passed both targets. The two rejection tests cover source substitution, NaN and a broadcastable shape mismatch. Each US comparison covers 1,600 transition entries, 280 impact entries and 2,240 impulse responses. Both candidates met the registered threshold on the full arrays. The plugin and all three linear kernels also recovered both synthetic demand paths. Klein rejected the unit-root example. PyDSGE matched the five in-range spells (0, 0, 1, 3 and 7 quarters) and returned failure flag 2 for the eleven-quarter spell beyond the eight-quarter grid.

Invocation `0a77d220-2bf4-4e0d-bc63-ac3a5c54730d` captured the numerical report. The largest absolute demand error across both parameter values and all four implementations was 7.8410e-16. The US maximum absolute errors were as follows.

| Kernel | Transition | Impact | Impulse response |
| --- | ---: | ---: | ---: |
| dsgelab Klein | 9.7344e-13 | 1.3645e-13 | 2.2693e-13 |
| dyno.py time iteration | 2.1333e-12 | 2.0520e-12 | 5.8689e-12 |

**Negative finding.** Dolo's helper reported magnitudes `[0, 0]` for eigenvalues ±0.8i. It computes ratios of diagonal entries of a real generalized Schur form, which omit the off-diagonal terms of the two-dimensional block. This observation was registered separately from the pass gates. Do not use this output to admit or reject an equilibrium with complex roots. The two US kernels provide corroboration for the fixed linear fragment only. Keep the official import, stationarity and determinacy checks. No full-library substitute for Dynare was established.
