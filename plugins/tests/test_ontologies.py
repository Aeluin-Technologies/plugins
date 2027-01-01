"""Plugin sources carry contracts without implementing a second GOL compiler."""

import unittest
from importlib.resources import files

from galadril_plugin_runtime import PluginRegistry
from galadril_plugin_sdk import MarketplaceDescriptor, PluginManifest
from galadril_plugin_sdk.instances import Assertion, DefinitionPin, InstanceBody
from galadril_plugin_sdk.ontologies import (
    GolPackageManifest,
    GolSource,
    OntologyPackage,
)
from galadril_plugins.contentieux_administratif.migrations.legacy_codes import (
    translate_codes,
)
from galadril_plugins.law.links import ExhibitReference, ProceedingLink
from galadril_plugins.law.proceedings import JoinderReview, WorkDocument
from pydantic import ValidationError

from plugins.tests.json_assertions import json_at


class Packages(unittest.TestCase):
    def test_catalog_ships_sources_instead_of_a_second_ontology_model(
        self,
    ) -> None:
        packages = PluginRegistry.discover().ontology_packages()
        self.assertEqual(len(packages), 11)
        self.assertIn(
            "economics.macro",
            {json_at(p, "id", expected=str) for p in packages},
        )
        for package in packages:
            with self.subTest(package=package["id"]):
                self.assertNotIn("ontologies", package)
                self.assertNotIn("imports", package)
                publication = OntologyPackage.model_validate(
                    {
                        key: value
                        for key, value in package.items()
                        if key not in {"plugin_id", "plugin_version"}
                    }
                )
                for source in publication.files:
                    self.assertTrue(source.path.endswith(".gol"))
                    self.assertIn("ontology ", source.text)
                    if publication.id != "law.litigation":
                        self.assertIn('resource: "gol_resource";', source.text)

    def test_mail_contracts_and_mapping_metadata_remain_explicit(self) -> None:
        mail = next(
            package
            for package in PluginRegistry.discover().ontology_packages()
            if package["id"] == "communication.mail"
        )
        self.assertEqual(
            mail["contracts"],
            {
                "utils.input.email": {
                    "mode": "optional",
                    "targets": ["communication.mail::Message"],
                },
                "utils.algorithm.message_observation": {
                    "mode": "required",
                    "targets": ["communication.mail::Message"],
                },
                "utils.algorithm.attachment_observation": {
                    "mode": "required",
                    "targets": ["communication.mail::Attachment"],
                },
            },
        )
        bindings = mail["bindings"]
        assert isinstance(bindings, dict)
        self.assertIn("communication.mail::MessageBcc", bindings)
        self.assertEqual(
            json_at(bindings, "communication.mail::MessageBcc", "visibility"),
            "mailbox_owner",
        )
        self.assertIn(
            'import type gal.time::Instant version "1.0.0";',
            json_at(mail["files"], 0, "text", expected=str),
        )

    def test_law_contracts_preserve_restricted_fields_and_dependency_imports(
        self,
    ) -> None:
        packages = PluginRegistry.discover().ontology_packages()
        socle = next(item for item in packages if item["id"] == "law.core")
        self.assertIn(
            "classification: Restricted;",
            json_at(socle["files"], 0, "text", expected=str),
        )
        self.assertIn(
            "compartments: [Legal];",
            json_at(socle["files"], 0, "text", expected=str),
        )
        admin = next(
            item for item in packages if item["id"] == "law.administratif"
        )
        self.assertEqual(socle["plugin_id"], "law")
        self.assertEqual(socle["version"], "0.10.0")
        source = json_at(socle["files"], 0, "text", expected=str)
        self.assertIn(
            "enum PartyKind { natural_person, legal_person, other }", source
        )
        self.assertIn(
            "field party_kind: Option<PartyKind> @label(LegalData);", source
        )
        self.assertIn("access PartyKind {", source)
        for symbol in ("ProceedingLink", "ExhibitReference"):
            self.assertIn(f"access {symbol} {{", source)
            entity = source.split(f"entity {symbol} {{")[1].split("}")[0]
            for field in ("source", "target"):
                self.assertIn(
                    f"field {field}: Ref<Proceeding> @label(LegalData);", entity
                )
            self.assertEqual(
                entity.count("field "), entity.count("@label(LegalData)")
            )
            self.assertNotIn("passage:", entity)
        self.assertIn(
            "field link: Ref<ProceedingLink> @label(LegalData);", source
        )
        self.assertIn(
            "field source_exhibit: Ref<Exhibit> @label(LegalData);", source
        )
        self.assertEqual(admin["plugin_id"], "contentieux_administratif")
        self.assertEqual(
            {
                json_at(item, "id", expected=str)
                for item in packages
                if item["plugin_id"] == "contentieux_judiciaire"
            },
            {"law.judiciaire", "law.penal"},
        )
        self.assertEqual(admin["version"], "0.10.0")
        self.assertIn(
            "@label(LegalData)",
            json_at(admin["files"], 0, "text", expected=str),
        )
        self.assertIn(
            'import law.litigation version "0.10.0" as LawLitigation;',
            json_at(admin["files"], 0, "text", expected=str),
        )
        self.assertNotIn(
            "extends", json_at(admin["files"], 0, "text", expected=str)
        )

    def test_working_records_match_the_restricted_publication(self) -> None:
        package = files("galadril_plugins.law")
        source = package.joinpath("ontologies/core.gol").read_text(
            encoding="utf-8"
        )
        manifest = PluginManifest.model_validate_json(
            package.joinpath("plugin.json").read_bytes()
        )
        context = manifest.frontend["law.algorithm.open_case"].business_context
        assert context is not None
        for model in (
            WorkDocument,
            JoinderReview,
            ProceedingLink,
            ExhibitReference,
        ):
            symbol = model.__name__
            self.assertIn(symbol, context.roots)
            self.assertIn(f"access {symbol} {{", source)
            entity = source.split(f"entity {symbol} {{")[1].split("}")[0]
            self.assertEqual(entity.count("field "), len(model.model_fields))
            for field in model.model_fields:
                self.assertIn(f"field {field}: ", entity)
            self.assertEqual(
                entity.count("field "), entity.count("@label(LegalData)")
            )
        exhibit = source.split("entity Exhibit {")[1].split("}")[0]
        self.assertIn("field proceeding: Option<Ref<Proceeding>>", exhibit)
        self.assertIn("field party: Option<Ref<Party>>", exhibit)
        for private in (
            "exclusion_reason",
            "rationale",
            "source_exhibit",
            "link",
            "source_proceeding",
        ):
            self.assertNotIn(f"field {private}:", exhibit)

    def test_base_legal_order_is_available_without_specialist_plugins(
        self,
    ) -> None:
        package = files("galadril_plugins.law")
        manifest = PluginManifest.model_validate_json(
            package.joinpath("plugin.json").read_bytes()
        )
        registry = PluginRegistry([manifest])
        self.assertEqual(
            {
                json_at(item, "id", expected=str)
                for item in registry.ontology_packages()
            },
            {
                "law.core",
                "law.filings",
                "law.arguments",
                "law.evidence",
                "law.litigation",
            },
        )
        self.assertFalse(manifest.document_templates)
        context = manifest.frontend["law.algorithm.open_case"].business_context
        assert context is not None
        self.assertTrue(
            {"LegalOrder", "AuthorityCitation"} <= set(context.roots)
        )
        self.assertTrue(
            {"GoverningLaw", "AuthorityTreatment"} <= set(context.relations)
        )

    def test_litigation_workspace_uses_the_reviewed_proposal_contract(
        self,
    ) -> None:
        package = files("galadril_plugins.contentieux_administratif")
        manifest = PluginManifest.model_validate_json(
            package.joinpath("plugin.json").read_bytes()
        )
        capability = "contentieux_administratif.algorithm.propose_evidence"
        descriptor = manifest.frontend[capability]
        context = descriptor.business_context
        assert context is not None
        self.assertEqual(context.ontology_id, "law.core")
        self.assertTrue(context.documents)
        self.assertTrue(
            {"Case", "Proceeding", "Exhibit", "EvidenceCandidate"}
            <= set(context.roots)
        )
        self.assertTrue(
            {"Appearance", "CaseProceedings", "CaseExhibits", "CaseEvidence"}
            <= set(context.relations)
        )
        symbols = {name.lower() for name in context.roots + context.relations}
        profiles = [
            entry for entry in descriptor.entries if entry.kind == "settings"
        ]
        self.assertEqual(len(profiles), 1)
        profile = profiles[0]
        self.assertEqual(profile.id, "document_profile")
        self.assertIsNone(profile.action)
        self.assertEqual(profile.target, "case")
        self.assertIn(profile.target, symbols)
        self.assertEqual(
            {field.id for field in profile.fields},
            {slot.slot for slot in context.vault},
        )
        self.assertEqual(
            [
                (field.id, field.default)
                for field in profile.fields
                if field.type == "boolean"
            ],
            [("number_paragraphs", False)],
        )
        for entry in descriptor.entries:
            if entry.kind != "settings":
                self.assertIn(entry.id, symbols)
        for slot in context.vault:
            self.assertIn("document_inject", slot.purposes)
            self.assertNotIn("model", slot.purposes)
        marketplace = MarketplaceDescriptor.model_validate_json(
            package.joinpath("marketplace.json").read_bytes()
        )
        self.assertTrue(marketplace.permissions)
        self.assertTrue(marketplace.requirements)

    def test_unattributed_candidate_is_rejected_at_worker_boundary(
        self,
    ) -> None:
        proposal = PluginRegistry.discover().proposal_contract(
            "contentieux_administratif.algorithm.propose_evidence",
            "0.5.0",
        )
        with self.assertRaises(ValueError):
            proposal.validate_output(
                {
                    "symbol": "EvidenceCandidate",
                    "body": {"fields": {"passage": "Unverified"}},
                }
            )

    def test_legacy_translation_preserves_the_original_and_its_evidence(
        self,
    ) -> None:
        source = DefinitionPin(
            ontology_id="law.ecritures",
            module_version="0.5.0",
            symbol="Filing",
            kind="entity",
            source_revision="original",
            generation="a" * 32,
            sha256="b" * 64,
        )
        original = InstanceBody(
            fields={"kind": "courrier", "title": "Original"},
            documents=("a" * 32,),
            assertions=(Assertion(field="title", document="a" * 32),),
        )
        replacement = translate_codes(source, original)
        self.assertEqual(original.fields["kind"], "courrier")
        self.assertEqual(replacement.fields["kind"], "correspondence")
        self.assertEqual(replacement.fields["title"], "Original")
        self.assertEqual(replacement.assertions, original.assertions)
        self.assertEqual(replacement.documents, original.documents)
        with self.assertRaises(ValueError):
            translate_codes(source, replacement)
        with self.assertRaises(ValueError):
            translate_codes(
                source.model_copy(update={"module_version": "0.6.0"}),
                original,
            )
        with self.assertRaises(ValueError):
            translate_codes(
                source.model_copy(
                    update={"symbol": "Party", "ontology_id": "law.socle"}
                ),
                InstanceBody(fields={"representation": "avocat"}),
            )

    def test_catalog_is_deterministic(self) -> None:
        registry = PluginRegistry.discover()
        self.assertEqual(
            registry.ontology_packages(), registry.ontology_packages()
        )

    def test_source_paths_cannot_escape_packaged_data(self) -> None:
        for path in (
            "../secret.gol",
            "/tmp/a.gol",
            "folder//a.gol",
            "old.json",
            "a\\b.gol",
        ):
            with self.subTest(path=path), self.assertRaises(ValidationError):
                GolSource(path=path, text="ontology demo version 1 {}")

    def test_publication_bounds_the_combined_utf8_source_size(self) -> None:
        source = "é" * (128 * 1024)
        sources = (
            GolSource(path="first.gol", text=source),
            GolSource(path="second.gol", text=source),
        )
        publication = OntologyPackage(
            id="sample.core", name="Sample", version="1", files=sources
        )
        self.assertEqual(publication.files, sources)

        with self.assertRaisesRegex(
            ValidationError, "Ontology package exceeds limit"
        ):
            OntologyPackage(
                id="sample.core",
                name="Sample",
                version="1",
                files=(*sources, GolSource(path="third.gol", text="x")),
            )

    def test_legacy_semantic_packages_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            OntologyPackage.model_validate(
                {
                    "id": "sample.core",
                    "name": "sample",
                    "version": "1",
                    "ontologies": [],
                }
            )
        with self.assertRaises(ValidationError):
            GolPackageManifest(
                id="sample.core",
                name="sample",
                version="1",
                files=("a.gol", "a.gol"),
            )


if __name__ == "__main__":
    unittest.main()
