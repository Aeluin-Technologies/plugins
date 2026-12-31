# Synthetic national panels. Never serialize worker-level or firm-level states.
include("micro_checks.jl")
include(joinpath(@__DIR__, "..", "..", "plugins", "economics", "src",
    "galadril_plugins", "economics", "abm", "engine.jl"))
import .EuropeanFirms as EF
import BeforeIT as Bit
using Random: seed!

"""Capture opening strata and enough state to reject mismatched paired draws."""
function opening(model)
    f, w = model.firms, model.w_act
    valid_graph(w.ID, f.ID, w.O_h, f.N_i)
    return (; jobs=copy(f.N_i), sector=copy(f.G_i), employers=copy(w.O_h),
        income=copy(w.Y_h), loans=copy(f.L_i), cash=copy(f.D_i), equity=model.bank.E_k)
end

"""Compare the charge calculated from pre-reset firm books with native refinancing."""
function refinancing(model)
    f = model.firms
    ids = findall((f.D_i .< 0) .& (f.E_i .< 0))
    isempty(ids) && return ids, 0.0
    rate = model.prop.zeta_b * model.agg.P_bar_CF
    charge = sum(f.L_i[i] - f.D_i[i] - rate*f.K_i[i] for i in ids)
    trial = deepcopy(model)
    Bit.finance_insolvent_firms!(trial)
    abs(model.bank.E_k - trial.bank.E_k - charge) <= EF.TOLERANCE ||
        error("refinancing charge mismatch")
    all(i -> trial.firms.D_i[i] == 0 && trial.firms.L_i[i] == rate*f.K_i[i], ids) ||
        error("firm reset mismatch")
    return ids, charge
end

function panel(inputs, seed, cap, shock)
    seed!(seed)
    native = Bit.Model(inputs...)
    EF.reconcile(native, inputs[2])
    rule = cap == 0 ? nothing : EF.Prudence(cap)
    m = isnothing(rule) ? native : EF.adaptive(native, rule)
    initial = opening(m)
    f, w = m.firms, m.w_act
    previous = copy(initial.employers)
    path = [EF.observe(m)]
    routes = Set{Tuple{Int,Int}}()
    events = zeros(Int, length(f))
    prior_jobs = switches = cross = 0
    total_charge = 0.0
    for q in 1:4
        slots, charge = refinancing(m)
        events[slots] .+= 1
        total_charge += charge
        prior_jobs += sum(f.N_i)
        if q == 1 && shock != 0
            Bit.step!(m; parallel=false, shock! = x -> (x.cb.r_bar += shock/10000))
        else
            Bit.step!(m; parallel=false)
        end
        Bit.collect_data!(m)
        push!(path, EF.observe(m))
        valid_graph(w.ID, f.ID, w.O_h, f.N_i)
        f.G_i == initial.sector || error("industry reassignment")
        flows = mobility(previous, w.O_h, f.G_i)
        switches += flows.switches
        cross += flows.cross
        union!(routes, flows.routes)
        copyto!(previous, w.O_h)
    end
    if seed == 1729
        path == EF.simulate(inputs..., seed, 4, rule, shock) || error("diagnostic changed path")
    end
    high = initial.loans .> max.(initial.cash, 0)
    small = initial.jobs .<= 10
    job_change(mask) = sum(f.N_i[mask]) / sum(initial.jobs[mask]) - 1
    incidence(mask) = count(>(0), events[mask]) / count(mask)
    distinct = count(>(0), events)
    metrics = (; gdp=last(path).gdp, worker_gini=gini(w.Y_h), firm_gini=gini(f.N_i),
        switches=switches/prior_jobs, cross=cross/prior_jobs,
        routes=1000*length(routes)/sum(initial.jobs),
        events=1000*sum(events)/length(f), repeats=sum(events)-distinct,
        backlog=last(path).insolvency, charge=total_charge/initial.equity,
        high_debt=incidence(high), low_debt=incidence(.!high),
        small_jobs=job_change(small), large_jobs=job_change(.!small))
    all(isfinite, values(metrics)) || error("nonfinite metric or empty group")
    return initial, metrics
end

function compare(country, scale, inputs, seed)
    start, base = panel(inputs, seed, 0, 0)
    for (cap, shock) in ((0,0), (0,25), (2500,0), (2500,25))
        if cap == shock == 0
            row = base
        else
            opening_state, row = panel(inputs, seed, cap, shock)
            opening_state == start || error("unpaired microstates")
        end
        println(join(("MICRO", country, scale, seed, cap, shock, values(row)...), '\t'))
    end
end

for country in ("FR","IT"), scale in (10000,1000)
    inputs = EF.calibrate(EF.calibration(country), scale)
    for seed in 1729:1731
        compare(country, scale, inputs, seed)
    end
end
