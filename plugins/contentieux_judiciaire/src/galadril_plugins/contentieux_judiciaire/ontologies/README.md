# French civil and criminal proceedings

This optional distribution depends on Law 0.5.0. Publish the shared
foundations and litigation modules before publishing [law.judiciaire](judiciaire.gol)
or [law.penal](penal.gol). Both modules retain their court vocabularies
and adopt version 0.10.0 with the shared Law imports. Neither depends on the administrative plugin.

Each module imports the neutral 0.10.0 proceeding stage and status from
Law. Republishing changes generation pins even when the local version
remains unchanged. Review legacy stage and status codes against the new
definitions before replacing linked records. Retain the original court and
case references. A court label alone establishes no procedural role.
