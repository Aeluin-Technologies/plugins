# GDP volatility and downside qualification

**No stationary GARCH model or Growth-at-Risk pair passed the registered
screen.** The 9.0.0 Arch package estimated all 129 AR(1)–GARCH(1,1)
models. Only 62 met the stationarity and positivity criteria. Every
excluded fit had ARCH plus GARCH weights at the persistence boundary.
Convergence alone is insufficient to infer finite unconditional variance.
Among admissible fits the analytic mean and variance agreed with the
one-step recursions within 1e-7 absolute error.

## Evidence

[Protocol](PROTOCOL.md) hash before fitting
`2d22b7174f5dadb29e7ee147967003e44ee4f5d35a5f590ce9cecb0a747e9056`.
The [trace](trace.csv) reports each decision and all exclusions.
Its persistence column is the fitted sum of ARCH and GARCH weights.
[Scores](scores.csv) use the dates on which all four methods produced
valid forecasts. The following table gives the number of admissible
Arch fits out of 43, lower and upper breaches of its central 90%
interval, coverage, mean 5% pinball loss and mean interval score.

| Cohort | Valid | Below | Above | Coverage | Pinball | Interval score |
|---|---:|---:|---:|---:|---:|---:|
| Eurostat revised FR | 22 | 2 | 0 | 90.9% | 0.228 | 5.549 |
| Eurostat revised EA21 | 20 | 2 | 0 | 90.0% | 0.149 | 3.725 |
| OECD third-edition FR | 20 | 1 | 0 | 95.0% | 0.283 | 6.543 |

All three common samples retained just **one of eight stress dates**,
2020Q1. Realized growth fell below the lower bound of every method then.
Six pairs of separately estimated Growth-at-Risk quantiles crossed during
2020–21. They were excluded without reordering. Only BVAR on revised EA21
and the French OECD editions passed the paired screens, and both outcomes
depend heavily on exclusions.

The [post hoc sensitivity](SENSITIVITY.md) compares each method to the
historical baseline using all available dates for that method.
[Results](sensitivity.csv) show EA21 BVAR pinball loss rising from 0.155
on shared dates to 0.367 on its full sample, worse than the corresponding
baseline at 0.356. Its full-sample interval score also exceeded the
baseline (14.445 vs 13.591). The French OECD BVAR full-sample interval
score was 19.906 versus 19.769 for historical quantiles. The French OECD
Growth-at-Risk pair covered 36 of 41 valid dates, including just two of
six stress dates. On the full 43-date revised FR panel the BVAR covered
38 observations. Only four of eight stress targets were covered.

These are percentage-point diagnostics of the specified models.
Statistical power is limited and conditional Gaussian intervals exclude
parameter uncertainty. Eurostat uses later revisions. OECD uses monthly
editions and the first captured GDP growth from the same vintage as its
denominator. The one-step OECD target quarter had already ended at the
decision cutoff. Neither exercise validates a deployed service.

## Reproduction

The optional [Arch package](https://pypi.org/project/arch/9.0.0/) is
a research comparator for [conditional volatility forecasts](https://arch.readthedocs.io/en/latest/univariate/univariate_volatility_forecasting.html).
Its distribution declares NCSA. Check the wheel's license and third-party
notices before redistribution. No model or source observations are shipped.
The plugin has no runtime dependency on Arch.

The run used CPython 3.13 on macOS, the packages pinned in the separate
[DynamicFactorMQ environment](../dynamic_factor/requirements.txt) and an
isolated Arch wheel. Supply an approved matching Python interpreter as
`$python`, fresh temporary directories `$isolated` and `$out`, and the four
verified Eurostat files with receipts in `$eu` and the two OECD edition
archives in `$fr` as specified by the [protocol](PROTOCOL.md). The optional
isolated wheel lock contains only Arch. Its dependencies NumPy, pandas,
SciPy, statsmodels and packaging are provided by the reference environment.
Run from the plugins repository.

```sh
uv pip install --python "$python" --target "$isolated" --only-binary=:all: --require-hashes --no-deps -r qualification/volatility/requirements.txt
export PYTHONPATH="$isolated:$PWD:$PWD/plugins/economics/src"
export MPLCONFIGDIR="$out/matplotlib"
uv run --no-project --python "$python" python qualification/volatility/reference.py
uv run --no-project --python "$python" python qualification/volatility/study.py "$eu" "$fr" "$out/trace.csv" "$out/sensitivity.csv" > "$out/scores.csv"
```

Regenerate the optional lock from this folder using
`uv pip compile --no-config --python-version 3.13 --only-binary=:all: --generate-hashes --no-deps --no-header requirements.in -o requirements.txt`.
Both local runs produced byte-identical primary scores and traces.
Optimizer tolerances near a persistence boundary may produce different
admission counts with different numerical libraries. The three direct tests
exercise crossed quantile rejection, gaps, pinball loss, interval scoring,
a deterministic fit and the independent variance recursion.
