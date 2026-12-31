# Strict high-fidelity diagnostic. No failed path enters an accepted ensemble.
include("engine.jl")
import .EuropeanFirms as EF
import BeforeIT as Bit
using Random: seed!
include("turnover.jl")


function inspect_fine(country, params, initial, response, shock)
    seed!(1729)
    native = Bit.Model(params, initial)
    EF.reconcile(native, initial)
    model = response == 0 ? native : EF.adaptive(native, EF.Prudence(response))
    origin = EF.observe(model)
    for quarter in 1:4
        if quarter == 1 && shock != 0
            Bit.step!(model; parallel=false, shock! = x -> (x.cb.r_bar += shock / 10000))
        else
            Bit.step!(model; parallel=false)
        end
        Bit.collect_data!(model)
        # Re-evaluate the stored Float64 micro fields in higher precision.
        ledger = setprecision(BigFloat, 128) do
            turnover(model)
        end
        @info "fine micro audit" country response shock quarter ledger
        row = EF.observe(model)
        println(join((country, response, shock, quarter, row.firms, row.gdp/origin.gdp - 1), '\t'))
    end
end

function fine()
    failures = 0
    for country in ("FR", "IT")
        params, initial = EF.calibrate(EF.calibration(country), 100)
        for (response, shock) in ((0, 0), (2500, 0), (0, 25))
            try
                inspect_fine(country, params, initial, response, shock)
            catch e
                e isa EF.LedgerMismatch || rethrow()
                @error "Rejected fine path" country response shock discrepancy=e.gaps
                failures += 1
            end
        end
    end
    failures == 0 || error("$failures fine paths failed independent accounting")
end

fine()
