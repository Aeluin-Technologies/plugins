# Composer avec recoursadmin.cls v3.0

## Choisir la sortie

- **GOL, modèle pleadings.** Le client appelle `record_draft`, puis `prepare_pleading`. Après relecture, `reviewed_pleading` recontrôle les révisions. Le coffre reste côté client. Vérifie les originaux Library et les liens CaseTimeline et CaseExhibits de l’écriture. La classe charge pieces.tex et imprime le bordereau.
- **Champs GOL.** Texte littéral sans TeX. Pour `Submission`, sépare nature et objet. Chaque paragraphe narratif relie ses événements et pages. Un moyen contient ses paragraphes ordonnés. Place [p1] ou [a1] au point utile pour la première page citée ou autorité de ce paragraphe, puis [p2], [a2] selon le cas. Utilise section pour regrouper les moyens. Marque avec featured les pages décisives (ordinaux locaux) pour CitationPiece, garde les simples renvois dans la phrase. Le client encode Filing.body. Dans les anciens brouillons, [moyen]Titre et [moyen-nouveau]Titre précèdent les paragraphes séparés par une ligne vide, [piece:2:4] vise la pièce 2 page 4. Filing.brief_number désigne le mémoire. Exhibit.produced_on exige la date attestée de production.
- **Dossier pseudonymisé.** Utilise validate_dossier puis render_litigation_filing avec filing_id et standalone=False pour un fragment.
- **Modèle recoursadmin.** Si autorisé, vérifie la révision avec read_document. main.tex lit information.tex puis draft.tex. Ne remplace que draft.tex par le fragment validé. Échappe les extraits. Aucun préambule, paquet, accès fichier, appel système ni donnée du coffre. Compile avec compile_document si disponible.

Pour la note en délibéré et la demande de mesures d’instruction, employer le courrier du dossier avec titre propre, objet, salutation, paragraphes et formule finale. Pas de plan de mémoire. Adresser la note à la présidence de la formation de jugement. Pour chaque mesure, préciser la lacune, son incidence et la demande exacte, sans affirmer un défaut faute de trace.

## Vérifier l’en-tête

Ne redéclare ni le dossier courant ni les parties fournies. Vérifie juridiction, procédure, acte, auteur, adversaire et but propre de l’écriture. Laisse le numéro inconnu vide. Choisis selon le cas `\ModeREP`, `\ModePleinContentieux` ou `\ModeRefere{suspension}` avec le régime exact. Pour un mémoire, précise par exemple `\NatureActe{memoire}`, `\TypeMemoire{replique}` et `\NumeroMemoire{2}` si confirmé.

Contrôle Party.party_kind, Participation et Appearance.representative. Distingue domicile, siège et adresse neutre si la nature manque. La mention « sans avocat » exige une personne physique explicitement self_represented. Vérifie mandat et position de l’auteur, notamment en défense. Ajoute chaque autre partie une fois avec `\AjouterPartie{pour}{nom}{qualité}{adresse}{représentation}` ou contre. Confirme `\DateDepot{date}`. Omets `\VilleSignature{ville}` si inconnue.

## Citer au point utile

Déclare chaque clé une seule fois. Cite dans la phrase avec `\Arret{clé}` ou entre parenthèses avec `(\Arret[point]{clé})`. N’ajoute de point qu’après lecture des motifs. Une décision reçoit au plus une destination vérifiée parmi url HTTPS, legifrance et opendata. N’insère aucune donnée privée dans les liens. Vérifie le texte applicable à la date utile.

~~~tex
\DeclarerNorme{contenu}{R.~411-1}{code de justice administrative}[LEGIARTI000006449919]
\DeclarerArret{eden}{CE, Sect.}{21 décembre 2018}{409678}[titre={Société Eden},legifrance=CETATEXT000037847465]
\DeclarerPiece{1}{Décision attaquée}
~~~

Dans le fragment LaTeX, écris `\no~260001`, `\nos~260001 et 260002` et `\enquote{…}` pour les citations brèves vérifiées. En GOL, conserve le texte sans commandes.

En contexte, emploie `\Norme{contenu}` ou `(\Arret[pt~8]{eden})` si la proposition le justifie. Numérote les pièces en continu à partir de 1, sans renuméroter celles déjà produites. Utilise `\DeclarerPiece{numéro}{intitulé}[date]` seulement avec la date de production établie, jamais celle du document par défaut. Dans un paragraphe, réserve `\CitationPiece` à l’appui décisif avec son intitulé et sa page. En GOL, désigne cette page par `featured` ou le repère `[p7:3!]` du rédacteur, sans TeX. Après le paragraphe, `\CitePiece[p.~2]{1}` met en valeur l’appui principal. Dans la phrase, `\RefPiece{1}` suffit. Pour une citation exacte, remplace le renvoi par cette attribution, puis explique le passage.

~~~tex
\begin{citationjuridique}[{\CitePiece[p.~2]{1}}]
% Transcrire uniquement le passage vérifié.
\end{citationjuridique}
~~~

## Composer le fragment

~~~tex
\NatureActe{requete}
\ModeREP
\ObjetActe{Demande et décision identifiée}
\begin{document}
\EnteteDocument
\Faits
\Discussion
\Recevabilite
\LegaliteExterne
\Moyen*{Titre du grief}
\ParCesMotifs
\begin{conclusions}
  \item Annuler …
  \item Enjoindre …
\end{conclusions}
\SignatureActe
\BordereauPieces
\end{document}
~~~

Garde les seules rubriques utiles. Sans regroupement par cause, emploie `\Moyen{titre}` directement sous la discussion. Réserve `\MoyenNouveau` au moyen nouveau recevable. Un seul `\Sommaire` facultatif. Chaque demande autorisée commence par un infinitif. La classe fournit formule et numéros. Le modèle GOL utilise `\ParCesMotifs*` puis `\ConclusionsGOL{...}` avec une ligne vide entre demandes. Omettre la formule pour une note sans conclusions.

Le bordereau commence sur une page distincte, pagination continue. Pour un bordereau seul, emploie `\NatureActe{bordereau}`. Pour une lettre, `\FormuleCourrier` inclut la signature. Ne la double pas.

## Avant validation humaine

Contrôle chaque page, les parties, l’inventaire et les liens. Les métadonnées `\TitrePDF`, `\SujetPDF` et `\MotsClesPDF` ne contiennent que du texte public autorisé, sans macro, auteur privé ni numéro d’instance. Vérifie les champs vides galadril:claimant, galadril:respondent ou galadril:sender selon l’auteur. Toute incohérence bloque la remise. Ne signe, ne dépose et n’envoie rien.
