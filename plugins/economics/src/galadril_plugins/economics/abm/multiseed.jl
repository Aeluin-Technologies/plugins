# Follow-up after the initial paired study. Keep only aggregate output per arm.
include("engine.jl")
import .EuropeanFirms as EF

function paired(params, initial, seed)
    base = EF.simulate(params, initial, seed, 4, nothing, 0)
    adaptive = EF.simulate(params, initial, seed, 4, EF.Prudence(2500), 0)
    shock = EF.simulate(params, initial, seed, 4, nothing, 25)
    first(adaptive) == first(base) == first(shock) || error("different starting populations")
    return (; firms=first(base).firms, growth=last(base).gdp / first(base).gdp - 1,
        rate=last(shock).gdp / last(base).gdp - 1,
        rule=last(adaptive).gdp / last(base).gdp - 1)
end

function describe(values)
    lo, hi = extrema(values)
    return (; average=sum(values)/length(values), lo, hi, directional=!(lo <= 0 <= hi))
end

function followup(country, scale, seeds)
    params, initial = EF.calibrate(EF.calibration(country), scale)
    outcomes = map(seeds) do seed
        row = paired(params, initial, seed)
        println(join((country, scale, seed, values(row)...), '\t'))
        return row
    end
    if length(seeds) > 1
        growth = describe(map(x -> x.growth, outcomes))
        rate = describe(map(x -> x.rate, outcomes))
        rule = describe(map(x -> x.rule, outcomes))
        @info "three-seed range" country scale growth rate rule
    end
end

println("country\tscale\tseed\tfirms\tgrowth\trate\trule")
for scale in (10000, 1000), country in ("FR", "IT")
    followup(country, scale, (1729, 1730, 1731))
end
