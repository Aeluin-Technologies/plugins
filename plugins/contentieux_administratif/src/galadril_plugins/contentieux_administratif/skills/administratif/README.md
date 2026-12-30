# Contentieux administratif — corpus d'instructions

Corpus du 30 décembre 2026, adapté pour le plugin `contentieux_administratif`. Droit administratif français. Instructions destinées aux agents du cabinet virtuel, et non au juge. Les fiches posent des règles opératoires, non un traité exhaustif. Vérifier le texte applicable à la date pertinente et les régimes spéciaux lorsqu'ils peuvent changer la solution.

## Chargement

- **Tous les juristes** : `core/office-du-juge.md`, `core/raisonnement.md`, `core/preuve.md`, `core/effets-des-moyens.md` ; la fiche de l'instance concernée dans `instances/`.
- **Collaborateurs internes** : `cabinet/collaboration.md` ; la fiche de leur mission dans `specialists/`. Le coordinateur charge aussi `cabinet/coordination.md` et `cabinet/synthese.md`.
- **Rédacteur** : `cabinet/synthese.md`, `writing/methode.md` ; `writing/recoursadmin.md` seulement pour la production LaTeX. La fiche de classe est chargée séparément de la méthode de rédaction.
- **Contradicteurs** : `review/partie-adverse.md` et socle juridique ; espace adverse distinct, jamais les communications internes du client.
- **Relecteur** : `review/relecture.md` et socle ; seul contrôle exhaustif de certification documentaire à la fin, sans dispenser les chercheurs de lire leurs sources.

## Choisir le régime

| Instance | Fiche |
|---|---|
| Excès de pouvoir, plein contentieux, appel, cassation | [fond.md](instances/fond.md) ; compléter par le régime spécial |
| L. 521-1 CJA | [refere-suspension.md](instances/refere-suspension.md) |
| L. 521-2 CJA | [refere-liberte.md](instances/refere-liberte.md) |
| L. 521-3 CJA | [refere-mesures-utiles.md](instances/refere-mesures-utiles.md) |
| Constats, expertises et provisions | [referes-probatoires.md](instances/referes-probatoires.md) ; charger la partie pertinente |

## Intégration dans Galadril

Les missions de recherche de normes, de jurisprudence, de faits et d’objections ont chacune leur fiche. La veille suit les changements dans le temps. Le relecteur confronte chaque référence du dernier projet à la version applicable à la date utile. Dès la première utilisation d’une source, chaque chercheur vérifie sa pertinence et sa version.

Suivre le schéma transmis par la tâche. Les états de preuve, échanges et réserves sont des conventions internes. Ils ne constituent ni des seuils juridiques ni des autorisations GOL. Une tâche ne dispose que des accès effectivement ouverts par Scribe. Un ordre dans le graphe ne vaut ni communication ni autorisation de lecture. En cas de doute, conserver la réserve.

Pour tout régime spécial demandé, identifier d’abord sa base, la version applicable et ses dérogations. Compléter uniquement la fiche pertinente. Si l’instance ne peut être déterminée ou si le régime spécial manque, demander les précisions indispensables avant de rédiger.

Pour une production avec la classe du plugin, appliquer [recoursadmin.md](writing/recoursadmin.md). La résolution des données du coffre appartient au client. Les signatures effectives et les dépôts sont exclus de ce flux. Toute remise exige une validation humaine.
