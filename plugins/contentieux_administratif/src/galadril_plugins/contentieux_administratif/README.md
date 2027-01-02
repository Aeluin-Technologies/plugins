# Contentieux administratif

Le plugin `contentieux_administratif` réunit la recherche juridique,
les spécialistes Pengolo, les modèles LaTeX et la gestion du contentieux
administratif français. Les contextes judiciaire et pénal relèvent du plugin
`contentieux_judiciaire`.

## Installation dans Registry

1. Installer `law` 0.5.0, publier ses modules GOL avec leurs imports versionnés
   et activer `law.algorithm.open_case` 0.5.0 pour le tenant. Le module
   facultatif `law.correspondence` requiert aussi Utils 1.1.0.
2. Installer le présent paquet 0.5.0. Son manifeste référence la définition
   publique `law.core` 0.10.0, fournie par Law. Publier `law.administratif`
   0.10.0 après ses dépendances et vérifier les empreintes des artefacts
   approuvés. La dépendance Marketplace porte sur la version exacte du
   service d’ouverture de dossier.
3. Activer les [algorithmes de revue](pipelines/README.md) et ouvrir
   **Affaires** dans Studio. Le contexte métier est celui de l’installation
   administrative. Installer Law ne donne aucun droit de consulter un
   dossier préexistant. Les instances et les révisions d’activation restent
   distinctes entre les installations.
4. Pour Pengolo, choisir le contexte
   `contentieux_administratif.administratif`. Charger les deux
   paquets dans le service hébergeant le fournisseur MCP. Son chemin public
   reste `/law/mcp` pour les clients OAuth existants.

## Client ChatGPT

