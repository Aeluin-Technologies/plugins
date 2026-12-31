# Single-use MacroModelling worker. Only reviewed expressions, no caller source.
using MacroModelling
using SHA: sha256

pkgversion(MacroModelling) == v"0.3.1" || error("unexpected MacroModelling release")

@model ForwardDemand begin
    demand[0] = 0.6 * demand[1] + income[0]
    income[0] = intercept + 0.8 * income[-1] + 0.01 * income_shock[x]
end
@parameters ForwardDemand silent = true begin
    intercept = 0.2
end

"""Check the first-order solution against the exact discounted-income response."""
function evaluate_response(model, cost)
    response = get_irf(model; algorithm=:first_order, variables=:demand,
                       shocks=:income_shock, periods=20, levels=false, verbose=true, caching=false, use_workspaces=false)
    values = Tuple(vec(Array(response)))
    length(values) == 20 || error("unexpected response dimensions")
    oracle = ntuple(t -> 0.01 * 0.8^(t - 1) / (1 + cost - 0.6 * 0.8), 20)
    distance = maximum(abs.(values .- oracle))
    distance < 1e-8 || error("discounted demand response mismatch")
    return (; values, distance)
end

"""Apply a reviewed input-cost feedback, then undo it in the disposable worker."""
function revise(model)
    baseline = evaluate_response(model, 0.0)
    add_equation!(model, :(input_cost[0] = 0.25 * demand[0]))
    update_equations!(model, 1, :(demand[0] = 0.6 * demand[1] + income[0] - input_cost[0]))
    add_calibration_equation!(model, :(income[ss] = 1.5 | intercept))
    update_calibration_equations!(model, 1, :(income[ss] = 2.0 | intercept))
    steady = get_steady_state(model; derivatives=false)
    isapprox(steady(:income), 2.0; atol=1e-8) || error("calibration failed")
    isapprox(steady(:input_cost), 0.25 * steady(:demand); atol=1e-8) || error("cost identity failed")
    isapprox(steady(:demand), 2.0 / (1.25 - 0.6); atol=1e-8) || error("revised steady state failed")
    remove_calibration_equation!(model, 1; parameters=:intercept => 0.4)
    # Eliminate the static cost identity exactly before solving the dynamic pencil.
    update_equations!(model, 1, :(demand[0] = (0.6 * demand[1] + income[0]) / 1.25))
    remove_equation!(model, 3)
    revised = evaluate_response(model, 0.25)
    revised.values[1] < baseline.values[1] || error("no contribution effect")
    digest = mktempdir() do directory
        cd(directory) do
            export_model(model; order=1, irf_periods=20)
            bytes2hex(sha256(read("ForwardDemand.mod")))
        end
    end
    update_equations!(model, 1, :(demand[0] = 0.6 * demand[1] + income[0]); parameters=:intercept => 0.2)
    restored = evaluate_response(model, 0.0)
    maximum(abs.(restored.values .- baseline.values)) < 1e-8 || error("restore failed")
    history = Tuple(change.action for change in get_revision_history(model))
    history == (:add_equation, :update_equation, :add_calibration_equation,
                :update_calibration_equation, :remove_calibration_equation,
                :update_equation, :remove_equation, :update_equation) || error("unexpected edit history")
    println("history\t", join(history, '\t'))
    println("export\t", digest)
    for (name, path) in (("parent", baseline), ("child", revised), ("restored", restored))
        println(name, '\t', path.distance, '\t', join(path.values, '\t'))
    end
end

revise(ForwardDemand)
