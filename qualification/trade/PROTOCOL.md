# FIGARO domestic, bilateral and trilateral comparison

Specify before solving. Use the same 2023 current basic prices in millions
of euros throughout. Freeze Eurostat naio_10_fcp_ii4 by supplier country
and separately by purchaser country. Use France and Italy and, if its two
slices pass the same checks, Germany. No inference to the euro area as
a whole. Check the original French aggregation against the frozen wheel.

1. Accept only the reviewed UTC release and six payload digests. Check the
   69 uses, 64 supplier industries, 50 territories and destination-only DOM
   accounting rows. Reject missing values. Compare mirrored intermediate and
   final sales cell by cell at source precision of EUR 1,000. Do not truncate
   signed inventory changes. Drop U only if its sales and input column vanish.
2. Recover gross output by industry from all uses of national supply.
   Independently sum intermediate purchases from all origins plus B2A3G,
   D1, D21X31 and D29X39. Reject differences above 3.327 M EUR per industry,
   the worst-case sum of half-unit rounding errors from 3,450 sales and
   3,204 cost cells. Carry the observed discrepancy separately. No fitting
   or balancing adjustment. Reject negative modeled intermediate flows,
   zero gross output and maximum input coefficient column sum >= 1.
3. Compare 20 NACE sections per country for FR, IT, FR+IT and FR+IT+DE.
   Also solve FR+IT at 63 industries each, within the wheel's 128-node cap.
   Keep the same countries for the aggregation comparison. Aggregate
   transactions and output first and then calculate technical coefficients.
4. Conditional demand experiments in M EUR of output by producing industry
   are FR:D35 +1, IT:D35 +1, IT:C29 −1 and the joint FR:D35 +1 / IT:C29 −1.
   Skip only shocks outside each network. Broad aggregation maps C29 to
   all manufacturing, which also changes the composition of that shock.
   D35 alone forms D, making the two energy experiments cleaner comparisons.
   Neither experiment is a supply interruption. External final demand and
   exports to excluded economies are exogenous. Outside intermediate imports
   respond proportionately to modeled output, with no external feedback.
5. Compare the wheel's direct solve to independent repeated upstream
   propagation for at most 512 rounds. Require a geometric remainder
   bound below 1e-12 M EUR and maximum absolute difference, equation
   residual, signed superposition error and change-account discrepancy
   each below 1e-10 M EUR. External imports plus primary inputs including
   product taxes and the measured rounding wedge must exhaust the shock.
   Verify nonnegative production response to positive shocks and the reverse
   for a purely negative shock. Report total and national effects, external
   imports and mirrored intermediate sales. Preserve failed specifications
   without data-dependent substitutions. These are accounting tests without
   causal identification, parameter estimation or forecasting validation.
