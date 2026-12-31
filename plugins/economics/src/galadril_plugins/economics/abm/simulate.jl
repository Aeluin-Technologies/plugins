# The host admits exactly one scenario per isolated Julia worker.
include("engine.jl")
import .EuropeanFirms as EF

EF.emit(ARGS, EF.scenario(ARGS))
