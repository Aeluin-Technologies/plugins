# Écritures déterministes

Le client du titulaire prépare une requête, un mémoire ou une note en délibéré avec les méthodes
`get` et `search` de `InstanceStore`. Ce parcours Python utilise le contexte
de `contentieux_administratif.algorithm.propose_evidence` et une
seule publication active de `law.core` en version `0.10.0`.

## Consultation du tenant

Pour chaque nouvelle rédaction, l’agent remet aussi `Submission.advice`. Il rédige l’objet, les paragraphes et la recommandation. Les clés des paragraphes renvoient à ses appréciations. Le titulaire fournit les risques connus et les points non résolus (`Dossier.known_risks` et `Dossier.unresolved`). La couverture des clés est vérifiée avant toute écriture. Elle ne garantit pas la qualité de l’analyse.

`record_draft` conserve cette réponse dans une `Position` privée de type `law.advice/1` liée à l’affaire, à l’instance et au mandant, sans rôle `filing`. Le titulaire sélectionne cette position et appelle `advice_request` dans sa session avec l’identifiant de tenant authentifié et les références du modèle installé `consultation.json`. Le coffre fournit le libellé du destinataire via `tenant_name`. Ce champ est distinct des noms et adresses des parties. Envoyer la demande de compilation au coffre du titulaire uniquement. La lettre utilise la classe commune en mode courrier. Aucun envoi ni ajout au bordereau. Ne jamais fabriquer une lettre à partir des traces ou de la note brute d’un essai antérieur.

## Préparer les données

| Élément | Source et contrôles |
| --- | --- |
| Affaire, instance, écriture | `CaseProceedings` et `CaseFilings` doivent relier les trois identifiants choisis. `ProceedingCourt` désigne une seule juridiction. |
| Régime | Renseigner `Proceeding.procedure` avec `exces_pouvoir`, `plein_contentieux`, `refere_suspension`, `refere_liberte`, `refere_mesures_utiles`, `refere_modification`, `refere_constat`, `refere_expertise`, `refere_provision`, `fond`, `appel`, `cassation` ou `autre`. Le numéro de greffe est facultatif. En annulation pour excès de pouvoir et en suspension, le modèle exige une décision liée par `ProceedingContestedActs`. |
| Signature | Confirmer la date et, si elle est connue, la commune de signature dans `Selection.signature_city`. Laisser le champ absent pour afficher uniquement la date. Ne pas transmettre l’adresse du coffre. Après migration, fournir une adresse brute au coffre et supprimer les anciennes formules préfixées pour éviter les doublons. |
| Nature de la partie | Dans `Party.party_kind`, choisir `natural_person` (personne physique), `legal_person` (personne morale) ou `other`. Sans information, omettre le champ. Pour le signataire, le coffre fournit l’adresse seule, sans formule introductive. |
| Représentation | Choisir `self_represented` uniquement si la partie agit elle-même. Pour `counsel`, `agent` ou `statutory_representative`, relier le représentant à cette comparution. L’absence de lien ne signifie pas que la partie agit sans avocat. |
| Compétence | À l’ouverture, le spécialiste procédure qualifie la matière et le rattachement, contrôle les exceptions et utilise `orient_filing`. Les réponses restent des propositions. Confirmer le ressort, le nom, le siège et les sources à la date utile avant de renseigner `Court` et `Party`. L’annuaire municipal reçoit seulement le code INSEE public. Ne jamais rechercher une partie fictive ou privée. |
| Parties | Relier les deux camps via `ProceedingClaimants` et `ProceedingDefendants`. Pour chaque partie, créer une `Appearance` avec sa qualité dans `Participation` et, le cas échéant, son représentant dans le rôle `representative`. Pour une personne morale, renseigner son siège public dans `Party.public_postal_address`, puis sa représentation statutaire dans `Participation.representation` avec `statutory_representative`. Vérifier le mandat et la qualité avant signature. |
| Objet | Énoncer dans `Submission.subject` la finalité propre de l’écriture. Cette valeur devient `Filing.title`. La nature vient de `Filing.kind`, le litige de l’affaire et de `ContestedAct`. Éviter de recopier le titre, le dispositif ou le nom des parties. L’alerte `filing.specific_purpose` signale notamment un objet générique. |
| Faits et procédure | Relier les événements utiles à cette écriture par `CaseTimeline`. Chaque `TimelineEntry` conserve sa date ISO et ses documents. Dans `Narrative`, le rédacteur agence les événements et les renvois aux pages. Le compilateur respecte cet ordre et n’ajoute aucune date. |
| Discussion | Chaque `Ground` a un titre et des paragraphes `Passage` ordonnés. Rattacher la référence à la proposition qui en dépend. Signaler un moyen nouveau après examen de sa recevabilité. |
| Acte | `Filing.kind` accepte `requete`, `complementaire`, `replique`, `defense`, `duplique`, `recapitulatif`, `observations` ou `note_delibere`. Vérifier le camp de l’auteur. |
| Numéro du mémoire | Fournir `Filing.brief_number` uniquement lorsque le mémoire est numéroté. Sur le fil GOL, employer une chaîne décimale de 1 à 9999 sans zéro initial. Le numéro de l’instance et le numéro de révision de l’écriture restent indépendants. |
| Conclusions | Lier les `Position` de l’auteur à cette écriture par `CasePositions`. Chaque texte distinct de `relief` est repris une fois. Si l’ordre compte, réunir les demandes hiérarchisées dans un seul texte. Séparer les demandes à l’infinitif par une ligne vide. La classe adresse les demandes à la juridiction et les numérote dans l’ordre. Seule la note en délibéré peut se limiter à des observations sans demande liée. Vérifier expressément l’absence de conclusions dans ce cas. |
| Sources | Relier chaque `ResearchNote` par `CaseResearch` à la position et à l’instance. Vérifier le texte officiel, la version, la date d’application et le passage cité. `AuthorityTreatment` fournit le lien vers `AuthorityCitation` et son repère. Employer des dates `AAAA-MM-JJ`. Le contrôle des dates ne vérifie pas lui-même l’autorité ni la portée de la source. |
| Pièces | `CaseExhibits` doit préciser affaire, instance et écriture. Chaque `Exhibit` doit comporter au moins un document Library accessible dans `body.documents`. `Exhibit.number` va de 1 à 9999, sans zéro initial, doublon ni trou. Le premier numéro est 1 pour la requête. Vérifier la continuité avec les dépôts antérieurs pour chaque mémoire. |
| Production | Renseigner `Exhibit.produced_on` uniquement si la date de production de cette pièce dans l’instance est établie, au format `AAAA-MM-JJ` et au plus tard le jour de la signature. Si un original est produit dans plusieurs instances à des dates distinctes, créer les pièces correspondantes dans chacune avec leur propre date. En l’absence de date attestée, omettre le champ. |

