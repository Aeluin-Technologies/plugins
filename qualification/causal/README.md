# Causal estimation on a common intervention

## Protocol fixed before execution

Test an isolated research environment, outside the distributed wheel. The
question is the mean change in Y on setting continuous D from 0 to 1.
Compare the same 4096 rows, observed pretreatment Z, graph Z → D, Z → Y,
D → Y and identical information in each fit. Take the Cartesian product
of Z, U and E in {-1, +1}, repeated 512 times in complete blocks. Set

    D = 1/2 + Z/4 + 3U/4
    Y = 3D + Z + E/4

The exact finite population mean of Y(1) − Y(0) is 3 with no modification
by Z. Omitting Z gives slope 3 + Cov(D,Z)/Var(D) = 3.4. This intentional
negative control must differ from the oracle by at least 0.3. Check both
quantities independently by exact arithmetic. Neither arm extrapolates
beyond a stratum's observed range. Interior support still requires the
declared linear model. Repeated cells are quadrature weights, so sampling
independence and inferential coverage are outside this check.

* Use [DoWhy](https://www.pywhy.org/dowhy/v0.14/user_guide/causal_tasks/estimating_causal_effects/index.html)
  through Amarth's DowhyEstimator with backdoor linear regression, the
  declared DAG and refutation disabled. Require adjustment Z and absolute
  error at most 1e-9.
* Use Amarth's EmbeddingConfounderEstimator, the same DAG, Z as
  modifier and continuous treatment with contrast (0, 1). The adapter
  uses [EconML LinearDML](https://econml.azurewebsites.net/_autosummary/econml.dml.LinearDML.html)
  with two seeded LightGBM nuisance folds. Require conditioning on Z,
  absolute mean and modifier slope errors at most 0.08 and refusal when
  requesting D = 1.25, outside the range for Z = −1.
* Use [DoubleMLPLR](https://docs.doubleml.org/stable/api/generated/doubleml.plm.DoubleMLPLR.html)
  as a separate partially linear comparator, with Z as the only control,
  linear nuisance regressions, two fixed equal folds of complete blocks
  and partialling out. Require absolute error at most 1e-9. No second
  identification claim is implied by using a different estimator.

Fail on non-finite results, changed versions, missing providers or changed
adjustment. Preserve failures and run each fit twice to check repeatability
at 1e-9 absolute tolerance. Agreement from these shared assumptions and rows
does not supply independent evidence. No model selection, live intervention
or Amarth cooperation study is part of this test.

## Local result

Both runs passed the fixed numerical criteria. Point estimates are rounded
to 12 decimal places. The omitted-variable slope was exactly 17/5, and
Amarth refused the contrast exceeding the observed conditional range.

| Quantity | Exact | Fit 1 | Fit 2 |
|---|---:|---:|---:|
| DoWhy adjusted slope | 3 | 3.000000000000 | 3.000000000000 |
| EconML mean contrast | 3 | 3.016458802060 | 3.016458802060 |
| EconML modifier slope | 0 | 0.000141990169 | 0.000141990169 |
| DoubleML partial slope | 3 | 3.000000000000 | 3.000000000000 |

EconML retained a positive mean error of 0.01646. It used the existing
Amarth nuisance models and fold allocation. DoubleML used linear learners
and balanced folds. The exercise cannot rank algorithms. DoWhy warned
about pandas' deprecated copy argument and passing an EconML estimator
by name. EconML warned about the deprecated linear_first_stages option.
Recheck the adapters on upgrades. Only DoWhy and EconML were executed
through Amarth. DoubleML was an external reference, with no change to
the runtime, the SDK, production dependencies or the decision policy.

## Reproduction

The test used CPython 3.13.15 on arm64 macOS and the existing Galadril
research environment. Use the [Galadril lock](https://github.com/Aeluin-Technologies/Galadril/blob/05eb83fbb9cf0abde42a00a83d5693b190f19dd7/uv.lock)
with Amarth at that revision. The exercised
[estimation adapters](https://github.com/Aeluin-Technologies/Galadril/tree/05eb83fbb9cf0abde42a00a83d5693b190f19dd7/platform/amarth/src/amarth/estimation)
and hypothesis implementation were unchanged in the working tree.
[study.py](study.py) checks the direct numerical package versions including
DoWhy 0.14, EconML 0.17.0, LightGBM 4.7.0 and scikit-learn 1.9.1.
[optional.txt](optional.txt) pins the three additional PyPI wheels by
SHA-256. Prepare them separately, before the offline experiment. Use an
approved wheelhouse or the public index during preparation only.

Run in this directory with GALADRIL pointing to the locked checkout and
its already prepared environment. The local macOS run used the OpenMP
library shipped with scikit-learn to load LightGBM.

```sh
profile=$(mktemp -d)
python="$GALADRIL/.venv/bin/python"
uv pip install --python "$python" --target "$profile" --no-deps \
  --only-binary=:all: --require-hashes -r optional.txt
export PYTHONPATH="$GALADRIL/platform/amarth/src:$profile"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
if [ "$(uname -s)" = Darwin ]; then
  export DYLD_FALLBACK_LIBRARY_PATH="$GALADRIL/.venv/lib/python3.13/site-packages/sklearn/.dylibs"
fi
uv run --offline --no-project --python "$python" python reference_test.py
```

Installed wheel license files identify DoWhy, EconML and Plotly as MIT,
DoubleML and Seaborn as BSD 3-Clause. These local results use generated
rational inputs only. No package artifacts, external data or replication
programs are distributed here. Dependency redistribution and empirical
causal inference are outside the evidence.
