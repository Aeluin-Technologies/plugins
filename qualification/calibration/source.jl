"""Read only vector-level SHA-256 commitments from the bounded operator replay."""
function reference_hashes()
    result = Dict{String,String}()
    for row in eachline(joinpath(@__DIR__, "source.tsv"))
        parts = split(row, '\t')
        length(parts) == 2 && occursin(r"^[0-9a-f]{64}$", parts[2]) ||
            error("malformed reference")
        haskey(result, parts[1]) && error("duplicate reference")
        result[parts[1]] = parts[2]
    end
    length(result) == 10 || error("incomplete reference set")
    return result
end

"""Compare binary64 labor measures and euro-rounded sector aggregates."""
function compare_source(country, series)
    hashes = reference_hashes()
    function inspect(name, values, exact=false)
        buffer = IOBuffer()
        for value in values
            if exact
                write(buffer, htol(reinterpret(UInt64, Float64(value))))
            else
                write(buffer, htol(round(Int64, value * 1000000)))
            end
        end
        actual = bytes2hex(sha256(take!(buffer)))
        println(join(("SOURCE", country, name, length(values), actual == hashes[name]), '\t'))
        @test actual == hashes[name]
    end
    for field in ("employees", "wages_by_sector")
        inspect(country * "_" * field, series(field), true)
    end
    country == "FR" && inspect("FR_total", [sum(series("capital_consumption"))])
    suffix = country == "FR" ? "_eu20" : ""
    for field in ("nominal_nace64_output" * suffix,
            "nace64_capital_consumption" * suffix, "nominal_nace64_output_eu7")
        inspect(field, series(field))
    end
end
