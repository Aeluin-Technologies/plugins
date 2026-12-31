# Standalone ABCredit research profile. No BeforeIT state or parameters enter.
import ABCredit
using Random: seed!

function credit_path(seed::Int)
    seed!(seed)
    m = ABCredit.initialise_model(1000, 100, 20)
    d = ABCredit.run_one_sim!(m, 1000; seed=seed, burn_in=100)
    all(x -> isfinite(x) && x > 0, d.Y_real) || error("invalid real output")
    debt = d.totalDeb .+ d.totalDeb_k
    all(isfinite, debt) && all(isfinite, d.bankruptcy_rate) || error("invalid credit path")
    return (; output=d.Y_real, debt=debt, bankruptcies=d.bankruptcy_rate)
end

function check_conservation(seed::Int)
    seed!(seed)
    economy = ABCredit.initialise_model(1000, 100, 20; params=ABCredit.PARAMS_GRAZZINI)
    economy.gov.subsidy = 0.0
    economy.params[:tax_rate] = 0.0
    money = ABCredit.get_tot_money(economy)
    for _ in 1:100
        ABCredit.one_model_step!(economy)
        abs(ABCredit.get_tot_money(economy) - money) <= 1e-5 || error("monetary conservation failed")
    end
end

check_conservation(1729)
baseline = credit_path(1729)
baseline == credit_path(1729) || error("non-reproducible ABCredit replication")
println("ABCredit/0.1.3\t1729\t1000\t100")
for row in zip(values(baseline)...)
    println(join(row, '\t'))
end
