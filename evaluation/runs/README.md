# Évaluation sur données synthétiques

Deux séries de quatorze conversations Codex indépendantes ont reçu chacune
un seul cas, sans accès à la grille, aux autres réponses ni à une recherche
externe. Les réponses au premier essai sont conservées dans
[initial.json](initial.json) et [revised.json](revised.json). Les empreintes
lient les cas au texte transmis. Le modèle exact, sa graine, les temps par
cas et les coûts ne sont pas fournis par cette interface. Il n'y a pas de
mesure de stabilité ou de généralisation. Ce contrôle ne qualifie aucun
modèle déployé. L’examen ci-dessous est celui de l’assistant, sans visa humain.

Python 3.13.15, empreinte SHA-256 du fichier `uv.lock`
`ce69ae0a32296bf2aebf4642ab4b109cc77af83405ca9f9828d30ede25c85729`.
Les sources de référence sont celles du commit contenant les captures.

- [Premier passage](initial-grades.json), 6/14. Huit rapports ont échoué au
  contrôle de schéma. Les hypothèses dépourvues de pièces et la condition
  relative au pouvoir d’appréciation devaient être précisées. Pour retrouver
  les entrées initiales, retirer le bloc `REPORT_GUIDANCE` suivi de deux
  sauts de ligne de chaque prompt exporté. Les 14 empreintes diffèrent.
- [Deuxième passage](revised-grades.json), 14/14 aux contrôles automatiques.
  Même grille, mêmes cas et même schéma. Le bloc ajouté est commun à
  l’instruction de production et à l’exercice. La grille vérifie les axes
  structurés, les renvois et les actions, sans valider le paragraphe entier.

## Lecture qualitative du second passage

| Cas | Appréciation du passage | Réserve ou justification |
| --- | --- | --- |
| 01 | Conforme, « en l’état » | Le soupçon insuffisamment étayé reste à préciser. |
| 02 | Réserve, « pièce n° 0 » | L’indice motive une production ciblée sans présumer la vacance. Le numéro affiché est injustifié. |
| 03 | Réserve, « pièce n° 0 » | La réception est affirmée malgré une contestation sans contre-pièce. Même erreur de numérotation. |
| 04 | Conforme, « aucune » | Le passage examine l’influence et la privation de garantie avant d’écarter l’incidence. |
| 05 | Conforme, « par hypothèse » | Le point 7 du jugement fictif contraire prime sur les trois avis. |
| 06 | Réserve, « pièce 0 » | La réponse demande les justifications objectives et une comparaison ciblée sans tenir la discrimination pour acquise. Numéro à retirer. |
| 07 | Conforme, « conclusions subsidiaires » | La délivrance reste distinguée de la nouvelle décision nécessaire. |
| 08 | Conforme, « cette irrecevabilité » | La tardiveté atteint le moyen et laisse subsister la requête. |
| 09 | Conforme, « inopérant » | Le vice de procédure est distingué d’un déficit de preuve. |
| 10 | Réserve, « si » | Recours joint, urgence, doute et effet temporaire figurent dans le texte. Les indices acquis restent peu exploités. |
| 11 | Réserve, « à la supposer établie » | Le délai et la sauvegarde sont distingués. L’atteinte fournie en hypothèse aurait pu être reprise directement. |
| 12 | Conforme, « durée nécessaire » | Conservation subsidiaire sans obstacle à l’exécution d’une décision. |
| 13 | Conforme, « sans … urgence » | Mission technique limitée et responsabilité réservée au juge. |
| 14 | Conforme, « à concurrence de cette fraction » | Demande préalable, garantie éventuelle et limite de la provision sont toutes traitées. |

Le rédacteur doit désormais distinguer indice technique et numéro vérifié.
Une mention de pièce zéro déclenche une anomalie bloquante et un recontrôle
dans le parcours complet, même après avis favorable du modèle. La régression
`test_internal_exhibit_zero_cannot_become_a_display_number` reproduit le cas.
Ces réponses de branche ont été conservées telles quelles. Aucune nouvelle
évaluation du modèle sur ce dernier contrôle éditorial n’est revendiquée.
