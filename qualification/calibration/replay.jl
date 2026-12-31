# Isolated scientific test on publication objects only.
include("checks.jl")
import BeforeIT as Bit
using JLD2: load
using Dates: DateTime
using SHA: sha256
include("source.jl")
include("national.jl")

const FILES = (
    "FR" => "a70364feddddc3e0e1e242657f89d6e4ca1668581e518c7aa85225e1a4dd4e9b",
    "IT" => "ad637ada0095d9e3a20106818e39806b8a13dac963ff557761302671fbb4d37b",
)

"""Take an annual vector and enforce complete coverage of the sector axis."""
function column(source, field, year)
    data = source[field][:, year]
    length(data) == 62 && all(isfinite, data) || error("invalid sector column $field")
    return BigFloat.(data)
end

function report(country, name, actual, expected)
    error = verify(actual, expected)
    println(join(("ALLOC", country, name, length(actual), Float64(sum(actual)),
        Float64(error)), '\t'))
end

function holdout(country, name, published, predictions)
    residuals = abs.(predictions .- published)
    total = sum(abs, published)
    total > 0 && all(isfinite, residuals) || error("invalid holdout")
    matches = count(i -> residuals[i] <= 1e-8 + 1e-12 * abs(published[i]),
        eachindex(residuals))
    println(join(("MASK", country, name, length(residuals), matches,
        Float64(sum(residuals)/length(residuals)), Float64(sum(residuals)/total)), '\t'))
end

function replay(country, digest)
    path = ENV["ABM_" * country]
    bytes2hex(open(sha256, path)) == digest || error("input verification failed")
    co = load(path, "calibration_object"; typemap=Dict("Main.CalibrationData" => Bit.CalibrationData))
    co isa Bit.CalibrationData || error("invalid calibration")
    y = only(findall(==(Bit.date2num(DateTime(2019,12,31))), vec(co.calibration["years_num"])))
    series(key) = column(co.calibration, key, y)
    flows(key) = column(co.figaro, key, y)
    matrix = co.figaro["intermediate_consumption"][:, :, y]
    size(matrix) == (62, 62) || error("invalid intermediate matrix")
    inputs = [sum(BigFloat, view(matrix, :, j)) for j in 1:62]
    pay = flows("compensation_employees")
    output = inputs + pay + flows("taxes_products") + flows("taxes_production") +
        flows("operating_surplus")
    println(join(("OUTPUT", country, Float64(sum(output))), '\t'))

    capital = series("capital_consumption")
    suffix = country == "FR" ? "_eu20" : ""
    expected = allocate(output, series("nace64_capital_consumption" * suffix),
        series("nominal_nace64_output" * suffix), country == "FR" ? sum(capital) : nothing)
    report(country, "capital_consumption", capital, expected)

    assets = series("fixed_assets")
    homes = series("dwellings")
    other = allocate(output, series("fixed_assets_eu7") - series("dwellings_eu7"),
        series("nominal_nace64_output_eu7"), sum(assets) - sum(homes))
    housing = zeros(BigFloat, 62)
    housing[44] = sum(homes)
    report(country, "other_assets", assets - homes, other)
    report(country, "dwellings", homes, housing)
    report(country, "fixed_assets", assets, other + housing)

    @testset "Raw source vectors $country" begin
        compare_source(country, series)
    end
    @testset "Full archive $country" begin
        compare_national(country, co, y)
    end
    wages = series("wages_by_sector")
    holdout(country, "D11", wages, [wage_fill(pay, wages, j) for j in 1:62])
    holdout(country, "SAL_DC", series("employees"), fill(employed(missing), 62))
end

setprecision(BigFloat, 128) do
    @testset "National profiles" begin
        for (country, digest) in FILES
            replay(country, digest)
        end
    end
end
