# Offline operator profile. The launcher verified the source, ZIP and individual tables.
println("STAGE\tloading")
flush(stdout)
using Dates: DateTime
using SHA: sha256
using Test
import BeforeIT as Bit
import CalibrateBeforeIT as C
include(joinpath(@__DIR__, "..", "..", "plugins", "economics", "src",
    "galadril_plugins", "economics", "abm", "engine.jl"))
import .EuropeanFirms as EF
include("source.jl")
include("projection.jl")
stage("loaded")

"""Check that the euro quarterly source needs no monthly fallback at this origin."""
function rates(conn)
    rows = C.Tables.columntable(C.DBInterface.execute(conn, """
        SELECT time, value FROM 'data/010_eurostat_tables/irt_st_q.parquet'
        WHERE geo='EA' AND int_rt='IRT_M3' AND time BETWEEN '1996-Q1' AND '2024-Q4'
        ORDER BY time
    """))
    expected = ["$y-Q$q" for y in 1996:2024 for q in 1:4]
    rows.time == expected && all(v -> !ismissing(v) && isfinite(v), rows.value) ||
        error("incomplete EA quarterly history")
    return 0.01 .* rows.value
end

function prepare()
    conn = C.DBInterface.connect(C.DuckDB.DB)
    try
        for setting in ("SET threads=1", "SET memory_limit='1200MB'",
                "SET autoinstall_known_extensions=false", "SET autoload_known_extensions=false")
            C.DBInterface.execute(conn, setting)
        end
        dir = C.eurostat_path
        stage("combine_figaro")
        C.combine_tables(dir; conn=conn, skip_if_missing=false)
        for name in ("une_rt_a", "une_rt_q")
            stage("unemployment", name)
            C.unify_unemployment_rate_sources(name, conn)
        end
        if isdefined(Main, :PROJECT_BUSINESS) && PROJECT_BUSINESS
            project_all(conn)
        end
        for (generate, sources) in (
            (C.create_business_demographic_a64_data, ("bd_9ac_l_form_r2", "bd_l_form")),
            (C.create_enterprise_statistics_a64_data, ("sbs_na_sca_r2", "sbs_ovw_act")))
            for name in sources
                stage("classify", name)
                success, count = generate(name, dir, conn)
                success && count > 0 || error("classification failed for $name")
                println("CLASSIFIED\t$name\t$count")
            end
        end
        return rates(conn)
    finally
        C.DBInterface.close!(conn)
    end
end

"""Keep levels and missing-data evidence distinct from numerical differences."""
function diagnostic(country, name, actual, reference)
    size(actual) == size(reference) || error("shape change for $name")
    all(isfinite, actual) && all(isfinite, reference) || error("invalid $name")
    gap = abs.(actual .- reference)
    maximum_gap = maximum(gap)
    mismatches = count(gap .> (1e-8 .+ 1e-12 .* abs.(reference)))
    println(join(("DIFF", country, name, length(actual), maximum_gap, mismatches), '\t'))
end

function national(country, area, expected_rates)
    stage("calendar", country)
    start, stop = C.get_minmax_calibration_years(country)
    start <= 2019 <= stop || error("2019 outside FIGARO support")
    stage("figaro", country)
    io = C.import_figaro_data(country, start, stop, 62)
    stage("history", country)
    history = C.import_data(country, 1996, 2024)
    history["euribor"] == expected_rates || error("unexpected national rate series")
    stage("stocks", country)
    stocks = C.import_calibration_data(country, start, stop, 62, io)
    co = Bit.CalibrationData(stocks, io, history, area, DateTime(2023,12,31), DateTime(1996,12,31))
    (2019,4) in Bit.get_valid_calibration_quarters(co) || error("unavailable origin")
    EF.audit(country, co)
    published = EF.calibration(country)
    annual(data) = only(findall(==(Bit.date2num(EF.ORIGIN)), vec(data.calibration["years_num"])))
    y, release_year = annual(co), annual(published)
    series(field) = stocks[field][:, y]
    println("HISTORY\t$country\t$start\t$stop")
    for field in ("employees", "firms")
        diagnostic(country, field * "_panel", stocks[field], published.calibration[field])
    end
    @testset "Labor and source groups $country" begin
        compare_source(country, series)
    end
    for field in ("intermediate_consumption", "compensation_employees",
            "taxes_products", "taxes_production", "operating_surplus", "imports", "exports")
        diagnostic(country, field, selectdim(io[field], ndims(io[field]), y),
            selectdim(published.figaro[field], ndims(published.figaro[field]), release_year))
    end
    for field in ("wages_by_sector", "employees", "capital_consumption", "fixed_assets", "dwellings")
        diagnostic(country, field, series(field), published.calibration[field][:,release_year])
    end
    diagnostic(country, "real_gdp_quarterly", vec(history["real_gdp_quarterly"]),
        vec(published.data["real_gdp_quarterly"]))
    for scale in (10000, 1000)
        simulate(bundle) = EF.simulate(EF.calibrate(bundle, scale)..., 1729, 4, nothing, 0)
        stage("simulation", country, scale)
        actual, release = simulate(co), simulate(published)
        for (q, (a, b)) in enumerate(zip(actual, release))
            gap = maximum(abs, (a.income, a.nominal, a.real, a.central, a.commercial))
            println(join(("REBUILT",country,scale,q-1,a.firms,b.firms,a.gdp,b.gdp,a.gdp/b.gdp-1,gap),'\t'))
        end
    end
end

function run_national()
    expected_rates = prepare()
    stage("history", "EA19")
    area = C.import_data("EA19",1996,2024)
    area["euribor"] == expected_rates || error("unexpected EA19 rate series")
    for country in ("FR","IT")
        national(country, area, expected_rates)
    end
end

run_national()
