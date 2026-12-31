"""Parse an approved fixed-format scenario and return its native trajectory."""
function scenario(args::Vector{String})
    length(args) == 6 || throw(ArgumentError("expected six scenario fields"))
    country = first(args)
    all(x -> occursin(r"^(0|-?[1-9][0-9]{0,9})\z", x), args[2:end]) ||
        throw(ArgumentError("expected decimal integers"))
    denominator, seed, horizon, response, shock = parse.(Int, args[2:end])
    rule = response == 0 ? nothing : Prudence(response)
    params, initial = calibrate(calibration(country), denominator)
    return simulate(params, initial, seed, horizon, rule, shock)
end

"""Emit one bounded aggregate record per quarter and the canonical scenario."""
function emit(args, path)
    println("BeforeIT/0.6.0\t", join(args, '\t'))
    for (index, row) in enumerate(path)
        println(index - 1, '\t', join(values(row), '\t'))
    end
end
