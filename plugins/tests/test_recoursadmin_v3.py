"""Exercise the merged public API from the exact distributed template bytes."""

import re
import shutil
import subprocess
import tempfile
import unicodedata
import unittest
from pathlib import Path

import galadril_plugins.contentieux_administratif as plugin
from pydantic import BaseModel

_ROOT = Path(plugin.__file__).parent
_OFFLINE = all(
    shutil.which(name) for name in ("tectonic", "pdftotext", "pdfinfo", "qpdf")
)


class _Asset(BaseModel):
    path: str
    data: str


class _Catalog(BaseModel):
    assets: tuple[_Asset, ...]


def _assets(name: str) -> dict[str, str]:
    catalog = _Catalog.model_validate_json((_ROOT / name).read_bytes())
    return {asset.path: asset.data for asset in catalog.assets}


class CatalogTest(unittest.TestCase):
    def test_all_catalogs_are_generated_from_current_sources(self) -> None:
        source = _ROOT / "latex"
        for name, folder in (
            ("recoursadmin.json", source),
            ("pleadings.json", source / "pleadings"),
            ("dossier.json", source / "dossier"),
            ("consultation.json", source / "consultation"),
        ):
            with self.subTest(name=name):
                paths = list(folder.glob("*.tex"))
                if name != "dossier.json":
                    paths.append(source / "recoursadmin.cls")
                self.assertEqual(
                    _assets(name),
                    {
                        path.name: path.read_text(encoding="utf-8")
                        for path in paths
                    },
                )

    def test_library_copy_removes_only_the_interactive_controls(self) -> None:
        original = _assets("pleadings.json")
        passive = _assets("pleadings_copy.json")
        self.assertIn(r"\GaladrilEnableSignatureFields", original["main.tex"])
        self.assertNotIn(r"\GaladrilEnableSignatureFields", passive["main.tex"])
        self.assertIn(
            r"\hypersetup{pdfstartpage={},pdfstartview={}}", passive["main.tex"]
        )
        self.assertEqual(
            passive,
            {
                **original,
                "main.tex": original["main.tex"].replace(
                    r"\GaladrilEnableSignatureFields",
                    r"\hypersetup{pdfstartpage={},pdfstartview={}}",
                ),
            },
        )

    def test_class_commands_are_available_in_the_distributed_guide(
        self,
    ) -> None:
        guide = (
            _ROOT / "skills/administratif/writing/recoursadmin.md"
        ).read_text(encoding="utf-8")
        self.assertNotIn(r"\ArretParenthese", guide)
        self.assertIn(r"(\Arret[point]{clé})", guide)
        self.assertIn(r"\Arret{clé}", guide)
        self.assertLess(len(guide.encode()), 7200)
        commands = set(re.findall(r"\\[A-Z][A-Za-z]+", guide))
        self.assertIn(r"\ConclusionsGOL", commands)
        self.assertIn(r"\MoyenNouveau", commands)
        declarations = set(
            re.findall(
                r"\\(?:newcommand|NewDocumentCommand|NewExpandableDocumentCommand|NewCommandCopy)\{(\\[A-Z][A-Za-z]+)\}",
                _assets("recoursadmin.json")["recoursadmin.cls"],
            )
        )
        self.assertEqual(commands - declarations, set())

    def test_v3_semantic_headings_are_used_in_the_packaged_drafts(self) -> None:
        filing = _assets("recoursadmin.json")
        self.assertIn("2026/12/29 v3.0", filing["recoursadmin.cls"])
        for draft in (
            filing["requete.tex"],
            filing["memoire.tex"],
            _assets("pleadings.json")["draft.tex"],
        ):
            discussion = re.search(r"\\Discussion\b", draft)
            if discussion is None:
                self.fail("Missing discussion heading")
            self.assertLess(draft.index(r"\Faits"), discussion.start())
            self.assertLess(discussion.start(), draft.index(r"\ParCesMotifs"))
        letter = _assets("pleadings.json")["draft.tex"].partition(r"\else")[0]
        self.assertLess(
            letter.index(r"\SalutationCourrier"),
            letter.index(r"\DiscussionGOL"),
        )
        self.assertLess(
            letter.index(r"\DiscussionGOL"), letter.index(r"\FormuleCourrier")
        )
        self.assertNotIn(r"\ParCesMotifs", letter)
        self.assertLess(
            filing["requete.tex"].index(r"\Discussion"),
            filing["requete.tex"].index(r"\Recevabilite"),
        )


