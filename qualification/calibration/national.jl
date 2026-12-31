"""Cross-check raw FIGARO, national stocks and imputed farm counts with the release."""
function compare_national(country, co, y)
    hashes = Dict{String,String}()
    for row in eachline(joinpath(@__DIR__, "national.tsv"))
        name, digest = split(row, '\t')
        haskey(hashes, name) && error("duplicate aggregate")
        hashes[name] = digest
    end
    length(hashes) == 16 || error("incomplete aggregate set")
    function inspect(name, values, exact=false)
        buffer = IOBuffer()
        for value in values
            if exact
                write(buffer, htol(reinterpret(UInt64, Float64(value))))
            else
                write(buffer, htol(round(Int64, value * 1000000)))
            end
        end
        match = bytes2hex(sha256(take!(buffer))) == hashes[country * "_" * name]
        println(join(("RAW_REFERENCE", country, name, length(values), match), '\t'))
        if name != "agriculture" || (isdefined(Main, :FARM_HYPOTHESIS) && FARM_HYPOTHESIS === :survey)
            @test match
        end
    end
    for field in ("intermediate_consumption", "compensation_employees",
            "taxes_products", "taxes_production", "operating_surplus")
        table = co.figaro[field]
        inspect(field, selectdim(table, ndims(table), y))
    end
    inspect("N11N", [sum(BigFloat, co.calibration["fixed_assets"][:, y])])
    inspect("N111N", [sum(BigFloat, co.calibration["dwellings"][:, y])])
    dates = vec(co.calibration["years_num"])
    years = [only(findall(==(Bit.date2num(DateTime(year,12,31))), dates)) for year in 2010:2023]
    observed = co.calibration["firms"][1, years]
    employees = co.calibration["employees"][1, years]
    fallback = max.(1, round.(employees ./ 5))
    matched = observed .== fallback
    println(join(("FARM_FALLBACK", country, count(matched), length(matched),
        maximum(abs.(observed .- fallback))), '\t'))
    inspect("agriculture", observed, true)
    if isdefined(Main, :FARM_HYPOTHESIS) && FARM_HYPOTHESIS === :employees
        @test all(matched)
    end
end
