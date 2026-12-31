"""Contractive scalar fixed point with the same stopping rule as CPython."""
function equilibrium(::Val{R}) where R
    value = 0.0
    for _ in 1:1024
        updated = 0.125 * R + 0.875 * value
        abs(updated - value) <= 1e-12 && return updated
        value = updated
    end
    error("fixed point did not converge")
end

"""Posterior slope under a unit normal prior and known unit error variance."""
function posterior()
    precision, numerator = 1.0, 0.0
    for index in 1:4096
        x = (index % 17) / 16
        y = 0.875 * x + (index % 7 - 3) / 32
        precision += x * x
        numerator += x * y
    end
    return numerator / precision
end

"""Mean terminal level over common Park–Miller innovations."""
function monte_carlo(::Val{R}) where R
    seed = 17
    total = 0.0
    for _ in 1:2048
        value = 0.0
        for _ in 1:64
            seed = seed * 16807 % 2147483647
            value = 0.125 * R + 0.875 * value + (seed / 2147483647 - 0.5)
        end
        total += value
    end
    return total / 2048
end

# Top-level timed calls include the first specialization. Keep I/O outside them.
Base.cumulative_compile_timing(true)
for revision in (1, 2, 3)
    if revision == 3
        start = time_ns()
        precompile(equilibrium, (Val{3},)) || error("equilibrium precompile failed")
        precompile(monte_carlo, (Val{3},)) || error("simulation precompile failed")
        println(time_ns() - start)
    end
    for _ in 1:(revision == 3 ? 1 : 13)
        compiled, recompiled = Base.cumulative_compile_time_ns()
        start = time_ns()
        model = Val(revision)
        fixed = equilibrium(model)
        solved = time_ns()
        mean = posterior()
        estimated = time_ns()
        terminal = monte_carlo(model)
        finish = time_ns()
        now, invalidated = Base.cumulative_compile_time_ns()
        println(join((solved - start, estimated - solved, finish - estimated,
                      fixed, mean, terminal, now - compiled, invalidated - recompiled), ' '))
    end
end
Base.cumulative_compile_timing(false)
println(Sys.maxrss(), ' ', VERSION)
