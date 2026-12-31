"""Read the five finite column-major arrays provided by the pinned fixture decoder."""
function equilibrium(path)
    lines = readlines(path)
    length(lines) == 5 || error("expected five canonical arrays")
    arrays = [parse.(Float64, split(line, '\t')) for line in lines]
    all(values -> all(isfinite, values), arrays) || error("nonfinite system")
    current, lag, constant, shock, expectations = arrays
    n = length(constant)
    n > 0 || error("empty system")
    return reshape(current, n, n), reshape(lag, n, n), constant,
           reshape(shock, n, :), reshape(expectations, n, :)
end

using LinearAlgebra

# The upstream solver consults this table only for diagnostic verbosity.
const VERBOSITY = Dict(:none => 0, :low => 1, :high => 2)
solver, fixture = ARGS
include(solver)
transition, intercept, impact, existence = gensys(equilibrium(fixture)..., 1 + 1e-6)
existence == [1, 1] || error("equilibrium status $existence")
for values in (existence, transition, intercept, impact)
    all(isfinite, values) || error("nonfinite solution")
    println(join(vec(values), '\t'))
end
