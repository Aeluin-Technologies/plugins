# Uncertainty in the French import-price slope

The [primary French comparison](../energy/README.md) rejected its C2
coefficient. This separate follow-up asks how precisely the conditional
regression identifies the sign. [Protocol](PYMC_PROTOCOL.md) SHA-256
`1cf4c73ee8151961643f912581c4128d93dd0162b7c9f2bba90269c5a46ead0c`
was recorded after that failure and before computing the probabilities.

The manual target `//qualification/gecon:pymc_followup` uses the isolated
Linux x86-64 [BuildBuddy profile](README.md) and its existing
[wheel lock](requirements.txt). The only input is the pinned INSEE extract
from the [French qualification](../energy/README.md). The reader checks the
entire digest, then uses only observations through 2019-Q4. It does not
supply any withheld values to the likelihood or estimation routines.
The [PyMC 6.5.1 model log density](https://www.pymc.io/projects/docs/en/stable/api/model/generated/classmethods/pymc.model.core.Model.compile_logp.html)
contains all 99 transitions. There are four scalar unknowns and no
stochastic draws. This evaluates the ARX restrictions implied by the
energy model separately from gEconpy's symbolic equilibrium calculation.

## Independent calculation

Residualize current output and log price against a constant and lagged
output to obtain vectors u and v. Let b = (v'u)/(v'v) and let RSS be the
squared norm of u - b v. For a fixed price coefficient d, integrating
the constant and lag coefficient in the Gaussian likelihood contributes
a factor proportional to sigma squared. Integrating over log sigma gives
a density in d proportional to

    [RSS + (d - b)^2 (v'v)]^(-97/2).

This is a Student distribution with 96 degrees of freedom, location b
and scale sqrt(RSS / (96 v'v)). Its CDF uses the integral of cos(theta)^95
after the substitution t = sqrt(96) tan(theta). This calculation has no
dependence on the PyMC implementation. The joint probability additionally
uses the conditional Gaussian distribution of the lag coefficient at each
quadrature point and is tested for numerical convergence and ordering.

## Results and limits

[BuildBuddy invocation ee01fce8-7685-40fe-b1a7-ef2f17fd790e](https://app.buildbuddy.io/invocation/ee01fce8-7685-40fe-b1a7-ef2f17fd790e)
passed the isolated target. Under this conditional Gaussian likelihood and
reference prior, the negative sign has **49.02%** posterior probability
and the positive sign has **50.98%**. The joint probability of a negative
price slope and a lag coefficient strictly between zero and one is
**42.05%**.

| Calculation | Mean slope | Standard deviation | Pr(d < 0) | Pr(d < 0, 0 < g < 1) |
| --- | ---: | ---: | ---: | ---: |
| Analytical Student t | 0.000079159085 | 0.003235802461 | 0.4901638563 | not computed |
| PyMC, 128 price intervals | 0.000079159085 | 0.003235802461 | 0.4901594577 | 0.4205531144 |
| PyMC, 256 price intervals | 0.000079159085 | 0.003235802461 | 0.4901636023 | 0.4205479526 |

The final marginal sign probability differs from the exact reference by
2.54e-7. Doubling the price resolution changes the marginal and joint
probabilities by 4.15e-6 and 5.16e-6. All predeclared tolerances passed.
The analytical comparison covers the marginal slope. It does not provide
an independent analytical check on the joint probability.

The estimated price slope is small relative to its conditional uncertainty.
The sign remains unresolved, and the original non-interior calibration
remains rejected. These probabilities depend on the assumed iid errors,
prior, observed relative-price path and single revised vintage. They cannot
establish price exogeneity, validate the fuel proxy, select a structural
model or qualify a forecast. This exercise does not estimate a full DSGE
state-space posterior.