Le [client Galadril](https://github.com/Aeluin-Technologies/Galadril/blob/main/integrations/chatgpt/README.md) se construit
indépendamment du plugin. Le fournisseur MCP administratif expose le guide
`galadril-legal-research`, les procédures de recherche et les références
LibreJustice à travers le catalogue des Skills du serveur autorisé. Le client
utilise la même archive avec ou sans cette spécialisation.

## Application métier

La publication 0.5.0 sépare la recherche sur corpus publics (`research/`) de
la gestion contentieuse (`litigation/`). Le fournisseur MCP ne reçoit aucun
accès au dossier. Les [pipelines](pipelines/README.md) soumettent des
propositions. Seul un client habilité peut enregistrer une révision.
Les bibliothèques de recherche, les modèles LaTeX et les procédures des
spécialistes restent distribués avec le même manifeste. Le fournisseur MCP
est épinglé à `contentieux_administratif.mcp.research@0.5.0` dans le déploiement optionnel.

Avec le client authentifié de la plateforme, sélectionner
`contentieux_administratif.algorithm.propose_evidence` et le contexte `law.core`. Utiliser
`describe` pour chaque définition puis `commit` avec sa révision attendue.
Une affaire peut avoir plusieurs instances via `CaseProceedings`.
L’autorisation de lire une affaire ne donne aucun droit sur ses documents.
Conserver les identifiants et les révisions pour la reprise. Ne jamais
copier des identités privées dans les champs, les titres ou les pièces de
travail transmis aux spécialistes.

### Courrier au greffe depuis une affaire enregistrée

1. Renseigner un `Proceeding` numéroté et une unique `Court` avec son adresse
   publique via `ProceedingCourt`. Relier l’écriture `Filing` à l’affaire et
   à cette instance par `CaseFilings`. Employer `kind = courrier`, un titre
   et un corps de texte ordinaire, sans coordonnées personnelles.
2. Enregistrer séparément les deux valeurs privées dans les emplacements
   `party_name` et `party_address` du coffre pour l’UUID de l’affaire.
   Conserver seulement les références opaques et leurs révisions.
3. Depuis le client du titulaire, appeler
   `litigation.correspondence.prepare_letter(store, case_id=…, proceeding_id=…,
   filing_id=…, signed_on=…)` avec le port de lecture du SDK. Présenter les
   variables et les sept références de provenance au titulaire. Une
   recherche distincte des relations `ProceedingCourt` autorisées contrôle
   l’unicité du greffe, même si le voisinage ne montre qu’une juridiction.
   Une seconde relation, une source manquante ou un dépassement du budget
   de recherche bloque le rendu.
4. Après validation, passer la sélection à
   `litigation.letter_request.reviewed_request(store, draft, bindings)`.
   `LetterBindings` prend la révision d’activation, l’identifiant et la
   version du modèle installé `dossier.json` et les deux références du coffre.
   Toute modification détectée pendant cette relecture impose une nouvelle
   validation. Les contrôles de lecture et la compilation sont distincts.
5. Le client du titulaire envoie directement le résultat à
   `POST /plugin-vault/v1` dans la même session. Le PDF retourné est
   confidentiel. Ne journaliser ni la requête ni le résultat. Ce parcours
   Python ne crée ni envoi, ni copie publique, ni indexation. La compilation
   intégrée et les droits de déploiement restent à vérifier sur la pile réelle.

Les recherches PISTE dans les fonds datés conservent le fonds et la date
demandée dans `fund` et `requested_as_of`. Distinguer cette date de
`retrieved_at` et de la date d’effet effectivement vérifiée dans la source.

## Modèle de document

Pour une affaire persistante, suivre le parcours
[Écritures déterministes](pleadings/README.md). Vérifier les parties,
les références, la numérotation des pièces et la qualité du signataire
avant de valider le document. Le rendu d’une proposition de rédaction
`render_litigation_filing` reste un aperçu à contrôler. Il n’atteste ni
la provenance GOL des champs ni la qualité du signataire.

Dans Pengolo, demander la liste des modèles de documents et choisir
**Contentieux administratif — recoursadmin**. La génération PDF et l'export
du projet sont disponibles si le compilateur de documents est déployé et
si l'administration du tenant a activé les modèles du plugin `contentieux_administratif`.

1. Pour un rendu local, remplacer les marqueurs de `information.tex` par les coordonnées du dossier.
2. Choisir l'acte dans `draft.tex` avec `\input{memoire}`, `\input{requete}`
   ou `\input{courrier}`.
3. Remplacer les champs entre crochets et relire le PDF. Le dossier d'exemple
   utilise le recours pour excès de pouvoir. Pour un autre régime, modifier
   le troisième argument de `\DeclarerDossier` et vérifier la qualification
   affichée.

Déclarer les pièces avec `\DeclarerPiece{numéro}{intitulé}` ou
`\AjouterPiece{intitulé}`. Les citations autonomes, les renvois courts et
le bordereau utilisent respectivement `\CitePiece` (ou `\CitationPiece`), `\RefPiece` et
`\BordereauPieces`.

Déclarer les décisions vérifiées avec
`\DeclarerArret{clé}{juridiction}{date}{numéro}[url=…,ecli=…]`.
Citer par `\Arret{clé}` ou entre parenthèses avec un repère facultatif,
par exemple `(\Arret[pt.~12]{clé})`. La forme étoilée désactive le lien pour
cette citation. `\FicheArret` affiche aussi l'ECLI lorsqu'il est renseigné.

Les sources éditables se trouvent sous `latex/`. Après modification,
reconstruire la ressource distribuée depuis la racine du dépôt.

```sh
uv run plugins/contentieux_administratif/src/galadril_plugins/contentieux_administratif/package_template.py
bazel test //:test_document_templates
```

## État de la confidentialité

Les contextes du plugin exigent une entrée pseudonymisée. Cette exigence est
déclarée dans le manifeste et contrôlée par les contrats génériques de Gateway
et Scribe. Tant qu’une préparation complète et approuvée n’est pas disponible,
les générations et les chargements privés sont refusés avant transmission au
modèle. Le caviardage manuel natif produit une copie à relire, sans attestation
d’anonymisation complète ; il ne débloque pas automatiquement ces contextes.
L’extraction Télérecours reste à implémenter.

Après consentement explicite pour le tour courant et contrôle GOL de
transfert, `current_facts()` ne présente à la coordination que les champs
non secrets autorisés de la racine sélectionnée. Traiter ces valeurs comme
des éléments à vérifier, citer leur révision et ne pas les retransmettre aux
spécialistes. Le consentement ne s’étend pas au tour suivant.

### Remplissage dans Pengolo

Dans un projet de contentieux administratif, le modèle publié `recoursadmin`
utilise les coordonnées de la juridiction et de l’administration enregistrées
pour ce projet. Pengolo demande les champs requis qui manquent puis présente
leurs valeurs pour confirmation avant enregistrement. Le profil du requérant
se renseigne séparément dans **Personnalisation → Profil privé pour les documents**.

Gateway chiffre ce profil par utilisateur et par tenant. Le compilateur
récupère les champs juste avant le rendu et les échappe dans `information.tex`.
Le modèle publié, ses exports de source et les tâches de compilation
contiennent seulement les marqueurs ou les données de rédaction. Les PDF
produits depuis un projet spécialisé sont déposés dans la bibliothèque
personnelle de l’utilisateur. Leur contenu est exclu de l’index et de la
lecture par les outils du chat.

Le déploiement doit activer le plugin de modèles `contentieux_administratif` et le service de
compilation. Fournir à Gateway `PENGOLO_DOCUMENT_VAULT_KEY` sous la forme de
32 octets aléatoires encodés en base64. Fournir une clé aléatoire distincte de
64 caractères hexadécimaux dans `DOCUMENT_COMPILER_BINDING_KEY` à Gateway
et au compilateur uniquement. Conserver la clé du coffre pour relire les
profils existants. Pour compiler les sources manuellement, remplacer les
marqueurs de `information.tex` localement.

## Instruire une affaire

Le [cabinet](litigation/instruction.py) reçoit un mémoire pseudonymisé. Il
sépare les demandes, les moyens soulevés et les pistes. Les passages et
demandes doivent figurer dans l’original. Seul le texte communiqué et la
liste des indices disponibles alimentent la décomposition. Les pièces ne sont
pas ouvertes à ce stade. Une branche reçoit une clé stable (`c1`, `c2`…)
au sein d’une question. Chaque chercheur reprend exactement les clés et
propositions avant de qualifier les faits, les sources et leurs effets.

### Accès textuel par Pengolo

Sur un hôte disposant du pilote texte, utiliser la mutation authentifiée
`sendPengolo` avec `modelAlias=registry`, `executionMode=research` et
l’identifiant du seul spécialiste officiel associé à
`contentieux_administratif.skill.collaboration`, obtenu par
`pengoloAgents`. Le projet doit avoir le contexte administratif enregistré,
sans instruction personnalisée. Ouvrir une nouvelle conversation sans
historique, mémoire, fichier, bibliothèque ni accès Web. Exemple de message
synthétique dont la première ligne fixe la voie examinée.

```text
instance=rep
Le refus est contesté pour défaut de consultation. Le demandeur sollicite
son annulation. La date de notification reste à établir.
```

Les voies acceptées sont `rep`, `plein_contentieux`, `appel`, `cassation`,
`refere_suspension`, `refere_liberte`, `refere_mesures_utiles`,
`refere_constat`, `refere_expertise` et `refere_provision`.
Ce parcours exécute les missions sur le transport texte de Registry.
Aucun outil de recherche, accès au dossier ou contrôle PDF ne lui est
accordé. Il fournit au mieux un brouillon non validable. Une anomalie
bloquante de relecture empêche aussi la communication de ce brouillon.
La disponibilité du modèle et l’activation du plugin relèvent de l’hôte.

### Instruction avec pièces et vérification documentaire

Sur un hôte Scribe disposant du moteur natif et des outils autorisés,
`instruct_litigation` reçoit le mémoire, `instance`, `special_regime` sur
demande et les indices `evidence` des pièces du tour courant. Réserver
`reviewer_evidence` au sous-ensemble expressément partageable. Le serveur
revérifie les accès. Le seul indice interne d’une pièce ne permet pas de
déduire son numéro au bordereau. La présence d’une fiche ou d’une clé de
source ne prouve ni l’accès ni la consultation. Contrôler les versions et
les passages dans les bases officielles, notamment
[ArianeWeb](https://www.conseil-etat.fr/arianeweb/),
[les données ouvertes de la justice administrative](https://opendata.justice-administrative.fr/)
et [Légifrance](https://www.legifrance.gouv.fr/codes/texte_lc/LEGITEXT000006070933/).

Pour les décisions des TA liées au [répertoire public mensuel](https://opendata.justice-administrative.fr/DTA/),
une recherche énumère des pistes. Seule la consultation ciblée ouvre le
fichier XML correspondant. Le fournisseur MCP `justice_administrative`
accepte les identifiants structurés des décisions et ordonnances DTA et ORTA.
Il vérifie le tribunal, le numéro et la date dans l’archive. Confirmer le
passage par une seconde lecture et rapprocher les empreintes des deux
réponses. Une publication révisée nécessite un nouvel examen. La date de
lecture du jugement et la date de modification technique du XML ne prouvent
pas la disponibilité historique. Les liens isolés vers un site de juridiction
restent à vérifier séparément.

Chaque analyste reçoit le [socle](skills/administratif/core/) et une seule
[fiche d’instance](skills/administratif/instances/). Pour chaque niveau du
graphe, les équipes de questions indépendantes confrontent normes,
jurisprudence, preuves et objections. La [méthode de rédaction](skills/administratif/writing/methode.md)
s’appuie sur la [synthèse](skills/administratif/cabinet/synthese.md).
Le [guide LaTeX](skills/administratif/writing/recoursadmin.md) est réservé à
la production avec `latex=true`. La [relecture](skills/administratif/review/relecture.md)
vérifie l’ensemble des références après les contrôles propres à chaque mission.

Le registre interne conserve chaque appréciation, ses sources et ses
prémisses. Une consultation ou une piste est adressée directement à un rôle
de l’annuaire. Le pilote livre les messages par lots de huit au plus lors
des reprises et exige un reçu motivé. Les urgences sont prioritaires au tour
suivant. Une piste instruite reste une piste. Une modification de prémisse
réouvre les rôles concernés. Un accès manquant, des messages en attente ou
une recherche interrompue faute de budget empêchent la remise. Par défaut,
deux tours supplémentaires et 128 tâches de recherche sont disponibles dans
les limites de l’hôte. Un JSON mal formé peut être repris une seule fois
sous un identifiant distinct. Conserver la même `revision` uniquement pour
la reprise à périmètre inchangé. Le rapport typé de cette génération ne
réutilise aucun avis libre historique. Recommencer sous une nouvelle révision
après changement de contrat, de source ou d’autorisation.

Trois défenseurs isolés examinent la procédure, les sources et le rejet au
fond. Chacun reçoit le seul projet communicable et les pièces autorisées,
sans dossier, stratégie, registre ni historique. L’outil de pagination de
l’hôte donne uniquement accès au projet communiqué. Avant toute communication
vérifier la pseudonymisation, y compris les citations partielles et les
paraphrases que les filtres techniques peuvent manquer.

Après contradiction et révision, le relecteur rattache chaque demande à un
passage du projet. Une correction suivie d’un dernier contrôle est permise.
Pour vérifier le rendu, renseigner `pdf_index` séparément, `pdf_draft_id`
et `pdf_draft_digest` avec les valeurs `draft_id` et `draft_digest` de la
version effectivement rendue. Une projection textuelle ne vérifie ni la
mise en page, ni les liens, ni les signatures. Si le projet change, refaire
le rendu. Le contrôle automatique reste une aide à la lecture.

`corrections_required` réserve le document au travail interne et laisse
`project` vide. Examiner `blocking_reasons`, `review_history`, `messages`
et les réserves par condition. `human_validation_required` exige toujours
une validation humaine. Aucun dépôt, envoi ni signature n’est effectué.

La rédaction demande de confirmer les coordonnées publiques trouvées à partir
du nom ou de l'adresse d'un organisme. Les informations personnelles restent
des champs à renseigner dans les sources hors du fil. La saisie dédiée et le profil chiffré sont reliés au compilateur comme décrit
ci-dessus.
[Annuaire de l'administration et des services publics](https://www.data.gouv.fr/dataservices/api-annuaire-de-ladministration-et-des-services-publics).

## Télérecours Citoyens

Le futur connecteur devra relever les événements d'un compte autorisé et
rattacher les pièces et mémoires à leur dossier. Avant de choisir son
protocole, il reste à établir les flux d'authentification, les identifiants
stables, les règles de reprise et la provenance des documents. Le mécanisme
d'ingestion autorisée de Gateway constitue le point d'intégration côté
Galadril. [Contrat des connecteurs](https://github.com/Aeluin-Technologies/Galadril/blob/main/plugins/README.md#authorized-input-delivery).

## Ontologies par couches

Le plugin administratif expose le [dossier persistant](ontologies/README.md) dans Studio.
Depuis **Affaires**, créez une affaire puis une instance et reliez-les avec
`CaseProceedings`. Une nouvelle instance conserve son propre numéro de rôle,
y compris en appel. Les imports de chaque module sont versionnés.

| Paquet              | Contenu propre                                                                                                        |
| ------------------- | --------------------------------------------------------------------------------------------------------------------- |
| `law.core`         | Dossier, instance, juridiction, partie, jugement rendu et article.                                                    |
| `law.filings`     | Une écriture avec son type : requête, mémoire en défense, en réplique ou complémentaire ; son auteur et son instance. |
| `law.arguments`        | Moyens reliés aux écritures, aux articles et aux jugements cités.                                                     |
| `law.evidence`       | Pièces, numérotation, document source et référence de fichier.                                                        |
| `law.litigation`   | Composition des quatre couches et contrat d’extraction du dossier.                                                    |
| `law.administratif` | Instance et juridiction administratives, acte attaqué et document qui le révèle.                                      |

Le jugement conserve son dispositif et sa source. Utilisez un pseudonyme
pour chaque partie. Décrivez sa qualité et son mode de représentation dans
`Participation`, puis associez celle-ci, la partie et son éventuel représentant
à l’instance via `Appearance`. Les coordonnées privées destinées au document
final restent dans le coffre.

Une pièce reçoit son propre numéro dans une instance. Pour produire à nouveau
le même document, créez une autre pièce associée au document de la bibliothèque.
Les droits portant sur ce document restent indépendants de ceux du dossier.

### Compatibilité

La représentation est attachée à la participation dans chaque instance. Vérifiez le mandat dans chaque instance avant toute migration.
Les révisions antérieures restent liées à leur schéma d’origine. La publication
ne convertit aucune donnée automatiquement. Le module facultatif
`law.correspondence` exige Utils 1.1.0. Les autres modules fonctionnent sans
cette dépendance.

### Contrôle des écritures projetées

Pour une nouvelle écriture, le rédacteur remet une \`Submission\`. L’objet
de cette production est enregistré dans \`law.core::Filing.title\`, sa nature
dans \`kind\`. L’acte attaqué reste distinct dans \`ContestedAct\`. Le champ
\`subject\` d’un autre module ne fait pas partie de cette génération de
\`law.core\`. La classe ne synthétise ni ouverture ni exposé à partir du titre.

Le client remet séparément à \`record_draft\` son \`Dossier\` autorisé et les
pages des mémoires effectivement communiqués. Il vérifie demandes, positions
antérieures, révisions et initiatives utiles. Les positions confidentielles
sont liées sans rôle filing. Seuls les choix publics entrent dans le corps
littéral versionné \`law.prose/1\`. Une nouvelle publication exige de relire
le graphe. Ce contrat ne signe, ne transmet et ne dépose rien.

Chaque paragraphe factuel relie ses événements aux documents cités.
Les renvois [p1] et [a1] sont locaux au paragraphe. Une pièce antérieure
conserve son auteur et son numéro. Après lecture des originaux, le client
fournit les empreintes, nombres de pages et dates de communication via
\`Selection.exhibit_checks\`. Le modèle ne certifie pas ces valeurs. Aucun
renvoi ne confère de droit supplémentaire. Vérifier également l’exactitude
des affirmations et des extraits lors de la relecture.

Les notes anciennes restent lisibles. Dans
les nouvelles notes officielles, source_version contient la date de version
ISO suivie de « | » et du libellé attesté. La projection ne reconnaît que les
libellés des notes reliées aux positions et relues pour cette écriture. Un
libellé ambigu bloque le rendu. Le contrôle de la portée de l’autorité reste
à la charge du relecteur. Les numéros entre crochets de la forme
`[piece:3:2]` identifient la pièce produite 3, page 2. Sans page établie,
utiliser `[piece:3]`. Une revue des originaux reste nécessaire. Le banc
contrôle en outre l’existence de la page dans les unités d’extraction.

Les variables de composition sont du texte échappé. La classe décode une
liste fermée de références, construit les liens officiels et conserve les
renvois aux pièces en texte simple. Le champ historique references reste
réservé au contrôle interne. Le relecteur vérifie review_issues avant le
visa, notamment les adresses manquantes et la correspondance des pièces.

### Identité et présentation des écritures

Dans les paramètres de l’extension, ouvrir « Identité et présentation des écritures » et sélectionner l’affaire personnelle. Enregistrer le nom complet ou la dénomination de la partie représentée et son domicile ou son siège dans les deux champs du coffre. Une personne morale et son représentant sont distincts. La nature, le rôle et la représentation restent contrôlés par Party, Participation et Appearance. Le profil de compte ne remplace jamais la partie d’une affaire. Ne jamais reporter ces valeurs dans le chat.

La numérotation est désactivée par défaut. Pour l’activer, enregistrer le réglage de l’affaire et joindre le reçu opaque à `LetterBindings.number_paragraphs` avec les deux reçus d’identité lors de la demande d’écriture. Le client qui omet ce reçu conserve le rendu sans numéros. Le coffre injecte uniquement à la compilation. Les courriers ne sont pas numérotés. Après toute modification, utiliser la nouvelle révision du reçu et prévisualiser le document. Une préférence de mise en page ne modifie ni les données GOL ni les plis déjà communiqués.

## Instances liées

Dans un cabinet, ouvrir la fiche de l’instance de travail A puis **Instances
liées**. Rechercher B par son numéro et vérifier la juridiction. Les suggestions
restent à examiner. La qualité d’une partie et son mandat se vérifient par
`Appearance` dans chaque instance. Une jonction exige une décision expressément
qualifiée et rattachée aux deux instances.

Le service hôte `litigation.linked.LinkedProceedings` utilise une session SDK
authentifiée par personne et par espace. Le modèle ne reçoit ni port d’écriture,
ni droit sur le cabinet voisin. `discover` compare les références attestées ou,
en leur absence, les signaux des instances accessibles dans ce seul espace.
`record` puis `review` séparent la proposition de la confirmation. Pour corriger,
passer l’ancien lien à `replaced` et enregistrer la proposition avec `replaces`.
Une simple mention reste `reference_only`.

Une consultation ne vaut ni sélection ni production. `select` épingle les pages
et la révision de l’original. `produce` enregistre une décision explicite avec
un numéro propre à A et un justificatif. Pour un bordereau, fournir uniquement
les identifiants de productions voulus à `Selection.linked_productions`.
Les originaux et leurs autorisations sont relus lors de la projection et de
la revue. `communicate` consigne un reçu distinct et les destinataires dans A.
Ces méthodes ne contactent ni le greffe ni les parties. Les reçus sont des
déclarations à contrôler sur les originaux.

Pour le régime ordinaire, `service_review` distingue la requête, le complément
annoncé et le premier mémoire de chaque défendeur des autres productions
contenant des éléments nouveaux. Examiner séparément toute obligation spéciale
ou demande du juge ([CJA, R. 611-1](https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000038114774)).
La jonction est facultative ([CE, 370251](https://www.legifrance.gouv.fr/ceta/id/CETATEXT000031360879)).
Elle ne dispense pas de soumettre un élément déterminant à la contradiction
de la partie concernée ([CE, 346641](https://www.legifrance.gouv.fr/ceta/id/CETATEXT000026555860/)).
Un avocat désigné dans une procédure ne l’est pas de ce seul fait dans l’autre
([CE, 423129](https://www.legifrance.gouv.fr/ceta/id/CETATEXT000042375605)).
