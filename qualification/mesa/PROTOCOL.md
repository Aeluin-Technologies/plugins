# Mesa activation protocol

Use the wheel's fixed 2023 French FIGARO table with one representative
firm per section A–T. No stochastic firm parameters. In each of 16
discrete planning rounds sustain an additional EUR 1,000,000 of final
orders for D, zero for other firms. Start all incremental plans at zero.
Each customer requests input from each supplier in proportion to its
existing production plan using published basic-price coefficients. Round
each nonnegative supplier-customer order to the nearest euro, halves up.
Firms plan to meet all orders. Do not mix the rounds with calendar quarters.

Compute one independent reference by distributing orders from a frozen
vector of customer plans using integer quotient and remainder. Check
Mesa 3.5.5 two-phase activation in forward and reverse registration
orders and shuffled activation with seeds 17 and 9026. Require exact
equality of every firm plan at every round, one decision and one update
per firm per round, and exact order and value replay under identical seeds.
Report maximum absolute error, first differing round, mismatch count and
the aggregate plan at the last round. Log actual decision order and plans.

As a negative control let each firm install its new plan immediately, with
no barrier. Require at least one deviation from the frozen reference and
at least one forward-versus-reverse difference. Keep the two failing
traces. This only tests simultaneous semantics. A sequential model could
legitimately specify immediate responses. No execution speed, equilibrium,
firm-level empirical fit or country forecast is being tested.
