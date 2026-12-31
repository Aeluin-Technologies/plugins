"""Report a stage before doing work, including when a later stage times out."""
function stage(name, details...)
    println(join(("STAGE", name, details...), '\t'))
    flush(stdout)
end

"""Keep every selected row plus original witnesses for all lookup domains."""
function project_business(conn, table, indicator, item, demography)
    target = C.pqfile(table)
    original = C.pqfile(table * "_unfiltered")
    mv(target, original)
    dimensions = ["nace_r2", "geo", "time", indicator]
    demography && push!(dimensions, "leg_form")
    predicate = "geo IN ('FR','IT') AND $indicator='$item'"
    demography && (predicate *= " AND leg_form='TOTAL'")

    # The converter takes independent distinct dimensions before its Cartesian
    # product. Preserve each domain with deterministic physical row witnesses.
    source = "read_parquet('$original', file_row_number=true)"
    witnesses = join(["SELECT min(file_row_number) AS position_key FROM $source GROUP BY $d"
        for d in dimensions], " UNION ALL ")
    query = """
        COPY (
            SELECT * EXCLUDE(file_row_number) FROM $source
            WHERE ($predicate) OR file_row_number IN ($witnesses)
        ) TO '$target' (FORMAT PARQUET)
    """
    C.DBInterface.execute(conn, query)

    # Equality of multisets preserves duplicate source rows and missing cells.
    verify(left, right) = begin
        sql = "SELECT COUNT(*) FROM (($left EXCEPT ALL $right) UNION ALL ($right EXCEPT ALL $left))"
        only(C.execute(conn, sql)) == 0 || error("projection changed $table")
    end
    verify("SELECT * FROM '$original' WHERE $predicate", "SELECT * FROM '$target' WHERE $predicate")
    for d in dimensions
        verify("SELECT DISTINCT $d FROM '$original'", "SELECT DISTINCT $d FROM '$target'")
    end
    raw_rows = only(C.execute(conn, "SELECT COUNT(*) FROM '$original'"))
    selected = only(C.execute(conn, "SELECT COUNT(*) FROM '$target' WHERE $predicate"))
    retained = only(C.execute(conn, "SELECT COUNT(*) FROM '$target'"))
    0 < selected <= retained <= raw_rows || error("invalid projection size")
    stage("projection", table, raw_rows, selected, retained)
end

function project_all(conn)
    project_business(conn, "bd_9ac_l_form_r2", "indic_sb", "V11910", true)
    project_business(conn, "bd_l_form", "indic_sbs", "ENT_NR", true)
    project_business(conn, "sbs_na_sca_r2", "indic_sb", "V11110", false)
    project_business(conn, "sbs_ovw_act", "indic_sbs", "ENT_NR", false)
end
