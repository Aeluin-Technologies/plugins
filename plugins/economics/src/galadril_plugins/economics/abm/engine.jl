"""Native quarterly simulations on approved, read-only calibration inputs."""
module EuropeanFirms

import BeforeIT as Bit
using Dates: DateTime
using JLD2: load
using Random: seed!
using SHA: sha256

const ORIGIN = DateTime(2019, 12, 31)
const TOLERANCE = 1e-7

"""Signed, ordered discrepancies for the five native ledger checks."""
struct LedgerMismatch <: Exception
    gaps::NTuple{5,Float64}
end

const BUNDLES = (
    FR = "a70364feddddc3e0e1e242657f89d6e4ca1668581e518c7aa85225e1a4dd4e9b",
    IT = "ad637ada0095d9e3a20106818e39806b8a13dac963ff557761302671fbb4d37b",
)

"""A closed contribution. Strength is the maximum investment reduction in bp."""
struct Prudence
    strength::Float64
    function Prudence(bp::Int)
        0 <= bp <= 5000 || throw(ArgumentError("response outside domain"))
        return new(bp / 10000)
    end
end

"""Preserve native ledgers and add a persistent per-firm credit stress signal."""
Bit.@object mutable struct Adaptive(Bit.Model) <: Bit.AbstractModel
    rule::Prudence
    stress::Vector{Float64}
    changed::Int
end

function adaptive(m::Bit.Model, rule::Prudence)
    return Adaptive(m.w_act, m.w_inact, m.firms, m.bank, m.cb, m.gov, m.rotw,
        m.agg, m.prop, m.data, rule, zeros(length(m.firms)), 0)
end

"""Change desired purchases before matching. Never write realized flows."""
function Bit.firms_expectations_and_decisions(m::Adaptive)
    plan = @invoke Bit.firms_expectations_and_decisions(m::Bit.AbstractModel)
    investment = plan[2]
    f, p = m.firms, m.prop
    p.G == 62 || error("requires the FIGARO 62-sector concordance")
    m.changed = 0
    for i in eachindex(investment)
        s = f.G_i[i]
        exposure = clamp(p.a_sg[24, s] + p.c_E_g[s], 0.0, 1.0)
        debt = max(f.L_i[i], 0.0)
        burden = debt / max(eps(), debt + max(f.D_i[i], 0.0))
        denied = f.DL_i[i] < f.DL_d_i[i]
        signal = (burden + denied) / 2
        m.stress[i] = (m.stress[i] + signal) / 2
        # Small or previously rationed firms defer part of replacement investment.
        if f.N_i[i] <= 10 || denied
            response = m.rule.strength * (1 + exposure) / 2
            original = investment[i]
            investment[i] *= 1 - response * m.stress[i]
            m.changed += investment[i] != original
        end
    end
    return plan
end

"""Record identifiable fallback branches of the pinned calibration, by country."""
function audit(country, co)
    c = co.calibration
    q = only(findall(==(Bit.date2num(ORIGIN)), vec(c["quarters_num"])))
    y = only(findall(==(Bit.date2num(ORIGIN)), vec(c["years_num"])))
    quarterly = ("firm_interest", "interest_government_debt", "government_deficit")
    annual = filter(k -> !Bit.has_quarterly(c, k * "_quarterly", q), quarterly)
    wages = haskey(c, "wages_by_sector") && size(c["wages_by_sector"], 2) >= y
    consolidated = Bit.has_quarterly(c, "firm_debt_consolidation_ratio_quarterly", q)
    sector_assets = all(k -> size(c[k], 1) == 62, ("fixed_assets", "dwellings"))
    census = map(k -> haskey(c, k), ("inactive_census", "unemployed_census"))
    clipped = count(<(0), co.figaro["intermediate_consumption"][:, :, y])
    @info "BeforeIT 2019Q4 input branches" country annual wages consolidated sector_assets census clipped
end

"""Load only reviewed Zenodo bytes from the provisioned offline depot."""
function calibration(country::String)
    country in ("FR", "IT") || throw(ArgumentError("unapproved bundle"))
    digest = country == "FR" ? BUNDLES.FR : BUNDLES.IT
    path = ENV["ABM_" * country]
    bytes2hex(open(sha256, path)) == digest || error("calibration digest mismatch")
    co = load(path, "calibration_object"; typemap=Dict("Main.CalibrationData" => Bit.CalibrationData))
    co isa Bit.CalibrationData || error("unexpected calibration type")
    audit(country, co)
    return co
