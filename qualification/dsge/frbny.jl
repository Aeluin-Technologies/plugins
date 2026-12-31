# Isolated headless ss10 experiment. Only training data enter this worker.
import DSGE
using LinearAlgebra: diag, eigvals

"""Evaluate a monetary shock scale by integrating the latent states."""
function condition_ss10(scale, training)
    model = DSGE.Model1002("ss10")
    model.exogenous_shocks[:rm_sh] == 7 || error("incorrect monetary shock")
    model.observables[:obs_nominalrate] == 6 || error("incorrect policy rate")
    model[:σ_r_m] = scale
    dynamics, impact, constant = DSGE.solve(model)
    maximum(abs, eigvals(dynamics)) < 1 || error("unstable dynamics")
    obs = DSGE.measurement(model, dynamics, impact, constant)
    isapprox(obs[:QQ][7,7], scale^2; atol=1e-14, rtol=0) || error("incorrect variance")
    observations = fill(NaN, 19, 12)
    observations[6,:] = training
    likelihood, _, _, _, _, _, _, state, covariance =
        DSGE.StateSpaceRoutines.kalman_filter(
            observations, dynamics, impact, constant, obs[:QQ], obs[:ZZ],
            obs[:DD], obs[:EE], zeros(84), zeros(84,84))
    all(isfinite, likelihood) || error("nonfinite likelihood")

    system = DSGE.System(DSGE.Transition(dynamics, impact, constant), obs)
    _, center, _, _ = DSGE.forecast(system, state, zeros(24,4))
    innovation = impact * obs[:QQ] * impact'
    variance = zeros(19,4)
    for t in 1:4
        covariance = dynamics * covariance * dynamics' + innovation
        variance[:,t] = diag(obs[:ZZ] * covariance * obs[:ZZ]' + obs[:EE])
    end
    all(isfinite, center) && all(isfinite, variance) && minimum(variance) >= 0 ||
        error("invalid component distribution")
    return (; loglik=sum(likelihood), center, variance)
end

"""Enumerate the complete prior and combine within- and between-model variance."""
function estimate(training)
    length(training) == 12 && all(isfinite, training) || error("invalid training window")
    scales = [0.119, 0.238, 0.476]
    components = [condition_ss10(x, training) for x in scales]
    loglik = [component.loglik for component in components]
    joint = loglik + log.([0.25, 0.50, 0.25])
    evidence = maximum(joint) + log(sum(exp.(joint .- maximum(joint))))
    weights = exp.(joint .- evidence)
    all(>(0), weights) && abs(sum(weights) - 1) <= 1e-12 || error("invalid posterior")
    mean_scale = sum(weights .* scales)
    sd_scale = sqrt(sum(weights .* (scales .- mean_scale).^2))
    center = sum(w * part.center for (w, part) in zip(weights, components))
    variance = sum(w * (part.variance + (part.center - center).^2)
                   for (w, part) in zip(weights, components))
    println("loglik\t", join(loglik, '\t'))
    println("weights\t", join(weights, '\t'))
    println("posterior\t", join((evidence, mean_scale, sd_scale), '\t'))
    for t in 1:4
        println("mean\t", t, '\t', join(center[:,t], '\t'))
        println("sd\t", t, '\t', join(sqrt.(variance[:,t]), '\t'))
    end
end

pkgversion(DSGE) == v"1.3.0" || error("unexpected DSGE release")
estimate(parse.(Float64, ARGS))
