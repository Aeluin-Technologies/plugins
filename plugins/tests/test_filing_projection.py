"""Verify the public dossier projection independently of the owner's vault."""

import re
import shutil
import subprocess
import tempfile
import unittest
from importlib.resources import files
from pathlib import Path

from galadril_plugins.contentieux_administratif.litigation.dossier import (
    Dossier,
)
from galadril_plugins.contentieux_administratif.litigation.writings import (
    render_filing,
)
from pydantic import JsonValue


def dossier(
    regime: str,
    *,
    produced_on: JsonValue = None,
    discussion: str = "Discussion du dossier",
    **brief: JsonValue,
) -> Dossier:
    return Dossier.model_validate(
        {
            "id": "test",
            "parties": [
                {"id": "claimant", "name": "PRIVATE"},
                {"id": "one", "name": "Commune & associés"},
                {"id": "two", "name": "Association 100%"},
            ],
            "proceedings": [
                {
                    "id": "p",
                    "court": "Tribunal",
                    "regime": regime,
                    "defendant_ids": ["one", "two"],
                    "claimant_ids": ["claimant"],
                }
            ],
            "petition": {
                "id": "request",
                "proceeding_id": "p",
                "subject": "Demande",
                "facts": "Faits du dossier",
                "discussion": discussion,
                "relief": "[1] Ordonner une mesure.",
                "filed_on": "2026-03-26",
                "exhibit_ids": ["notice"],
                "productions": []
                if produced_on is None
                else [{"exhibit_id": "notice", "produced_on": produced_on}],
            },
            "briefs": [
                {
                    "id": "brief",
                    "proceeding_id": "p",
                    "kind": "complementaire",
                    "body": "Motifs",
                    **brief,
                }
            ],
            "exhibits": [
                {
                    "id": "notice",
                    "title": "Lettre",
                    "source_ref": "INTERNAL",
                }
            ],
        }
    )


