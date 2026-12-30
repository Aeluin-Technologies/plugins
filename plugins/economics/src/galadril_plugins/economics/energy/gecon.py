"""Generate GCN optimization blocks without accepting executable user text."""

from .equilibrium import Model


def gcn(model: Model, price_persistence: float = 0.8) -> str:
    """Export the structural programs for external symbolic re-differentiation.

    The normalized steady state assumes unit TFP and import price. The shock
    scales and any estimation priors must be supplied by the research worker.
    """
    if isinstance(price_persistence, bool) or not -1 < price_persistence < 1:
        raise ValueError("stationary log-price process required")
    controls = ", Fuel[]" if model.eta else ""
    payment = " + P[] * Fuel[]" if model.eta else ""
    technology = (
        "L[] ^ (1 - alpha - eta) * Fuel[] ^ eta"
        if model.eta
        else "L[] ^ (1 - alpha)"
    )
    imports = (
        ""
        if not model.eta
        else f"""
block Imports {{
    identities {{ log(P[]) = rho * log(P[-1]) + epsP[]; }};
    shocks {{ epsP[]; }};
    calibration {{ rho = {float(price_persistence)}; }};
}};
"""
    )
    energy_ss = "P[ss] = 1; Fuel[ss] = eta * Y[ss];" if model.eta else ""
    eta = f"eta = {float(model.eta)};" if model.eta else ""
    state = model.steady()
    return f"""block Household {{
    controls {{ C[], K[], L[]; }};
    objective {{ U[] = log(C[]) + chi * log(1 - L[]) + beta * E[][U[1]]; }};
    constraints {{ C[] + K[] = R[] * K[-1] + W[] * L[] : lambda[]; }};
    calibration {{ beta = {float(model.beta)}; chi = {float(model.chi)}; }};
}};
block Firm {{
    controls {{ K[-1], L[]{controls}; }};
    objective {{ TC[] = -(R[] * K[-1] + W[] * L[]{payment}); }};
    constraints {{ Y[] = A[] * K[-1] ^ alpha * {technology} : mc[]; }};
    identities {{ mc[] = 1; }};
    calibration {{ alpha = {float(model.alpha)}; {eta} }};
}};
block Technology {{
    identities {{ log(A[]) = epsA[]; }};
    shocks {{ epsA[]; }};
}};
{imports}
block Steady_State {{
    identities {{
        A[ss] = 1;
        mc[ss] = 1;
        Y[ss] = {state.output};
        K[ss] = {state.capital};
        L[ss] = {state.labor};
        R[ss] = 1 / beta;
        W[ss] = {state.wage};
        C[ss] = {state.consumption};
        {energy_ss}
        lambda[ss] = 1 / C[ss];
        TC[ss] = -Y[ss];
        U[ss] = (log(C[ss]) + chi * log(1 - L[ss])) / (1 - beta);
    }};
}};
"""
