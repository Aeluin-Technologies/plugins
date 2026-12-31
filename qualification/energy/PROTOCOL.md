# French imported fuel comparison, protocol v1

Frozen before fitting or inspecting observation levels. Use the detailed
2025-Q4 release from INSEE dated 27 February 2026. All series are France,
quarterly, CVS-CJO, base 2020, billions of euros. The production quantity
is the total chain-linked production by branch. Do not use value added or
GDP. Divide each import implicit deflator by the gross output implicit
deflator, using current-price values over matching chain volumes. The
primary input is the C2 coke and refined petroleum import proxy. Repeat
with broad DE imports as sensitivity only. DE includes extraction,
utilities, water and waste. Neither directly measures industrial fuel use.
Never sum chain volumes. Require exactly one positive finite matched row
per quarter 1995-Q1 through 2025-Q4, from the pinned four workbooks.

Fit the frozen energy.compare estimator through 2019-Q4 (100 quarters).
Evaluate one-step log production forecasts on all 24 subsequent quarters
including the pandemic and the energy crisis. No post-fit exclusions,
rolling parameter selection or forecast-time observation of current price.
Report baseline, candidate and persistence MAE, RMSE, bias, Gaussian CRPS
and nominal 90% coverage where admissible. Preserve rejection diagnostics.
This is a fixed-vintage holdout, not a reconstruction of past information.

First test logged levels. The stationary model with iid TFP is also
tested on deviations of log production from a deterministic linear trend
fitted only on training dates and extrapolated unchanged. Keep relative
prices in logs in both cases. Treat this distinct specification as a
sensitivity, not a replacement for a failed levels test. Use all four
cells even if C2 fails. Reject nonstationary, unidentified or non-interior
estimates under the plugin restrictions. Report the unrestricted ARX
lag and price slopes for diagnosis even when the structural inversion
fails. For predictive acceptance require lower RMSE and MAE than both
comparators on primary logged levels. No causal calibration is admissible
without a credible external price instrument or other independent evidence
of exogeneity and a mapping from the fuel proxy to imported intermediate
use. A numerical holdout win does not meet those requirements.
