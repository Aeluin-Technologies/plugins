"""Recompute a sector profile, optionally preserving a given aggregate."""
function allocate(output, numerator, denominator, total)
    axes(output) == axes(numerator) == axes(denominator) ||
        throw(DimensionMismatch("unaligned sectors"))
    all(x -> isfinite(x) && x > 0, denominator) ||
        throw(ArgumentError("nonpositive reference output"))
    profile = [BigFloat(output[i]) * numerator[i] / denominator[i] for i in eachindex(output)]
    all(isfinite, profile) || throw(ArgumentError("nonfinite reference profile"))
    isnothing(total) && return profile
    mass = sum(profile)
    isfinite(total) && total > 0 && mass > 0 ||
        throw(ArgumentError("invalid national total or profile"))
    return [total * v / mass for v in profile]
end

"""Withhold one industry, excluding its own wages from the aggregate ratio."""
function wage_fill(compensation, wages, index)
    others = [i for i in eachindex(compensation, wages) if i != index]
    base = sum(BigFloat(compensation[i]) for i in others)
    base > 0 || throw(ArgumentError("no compensation for reference group"))
    return compensation[index] * sum(BigFloat(wages[i]) for i in others) / base
end

"""SAL_DC is published in thousands. The missing-cell fallback is in persons."""
employed(x) = ismissing(x) ? 100.0 : 1000 * x

"""Reject a mismatch in any sector even when the national total is conserved."""
function verify(actual, reference)
    axes(actual) == axes(reference) || throw(DimensionMismatch("unaligned comparison"))
    errors = abs.(actual .- reference)
    for i in eachindex(errors)
        isfinite(errors[i]) && errors[i] <= 1e-8 + 1e-12 * abs(reference[i]) ||
            throw(ArgumentError("sector $i residual $(errors[i])"))
    end
    return maximum(errors)
end
