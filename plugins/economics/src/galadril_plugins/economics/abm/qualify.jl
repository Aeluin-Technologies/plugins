# Predeclared replication and matched native behavior contrasts.
include("engine.jl")
import .EuropeanFirms as EF
import BeforeIT as Bit

function reference(country, state)
    path = EF.simulate(state.parameters, state.initial_conditions, 1729, 4, nothing, 0)
    println("reference ", country, " 2010Q1 ", path)
    return path
end

function summarize(base, adaptive, shocked, target)
    growth = last(base).gdp / first(base).gdp - 1
    mean_after(access) = sum(access, base[2:end]) / (length(base) - 1)
    return (; growth, absolute_error=abs(growth - target),
        employment_hhi=mean_after(r -> r.employment_hhi),
        supplier_hhi=mean_after(r -> r.input_hhi),
        insolvency=mean_after(r -> r.insolvency),
        rationing=mean_after(r -> r.rationed),
        rate_response=last(shocked).gdp / last(base).gdp - 1,
        rule_response=last(adaptive).gdp / last(base).gdp - 1)
end

function qualify(country::String)
    co = EF.calibration(country)
    index = only(findall(==(Bit.date2num(EF.ORIGIN)), vec(co.data["quarters_num"])))
    series = co.data["real_gdp_quarterly"]
    target = series[index + 4] / series[index] - 1
    summaries = map((10000, 1000)) do scale
        params, initial = EF.calibrate(co, scale)
        run(rule, shock) = EF.simulate(params, initial, 1729, 4, rule, shock)
        base = run(nothing, 0)
        println(country, " ", scale, " native ", base)
        run(EF.Prudence(0), 0) == base || error("dispatch changed zero-strength trajectory")
        adaptive = run(EF.Prudence(2500), 0)
        println(country, " ", scale, " adaptive ", adaptive)
        if !isempty(ARGS) && country == "FR" && scale == 10000
            projected = EF.scenario(ARGS)
            projected == adaptive || error("projected and direct paths differ")
            println("ABM_BEGIN")
            EF.emit(ARGS, projected)
            println("ABM_END")
        end
        shocked = run(nothing, 25)
        println(country, " ", scale, " shock ", shocked)
        any(row -> row.changed > 0, adaptive) || error("inactive behavioral contribution")
        any(abs(a.investment - b.investment) > 1e-10 * abs(b.investment)
            for (a, b) in zip(adaptive, base)) || error("investment did not respond")
        any(abs(a.gdp / b.gdp - 1) > 1e-10 for (a, b) in zip(adaptive, base)) ||
            error("real GDP did not respond")
        metrics = summarize(base, adaptive, shocked, target)
        @info "four-quarter retrospective diagnostic" country scale target metrics
        return metrics
    end
    coarse, fine = summaries
    effect = map(-, fine, coarse)
    @info "1:1000 minus 1:10000" country effect
end

reference("AT", Bit.AUSTRIA2010Q1) == reference("AT", Bit.AUSTRIA2010Q1) ||
    error("reference replay changed")
reference("IT", Bit.ITALY2010Q1)
for country in ("FR", "IT")
    qualify(country)
end
