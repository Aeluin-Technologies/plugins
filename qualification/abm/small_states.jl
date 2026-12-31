# Failure characterization only. The original EU27 target continues to reject all four.
include("eu_inputs.jl")
using Random: seed!

"""Reproduce the accounting rejection and test a zero intermediate-productivity origin."""
function diagnose(country, denominator)
    co = bundle(country, Dict(BUNDLES)[country])
    params, initial = EF.calibrate(co, denominator)
    seed!(1729)
    m = Bit.Model(params, initial)
    EF.reconcile(m, initial)
    f = m.firms
    y = only(findall(==(Bit.date2num(EF.ORIGIN)), vec(co.calibration["years_num"])))
    zero_beta = findall(iszero, vec(params["beta_s"]))
    for s in zero_beta
        inputs = sum(max.(co.figaro["intermediate_consumption"][:, s, y], 0.0))
        other = sum(co.figaro[k][s, y] for k in ("compensation_employees",
            "taxes_production", "operating_surplus"))
        selected = findall(==(s), f.G_i)
        println(join(("ZERO_BETA", country, denominator, s, inputs, other, params["alpha_s"][s],
            length(selected), sum(f.Y_i[selected]), count(isinf, f.M_i[selected])), '\t'))
    end
    println(join(("INITIAL", country, denominator, count(isinf, f.M_i),
        last(m.data.nominal_gdp), last(m.data.operating_surplus)), '\t'))
    try
        EF.observe(m)
    catch ex
        ex isa EF.LedgerMismatch || rethrow()
        income, nominal, real, cb, bank = ex.gaps
        isnan(income) && nominal == real == -Inf && max(abs(cb), abs(bank)) <= EF.TOLERANCE ||
            error("unexpected rejection")
        bad = findall(isinf, f.M_i)
        !isempty(bad) && all(i -> f.Y_i[i] > 0 && iszero(f.beta_i[i]), bad) ||
            error("zero input productivity hypothesis unsupported")
        last(m.data.nominal_gdp) == -Inf || error("unexpected GDP initialization")
        return
    end
    error("expected initialization to reject the original national calibration")
end

for country in ("LU", "MT"), denominator in (1000, 10000)
    diagnose(country, denominator)
end
