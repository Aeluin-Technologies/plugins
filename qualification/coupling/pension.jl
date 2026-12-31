"""One reviewed annual public transfer, as a fraction of current GDP."""
function transfer(required::Float64, feedback::Float64, debt::Float64)
    0 < required < 1 || error("invalid financing need")
    feedback in (0.0, 0.05) || error("unapproved feedback")
    0 <= debt <= 100 || error("outside gross debt range")
    levy = 0.27 + feedback * (debt - 1.126)
    0 <= levy < 1 || error("infeasible levy")
    return 0.55 * (required - levy)
end

"""The operator sends one frame per year over a private research pipe."""
function serve()
    for year in 2025:2055
        row = split(readline())
        length(row) == 5 || error("invalid frame")
        first(row) == string(year) || error("stale clock")
        occursin(r"^[0-9a-f]{64}\z", row[2]) || error("bad history")
        gap = transfer(parse.(Float64, row[3:5])...)
        println(year, ' ', row[2], ' ', gap)
        flush(stdout)
    end
    eof(stdin) || error("surplus request")
end

serve()
