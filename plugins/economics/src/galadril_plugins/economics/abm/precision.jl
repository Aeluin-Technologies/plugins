# Separated numerical experiment on BeforeIT 0.6.0's public model extension point.
include("engine.jl")
include("turnover.jl")
import .EuropeanFirms as EF
import BeforeIT as Bit
using Quadmath: Float128
using Random: seed!

"""Forward native model state, specializing only the stock buffer used in matching."""
struct InventoryPrecision{T,M<:Bit.AbstractModel} <: Bit.AbstractModel
    owner::M
end

Base.getproperty(m::InventoryPrecision, key::Symbol) =
    key === :owner ? getfield(m, :owner) : getproperty(getfield(m, :owner), key)

Bit.firms_expectations_and_decisions(m::InventoryPrecision) =
    Bit.firms_expectations_and_decisions(m.owner)

"""Reuse each upstream matching stage with one scratch vector of precision T."""
function Bit.search_and_matching!(m::InventoryPrecision{T}; parallel=false) where T
    parallel && throw(ArgumentError("serial experiment only"))
    supply = Bit.initialize_variables_firms_market(m.firms, m.rotw, m.prop)
    demand = Bit.initialize_variables_retail_market(
        m.firms, m.rotw, m.prop, m.agg, m.w_act, m.w_inact, m.gov, m.bank)
    technology, weights, price, available, capacity, sector, capital, materials, cost, capcost = supply
    _, _, _, _, _, _, _, _, _, _, domestic, imported, consumption, housing,
        government, exports, c_price, i_price, g_price, x_price = demand
    balance = similar(available, T)
    reserve = similar(capacity)
    guard = ReentrantLock()
    for product in 1:m.prop.G
        vendors = findall(==(product), sector)
        copyto!(balance, available)
        copyto!(reserve, capacity)
        Bit.perform_firms_market!(product, m.firms, technology, weights, price,
            available, capacity, capital, materials, cost,
            capcost, vendors, balance, reserve, sector)
        Bit.perform_retail_market!(product, m.agg, m.gov, m.rotw, demand...,
            balance, reserve, vendors, price, available, sector, guard, false)
    end
    return Bit.update_aggregate_variables!(m.agg, m.w_act, m.w_inact, m.firms, m.bank,
        m.gov, m.rotw, capcost, capital, cost, materials, consumption, housing,
        domestic, imported, government, exports, c_price, i_price, g_price, x_price)
end

function trajectory(::Type{T}, params, initial, response, shock) where T
    seed!(1729)
    native = Bit.Model(params, initial)
    EF.reconcile(native, initial)
    owner = response == 0 ? native : EF.adaptive(native, EF.Prudence(response))
    model = InventoryPrecision{T,typeof(owner)}(owner)
    rows = [EF.observe(owner)]
    worst = 0.0
    for quarter in 1:4
        if quarter == 1 && shock != 0
            Bit.step!(model; parallel=false, shock! = x -> (x.cb.r_bar += shock / 10000))
        else
            Bit.step!(model; parallel=false)
        end
        Bit.collect_data!(owner)
        push!(rows, EF.observe(owner))
        ledger = setprecision(BigFloat, 128) do
            turnover(owner)
        end
        residual = maximum(abs, (ledger.nominal, ledger.volume, ledger.central))
        residual <= EF.TOLERANCE || error("independent ledger failed $ledger")
        worst = max(worst, Float64(residual))
    end
    return rows, worst
end

function experiment(countries)
    control = EF.calibrate(EF.calibration("FR"), 10000)
    ordinary = EF.simulate(control..., 1729, 4, nothing, 0)
    replay, _ = trajectory(Float64, control..., 0, 0)
    replay == ordinary || error("matching orchestration changed Float64 behavior")
    println("country\tresponse\tshock\tfirms\tworst_micro_gap\tterminal_GDP")
    for country in countries
        inputs = EF.calibrate(EF.calibration(country), 100)
        for (response, shock) in ((0, 0), (2500, 0), (0, 25))
            path, worst = trajectory(Float128, inputs..., response, shock)
            println(join((country, response, shock, last(path).firms, worst, last(path).gdp), '\t'))
            flush(stdout)
        end
    end
end
