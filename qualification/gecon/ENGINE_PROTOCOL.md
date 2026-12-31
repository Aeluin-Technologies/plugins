# ARX engine differential protocol

This is an implementation comparison on the [existing French C2
experiment](PYMC_PROTOCOL.md). Retain the exact 99 transitions, reference
prior, conditional Gaussian assumption and primary rejection. No model or
statistical test selection is made. Do not rank libraries by wall time.

Use an invertible linear change of coordinates for numerical conditioning.
Regress (log output growth minus its sample mean) / 0.01 on a constant,
centered lagged log output divided by its root mean square deviation and
the similarly standardized residual of regressing log relative price on
constant and lag. The original price coefficient d is the new coefficient
times 0.01 divided by that price residual scale. The log standard deviation
is translated by a constant. The flat prior stays flat up to a constant
Jacobian. All centering and scaling use the same training prefix only.

Check three points (intercept, lag, price, log innovation sd), namely
(0,0,0,0), (0.03,-0.2,0.12,-0.4) and (-0.08,0.1,-0.1,0.2).
Require all 21 entries of normalized log likelihood, gradient and
four-by-four Hessian to agree to absolute 1e-8 with the analytical
Gaussian formulas at each point. Compare SymPy exact differentiation,
Numba nopython loops, and JAX CPU binary64 automatic differentiation of
NumPyro Normal log probabilities. Require repeated compiled evaluations
to agree within the same tolerance. Reject nonfinite or malformed outputs.

Separately use pymc-extras fit_laplace on the joint density of the same
four coordinates. Check the price mode against the analytical t location
and the inverse-information price sd against the analytical t standard
deviation times sqrt(94/99), both to absolute 1e-6 in original units.
Compute the normal approximation's sign probability and report its deviation
from the exact Student sign probability. A quadratic approximation need not
recover the t tails. The engine is not an exogeneity or calibration gate.
