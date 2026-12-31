"""Compare independently summed supplier and buyer records before final-use taxes."""
function turnover(m)
    f, r, g, b = m.firms, m.rotw, m.gov, m.bank
    total(v) = sum(BigFloat, v)
    amount(p, q) = sum(BigFloat(p[i]) * q[i] for i in eachindex(p, q))
    c = total(m.w_act.C_h) + total(m.w_inact.C_h) + total(f.C_h) + b.C_h
    i = total(m.w_act.I_h) + total(m.w_inact.I_h) + total(f.I_h) + b.I_h
    sales = amount(f.P_i, f.Q_i) + amount(r.P_m, r.Q_m)
    purchases = c + i + g.C_j + r.C_l + amount(f.P_CF_i, f.I_i) + amount(f.P_bar_i, f.DM_i)
    volume = total(f.Q_i) + total(r.Q_m) - total(f.I_i) - total(f.DM_i) -
        c / m.agg.P_bar_h - i / m.agg.P_bar_CF_h - BigFloat(g.C_j) / g.P_j - BigFloat(r.C_l) / r.P_l
    central = BigFloat(m.cb.E_CB) + r.D_RoW - g.L_G + b.D_k
    return (nominal=sales-purchases, volume=volume, central=central,
        relative_turnover=(sales-purchases)/sales,
        relative_gdp=(sales-purchases)/last(m.data.nominal_gdp))
end
