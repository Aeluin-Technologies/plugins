"""Packaged template discovery never imports executable plugin bindings."""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import galadril_plugins.contentieux_administratif
from galadril_plugin_runtime import PluginRegistry
from pydantic import JsonValue, TypeAdapter

from plugins.tests.json_assertions import json_at

_JSON_OBJECT = TypeAdapter(dict[str, JsonValue])
_COORDINATES = TypeAdapter(list[float])


class PackagedTemplatesTest(unittest.TestCase):
    def test_continuous_numbering_of_court_paragraphs(self) -> None:
        source = (
            Path(galadril_plugins.contentieux_administratif.__file__).parent
            / "latex"
        )
        self.assertIn(
            r"\ifstrequal{<<galadril:vault_number_paragraphs>>}{true}{\NumeroterParagraphes}",
            (source / "pleadings/draft.tex").read_text(),
        )
        self.assertIn(
            r"\ParagrapheNumerote",
            (source / "recoursadmin.cls")
            .read_text()
            .split(r"\ra_prose:n", 1)[1],
        )

    @unittest.skipUnless(
        shutil.which("tectonic") and shutil.which("pdftotext"),
        "Requires Tectonic and pdftotext",
    )
    def test_piece_citations_accept_page_details_in_quote_attributions(
        self,
    ) -> None:
        source = (
            Path(galadril_plugins.contentieux_administratif.__file__).parent
            / "latex"
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copyfile(
                source / "recoursadmin.cls", root / "recoursadmin.cls"
            )
            (root / "citation.tex").write_text(
                r"""
\documentclass{recoursadmin}
\begin{document}
\DeclarerPiece{17}{Lettre du maire}
\begin{citationjuridique}[\CitationPiece[p.~4]{17}]
Extrait de la lettre.
\end{citationjuridique}
\begin{quote}[\pieceint[pp.~5--6]{\DernierePiece}]
Autre extrait.
\end{quote}
\CitationPiece{17}
\CitationPiece[p.~7]{17}
\NumeroterParagraphes
\ChronologieGOL{0|Premier fait.\par 0|Second fait.}
\DiscussionGOL{[moyen]Sur la preuve\par Premier argument (||I|17|8||) puis la suite.\par Seconde proposition.||D|17|9||}
\end{document}
""",
                encoding="utf-8",
            )
            result = subprocess.run(
                ["tectonic", "--only-cached", "--untrusted", "citation.tex"],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            pdf_text = subprocess.check_output(
                ["pdftotext", "-layout", root / "citation.pdf", "-"],
                text=True,
                timeout=30,
            )
            self.assertEqual(
                re.findall(r"(?m)^\s*(\d+)\.\s+(?:Premier|Second)", pdf_text),
                ["1", "2", "3", "4"],
            )
            self.assertRegex(
                " ".join(pdf_text.split()),
                r"Premier argument \(Pièce n[ᵒº°o] 17 : Lettre du maire \(p\. 8\)\) puis la suite\.",
            )
            for suffix in (" (p. 4)", " (pp. 5–6)", "", " (p. 7)", " (p. 9)"):
                self.assertRegex(
                    pdf_text,
                    r"(?m)^\s*Pièce\s+n[ᵒº°o]\s*17\s*:\s*Lettre du maire"
                    + re.escape(suffix)
                    + r"[ \t]*$",
                )

    @unittest.skipUnless(
        shutil.which("tectonic") and shutil.which("qpdf"),
        "Requires Tectonic and qpdf",
    )
    def test_packaged_filings_compile_with_a_native_signature_field(
        self,
    ) -> None:
        sources = (
            Path(galadril_plugins.contentieux_administratif.__file__).parent
            / "latex"
        )
        for draft, field in (
            ("courrier", "galadril:sender"),
            ("memoire", "galadril:claimant"),
            ("requete", "galadril:claimant"),
        ):
            with (
                self.subTest(draft=draft),
                tempfile.TemporaryDirectory() as directory,
            ):
                root = Path(directory)
                shutil.copytree(sources, root, dirs_exist_ok=True)
                (root / "information.tex").write_text("", encoding="utf-8")
                (root / "draft.tex").write_text(
                    rf"\input{{{draft}}}", encoding="utf-8"
                )
                subprocess.run(
                    ["tectonic", "--only-cached", "--untrusted", "main.tex"],
                    cwd=root,
                    capture_output=True,
                    check=True,
                    timeout=60,
                )
                pdf = _JSON_OBJECT.validate_json(
                    subprocess.check_output(
                        [
                            "qpdf",
                            "--json",
                            "--json-key=acroform",
                            "--json-key=qpdf",
                            root / "main.pdf",
                        ],
                        timeout=30,
                    )
                )
                fields = json_at(pdf, "acroform", "fields")
                assert isinstance(fields, list)
                self.assertEqual(
                    [
                        (
                            json_at(item, "fullname"),
                            json_at(item, "fieldtype"),
                            json_at(item, "value"),
                        )
                        for item in fields
                    ],
                    [(field, "/Sig", None)],
                )
                pages = int(
                    subprocess.check_output(
                        ["qpdf", "--show-npages", root / "main.pdf"], timeout=30
                    )
                )
                self.assertEqual(
                    json_at(fields[0], "pageposfrom1"),
                    pages if draft == "courrier" else pages - 1,
                )
                annotation = json_at(
                    fields[0], "annotation", "object", expected=str
                )
                rectangle = json_at(
                    pdf, "qpdf", 1, "obj:" + annotation, "value", "/Rect"
                )
                left, bottom, right, top = _COORDINATES.validate_python(
                    rectangle, strict=True
                )
                self.assertAlmostEqual(right - left, 136, places=2)
                self.assertAlmostEqual(top - bottom, 64, places=2)

    def test_pengolo_receives_the_legal_method_and_reference_material(
        self,
    ) -> None:
        skills = {
            skill.capability.id: skill.instructions
            for skill in PluginRegistry.discover().skills()
        }
        case_law = skills["contentieux_administratif.skill.jurisprudence"]
        self.assertIn("case_chronology", case_law)
        self.assertIn("FR.TA.JUGE_REFERES", case_law)
        norms = skills["contentieux_administratif.skill.normes"]
        self.assertIn("valid_from", norms)
        self.assertIn("The renumbering blind spot", norms)
        self.assertIn("UNTS", norms)
        writing = skills["contentieux_administratif.skill.redaction"]
        for marker in (
            "nature, date et objet",
            "partie défendue",
            "En défense",
            "En réplique ou en duplique",
            "prémisse décisive",
            "concession",
            "faits défavorables",
            "conclusions et moyens maintenus",
            "sans avocat",
            "identifiants de travail",
            r"\ModeREP",
            "légalité externe",
            "avant dire droit",
            "R. 611-8-1",
            "R. 411-1",
            r"\AjouterPartie",
            r"\DeclarerNorme",
            r"\SignatureActe",
            "plein contentieux",
        ):
            with self.subTest(marker=marker):
                if marker.startswith(chr(92)):
                    self.assertIn(
                        marker,
                        skills["contentieux_administratif.skill.recoursadmin"],
                    )
                else:
                    self.assertIn(marker, writing)
        coordination = skills["contentieux_administratif.skill.coordination"]
        self.assertIn("current_facts", coordination)
        self.assertIn("reviewer_evidence", coordination)
        for marker in (
            "mono-agent",
            "document_search",
            "search_official_law",
            "consult_official_law",
            "si disponible",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, coordination)

    def test_saved_administrative_project_resolves_to_new_context(self) -> None:
        """Opening a saved project still uses the scoped specialist context."""
        catalog = PluginRegistry.discover().catalog
        context = catalog.resolve_execution_context("law.administratif")
        self.assertEqual(context.id, "contentieux_administratif.administratif")
        self.assertEqual(
            context, catalog.resolve_execution_context("administratif")
        )
        self.assertEqual(context.privacy, "pseudonymized")
        self.assertTrue(
            catalog.execution_allowed(
                "contentieux_administratif.skill.redaction", context.id
            )
        )
        self.assertFalse(
            catalog.execution_allowed(
                "contentieux_judiciaire.skill.penal", context.id
            )
        )

    def test_law_template_and_specialists_are_discoverable(self) -> None:
        registry = PluginRegistry.discover()
        workers = [
            skill
            for skill in registry.skills()
            if skill.capability.plugin_id == "contentieux_administratif"
            and skill.capability.execution_profile.role == "specialist"
        ]
        self.assertCountEqual(
            [worker.capability.id.rsplit(".", 1)[-1] for worker in workers],
            (
                "appel cassation collaboration faits fond jurisprudence normes "
                "objections partie-adverse plein-contentieux procedure suivi-instance recoursadmin "
                "redaction refere-constat refere-expertise refere-liberte "
                "refere-mesures-utiles refere-provision refere-suspension "
                "referes-probatoires relecture synthese veille"
            ).split(),
        )
        templates = [
            entry
            for entry in registry.document_templates()
            if entry["plugin_id"] == "contentieux_administratif"
        ]
        self.assertCountEqual(
            [entry["key"] for entry in templates],
            [
                "recoursadmin.json",
                "dossier.json",
                "pleadings.json",
                "pleadings_copy.json",
                "consultation.json",
            ],
        )
        letter = next(
            entry["template"]
            for entry in templates
            if entry["key"] == "dossier.json"
        )
        assert isinstance(letter, dict)
        variables = letter["variables"]
        assert isinstance(variables, dict)
        self.assertEqual(
            set(variables),
            {
                "vault_party_name",
                "vault_party_address",
                "court",
                "registry_address",
                "number",
                "subject",
                "body",
                "document_date",
            },
        )
        bundled = letter["assets"]
        assert isinstance(bundled, list)
        source = (
            Path(galadril_plugins.contentieux_administratif.__file__).parent
            / "latex"
            / "dossier"
        )
        for asset in bundled:
            assert isinstance(asset, dict)
            path = asset["path"]
            assert isinstance(path, str)
            self.assertEqual(
                asset["data"], list(source.joinpath(path).read_bytes())
            )

        filing = next(
            entry for entry in templates if entry["key"] == "recoursadmin.json"
        )
        self.assertEqual(
            filing["execution_context"],
            "contentieux_administratif.administratif",
        )
        template = filing["template"]
        self.assertIsInstance(template, dict)
        assert isinstance(template, dict)
        self.assertEqual(template["scope"], "plugin")
        self.assertEqual(template["plugin"], "contentieux_administratif")
        self.assertEqual(template["entrypoint"], "main.tex")
        assets = template["assets"]
        assert isinstance(assets, list)
        sources = (
            Path(galadril_plugins.contentieux_administratif.__file__).parent
            / "latex"
        )
        paths: set[str] = set()
        for asset in assets:
            assert isinstance(asset, dict)
            path, data = asset["path"], asset["data"]
            assert isinstance(path, str) and isinstance(data, list)
            paths.add(path)
            self.assertEqual(data, list(sources.joinpath(path).read_bytes()))
        self.assertEqual(
            paths,
            {
                "recoursadmin.cls",
                "main.tex",
                "information.tex",
                "draft.tex",
                "requete.tex",
                "memoire.tex",
                "courrier.tex",
            },
        )
        skills = {
            skill.capability.id: skill.instructions
            for skill in registry.skills()
            if skill.capability.plugin_id == "contentieux_administratif"
        }
        self.assertEqual(
            set(skills),
            {
                "contentieux_administratif.skill.coordination",
                "contentieux_administratif.skill.raisonnement",
                "contentieux_administratif.skill.faits",
                "contentieux_administratif.skill.procedure",
                "contentieux_administratif.skill.suivi-instance",
                "contentieux_administratif.skill.jurisprudence",
                "contentieux_administratif.skill.veille",
                "contentieux_administratif.skill.partie-adverse",
                "contentieux_administratif.skill.redaction",
                "contentieux_administratif.skill.normes",
                "contentieux_administratif.skill.objections",
                "contentieux_administratif.skill.synthese",
                "contentieux_administratif.skill.collaboration",
                "contentieux_administratif.skill.recoursadmin",
                "contentieux_administratif.skill.fond",
                "contentieux_administratif.skill.refere-provision",
                "contentieux_administratif.skill.refere-expertise",
                "contentieux_administratif.skill.refere-constat",
                "contentieux_administratif.skill.cassation",
                "contentieux_administratif.skill.appel",
                "contentieux_administratif.skill.plein-contentieux",
                "contentieux_administratif.skill.refere-suspension",
                "contentieux_administratif.skill.refere-liberte",
                "contentieux_administratif.skill.refere-mesures-utiles",
                "contentieux_administratif.skill.referes-probatoires",
                "contentieux_administratif.skill.relecture",
            },
        )
        prompt = skills["contentieux_administratif.skill.raisonnement"]
        self.assertIn("11 mars 1910", prompt)
        self.assertIn(
            "393541",
            skills["contentieux_administratif.skill.refere-mesures-utiles"],
        )
        examples = prompt.split("\n### ")[1:]
        self.assertEqual(len(examples), 3)
        self.assertNotIn(
            "### Jean Lessi",
            skills["contentieux_administratif.skill.redaction"],
        )
        for example in examples:
            self.assertEqual(
                sum(line.startswith("> «") for line in example.splitlines()), 1
            )
            self.assertIn(
                "https://www.conseil-etat.fr/fr/arianeweb/CRP/conclusion/",
                example,
            )
        self.assertFalse(
            any(
                plugin == "contentieux_administratif"
                for plugin, _ in registry.services()
            )
        )

    def test_pleadings_package_binds_the_reviewed_class_and_sources(
        self,
    ) -> None:
        entry = next(
            item
            for item in PluginRegistry.discover().document_templates()
            if item["plugin_id"] == "contentieux_administratif"
            and item["key"] == "pleadings.json"
        )
        template = entry["template"]
        assert isinstance(template, dict)
        self.assertEqual(template["plugin"], "contentieux_administratif")
        self.assertEqual(template["scope"], "plugin")
        self.assertEqual(template["entrypoint"], "main.tex")
        assets = template["assets"]
        assert isinstance(assets, list)
        source = (
            Path(galadril_plugins.contentieux_administratif.__file__).parent
            / "latex"
        )
        expected = {
            "recoursadmin.cls": source / "recoursadmin.cls",
            "main.tex": source / "pleadings/main.tex",
            "draft.tex": source / "pleadings/draft.tex",
            "pieces.tex": source / "pleadings/pieces.tex",
        }
        for asset in assets:
            assert isinstance(asset, dict)
            path = asset["path"]
            assert isinstance(path, str)
            self.assertEqual(
                asset["data"], list(expected.pop(path).read_bytes())
            )
        self.assertFalse(expected)

    def test_law_date_is_an_explicit_required_case_binding(self) -> None:
        templates = PluginRegistry.discover().document_templates()
        entry = next(
            item
            for item in templates
            if item["plugin_id"] == "contentieux_administratif"
            and item["key"] == "recoursadmin.json"
        )
        template = entry["template"]
        assert isinstance(template, dict)
        variables = template["variables"]
        assert isinstance(variables, dict)
        self.assertEqual(
            variables.get("project_document_date"),
            {"kind": "text", "required": True, "choices": []},
        )
        assets = template["assets"]
        assert isinstance(assets, list)
        information = next(
            item
            for item in assets
            if isinstance(item, dict) and item["path"] == "information.tex"
        )
        data = information["data"]
        assert isinstance(data, list)
        self.assertTrue(
            all(isinstance(value, int) and 0 <= value <= 255 for value in data)
        )
        self.assertIn(
            rb"\DateDepot{<<galadril:project_document_date>>}",
            bytes(value for value in data if isinstance(value, int)),
        )

    @unittest.skipUnless(
        shutil.which("tectonic") and shutil.which("qpdf"),
        "Requires Tectonic and qpdf",
    )
    def test_signature_fields_are_optional_named_and_empty(self) -> None:
        sources = (
            Path(galadril_plugins.contentieux_administratif.__file__).parent
            / "latex"
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copy2(sources / "recoursadmin.cls", root)
            for enabled in (False, True):
                setup = r"\GaladrilEnableSignatureFields" if enabled else ""
                (root / "signature.tex").write_text(
                    r"\documentclass{recoursadmin}"
                    + "\n"
                    + setup
                    + "\n"
                    + r"\begin{document}\SignatureRequerant\newpage"
                    + (
                        r"\GaladrilSignatureSlot{counsel}{136bp}{34bp}"
                        if enabled
                        else "{}Suite"
                    )
                    + r"\end{document}",
                    encoding="utf-8",
                )
                compilation = subprocess.run(
                    [
                        "tectonic",
                        "--only-cached",
                        "--untrusted",
                        "signature.tex",
                    ],
                    cwd=root,
                    capture_output=True,
                    check=False,
                    timeout=60,
                )
                self.assertEqual(
                    compilation.returncode,
                    0,
                    compilation.stderr.decode(errors="replace"),
                )
                pdf = subprocess.check_output(
                    [
                        "qpdf",
                        "--json",
                        "--json-key=acroform",
                        root / "signature.pdf",
                    ],
                    timeout=30,
                )
                fields = json_at(
                    _JSON_OBJECT.validate_json(pdf), "acroform", "fields"
                )
                assert isinstance(fields, list)
                self.assertEqual(
                    [
                        (
                            json_at(f, "fullname"),
                            json_at(f, "fieldtype"),
                            json_at(f, "pageposfrom1"),
                            json_at(f, "value"),
                        )
                        for f in fields
                    ],
                    [
                        ("galadril:claimant", "/Sig", 1, None),
                        ("galadril:counsel", "/Sig", 2, None),
                    ]
                    if enabled
                    else [],
                )


if __name__ == "__main__":
    unittest.main()