class FilingProjectionTest(unittest.TestCase):
    @unittest.skipUnless(
        shutil.which("tectonic") and shutil.which("pdftotext"),
        "Requires Tectonic with an offline bundle and Poppler",
    )
    def test_fragment_compiles_with_literal_injection_and_date(self) -> None:
        item = dossier(
            "refere_expertise",
            produced_on="2026-03-24",
            discussion=r"\input{x} & 80% {#1} ^^ _ $ ~",
        )
        latex = files("galadril_plugins.contentieux_administratif").joinpath(
            "latex"
        )
        bindings = {
            "profile_first_name": "Profil",
            "profile_last_name": "Fictif",
            "project_document_date": "26/03/2026",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("main.tex", "recoursadmin.cls", "information.tex"):
                source = latex.joinpath(name).read_text(encoding="utf-8")
                rendered = re.sub(
                    r"<<galadril:(\w+)>>",
                    lambda match: bindings.get(match[1], ""),
                    source,
                )
                (root / name).write_text(rendered, encoding="utf-8")
            (root / "draft.tex").write_text(
                render_filing(item, "request", standalone=False),
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    "tectonic",
                    "--only-cached",
                    "--untrusted",
                    "--reruns",
                    "2",
                    "main.tex",
                ],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = subprocess.check_output(
                ["pdftotext", "-layout", "main.pdf", "-"],
                cwd=root,
                text=True,
                timeout=30,
            )
        self.assertIn(r"\input{x} & 80%", text)
        self.assertIn("[1] Ordonner une mesure.", text)
        self.assertEqual(text.count("PAR CES MOTIFS"), 1)
        self.assertEqual(text.count("Produit le 24/03/2026"), 1)
        self.assertNotIn("Il est demandé", text)
        self.assertNotIn("PRIVATE", text)
        self.assertNotIn("INTERNAL", text)

    def test_fragment_fits_the_installed_entrypoint_once(self) -> None:
        item = dossier("fond")
        entry = (
            files("galadril_plugins.contentieux_administratif")
            .joinpath("latex/main.tex")
            .read_text()
        )
        fragment = render_filing(item, "request", standalone=False)
        self.assertNotIn(r"\documentclass", fragment)
        self.assertNotIn(r"\input{information}", fragment)
        self.assertEqual(
            entry.replace(r"\input{draft}", fragment.rstrip()),
            render_filing(item, "request"),
        )

    def test_literal_facts_discussion_and_freeform_conclusions(self) -> None:
        source = render_filing(
            dossier(
                "exces_pouvoir", discussion=r"\input{x} & 80% {#1} ^^ _ $ ~"
            ),
            "request",
        )
        self.assertIn(r"\Faits", source)
        self.assertIn(r"\Discussion", source)
        self.assertNotIn(r"\TitrePartie", source)
        self.assertIn(r"\textbackslash{}input\{x\} \& 80\% \{\#1\}", source)
        self.assertNotIn(r"\input{x}", source)
        self.assertNotIn("^^", source)
        self.assertIn(
            r"\ParCesMotifs*{}" + "\n[1] Ordonner une mesure.", source
        )
        self.assertEqual(source.count(r"\ParCesMotifs"), 1)
        self.assertNotIn(r"\ConclusionsGOL", source)
        self.assertNotIn("PRIVATE", source)
        self.assertNotIn("INTERNAL", source)
        self.assertIn(r"\DeclarerPiece{1}{Lettre}" + "\n", source)
        self.assertIn(r"\AjouterPartie{contre}{Association 100\%}", source)
        self.assertIn(r"\DefinirDefendeur{Commune \& associés}", source)

    def test_regime_date_and_brief_number_roundtrip(self) -> None:
        for regime, mode in (
            ("refere_constat", "constat"),
            ("refere_expertise", "expertise"),
            ("refere_provision", "provision"),
            ("refere_suspension", "suspension"),
            ("refere_liberte", "liberte"),
            ("refere_mesures_utiles", "mesures-utiles"),
            ("plein_contentieux", "plein-contentieux"),
            ("appel", "appel"),
            ("cassation", "cassation"),
        ):
            item = dossier(regime, produced_on="2026-03-25", brief_number=4)
            self.assertEqual(Dossier.model_validate(item.wire()), item)
            petition = render_filing(item, "request")
            self.assertIn(
                rf"\DeclarerDossier{{redaction}}{{}}{{{mode}}}", petition
            )
            self.assertIn(r"\DeclarerPiece{1}{Lettre}[25/03/2026]", petition)
            self.assertNotIn(r"\NumeroMemoire", petition)
            brief = render_filing(item, "brief")
            self.assertIn(r"\NumeroMemoire{4}", brief)
            self.assertIn(r"\TypeMemoire{complementaire}", brief)
            self.assertNotIn(r"\DeclarerPiece", brief)

    def test_note_and_defence_are_distinct(self) -> None:
        note = render_filing(
            dossier("fond", kind="note_delibere", author_side="defendeur"),
            "brief",
        )
        self.assertIn(r"\NatureActe{courrier}", note)
        self.assertIn(r"\TitreDocumentLibre{Note en délibéré}", note)
        for kind in ("demande_instruction", "renouvellement_instruction"):
            letter = render_filing(
                dossier("fond", kind=kind, subject="Production du registre"),
                "brief",
            )
            self.assertIn(r"\NatureActe{courrier}", letter)
            self.assertIn(r"\ObjetActe{Production du registre}", letter)
            self.assertIn(r"\SalutationCourrier", letter)
            self.assertIn(r"\FormuleCourrier", letter)
            self.assertNotIn(r"\SignatureActe", letter)
            with self.assertRaises(ValueError):
                dossier("fond", kind=kind, brief_number=1)
        self.assertNotIn(r"\TypeMemoire", note)
        self.assertIn(r"\PositionAuteur{defendeur}", note)
        self.assertIn(r"\AjouterPartie{pour}", note)
        for kind in ("defense", "duplique"):
            defense = render_filing(dossier("fond", kind=kind), "brief")
            self.assertIn(r"\PositionAuteur{defendeur}", defense)
            self.assertIn(r"\AjouterPartie{pour}", defense)
            self.assertIn(r"\SignatureActe", defense)
            self.assertNotIn("PRIVATE", defense)
            with self.assertRaises(ValueError):
                dossier("fond", kind=kind, author_side="requerant")

    def test_refuse_noncanonical_data_before_render(self) -> None:
        day: dict[str, JsonValue] = {
            "exhibit_id": "notice",
            "produced_on": "2026-03-25",
        }
        with self.assertRaises(ValueError):
            dossier("fond", productions=[day])
        with self.assertRaises(ValueError):
            dossier("fond", productions=[day, day], exhibit_ids=["notice"])
        undated = dossier(
            "fond", produced_on="2026-03-25", exhibit_ids=["notice"]
        )
        self.assertIn(
            r"\DeclarerPiece{1}{Lettre}" + "\n", render_filing(undated, "brief")
        )
        for malformed in (0, 10000, True, "4", "0004", r"\input{file}"):
            with self.subTest(value=malformed), self.assertRaises(ValueError):
                dossier("fond", brief_number=malformed)
        for invalid in ("2026-02-29", "20260325", "2026-03-27", 0):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                dossier("fond", produced_on=invalid)
        with self.assertRaises(ValueError):
            dossier("fond", kind="note_delibere", brief_number=2)
        for control in ("\x00", "\u202e", "\x1b"):
            with self.subTest(control=control), self.assertRaises(ValueError):
                render_filing(
                    dossier("fond", discussion=f"A{control}B"), "request"
                )


if __name__ == "__main__":
    unittest.main()
