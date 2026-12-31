//! Offline GOL qualification for economics. Never reuse this deny-all
//! authority for publication. Compile as a Rust test with GOL defaults.
#![forbid(unsafe_code)]
#![deny(warnings)]

use std::collections::BTreeSet;

use galadril_ontology::archive::{ArchiveError, compile_archive};
use galadril_ontology::authorization::{
    AuthorityRevision, CedarInput, CedarResource, Flow, Operation,
    RelationshipInput, RelationshipResource, Route, SecurityEnvironment, Sink,
    SinkKind,
};
use galadril_ontology::deduction::{
    Engine, Reference as Oracle, Scope, verify,
};
use galadril_ontology::rules::Polarity::{Refute, Support};
use galadril_ontology::rules::Program;
use galadril_ontology::semantic::{Environment, Project, analyze_project};
use galadril_ontology::syntax::parse_source;
use galadril_ontology::{
    Classification, Declaration, ExternalTypeRegistry, FieldRef, Reference,
    Version, VersionedName,
};

const SOURCE: &str = include_str!(
    "../../plugins/economics/src/galadril_plugins/economics/ontologies/macro.gol"
);
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn identity(name: &str) -> Result<VersionedName> {
    Ok(VersionedName::new(name.parse()?, Version::new(1, 0, 0)))
}

fn revision(name: &str) -> Result<AuthorityRevision> {
    Ok(AuthorityRevision::new(identity(name)?, [1; 32]))
}

fn analyze(text: &str) -> Result<Project> {
    let registry = ExternalTypeRegistry::default();
    let source = parse_source("macro.gol", text)?;
    Ok(analyze_project(&[source], &Environment::new(&registry))?)
}

fn check_labels(project: &Project) -> Result<()> {
    for module in project.modules().values() {
        for (name, declaration) in module.declarations().iter() {
            if let Declaration::Entity(entity) = declaration {
                let owner = module.module().reference(name.clone());
                for (field, _) in entity.fields.iter() {
                    let reference =
                        FieldRef::new(owner.clone(), field.clone());
                    let label = project
                        .security()
                        .get(&reference.into())
                        .and_then(|security| security.label.as_ref());
                    if label.is_none_or(|id| {
                        id.key().name().as_str() != "EconomicData"
                    }) {
                        return Err("unprotected economic field".into());
                    }
                }
            }
        }
    }
    Ok(())
}

#[test]
fn every_entity_field_has_an_explicit_label() -> Result<()> {
    check_labels(&analyze(SOURCE)?)?;
    let stripped = SOURCE.replacen(" @label(EconomicData)", "", 1);
    assert!(check_labels(&analyze(&stripped)?).is_err());
    Ok(())
}

fn deny_all(project: &Project) -> Result<SecurityEnvironment> {
    let mut deployment = SecurityEnvironment::new(
        revision("fixture.deployment")?,
        Flow::new(Classification::Restricted),
    );
    let mut spice = RelationshipInput::new(
        revision("fixture.rebac")?,
        revision("fixture.bridge")?,
    );
    let mut cedar = CedarInput::new(
        revision("fixture.cedar")?,
        "IAM::Actor".parse()?,
        "forbid(principal,action,resource);",
    );
    cedar.schemas.push("namespace IAM { entity Actor; }".into());
    for (reference, security) in project.security() {
        match reference {
            Reference::Symbol(symbol) if security.resource.is_some() => {
                let mut resource = CedarResource::new(
                    format!("Gol::{}", symbol.key().name()).parse()?,
                );
                let mut permissions = BTreeSet::new();
                for action in
                    ["read", "write", "execute", "describe", "transfer"]
                {
                    resource
                        .actions
                        .insert(format!("Gol::Action::\"{action}\"").parse()?);
                    permissions.insert(action.parse()?);
                }
                cedar.resources.insert(symbol.clone(), resource);
                spice.resources.insert(
                    symbol.clone(),
                    RelationshipResource::new("gol_resource", permissions),
                );
                deployment.routes.insert(
                    Route::new(symbol.clone(), Operation::Read),
                    BTreeSet::from(["read_access".parse()?]),
                );
            },
            Reference::Field(field) => {
                deployment.routes.insert(
                    Route::new(field.clone(), Operation::Read),
                    BTreeSet::new(),
                );
            },
            _ => {},
        }
    }
    deployment.cedar = Some(cedar);
    deployment.relationship = Some(spice);
    let mut sink = Sink::new(SinkKind::Internal, Classification::Restricted);
    sink.compartments.insert("Economics".parse()?);
    deployment.sinks.insert("Internal".parse()?, sink);
    Ok(deployment)
}

