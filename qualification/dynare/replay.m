% Internal numerical comparison. No source arguments or interactive startup.
prefix = getenv("OCTAVE_HOME");
assert(strcmp(version(), "7.3.0"));
pkg("prefix", fullfile(prefix,"share","octave","packages"), fullfile(prefix,"lib","x86_64-linux-gnu","octave","packages"));
pkg("rebuild","-local");
addpath(fullfile(prefix,"lib","dynare","matlab"));
assert(strcmp(dynare_version(), "5.3"));
dynare sw_reference.mod noclearall nolog
assert(M_.endo_nbr == 40 && M_.exo_nbr == 7);
assert(M_.maximum_lag == 1 && M_.maximum_lead == 1);
[~, rank_ok, diagnostic] = check(M_,options_,oo_);
assert(rank_ok == 1 && diagnostic(1) == 0);
order = oo_.dr.order_var;
states = order(M_.nstatic + (1:M_.nspred));
transition = zeros(40);
transition(order,states) = oo_.dr.ghx;
impact = zeros(40,7);
impact(order,:) = oo_.dr.ghu;
forecast_path = simult_(M_, options_, oo_.dr.ys + 0.01, oo_.dr, zeros(8,7), 1);
responses = zeros(280,8);
for j = 1:7
    for i = 1:40
        field = [M_.endo_names{i} "_" M_.exo_names{j}];
        responses((j-1)*40+i,:) = oo_.irfs.(field);
    endfor
endfor
write_precision = "%.17g";
dlmwrite("steady.csv", oo_.dr.ys, "precision",write_precision);
dlmwrite("transition.csv", transition, "precision",write_precision);
dlmwrite("impact.csv", impact, "precision",write_precision);
dlmwrite("forecast.csv", forecast_path(:,2:end), "precision",write_precision);
dlmwrite("irfs.csv", responses, "precision",write_precision);
fid = fopen("order.txt","w");
fprintf(fid,"%s\n", M_.endo_names{:}, M_.exo_names{:});
fclose(fid);
