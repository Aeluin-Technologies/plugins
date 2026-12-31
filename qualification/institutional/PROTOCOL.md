# Spring AMECO comparison protocol v1

Frozen before fitting the plugin BVAR. The 2023–26 AMECO archive was
previously used to score Commission forecasts versus two elementary
benchmarks. Its outcomes are known. This is a fixed specification
retrospective comparison, with no fitting or selection on forecast errors.

## Design

* Spring releases in 2019–25, real annual GDP growth for France, plus
  a separate fixed EA20 exercise starting 2023. No moving-membership
  proxies. Match the current and next calendar years to the estimate
  in the spring archive immediately after each target, through 2026.
  No repeated truth vintages, latest-data substitution or interpolation.
* Use annual AMECO volume series REGION.1.1.0.0.OVGD, in national
  reference volumes for France and Germany and the fixed EA20 weighted
  series for the euro area. Always calculate 100 × (level / prior level
  − 1) inside a single edition. A change of reference year between
  releases cannot change how the ratio is computed.
* Information boundary is the close of the dated spring release day.
  Inputs are historical levels 1995 through release year minus one only,
  taken from that same archive. Exclude an origin when the GDP member's
  date is later than the listed archive date. No later archive may supply
  missing input. The originating institution's internal information
  cutoff is not observable from this file. No claim that these reconstructed
  predictions could have been issued before public dissemination, or that
  either forecaster used identical auxiliary information.
* Forecast the first variable using the existing plugin BVAR(1) with
  historical annual growth of France and Germany for the France exercise,
  EA20 and France for the EA20 exercise. Germany provides a large trading
  partner with a long national series. France provides a large constituent
  of EA20. Each origin uses an expanding sample of 1996 through the last
  complete year. Seed 0, 500 paths, two annual steps. Point forecast is
  the arithmetic mean of simulated growth. Exclude an entire origin if
  any draw is nonfinite or at or below −100%. No retry, clipping or tuning.
* Compare to last complete year growth held fixed and the same spring's
  Commission projection. Both must match the model target and truth.
  Exclude ambiguous or missing inputs. Record unavailable pairs explicitly.
  Postdated or corrected archives can supply later estimates as labelled
  archival outcomes, never as historical inputs.
* For every geography and horizon, report matched count, signed mean
  error (forecast minus subsequent estimate), MAE, RMSE and BVAR empirical
  CRPS and central 90% coverage. CRPS includes self-pairs and the interval
  uses linearly interpolated empirical quantiles. Report the two point
  forecasts as degenerate distributions for CRPS. Descriptive point screen
  needs three matches, 80% of all planned cells with observed targets, and
  BVAR RMSE lower than both comparators. Density screen needs the same
  counts, coverage ≥80% and CRPS lower than both point masses. Sparse
  cohorts remain inconclusive. Keep each prediction and failure including
  pandemic observations. No pooled rankings or significance claims.