#[test]
fn archive_requires_approval_and_pins_semantics() -> Result<()> {
    let project = analyze(SOURCE)?;
    let mut deployment = deny_all(&project)?;
    let archive = compile_archive(&project, &deployment)?;
    let commented = analyze(&format!("// série révisée\n{SOURCE}"))?;
    assert_eq!(
        archive.pin(),
        compile_archive(&commented, &deployment)?.pin()
    );
    let changed = analyze(&SOURCE.replace("1..9999", "2..9999"))?;
    assert_ne!(archive.pin(), compile_archive(&changed, &deployment)?.pin());
    deployment.cedar = None;
    assert!(matches!(
        compile_archive(&project, &deployment),
        Err(ArchiveError::Security(_))
    ));
    Ok(())
}

#[test]
fn invalid_sources_fail_before_publication() {
    for (key, bad) in [
        ("Ref<Territory>", "Ref<NoSuchTerritory>"),
        (
            "information_cutoff_unix_us <= issued_at_unix_us",
            "information_cutoff_unix_us <= target_period",
        ),
        ("1..9999", "9999..1"),
        (
            "PublishedByCutoff(Candidate)",
            "PublishedByCutoff(Undefined)",
        ),
    ] {
        assert!(analyze(&SOURCE.replace(key, bad)).is_err(), "{key}");
    }
}

#[test]
fn quantile_probabilities_are_interior_basis_points() -> Result<()> {
    let project = analyze(SOURCE)?;
    let schema = project.shapes().ok_or("missing forecast shapes")?;
    for value in [-1, 0, 1, 5000, 9999, 10000, 10001] {
        assert_eq!(
            schema
                .validate("QuantileBps", value.to_string().as_bytes())
                .is_ok(),
            (1..10000).contains(&value)
        );
    }
    Ok(())
}

#[test]
fn signed_historical_evidence_matches_all_truth_assignments() -> Result<()> {
    let tree = parse_source("macro.gol", SOURCE)?;
    let extension = tree
        .modules
        .iter()
        .flat_map(|module| &module.value.extensions)
        .find(|ext| ext.value.name.value == "HistoricalEvidence")
        .ok_or("missing rule profile")?;
    let program = Program::compile(extension.value.body)?;
    let positive = program.atom("Contemporaneous", &["Vintage"], Support)?;
    let negative = program.atom("Contemporaneous", &["Vintage"], Refute)?;
    let names = ["PublishedByCutoff", "AcquiredByCutoff", "ArchivedEdition"];
    for mask in 0..64_u64 {
        let mut facts = Vec::new();
        for (index, name) in names.iter().enumerate() {
            for (shift, sign) in [(0, Support), (3, Refute)] {
                if mask & (1 << (index + shift)) != 0 {
                    facts.push(program.atom(name, &["Vintage"], sign)?);
                }
            }
        }
        let scope = Scope::new([1; 32], program.digest()?, mask + 1)?;
        let snapshot = program.snapshot(scope, &facts)?;
        let model = verify(&snapshot, &Oracle.derive(&snapshot)?)?;
        assert_eq!(model.contains(positive), mask & 7 == 7, "{mask}");
        assert_eq!(model.contains(negative), mask >> 3 != 0, "{mask}");
    }
    Ok(())
}
