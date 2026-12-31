# Nested quarterly selection protocol v1

Freeze before fitting. Reuse the GDP capture in
[the Eurostat receipt](../economics/receipts.csv), SHA-256
`7188d18a1dde6240a50dccd30cfce9901b494e5faf95e78a088cea38de6d288b`.
Run FR and EA21 separately. Use quarterly chain-linked, seasonally and
calendar adjusted real GDP growth in percent, 100 × (level / lag − 1),
starting 2001Q1. This is a new selection experiment on previously
examined **revised** series. It cannot establish real-time accuracy,
historical release availability or a blind holdout.

## Design

1. Call the unmodified public univariate outlook once with eight steps
   per completed origin 2015Q1–2025Q3. Supply the expanding history up
   to and including that origin. Score only target dates up to 2025Q4.
   Never use subsequent observations to fit a weight, fill a gap or
   choose a hyperparameter. Include the same final 16 observed target
   quarters at each horizon. For each inner target and horizon h, refit
   the BVAR on the history ending h periods before that target.
2. Independently regenerate each distinct needed history with the same
   public univariate BVAR estimator, 500 paths, eight steps, seed 0.
   Check the returned weight against the minimum of squared errors on
   the closed unit interval. Require agreement within 1e-9 absolute for
   weights, component points, combined points and central 90% BVAR
   bounds. Persistence means the last observed quarterly growth rate.
   A weight of one selects the BVAR. Do not construct a mixture density.
3. Require abstention on the entire eight-step invocation when a
   nonfinite or ≤−100% growth draw occurs at any step of any required
   fit, including inner fits. Report distinct offending histories,
   affected outer origins and omitted cells. Reject unexplained errors
   and fail if any invalid invocation returns forecasts. When fewer
   than 16 pairs are available or the sum of squared component differences
   is at most 1e-12, require no estimated weight and no combination.
   Check these boundaries and support errors with deterministic tests.
4. For each geography, horizon and target regime (all dates, stress
   2020Q1–2021Q4, remaining regular quarters) retain eligible counts,
   abstentions, mean weight and matched point RMSE, MAE and signed
   bias (forecast minus observed in percentage points). Compare the
   combination to persistence and univariate BVAR mean. No clipping,
   imputation, replacement forecasts, or omission of unsuccessful cells.
   At least 16 paired predictions and coverage of at least 80% of
   planned dates are required for an aggregate comparison. Require
   strictly lower RMSE than both components for a descriptive pass.
   Underpowered cells remain inconclusive. Regime cells are descriptive
   only. Report errors on matched dates even if the screen is ineligible.
   No general model ranking, statistical significance, approval or
   recommendation follows. Simultaneous failures can bias the sample.

Bound execution to one process and one numerical thread. Keep raw
data, fitted paths and individual observations outside the repository.
