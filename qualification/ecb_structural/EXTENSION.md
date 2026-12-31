# Secondary diagnostics after Figure 14 and EAGLE primary checks

The initial EAGLE rule residual exceeds 0.03 pp. The caption reports
annualized inflation. Test an alternative interpretation as annualized
quarterly inflation and feed the trailing four-quarter sum divided by
four into equation 71, using zero presample gaps. Compare against the
same 0.03 pp bound without replacing the original result. The peak and
impact dates are printed graph positions. Also show elapsed quarters
relative to the plotted first nonzero policy response.

The benchmark annual-average price-level convention missed three
NAWM II cells. Keep both price calculations for Figures 15–16 (higher
investment risk, exchange channel disabled), reusing the 0.01 pp
tolerance, the same GDP aggregation and the same AR(2) path. Require
the Figure 14 nominal-rate peg to hold for eight quarters within
0.001 pp, followed by a nonzero response. Retain all discrepancies.

Final conditional propagation check. Starting only at the common observed
impact rate, iterate equation 71 using each previous **generated** rate
and the given regional growth and inflation paths. Require maximum error
≤0.03 pp for both interpretations separately. This is a more demanding
conditional simulation than the one-step diagnostic. For NAWM II verify
that the announced 20% bond and 80% loan split finances the complete
purchase stock at market values (equation 40, no foreign purchases),
within 1e-12 pp. This is an accounting check.
