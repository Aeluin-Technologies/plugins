# Contentieux administratif — corpus d'instructions

Corpus du 30 décembre 2026, adapté pour le plugin `contentieux_administratif`. Droit administratif français. Instructions destinées aux agents du cabinet virtuel, et non au juge. Les fiches posent des règles opératoires, non un traité exhaustif. Vérifier le texte applicable à la date pertinente et les régimes spéciaux lorsqu'ils peuvent changer la solution.

## Chargement

Le cabinet charge [le socle](core/raisonnement.md), une fiche d’instance et une mission. Les collaborateurs internes reçoivent le protocole d’échange. Les contradicteurs isolés et le relecteur n’en disposent pas. Seules la rédaction et la relecture LaTeX demandent [le guide de composition](writing/recoursadmin.md).

Pour un point précis, utilise `read_skill_reference` si cet outil est disponible. Cherche un terme littéral dans les annexes de la tâche, par exemple Cordière ou Hallal. Vérifie l’autorité officielle à la date utile. Les références longues restent consultables dans [office](core/office-du-juge.md), [preuve](core/preuve.md), [effets](core/effets-des-moyens.md), [exemples](core/illustrations.md) et [voies de recours](instances/voies.md). Les canaux sans outils s’en tiennent aux instructions principales et signalent toute vérification manquante.

## Choisir le régime

- [REP](instances/fond.md), [plein contentieux](instances/plein-contentieux.md), [appel](instances/appel.md) ou [cassation](instances/cassation.md).
- [Suspension](instances/refere-suspension.md), [liberté](instances/refere-liberte.md) ou [mesures utiles](instances/refere-mesures-utiles.md).
- [Constat](instances/refere-constat.md), [expertise](instances/refere-expertise.md) ou [provision](instances/refere-provision.md).

## Intégration dans Galadril

Un rapporteur instruit chaque question avec les fiches communes de normes, de jurisprudence et de faits. Un second lecteur éprouve séparément les objections avec les mêmes ressources et les seules pièces autorisées. La veille suit les changements dans le temps. Le relecteur confronte chaque référence du dernier projet à la version applicable à la date utile. Dès la première utilisation d’une source, chaque chercheur vérifie sa pertinence et sa version.

Suivre le schéma transmis par la tâche. Les états de preuve, échanges et réserves sont des conventions internes. Ils ne constituent ni des seuils juridiques ni des autorisations GOL. Une tâche ne dispose que des accès effectivement ouverts par Scribe. Un ordre dans le graphe ne vaut ni communication ni autorisation de lecture. En cas de doute, conserver la réserve.

Pour tout régime spécial demandé, identifier d’abord sa base, la version applicable et ses dérogations. Compléter uniquement la fiche pertinente. Si l’instance ne peut être déterminée ou si le régime spécial manque, demander les précisions indispensables avant de rédiger.

Pour une production avec la classe du plugin, appliquer [recoursadmin.md](writing/recoursadmin.md). La résolution des données du coffre appartient au client. Les signatures effectives et les dépôts sont exclus de ce flux. Toute remise exige une validation humaine.
