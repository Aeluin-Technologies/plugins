# Follow-up protocol for French C2 uncertainty

Post hoc question after the primary [French study](../energy/README.md)
failed, fixed before examining Bayesian outputs. Retain the sign failure
and all primary results. Use the same hash-verified France single vintage
and its first 100 rows only (1995-Q1 to 2019-Q4). No detrending, DE
substitution or refitting on the 24 withheld quarters.

Condition on initial log production and the observed log relative price
path. For the 99 transitions assume y = a + g lag(y) + d p + e with
independent N(0, sigma^2) errors. This strong assumption treats price as
predetermined for the conditional likelihood. It cannot establish
exogeneity. Use a reference prior flat in a, g, d and log sigma. This is
improper. The full-rank design and positive residual sum of squares give
a proper conditional posterior, but no marginal likelihood for model
selection. Do not truncate signs or enforce stability before fitting.
Report Pr(d < 0), Pr(d > 0) and Pr(d < 0, 0 < g < 1). The joint event
corresponds to positive import and capital shares and positive labor
share via eta = -d/(1-d) and alpha = g/(1-d). Neither probability
constitutes evidence of an identified causal effect.

Use PyMC 6.5.1 to define a four-scalar model and compile the full log
density against the 99 observations. Integrate nuisance a and g exactly
at fixed d and log sigma. The conditional Gaussian integral is proportional
to the density at its conditional least-squares maximizer times sigma^2.
For the joint event, multiply by the corresponding conditional Gaussian
lag probability. Use composite Simpson quadrature in d on [-0.08, 0.08]
and log sigma on [log(0.003), log(0.02)] with 128 intervals on each axis.
Double resolution in d to 256 intervals to check numerical sensitivity.
Split at zero without assigning point mass. Require convergence of both
probabilities to within 1e-5. This is deterministic integration, not MCMC.

Independently recover the unrestricted slope and its Student t scale by
partialling out intercept and lag. Under the reference prior the marginal
slope is Student t with 96 degrees of freedom. Require agreement within
1e-6 in probability, mean and standard deviation. Check the original
positive least-squares sign, finite inputs, design rank, positive residual
variance and probability ordering. Do not use the posterior as a replacement
for the rejected structural calibration or as an out-of-sample score.