## Arbitrer avant de rédiger

Le client appelle `record_draft(writer, submission, dossier, served=...)`.
Dans `SelectionReview`, justifier le sort de chaque position antérieure à sa
révision connue. Localiser une réponse par écriture communiquée et page.
Le titulaire fournit séparément les demandes autorisées, les initiatives
approuvées et les abandons confirmés. Lors d’une récapitulation, le client
reprend aussi les moyens maintenus. Les alternatives et les motifs des choix
restent dans des positions privées sans lien à l’écriture publique.

Le client fournit `Dossier.consulted_pages` avant toute écriture, puis
`Selection.consulted_pages` à la relecture. Chaque `Page` provient d’une
lecture vérifiée de l’original dans le dossier autorisé. Elle identifie la
pièce, la page et, pour une production antérieure, son écriture. Ne jamais
déduire cet ensemble du répertoire, du texte proposé ou de la pagination.
Si une page citée manque, récupérer le passage et le contrôler ou reprendre
la rédaction. Le visa signale `exhibits.page_not_consulted` sur les anciens
brouillons sans attestation. Les contrôles d’accès, d’empreinte et de date
de communication restent indépendants.

### Vérifier la portée des pièces

Pour un brouillon structuré, `prepare_pleading` renvoie dans `Pleading.proofs`
les paragraphes à confronter aux originaux. Le cabinet peut appeler
`compare_documents` avec les documents de l’appréciation privée du moyen
(numéroté à partir de 1, faits à 0). Distinguer une source figurant ailleurs
dans les pièces chargées de celle qui manque à cet inventaire. Une alerte
appelle un examen. Une preuve contraire ou un renseignement de travail
peut rester interne.

Le titulaire renseigne `Selection.proof_reviews` hors contexte du modèle.
Pour chaque clé, confronter **toutes** les affirmations aux pages citées.
Indiquer dans `documents` les identifiants Library effectivement nécessaires
au soutien du passage. Ne jamais les préremplir à partir des renvois.
Si un courriel décisif manque, demander une décision sur sa production
ou reprendre le passage. Aucune pièce privée n’est ajoutée automatiquement.

