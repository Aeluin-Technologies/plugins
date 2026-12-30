include("eu_inputs.jl")

"""Measure the 2019Q4 to 2020Q4 change using the revised publication series."""
function retrospective(co)
    dates = vec(co.data["quarters_num"])
    index = only(findall(==(Bit.date2num(EF.ORIGIN)), dates))
    dates[index+4] == Bit.date2num(DateTime(2020, 12, 31)) || error("unexpected calendar")
    series = co.data["real_gdp_quarterly"]
    all(x -> isfinite(x) && x > 0, series[index:index+4]) || error("invalid GDP")
    return series[index+4] / series[index] - 1
end

function national(country, digest, denominator)
    co = bundle(country, digest)
    target = retrospective(co)
    inputs = EF.calibrate(co, denominator)
    path = EF.simulate(inputs..., 1729, 4, nothing, 0)
    gap(row) = maximum(abs, (row.income, row.nominal, row.real, row.central, row.commercial))
    terminal = last(path)
    growth = terminal.gdp / first(path).gdp - 1
    println(join(("EU27", country, denominator, terminal.firms, growth, target,
        terminal.employment_hhi, terminal.insolvency, maximum(gap, path)), '\t'))
end

function qualify()
    length(unique(first.(BUNDLES))) == 27 || error("incomplete cohort")
    failed = String[]
    for (country, digest) in BUNDLES, denominator in (1000, 10000)
        try
            national(country, digest, denominator)
        catch ex
            ex isa InterruptException && rethrow()
            push!(failed, "$country/$denominator")
            @error "Rejected national calibration" country denominator exception=ex
        end
    end
    isempty(failed) || error("Rejected national paths $failed")
end

qualify()