end

"""Observe a single quarter. Each ledger must close independently."""
function observe(m::Bit.AbstractModel)
    d, f = m.data, m.firms
    income = last(d.nominal_gva) - last(d.compensation_employees) -
        last(d.operating_surplus) - last(d.taxes_production)
    nominal = last(d.nominal_gdp) - last(d.nominal_household_consumption) -
        last(d.nominal_government_consumption) - last(d.nominal_capitalformation) -
        last(d.nominal_exports) + last(d.nominal_imports)
    real = last(d.real_gdp) - last(d.real_household_consumption) -
        last(d.real_government_consumption) - last(d.real_capitalformation) -
        last(d.real_exports) + last(d.real_imports)
    gaps = (income, nominal, real, Bit.get_accounting_identity_banks(m)...)
    maximum(abs, gaps) <= TOLERANCE || throw(LedgerMismatch(gaps))

    jobs = sum(f.N_i)
    employment_hhi = sum(abs2, f.N_i ./ jobs)
    by_sector = zeros(m.prop.G)
    for i in eachindex(f.G_i)
        by_sector[f.G_i[i]] += f.Y_i[i] / f.beta_i[i]
    end
    inputs = m.prop.a_sg * by_sector
    input_hhi = sum(abs2, inputs ./ sum(inputs))
    insolvency = count((f.D_i .< 0) .& (f.E_i .< 0)) / length(f)
    rationed = count(f.DL_i .< f.DL_d_i) / length(f)
    changed = m isa Adaptive ? m.changed : 0
    gdp = last(d.real_gdp)
    price = last(d.nominal_gdp) / gdp
    row = (; gdp, price, firms=length(f), employment_hhi, input_hhi, insolvency,
        rationed, changed, investment=sum(f.I_d_i), income, nominal, real,
        central=gaps[4], commercial=gaps[5])
    all(isfinite, values(row)) && gdp > 0 && price > 0 || error("invalid observation")
    return row
end

"""Reconcile synthetic agents against the calibrated aggregate balance sheet."""
function reconcile(m, initial)
    f = m.firms
    deposits = sum(m.w_act.D_h) + sum(m.w_inact.D_h) + sum(f.D_h) + m.bank.D_h
    for (actual, key) in ((deposits, "D_H"), (sum(f.D_i), "D_I"), (sum(f.L_i), "L_I"))
        isapprox(actual, initial[key]; atol=TOLERANCE, rtol=0) || error("stock mismatch $key")
    end
    for (s, target) in enumerate(initial["N_s"])
        sum(f.N_i[f.G_i .== s]) == round(Int, target) || error("sector employment mismatch")
    end
end

"""Run a native trajectory with optional adaptive behavior and a first-quarter shock."""
function simulate(params, initial, seed::Int, horizon::Int, rule::Union{Nothing,Prudence}, bp::Int)
    0 <= seed <= typemax(UInt32) && 1 <= horizon <= 12 && -100 <= bp <= 100 ||
        throw(ArgumentError("out-of-domain experiment"))
    seed!(seed)
    native = Bit.Model(params, initial)
    reconcile(native, initial)
    m = isnothing(rule) ? native : adaptive(native, rule)
    path = [observe(m)]
    for step in 1:horizon
        if step == 1 && bp != 0
            Bit.step!(m; parallel=false, shock! = x -> (x.cb.r_bar += bp / 10000))
        else
            Bit.step!(m; parallel=false)
        end
        Bit.collect_data!(m)
        push!(path, observe(m))
    end
    return path
end

"""Re-estimate national parameters from the full bundle for each fidelity."""
function calibrate(co::Bit.CalibrationData, denominator::Int)
    denominator in (10000, 1000, 100, 10, 1) || throw(ArgumentError("invalid fidelity"))
    return Bit.get_params_and_initial_conditions(co, ORIGIN; scale=1 / denominator)
end

include("scenario.jl")

end