_PREAMBLE = r"""
\documentclass{recoursadmin}
\GaladrilEnableSignatureFields
\DefinirJuridiction{Tribunal administratif de test}{TA test}{Greffe}
\DeclarerDossier{cas}{DOSSIER742}{rep}
\ChoisirDossier{cas}
\DefinirRequerant{NOM382}{}{ADRESSE947}{}{requérante}
\DefinirDefendeur{VILLE196}{}{}{représentée par la maire}
\ObjetActe{SUJET158}
\Signataire{COFFRE342}
\DateDepot{12 juin 2026}
"""


def _render(root: Path, source: str) -> subprocess.CompletedProcess[str]:
    (root / "recoursadmin.cls").write_text(
        _assets("recoursadmin.json")["recoursadmin.cls"], encoding="utf-8"
    )
    (root / "main.tex").write_text(
        _PREAMBLE + source + "\n\\end{document}\n", encoding="utf-8"
    )
    return subprocess.run(
        [
            "tectonic",
            "--only-cached",
            "--untrusted",
            "--reruns",
            "2",
            "main.tex",
        ],
        cwd=root,
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )


def _read(root: Path, *command: str) -> str:
    return subprocess.check_output(command, cwd=root, text=True, timeout=30)


def _text(root: Path) -> str:
    return " ".join(
        unicodedata.normalize(
            "NFKC", _read(root, "pdftotext", "-layout", "main.pdf", "-")
        ).split()
    )


