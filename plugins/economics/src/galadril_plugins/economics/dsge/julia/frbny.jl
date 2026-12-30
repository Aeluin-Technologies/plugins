# Offline DSGE.jl qualification in the pinned package directory only.
import DSGE
using SHA: sha256
using LinearAlgebra: eigvals

"""Compare each coefficient to the corresponding pinned reference layout."""
function compare_fixture(file, digest, fields)
    path = joinpath(pkgdir(DSGE), "test", "models", "representative", "m1002", file)
    bytes2hex(sha256(read(path))) == digest || error("unexpected fixture")
    DSGE.HDF5.h5open(path, "r") do reference
        for (name, value) in fields
            expected = read(reference, name)
            size(value) == size(expected) || error("wrong dimensions for $name")
            all(isfinite, value) || error("nonfinite $name")
            all(isapprox.(value, expected; atol=1e-8, rtol=1e-8)) || error("divergent $name")
            println("matrix\t", name, '\t', maximum(abs, value - expected))
        end
    end
end

"""Re-solve ss10 and emit deviations caused by one positive rm_sh standard deviation."""
function replicate()
    pkgversion(DSGE) == v"1.3.0" || error("unexpected DSGE release")
    model = DSGE.Model1002("ss10")
    structural = DSGE.eqcond(model)
    compare_fixture("eqcond.h5", "0dd4edae56f7aa0e25cb3482feb9a925d973e95eade7dd3d567e55e8bd5580b8",
                    zip(("G0", "G1", "C", "PSI", "PIE"), structural))
    transition, impact, constant = DSGE.solve(model)
    compare_fixture("transition.h5", "a41d1c73722e4ff6b38d54fdf7c1ea2d26b5c0fe8fe480047ec0096c043a4bc8",
                    ("TTT" => transition, "RRR" => impact, "CCC" => constant))
    maximum(abs, eigvals(transition)) < 1 || error("unstable transition")
    obs = DSGE.measurement(model, transition, impact, constant)
    compare_fixture("measurement.h5", "2a4df3192df201937063213930407003cad3952161c91a34fb337c7cf585dd21",
                    (String(key) => obs[key] for key in (:ZZ, :QQ, :DD, :EE)))
    idx = model.exogenous_shocks[:rm_sh]
    idx == 7 && model.observables[:obs_nominalrate] == 6 || error("unexpected index")
    state = impact[:, idx] * sqrt(obs[:QQ][idx, idx])
    for quarter in 1:20
        println("ss10\t", quarter, '\t', join(obs[:ZZ] * state, '\t'))
        state = transition * state
    end
end

replicate()