- `supported` exige la concordance des sources et des renvois.
- `no_documentary_claim` réserve un passage sans renvoi à une proposition
  qui ne dépend d’aucune preuve documentaire.
- `identity_unresolved` réserve au titulaire le rapprochement des qualités
  et des identités sur les originaux. Des initiales peuvent résulter du masquage.
- `unsupported` suspend la validation.

Un avis manquant ou périmé bloque la remise au coffre. Le contrôle lie l’avis
à la rédaction, aux pages, à leurs empreintes et au périmètre autorisé. Il
ne peut pas apprécier à la place du relecteur la vérité d’une phrase. Les clés
et les avis ne sont transmis ni au modèle ni au document.

### Conserver la prose

Le corps public est le JSON canonique `law.prose/1` produit par
`FilingText.encode()` et conservé dans `Filing.body`. Un paragraphe narratif
peut réunir plusieurs événements. Les repères locaux `[p1]` et `[a1]`
désignent les premières entrées de `pages` et `authorities` du paragraphe.
Ce sont des indices de liaison, jamais des numéros à imprimer. Le compilateur
contrôle les correspondances et échappe le texte littéral.

### Compatibilité des anciens aperçus

Un ancien corps reste lisible. Lorsqu’une chronologie est liée, elle sert à
un aperçu ordonné par date. Le visa reste bloqué par
`facts.require_public_narrative` tant que les faits ne sont pas rédigés.
Une ligne vide sépare les paragraphes de discussion. Le repère `[moyen]Sur …`
introduit un moyen. Les repères `[recevabilite]`, `[externe]`, `[interne]`
et `[accessoires]` structurent un recours pour excès de pouvoir.
Les repères autonomes `[competence]`, `[instruction]`, `[injonctions]` et `[frais]`
ouvrent respectivement les développements sur la compétence, l’instruction,
les injonctions d’exécution et les frais. Distinguer une mesure d’instruction
utile à l’établissement d’un fait d’une injonction demandée pour l’exécution.
Réserver `[moyen-nouveau]Titre` à un moyen dont l’introduction a été vérifiée
et autorisée. Ces repères sélectionnent une mise en forme et ne valent aucune
qualification de recevabilité.

## Vérifier le texte avant compilation

Pour chaque pièce, conserver son empreinte et son lien Library. Donner un
intitulé précis permettant de distinguer les originaux. Indiquer la nature,
l’objet et, si elle est établie, la date. Ne pas recopier le nom de fichier.
Les codes de recherche restent dans les références de provenance. Un code
résiduel dans les faits, la discussion, le dispositif ou une pièce bloque
le rendu. Reprendre la rédaction à la source sans modifier le PDF.

## Produire les renvois

Le compilateur remplit `pieces.tex` avec les intitulés échappés du bordereau.
Le fichier principal le charge avant la discussion. Dans
`Selection.exhibit_checks`, renseigner l’empreinte et le nombre de pages
vérifiés sur chaque original cité. Pour une production antérieure, préciser
aussi sa partie et la date de communication, puis renseigner l’écriture
d’origine dans `Page.filing`. La pièce conserve son ancien numéro sans
reparaître au bordereau. Chaque événement invoqué doit être étayé par un
original cité dans le paragraphe et réciproquement. Un repère de décision
dans `Passage.locators` exige une citation vérifiée pour la même autorité.

Dans le seul aperçu hérité, le premier original commun à l’événement et au
bordereau détermine le renvoi.
Le client refuse un original associé à plusieurs numéros. Le bordereau commence
sur une nouvelle page et conserve le pied de page et la pagination de l’acte.

## Préparer un aperçu à partir d’un dossier pseudonymisé

Hors du parcours confidentiel GOL, `render_filing(dossier, filing_id)` produit
un aperçu autonome qui dépend de `information.tex`. Employer
`standalone=False` pour remplir seulement `draft.tex` de `recoursadmin.json`.
Le texte libre des conclusions suit le titre sans formule supplémentaire.
Garder les données d’identité privées hors des entrées du modèle.

Dans le contrat JSON `Dossier`, chaque écriture liste ses `exhibit_ids`.
Une date connue s’ajoute à cette seule écriture dans `productions`, par exemple
`[{"exhibit_id":"avis","produced_on":"2026-03-25"}]`. L’écriture rejette
les doublons, les pièces non citées et les productions postérieures à son dépôt.
Pour un mémoire numéroté, employer un entier JSON `brief_number` de 1 à 9999.
Préciser `author_side` (`requerant` ou `defendeur`) pour une note ou des
observations. Par défaut, la défense et la duplique sont celles du défendeur.
L’aperçu ne confère aucun droit d’accès aux pièces ni au coffre.