@unittest.skipUnless(_OFFLINE, "Requires cached Tectonic, Poppler and qpdf")
class RenderTest(unittest.TestCase):
    def test_multi_party_numbering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = _render(
                root,
                r"""
\begin{document}
\AjouterPartie{pour}{Première partie}{requérante}{voie A}{mandataire A}
\AjouterParties{pour}{Seconde partie, voie B, mandataire B}
\AjouterParties{contre}{Personne C, voie C\par Personne D, voie D}
\EnteteDocument
\DeclarerPiece{4}{Acte déterminant}
\NumeroterParagraphes
\Faits
\ChronologieGOL{0|Une surface de 25 m².||D|4|2, 5||\par 0|Deuxième fait.}
\Discussion
\DiscussionGOL{[partie]Sur les moyens communs\par [moyen]Sur le délai\par Troisième paragraphe.}
\ParCesMotifs*\ConclusionsGOL{Annuler la décision.}
""",
            )
            self.assertEqual(result.returncode, 0, result.stderr[-520:])
            plain = _text(root)
            self.assertNotIn("mš", plain)
            self.assertIn("25 m2", plain)
            self.assertIn("2, 5", plain)
            self.assertRegex(
                plain, r"1\. Une surface.*2\. Deuxième fait.*3\. Troisième"
            )
            self.assertIn("Sur les moyens communs", plain)
            self.assertIn("Acte déterminant", plain)
            self.assertIn("d’annuler la décision", plain)
            self.assertGreaterEqual(plain.count("•"), 4)
            lines = _read(
                root, "pdftotext", "-layout", "main.pdf", "-"
            ).splitlines()
            for heading, party in (("POUR", "NOM382"), ("CONTRE", "VILLE196")):
                self.assertTrue(
                    any(
                        heading in line and "•" in line and party in line
                        for line in lines
                    ),
                    lines,
                )

    def test_private_letter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parts = _assets("consultation.json")
            source = parts["main.tex"]
            for key, value in {
                "vault_tenant_name": "Cabinet Exemple",
                "advice_subject": "Analyse interne",
                "advice_body": "Point incertain.",
                "recommendation": "Vérification indispensable.",
            }.items():
                source = source.replace("<<galadril:" + key + ">>", value)
            self.assertNotIn("<<galadril:", source)
            (root / "recoursadmin.cls").write_text(parts["recoursadmin.cls"])
            (root / "main.tex").write_text(source)
            _read(
                root,
                "tectonic",
                "--only-cached",
                "--untrusted",
                "--reruns",
                "2",
                "main.tex",
            )
            _read(root, "qpdf", "--check", "main.pdf")
            result = _text(root)
            for printed in (
                "Cabinet Exemple",
                "Point incertain",
                "Vérification indispensable",
                "confidentiel",
            ):
                self.assertIn(printed.casefold(), result.casefold())
            for absent in (
                "greffe",
                "tribunal",
                "signature",
                "bordereau",
                "déposé",
            ):
                self.assertNotIn(absent, result.casefold())
            self.assertNotIn("AcroForm", _read(root, "pdfinfo", "main.pdf"))

    def test_joinder_uses_babel_numbers_and_csquotes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = _render(
                root,
                r"\NatureActe{requete}\begin{document}"
                r"\let\originalNo\no\let\originalNos\nos\let\originalQuote\enquote"
                r"\renewcommand{\no}{SINGULIER\originalNo}"
                r"\renewcommand{\nos}{PLURIEL\originalNos}"
                r"\renewcommand{\enquote}[1]{CITATION\originalQuote{#1}}"
                r"\DiscussionGOL{Les instances nos 260001 et 260002 concernent nos 3 demandes. Dans ces affaires nos clients agissent. "
                r"||Q|une question commune|| (||A|CETATEXT000031360879|CE, n° 370251, pt 3||).}"
                r"\ParCesMotifs*\ConclusionsGOL{Joindre les instances nos 260001 et 260002.}",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = _text(root)
            self.assertEqual(text.count("PLURIEL"), 2, text)
            self.assertIn("SINGULIERno 370251", text)
            self.assertIn("CITATION", text)
            self.assertIn("nos 3 demandes", text)
            self.assertIn("nos clients", text)

    def test_last_request_stays_with_signature(self) -> None:
        request = " ".join(
            ["Prescrire une mesure utile avant la prochaine échéance."] * 9
        )
        for count in (1, 9):
            with (
                self.subTest(count=count),
                tempfile.TemporaryDirectory() as tmp,
            ):
                root = Path(tmp)
                result = _render(
                    root,
                    r"\NatureActe{requete}\begin{document}"
                    r"Discussion.\par\vspace*{\dimexpr\textheight-18\baselineskip\relax}"
                    r"\ParCesMotifs*\ConclusionsGOL{d’annuler la décision.\par "
                    + (request + r"\par ") * count
                    + r"de prononcer la mesure FINALE579.}\SignatureActe",
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                pages = _read(root, "pdftotext", "main.pdf", "-").split("\f")
                page = next(p for p in pages if "COFFRE342" in p)
                self.assertIn("FINALE579", page)
                if count == 1:
                    self.assertIn("PAR CES MOTIFS", page)
                self.assertEqual("".join(pages).count("Prescrire"), count * 9)
                self.assertNotIn("Overfull \\vbox", result.stderr)

    def test_structured_links_keep_ids_and_working_codes_out_of_the_pdf(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = _render(
                root,
                r"""
\NatureActe{requete}
\begin{document}
\ChargerPiecesGOL{1. Rapport}
\EnteteDocument
\Discussion
\DiscussionGOL{[interne]\par Selon ||Q|le rapport|| (||P|1|3||), le point est établi (||N|LEGIARTI000006449326|art. L. 521-1 du CJA||).\par Le juge statue (||A|CETATEXT000008206147|CE, 6 février 2004, n° 240560||).\par Voir ||A|TA75-DTA-2300123-20230418|TA Paris, 18 avril 2023, n° 2300123||.\par ||B|Une citation longue pour ce contrôle de composition.||}
\ParCesMotifs
\ConclusionsGOL{Annuler la décision.}
\SignatureActe
\BordereauPieces""",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = _text(root)
            for hidden in ("Sources citées", "CETATEXT", "LEGIARTI", "||"):
                self.assertNotIn(hidden, text)
            self.assertIn("6 février 2004", text)
            self.assertIn("18 avril 2023", text)
            self.assertNotIn("TA75-DTA", text)
            self.assertIn("p. 3", text)
            objects = _read(
                root, "qpdf", "--json", "--json-key=qpdf", "main.pdf"
            )
            self.assertIn(
                "https://www.legifrance.gouv.fr/ceta/id/CETATEXT000008206147",
                objects,
            )
            self.assertIn(
                "https://opendata.justice-administrative.fr/recherche/shareFile/TA75/DTA_2300123_20230418",
                objects,
            )
            self.assertIn(
                "https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000006449326",
                objects,
            )
            self.assertNotIn("ra-piece-", objects)

    def test_projection_calls_semantic_commands_and_scopes_compact_labels(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = _render(
                root,
                r"""
\NatureActe{requete}
\let\OldArret\Arret
\let\OldNorme\Norme
\let\OldCitation\CitationPiece
\def\Arret{\textbf{GOLCASE}\OldArret}
\def\Norme{\textbf{GOLNORM}\OldNorme}
\def\CitationPiece{\textbf{GOLPROOF}\OldCitation}
\begin{document}
\ChargerPiecesGOL{1. Rapport du service}
\EnteteDocument
\Discussion
\DiscussionGOL{Selon ||N|LEGIARTI000006449326|art. L. 521-1|| et ||N|LEGIARTI000006449326|art. L. 521-1 du CJA||.
\par (||A|CETATEXT000008206147|CE, 6 février 2004, n° 240560||).
\par ||C|1|4|Extrait reproduit sans modification.||}
\end{document}""",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = _text(root)
            self.assertEqual(text.count("GOLNORM"), 2)
            self.assertEqual(text.count("GOLCASE"), 1)
            self.assertEqual(text.count("GOLPROOF"), 1)
            self.assertIn(
                "art. L. 521-1 et art. L. 521-1 du CJA",
                text.replace("GOLNORM", ""),
            )
            self.assertEqual(text.count("6 février 2004"), 1)
            self.assertIn("Rapport du service (p. 4)", text)
            self.assertNotIn("||", text)
            self.assertNotIn("CETATEXT", text)
            self.assertNotIn("LEGIARTI", text)
            objects = _read(
                root, "qpdf", "--json", "--json-key=qpdf", "main.pdf"
            )
            self.assertNotIn("ra-piece-", objects)

    def test_dated_inventory_and_judgment_links_without_exhibit_links(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = _render(
                root,
                r"""
\NatureActe{memoire}\TypeMemoire{complementaire}\NumeroMemoire{4}
\DeclarerNorme{urgence}{L.~521-1}{code de justice administrative}[LEGIARTI000006449326]
\begin{document}
\ChargerPiecesGOL{1|2026-03-26. Acte\par 2|2026-03-26. Notification\par 3. Plan}
\AjouterPiece{Annexe}[30/03/2026]
\EnteteDocument
\Sommaire
\Faits
\ChronologieGOL{1|Faits relatés.}
\Discussion
\DiscussionGOL{[recevabilite]\par Argument.\par [interne]\par [moyen]Sur la preuve}
\DiscussionGOL{[competence]\par [moyen-nouveau]Sur la compétence}
\TitreAlinea{Sur les pièces}
\RefPiece[p.~2]{2}. \Norme{urgence}.
\DiscussionGOL{[instruction]\par Expertise.\par [injonctions]\par Exécution.\par [frais]\par Frais.}
\ParCesMotifs
\ConclusionsGOL{Annuler la décision.\par Réexaminer la demande.}
\SignatureActe
\BordereauPieces""",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = _text(root)
            self.assertRegex(
                text,
                r"Mémoire complémentaire n. 4 dans l['’]affaire n. DOSSIER742",
            )
            self.assertEqual(text.count("Il est demandé"), 1)
            for marker in (
                "[competence]",
                "[moyen-nouveau]",
                "[instruction]",
                "[injonctions]",
                "[frais]",
            ):
                self.assertNotIn(marker, text)
            for label in (
                "Sur la compétence de la juridiction",
                "Moyen nouveau",
                "Sur les mesures",
                "Sur les conclusions",
                "Sur les frais",
            ):
                self.assertIn(label.casefold(), text.casefold())
            self.assertEqual(text.count("Produit le 26 mars 2026"), 1)
            self.assertEqual(text.count("Produit le 30/03/2026"), 1)
            self.assertIn("Date de production non renseignée", text)
            self.assertNotIn("??", text)
            self.assertEqual(text.lower().count("bordereau des pièces"), 1)
            info = _read(root, "pdfinfo", "main.pdf")
            self.assertIn("Mémoire complémentaire", info)
            self.assertIn("Recours pour excès de pouvoir", info)
            for private in (
                "COFFRE342",
                "NOM382",
                "VILLE196",
                "ADRESSE947",
                "SUJET158",
                "DOSSIER742",
            ):
                self.assertNotIn(private, info)
            objects = _read(
                root, "qpdf", "--json", "--json-key=qpdf", "main.pdf"
            )
            self.assertIn(
                "https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000006449326",
                objects,
            )
            self.assertNotIn("ra-piece-", objects)
            self.assertNotIn("ra:piece:", objects)
            outlines = _read(
                root, "qpdf", "--json", "--json-key=outlines", "main.pdf"
            )
            self.assertIn("Discussion", outlines)
            self.assertNotIn("Bordereau", outlines)

    def test_manual_legacy_and_automatic_addresses_are_exclusive(self) -> None:
        cases = (
            (
                r"\ParCesMotifs*\ConclusionsGOL{de rejeter la requête.}",
                "au tribunal administratif de test",
                1,
            ),
            (
                r"\ParCesMotifs\ConclusionsGOL{de rejeter la requête.}",
                "au tribunal administratif de test",
                1,
            ),
            (
                r"\ParCesMotifs[La ville sollicite]\ConclusionsGOL{le rejet.}",
                "La ville sollicite",
                0,
            ),
            (
                r"\ParCesMotifs* La ville sollicite le rejet.",
                "La ville sollicite",
                0,
            ),
            (
                r"\ParCesMotifs\begin{conclusions}\item Rejeter la requête.\end{conclusions}",
                "au tribunal administratif de test de",
                1,
            ),
        )
        for body, address, count in cases:
            with self.subTest(body=body), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                result = _render(
                    root,
                    r"\NatureActe{memoire}\TypeMemoire{duplique}\begin{document}\EnteteDocument"
                    + body
                    + r"\SignatureActe",
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                text = _text(root)
                self.assertIn(address, text)
                self.assertEqual(text.count("Il est demandé"), count)
                self.assertNotRegex(text, r"de\s*:\s*1.\s*\) de rejeter")
                fields = _read(
                    root, "qpdf", "--json", "--json-key=acroform", "main.pdf"
                )
                self.assertIn("galadril:respondent", fields)
                self.assertRegex(fields, re.compile(r'"value":\s*null'))

    def test_public_metadata_and_express_production_dates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = _render(
                root,
                r"""
\NatureActe{note-delibere}
\TitrePDF{Note publique}\SujetPDF{Procédure}\MotsClesPDF{Droit, administration}
\DateProductionPieces{13 juin 2026}
\DeclarerPiece{4}{Photographie}
\AjouterPiece{Attestation}
\DateProductionPiece{5}{15 juin 2026}
\begin{document}
\EnteteDocument
\ParagrapheNumerote Premier passage.
\NumeroterParagraphes\ParagrapheNumerote Second passage.
\SignatureActe
\BordereauPieces""",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = _text(root)
            self.assertIn("NOTE EN DÉLIBÉRÉ", text)
            self.assertNotIn("1. Premier passage", text)
            self.assertIn("1. Second passage", text)
            self.assertIn("Produit le 13 juin 2026", text)
            self.assertIn("Produit le 15 juin 2026", text)
            info = _read(root, "pdfinfo", "main.pdf")
            for marker in (
                "Note publique",
                "Procédure",
                "Droit, administration",
            ):
                self.assertIn(marker, info)

    def test_graphical_helpers_and_extended_case_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = _render(
                root,
                r"""
\DeclarerArret{ta}{TA}{26 mars 2026}{1234}[opendata=TA00/ORTA_1234_20260326.xml]
\DeclarerArret{ue}{CJUE}{26 mars 2026}{C-1/26}[type=ue,ecli=ECLI:EU:C:2026:1]
\AjouterParties{pour}{PREMIER\par DEUXIEME}
\AjouterParties{contre}{TIERS\par QUATRIEME}
\begin{document}
\EnteteDocument
\Faits
\Asterisme
\Discussion
(\Arret[pt~1]{ta}) et \FicheArret{ue}.
\Fleuron
\FigureSource{Données synthétiques}
\Injonctions
\FraisInstance
\ParCesMotifs[Le requérant demande]
\begin{conclusions}
\item Annuler la décision.
\end{conclusions}
\SignatureActe""",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = _text(root)
            for marker in (
                "PREMIER",
                "DEUXIEME",
                "TIERS",
                "QUATRIEME",
                "Données synthétiques",
            ):
                self.assertIn(marker, text)
            objects = _read(
                root, "qpdf", "--json", "--json-key=qpdf", "main.pdf"
            )
            self.assertIn(
                "https://opendata.justice-administrative.fr/recherche/shareFile/TA00/ORTA_1234_20260326.xml",
                objects,
            )
            self.assertIn(
                "https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=ecli:ECLI:EU:C:2026:1",
                objects,
            )

    def test_procedure_selects_the_addressee_and_basis(self) -> None:
        for mode, court, basis, address in (
            (
                "appel",
                "Cour administrative d'appel de test",
                "Appel",
                "à la cour administrative",
            ),
            ("cassation", "Conseil d'État", "Cassation", "au Conseil"),
            ("liberte", "Tribunal de test", "L. 521-2", "au juge des référés"),
            (
                "mesures-utiles",
                "Tribunal de test",
                "L. 521-3",
                "au juge des référés",
            ),
            ("constat", "Tribunal de test", "R. 531-1", "au juge des référés"),
            (
                "expertise",
                "Tribunal de test",
                "R. 532-1",
                "au juge des référés",
            ),
            (
                "provision",
                "Tribunal de test",
                "R. 541-1",
                "au juge des référés",
            ),
        ):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                result = _render(
                    root,
                    rf"""
\DefinirJuridiction{{{court}}}{{}}{{}}
\DeclarerDossier{{nouveau}}{{}}{{{mode}}}
\ChoisirDossier{{nouveau}}
\begin{{document}}
\EnteteDocument
\ParCesMotifs
\begin{{conclusions}}\item Ordonner une mesure.\end{{conclusions}}
\SignatureActe""",
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                text = _text(root)
                self.assertIn(basis, text)
                self.assertIn("Il est demandé " + address, text)
                self.assertNotIn("DOSSIER742", text)

    def test_rejects_private_expansion_malformed_dates_and_unsafe_links(
        self,
    ) -> None:
        for declaration, expected in (
            (r"\TitrePDF{\Requerant}", "Invalid identifier"),
            (r"\SujetPDF{\NumeroDossier}", "Invalid identifier"),
            (r"\DateProductionPiece{7}{12 juin 2026}", "Unknown exhibit"),
            (
                r"\DeclarerArret*{LEGIARTI000006449326}{CE}",
                "Invalid identifier",
            ),
            (
                r"\DeclarerNorme*{CETATEXT000008206147}{CJA}",
                "Invalid identifier",
            ),
            (
                r"\DeclarerNorme*{https://example.org}{CJA}",
                "Invalid identifier",
            ),
            (
                r"\ChargerPiecesGOL{1|2025-02-29. Objet}",
                "Invalid inventory date",
            ),
            (
                r"\ChargerPiecesGOL{1|2026-15-28. Objet}",
                "Invalid inventory row",
            ),
            (
                r"\DeclarerArret{a}{TA}{date}{1}[opendata=file:local]",
                "Invalid identifier",
            ),
        ):
            with (
                self.subTest(declaration=declaration),
                tempfile.TemporaryDirectory() as tmp,
            ):
                root = Path(tmp)
                result = _render(
                    root, declaration + r"\begin{document}Document."
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected, result.stderr)


if __name__ == "__main__":
    unittest.main()
