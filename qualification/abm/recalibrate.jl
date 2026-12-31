# Restricted offline research only. Run after admission of preprocessed Eurostat tables.
import CalibrateBeforeIT as C
import BeforeIT as Bit
using Dates: DateTime
using SHA: sha256
include("../../plugins/economics/src/galadril_plugins/economics/abm/engine.jl")
import .EuropeanFirms as EF

"""Re-extract raw country cells and verify the 2019 imputations independently."""
function check_cells(country, co)
    conn = C.DBInterface.connect(C.DuckDB.DB)
    data = co.calibration
    y = only(findall(==(Bit.date2num(EF.ORIGIN)), vec(data["years_num"])))
    comp = co.figaro["compensation_employees"][:, y]
    for (name, table, item, unit) in (
        ("employees", "nama_10_a64_e", "SAL_DC", "THS_PER"),
        ("wages_by_sector", "nama_10_a64", "D11", "CP_MEUR"),
    )
        # All interpolated values are compile-time identifiers from this script.
        sql = """
            SELECT source.nace_r2, source.value
            FROM 'data/010_eurostat_tables/$table.parquet' AS source
            JOIN 'data/010_eurostat_tables/nace64.parquet' AS sectors
              ON source.nace_r2 = sectors.nace
            WHERE source.geo = ? AND source.time = '2019'
              AND source.na_item = ? AND source.unit = ?
              AND sectors.nace NOT IN ('T','U','L68A')
            ORDER BY source.nace_r2
        """
        raw = C.Tables.columntable(C.DBInterface.execute(conn, sql, (country, item, unit)))
        length(raw.value) == length(unique(raw.nace_r2)) == 62 || error("sector coverage")
        present = .!ismissing.(raw.value)
        ratio = sum(skipmissing(raw.value)) / sum(comp[present])
        for (i, value) in enumerate(raw.value)
            if name == "employees"
                expected = ismissing(value) ? 100.0 : value * 1000
                method = "employment constant"
            else
                expected = ismissing(value) ? ratio * comp[i] : value
                method = "observed wage share"
            end
            isapprox(data[name][i, y], expected; atol=1e-8, rtol=1e-12) ||
                error("unreconciled $name cell in $country sector $i")
            if ismissing(value)
                @info "imputed cell" country year=2019 sector=raw.nace_r2[i] name method expected
            end
        end
    end
end

"""Rebuild one calibration and compare its national trajectories with the release."""
function rebuild(country::String)
    country in Bit.AVAILABLE_COUNTRIES || throw(ArgumentError("outside EU27"))
    first_year = country == "MT" ? 2000 : 1996
    ea = C.import_data("EA19", first_year, 2024)
    start, stop = C.get_minmax_calibration_years(country)
    io = C.import_figaro_data(country, start, stop, 62)
    history = C.import_data(country, first_year, 2024)
    stocks = C.import_calibration_data(country, start, stop, 62, io)
    co = Bit.CalibrationData(stocks, io, history, ea, DateTime(2023,12,31), DateTime(first_year,12,31))
    vec(history["quarters_num"]) == vec(ea["quarters_num"]) || error("misaligned EA history")
    (2019, 4) in Bit.get_valid_calibration_quarters(co) || error("unavailable origin")
    check_cells(country, co)
    EF.audit(country, co)
    published = country in ("FR", "IT") ? EF.calibration(country) : nothing
    for scale in (10000, 1000)
        params, initial = EF.calibrate(co, scale)
        actual = EF.simulate(params, initial, 1729, 4, nothing, 0)
        @info "rebuilt national simulation" country scale actual
        isnothing(published) && continue
        source_params, source_initial = EF.calibrate(published, scale)
        release = EF.simulate(source_params, source_initial, 1729, 4, nothing, 0)
        differences = [a.gdp / b.gdp - 1 for (a, b) in zip(actual, release)]
        @info "rebuilt vs published GDP" country scale differences
    end
end

for table in sort(readdir(C.eurostat_path; join=true))
    endswith(table, ".parquet") || continue
    @info "offline input" table=basename(table) sha256=bytes2hex(open(sha256, table))
end
for country in (isempty(ARGS) ? ["FR", "IT"] : [only(ARGS)])
    rebuild(country)
end
