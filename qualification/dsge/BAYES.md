# Model 1002 monetary-shock uncertainty

## Protocol fixed before fitting

Use the [headless Julia profile](../julia/README.md) with the same ss10 model and [FRBNY source commit](https://github.com/FRBNY-DSGE/DSGE.jl/tree/c09dfe881f8809f65b8c0f08a761ec6cc456a6fb). Estimate one structural innovation scale, holding all other coefficients at their fixture values. This is a finite Bayesian model with an explicit discrete prior on the standard deviation of the unexpected monetary shock `σ_r_m`. Use probabilities (0.25, 0.50, 0.25) at (0.119, 0.238, 0.476), half, equal to and twice the fixture calibration. The prior centers on the log scale. It is an experiment-specific choice, distinct from the original continuous RootInverseGamma prior. Keep anticipated shock variances unchanged as prescribed by the [ss10 measurement rule](https://github.com/FRBNY-DSGE/DSGE.jl/blob/c09dfe881f8809f65b8c0f08a761ec6cc456a6fb/src/models/representative/m1002/measurement.jl#L359). Initial state and covariance are zero at 2015Q4, a restrictive initialization that may influence the estimate. Preserve the solved model's deterministic intercept and use the observed rate level. Apply no demeaning, detrending or lower bound.

Use calendar-quarter means of the daily effective federal funds rate for 2016Q1–2018Q4. Convert from annual percentage points to quarterly points by dividing by four, following the [observable](https://github.com/FRBNY-DSGE/DSGE.jl/blob/c09dfe881f8809f65b8c0f08a761ec6cc456a6fb/src/models/representative/m1002/observables.jl#L168). Treat all other series as missing. Withhold 2019Q1–Q4 from the Julia process entirely. Rebuild and solve each parameter setting in Julia, integrate out latent states with the native Kalman likelihood, normalize with the prior, and calculate the four-quarter mixture of Gaussian forecasts for all 19 observables using the law of total variance. No random draws or MCMC convergence assumptions enter.

Independently use the Python fixture transition and measurement matrices and direct joint-Gaussian conditioning by Cholesky factorization. Require every component's log likelihood, posterior probability, posterior mean and standard deviation of the parameter, log evidence, and all 76 means and 76 standard deviations to agree to absolute error ≤ 1e-8. Require finite values, canonical dimensions and ordering, positive weights summing to one within 1e-12 and nonnegative scales. Reject malformed or duplicate rows. At the baseline scale verify conditional means and standard deviations independently against the plugin's QR projection. Evaluate fixed-origin 2019 annualized-rate mean forecasts using MAE and RMSE in annual percentage points against fixed ss10 and a last-observation forecast. Compare marginal log scores of the exact Gaussian mixture and fixed model using annual percentage points. Retain unfavorable comparisons. Four observations and a single release snapshot provide no acceptance test of real-time performance, identification or policy effects.

## Historical inputs

The daily source is the [Board of Governors H.15 effective rate via FRED](https://fred.stlouisfed.org/series/DFF). The [bounded CSV](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFF&cosd=2016-01-01&coed=2019-12-31) had SHA-256 `2ddd7fe376ebf4760937d6960c784ddafde546c7daddd6b7dd55f9dd8443a515`. The [New York Fed EFFR CSV](https://markets.newyorkfed.org/api/rates/unsecured/effr/search.csv?startDate=2016-01-01&endDate=2019-12-31) had SHA-256 `384f40226075d463306d7c9be9dfdc388ece243bf17e7d965ba4bd64f0de22c8`. All 1,461 DFF calendar days matched using the latest available EFFR and initializing the 2016 New Year closure with DFF's 0.20%. Only derived quarterly totals in basis-point days are retained. The source files are external. This reconstruction retains full precision on quarterly averages. It does not assert identity with rounded quarterly FRED API responses. The downloads do not establish original release vintages. Dates and held-out comparisons are retrospective.

## Python checks and retrospective holdout

The Cholesky oracle agreed with the plugin's independent QR projection at the baseline scale within 7.11e-15 on all forecast means and 1.78e-15 on standard deviations. The finite prior's log evidence was −7.292898 with rates in quarterly percentage points. The resulting posterior mean of the unexpected shock scale was 0.372697 and the posterior standard deviation 0.127034.

| Scale | Prior mass | Joint data log likelihood | Posterior mass |
| ---: | ---: | ---: | ---: |
| 0.119 | 0.25 | −8.856844 | 0.052327 |
| 0.238 | 0.50 | −7.633823 | 0.355556 |
| 0.476 | 0.25 | −6.430655 | 0.592117 |

The largest mass occurs at the upper end of the support. As an exploratory check after fitting, multiplying the same likelihoods by a uniform prior gives a posterior mean of 0.401821, while weights (0.10, 0.80, 0.10) give 0.303176. The estimate is prior-sensitive. A single observed rate series cannot separate all shocks, and the known-state initialization may transfer an initial rate discrepancy to inferred volatility.

| Quarter | Observed annual rate % | Predictive mean % | Predictive SD, pp |
| --- | ---: | ---: | ---: |
| 2019Q1 | 2.401778 | 2.621631 | 2.176922 |
| 2019Q2 | 2.397363 | 2.897184 | 2.845883 |
| 2019Q3 | 2.192174 | 3.065412 | 3.124012 |
| 2019Q4 | 1.645652 | 3.167743 | 3.246508 |

| Forecast | MAE, pp | RMSE, pp | Mean marginal log density |
| --- | ---: | ---: | ---: |
| Posterior mixture | 0.778751 | 0.918894 | −1.994087 |
| Fixed ss10 | 0.839398 | 0.979247 | −1.949187 |
| Persistence | 0.240329 | 0.314326 | No density specified |

The mixture reduced point errors relative to fixed ss10 but scored worse on predictive density. Persistence achieved the lowest errors. The model overpredicted the rate in every quarter and did not anticipate the late-2019 decline. These forecasts are conditional on the restricted prior, the chosen presample state and the latest historical series. No other US data were used for conditioning. The results do not reproduce the New York Fed's full information set, posterior sampler or published forecasts.

## Native execution evidence

[BuildBuddy b1146651](https://app.buildbuddy.io/invocation/b1146651-3310-4ea1-bf92-1173502785d8) passed `//qualification/dsge:frbny_bayes` in 114.6 s and `//qualification/dsge:test_bayes` in 1.2 s. The Julia worker rebuilt ss10 three times, changed the scale through the model parameter API and verified each resulting innovation variance. The maximum absolute discrepancy against independent Python conditioning across 161 values was 1.439e-13. This covers three log likelihoods, three posterior probabilities, three posterior summary values and 152 predictive moments. Marginal scores and holdout errors use the verified Python component distributions. No package lock, wheel or tenant runtime changes are required.
