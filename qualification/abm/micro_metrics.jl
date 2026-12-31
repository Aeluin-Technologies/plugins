"""Population Gini by weighted ranks without quadratic pairwise allocation."""
function gini(x)
    all(v -> isfinite(v) && v >= 0, x) && sum(x) > 0 ||
        throw(ArgumentError("nonnegative observations with positive mass required"))
    n = length(x)
    return sum((2*i-n-1) * Float64(v) for (i,v) in enumerate(sort(x))) / (n * sum(x))
end

"""The fixed worker–employer graph must reproduce the complete employment vector."""
function valid_graph(worker_ids, firm_ids, employers, headcounts)
    worker_ids == eachindex(employers) && firm_ids == eachindex(headcounts) ||
        throw(ArgumentError("agent slots changed"))
    observed = zeros(Int, length(headcounts))
    for firm in employers
        0 <= firm <= length(observed) || throw(ArgumentError("unknown employer"))
        firm > 0 && (observed[firm] += 1)
    end
    observed == headcounts || throw(ArgumentError("employment graph mismatch"))
    return true
end

"""Decompose link changes and identify distinct directed firm-to-firm moves."""
function mobility(previous, current, sector)
    routes = Set{Tuple{Int,Int}}()
    hired = lost = cross = retained = switches = 0
    for worker in eachindex(previous, current)
        a, b = previous[worker], current[worker]
        if a == 0
            hired += b > 0
        elseif b == 0
            lost += 1
        elseif a == b
            retained += 1
        else
            switches += 1
            cross += sector[a] != sector[b]
            push!(routes, (a,b))
        end
    end
    lost + retained + switches == count(>(0), previous) || error("origin flow mismatch")
    hired + retained + switches == count(>(0), current) || error("destination flow mismatch")
    return (; hired, lost, retained, switches, cross, routes)
end
