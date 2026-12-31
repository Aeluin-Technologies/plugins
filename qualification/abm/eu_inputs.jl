# Independent national calibrations using published Zenodo 18698434 inputs.
include(joinpath(@__DIR__, "..", "..", "plugins", "economics", "src",
    "galadril_plugins", "economics", "abm", "engine.jl"))
include("eu27_pins.jl")
import .EuropeanFirms as EF
import BeforeIT as Bit
using Dates: DateTime
using JLD2: load
using SHA: sha256

"""Verify the publication pin before decoding any Julia object."""
function bundle(country, digest)
    path = ENV["ABM_" * country]
    bytes2hex(open(sha256, path)) == digest || error("bundle checksum failed")
    co = load(path, "calibration_object"; typemap=Dict("Main.CalibrationData" => Bit.CalibrationData))
    co isa Bit.CalibrationData || error("unexpected calibration type")
    EF.audit(country, co)
    return co
end