## Relire puis compiler

1. Dans la session autorisée, appeler `prepare_pleading(store, selection)`.
   Construire `Selection` avec `case_id`, `proceeding_id`, `filing_id`,
   `author_id` (identifiant de la partie signataire) et `signed_on` (date).
2. Présenter les variables et les sources au titulaire. Vérifier notamment
   les qualités, le mandat, la liste des parties et l’exhaustivité des pièces.
   Le résultat porte sur les enregistrements accessibles. L’aperçu accepte
   jusqu’à 256 sources, relations comprises. Une recherche qui sature la page
   de 64 relations bloque la préparation. La requête au coffre garde ses
   propres limites. Toute alerte de `review_issues` bloque le visa.
   Le modèle accepte un seul signataire privé par acte.
   Son nom et son adresse proviennent du coffre de l’affaire. Les autres
   parties et représentants doivent être publics ou pseudonymisés. Ne
   jamais recopier une identité protégée dans le corps ou les intitulés.
3. Après validation, appeler `reviewed_pleading(store, draft, bindings)`.
   Utiliser `litigation.letter_request.LetterBindings` avec la révision
   d’activation, les identifiants du modèle installé `pleadings.json` et les
   références révisées de `party_name` et `party_address`. Le client relit
   les sources et refuse toute divergence, y compris un changement de pièce
   jointe. Le champ `document.sources` contient chaque identifiant GOL et sa
   révision, affaire comprise. Jusqu’à 64 sources, il reste une liste d’objets.
   De 65 à 256 sources, il contient le nombre total `count` et les `pages`
   de couples `[identifiant, révision]` classés par identifiant croissant.
   Chaque page en contient 64, sauf la dernière qui peut être plus courte.
   Toutes les pages sont envoyées ensemble. Une passerelle antérieure refuse
   ce format. Ne jamais tronquer la liste ni fractionner la demande.
   Les identifiants de fichiers restent dans le dossier.
4. Adresser directement le résultat à `POST /plugin-vault/v1` dans cette
   session. Gateway contrôle l’affaire, le modèle et les références.
   La requête est limitée à 32 Kio. Aucun texte LaTeX de substitution
   n’est accepté par cette voie. Ne transmettre ni brouillon, ni requête,
   ni PDF à un modèle ou à la journalisation. Contrôler le PDF et les
   champs de signature avant tout usage. Aucun dépôt n’est effectué.


### Contrôles d’ouverture et de diffusion

Pour une requête, renseigner `Opening` en dehors de la sortie du rédacteur.
Après contrôle des originaux, conserver les révisions de chaque `Party`, sa
nature, le type d’adresse, l’URL ou la référence de la pièce, le SIREN si connu,
la date et l’empreinte disponible. Une adresse d’envoi DILA ne devient pas un
siège par défaut. Comparer les fiches par SIREN avant de retenir un siège.
La sélection de la juridiction exige de qualifier le litige et le rattachement
puis de contrôler les exceptions dans les versions applicables. Une réponse
d’annuaire est une piste. Une identité incertaine, un siège manquant ou une
juridiction non confirmée laissent le projet ouvert.

Transmettre le même contrôle au dossier et à la sélection. La note des risques
et la trace d’ouverture sont des positions internes du cabinet, hors relation
avec le mémoire communicable. Le titulaire rapproche les risques attendus de
ceux examinés et autorise séparément chaque obligation de production.
Un contrôle probatoire favorable ne vaut pas autorisation de publier. Vérifier
aussi la fidélité des nuances, la loyauté et les omissions avant de choisir
`publication="suitable"` pour le paragraphe relu. Les contrôles automatiques
ne garantissent ni l’exhaustivité de l’analyse ni la détection des paraphrases.

## Copie de consultation

Pour préparer un PDF destiné à la bibliothèque, choisir la révision installée de
`pleadings_copy.json` avant la compilation. Le contenu, les liens et les contrôles
des variables sont communs avec `pleadings.json`, qui conserve ses champs de
signature. La copie a sa propre empreinte. Elle ne remplace jamais un original
déjà communiqué ou signé. Si l’original est refusé à l’import, conserver ce refus
et demander un contrôle humain avant de lui attribuer une valeur probatoire.
