# Independent all-industry comparison, using only annual aggregate commitments.
import BeforeIT as Bit
using JLD2: load
using Dates: DateTime
using SHA: sha256
using Test

function commitments()
    result = Dict{Tuple{String, Int}, String}()
    for row in eachline(joinpath(@__DIR__, "business.tsv"))
        country, date, digest = split(row, '\t')
        key = (String(country), parse(Int,date))
        haskey(result, key) && error("repeated annual commitment")
        result[key] = digest
    end
    length(result) == 28 || error("incomplete business panel")
    return result
end

function verify_country(country, digest, expected)
    path = ENV["ABM_" * country]
    bytes2hex(open(sha256, path)) == digest || error("input verification failed")
    co = load(path, "calibration_object"; typemap=Dict("Main.CalibrationData" => Bit.CalibrationData))
    co isa Bit.CalibrationData || error("invalid calibration")
    dates = vec(co.calibration["years_num"])
    for year in 2010:2023
        i = only(findall(==(Bit.date2num(DateTime(year,12,31))), dates))
        firms = co.calibration["firms"][:,i]
        length(firms)==62 && all(isfinite, firms) || error("invalid firm vector")
        buffer = IOBuffer()
        for value in firms
            write(buffer, htol(reinterpret(UInt64, Float64(value))))
        end
        agrees = bytes2hex(sha256(take!(buffer))) == expected[(country,year)]
        println(join(("BUSINESS",country,year,length(firms),agrees), '\t'))
        @test agrees
    end
end

@testset "All business counts" begin
    reference = commitments()
    verify_country("FR", "a70364feddddc3e0e1e242657f89d6e4ca1668581e518c7aa85225e1a4dd4e9b", reference)
    verify_country("IT", "ad637ada0095d9e3a20106818e39806b8a13dac963ff557761302671fbb4d37b", reference)
end
