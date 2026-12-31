# Annual co-simulation protocol

Freeze before computing results. This is a conditional accounting experiment
for France from 2025 through 2055. Use the existing [Eurostat profiles](../../plugins/economics/src/galadril_plugins/economics/networks/README.md)
and no new source data. Start at the end of 2024 with gross debt equal to
112.6% of GDP. Combine both EUROPOP2023 paths with 3% or 4% nominal
interest and feedback coefficients 0 and 0.05. Use 75% employment, wage
replacement of 50%, annual productivity growth of 1% and a 2% GDP
deflator growth rate. Assume 2.5% nominal GDP growth in 2025 because
the population extract starts then. These are assumptions even for elapsed
years. They do not reconstruct French law, forecast outcomes, or identify
a causal effect.

Use lagged debt above its 2024 ratio to adjust a reference payroll rate
of 27% symmetrically. A 10 percentage point excess at coefficient 0.05
raises the rate by half a percentage point. Payroll is 55% of GDP.
The public budget funds exactly the gap between pension promises and
levies. A surplus flows back to the treasury. Assume a primary surplus
outside this transfer of 0.5% of GDP. No other stock-flow adjustments.
This keeps the scheme out of the remaining budget to avoid double counting.
Abort an infeasible case. Never clip rates, change the scenario in flight,
or substitute a successful run for a failed one.

Run two autonomous engines over an explicit GOL time contract. Julia
sets the annual financing gap and Python advances debt. Only immutable
prior-year debt can cross back to the levy rule. Compare every year with
a separate nominal ledger at 40 decimal digits. Require maximum absolute
differences in the debt ratio and transfer ratio below 1e-11, exact
clock and scenario alignment, finite values and budget closure. Preserve
both directions of change, report the final ratios and maximum error,
and compare all eight cases without ranking policies. Require rejection
of stale replies, mismatched history, missing pins, same-period feedback,
altered action order and a changed native implementation before admission.
Require an identical second replay within one pinned environment.
