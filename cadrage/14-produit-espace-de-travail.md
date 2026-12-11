# 14 — Produit F. Espace de travail

> Ajouté le 2026-12-11 après la comparaison avec morphic.io ([analyse](../docs/analyses/2026-12-11-comparaison-morphic-io.md)). Construit **après le jalon v1**, sur le socle de contexte et d'intégrations ([15](15-socle-contexte-agents-integrations.md)).

## 1. Problème et valeur
Le travail entre humains et agents est éclaté : demandes d'approbation dispersées par produit, tâches dans un outil, décisions de réunion perdues, agents invisibles pour l'équipe. Personne ne voit d'un coup d'œil ce que les agents ont fait, ce qui attend une décision et qui doit agir.

**Valeur :** un espace commun où humains et agents partagent **tâches, projets, réunions, routines et approbations**. Chaque action d'agent y est visible, sourcée et, selon les garde-fous, approuvable. L'espace est aussi accessible depuis Teams ou Slack : on ne force personne à changer d'outil.

**Ce que nous apportons en plus :** la **boîte d'approbations unifiée** de tous les produits (factures de A, relances de E, réponses de C, requêtes de B), avec les mêmes circuits par UO et le même audit ; et la gouvernance (D) appliquée aux agents de l'équipe.

## 2. Mécanique
```
Événement (approbation demandée, routine planifiée, réunion terminée, tâche créée)
→ tâche dans l'espace : assignée à un humain ou à un agent, rattachée à ses entités (15 §2)
→ agent : exécute dans ses garde-fous, joint ses sources, demande une approbation si besoin
→ humain : décide (web, Teams, Slack, email) → reprise du traitement → audit
```

## 3. Utilisateurs

| Persona | Besoin |
|---|---|
| Collaborateur | Voir ses tâches et ses approbations au même endroit, déléguer à un agent |
| Manager | Suivre les projets de l'équipe, préparer ses réunions et revues |
| Valideur (comptable, commercial, juriste) | Décider vite, avec les sources sous les yeux |
| Administrateur de BU | Déclarer agents, routines et objets de sa BU |
| Équipe de gouvernance | Voir l'activité des agents par UO, couper un agent |

## 4. Périmètre

### Noyau — F1
- **Tâches et projets** assignables à un humain ou à un agent, avec échéances, commentaires et liens vers les entités.
- **Boîte d'approbations unifiée** : toutes les pauses humaines des traitements (socle, `interrupt`) ; délais et escalade par UO ; décision depuis le web, Teams, Slack ou email.
- **Routines** déclarées dans le pack (point du matin, préparation de réunion, factures en attente de la semaine, rapport d'hygiène CRM), exécutées par le planificateur du socle, dans le fuseau horaire de l'UO.
- **Agents dans Teams et Slack** : mêmes agents, mêmes droits, même audit que dans l'interface web.
- **Objets personnalisables** (partenaires, distributeurs, projets clients…) : schéma JSON déclaré dans le pack, comme les types de document de A ; sert de « CRM léger » aux équipes sans CRM (E).
- Fil d'activité des agents par équipe et par UO, filtrable, avec les sources de chaque action.

### Extension — F2
- **Assistant de réunion** : enregistrement via les connecteurs de visioconférence ou import, transcription **locale** (Whisper) ou par connecteur, résumé, décisions et points d'action transformés en tâches ; envoi du compte rendu après approbation.
- **Création d'agents par description** : l'utilisateur décrit la tâche, la plateforme propose la déclaration (sources, objets, outils, garde-fous, canal, routine) ; un administrateur la valide ; elle passe ses évaluations avant activation (D).
- Enregistrements et base de connaissances de l'équipe, indexés par C1 avec les droits.

### Backlog
- Tableaux blancs, gestion de ressources ou de temps passé.

### Hors périmètre
- Messagerie instantanée ou visioconférence propres : on s'intègre à Teams, Slack, Zoom, Meet.
- Application mobile (exclusion du cadrage).
- **Tableaux de productivité individuelle** et suivi d'activité nominatif des salariés (droit du travail, [02](02-securite-conformite.md) §5.4).

## 5. Adaptation (pack et surcharges par UO)
Agents disponibles et leurs garde-fous ; routines (horaire, destinataires, contenu) ; circuits et délais d'approbation ; canaux autorisés ; objets personnalisables et leurs schémas ; durée de conservation des enregistrements et transcriptions ; enregistrement de réunion autorisé ou non par pays.

## 6. Sécurité

| Menace (STRIDE) | Exemple | Contrôle |
|---|---|---|
| Usurpation | Quelqu'un approuve depuis Slack à la place du valideur | Identité du canal rattachée à l'annuaire ; approbation refusée si l'identité ne correspond pas ; actions sensibles confirmées dans l'interface web |
| Altération | Instruction cachée dans une transcription ou une tâche | Contenu traité comme donnée ; tests d'injection en CI |
| Répudiation | « Je n'ai pas approuvé depuis Teams » | Audit de chaque décision avec canal, identité et version |
| Divulgation | Une routine envoie des données d'une BU à une autre ; un enregistrement visible de tous | Destinataires vérifiés contre les droits ; cloisonnement par UO ; conservation limitée |
| Déni de service | Routine qui boucle, flot de tâches d'agent | Budgets et quotas par agent et par UO ; kill switch (D) |
| Élévation de privilège | Un agent créé par description s'octroie l'écriture | Garde-fous plafonnés par la politique de l'UO (le plus restrictif l'emporte) ; validation par un administrateur ; évaluations avant activation |

## 7. Indicateurs (hypothèses à vérifier)

| Indicateur | Hypothèse cible |
|---|---|
| Délai médian de décision sur une approbation | – 50 % par rapport aux circuits par email |
| Approbations hors délai | < 5 % |
| Points d'action de réunion exacts (F2) | ≥ 90 % sur le jeu d'évaluation |
| Routines exécutées sans erreur | ≥ 99 % |
| Actions d'agent sans source | 0 |

## 8. Critères d'acceptation du noyau
- Les approbations de A et de E traitées depuis la boîte unifiée, depuis le web et depuis Teams ou Slack, avec le même audit.
- Une routine déclarée dans le pack tourne dans deux UO de fuseaux différents.
- Un objet personnalisable ajouté par une BU sans modification de code.
- Aucun indicateur nominatif de productivité ; test d'isolation entre UO à 100 %.

## 9. Compétences FDE développées
Conduite du changement, intégration aux outils de collaboration, conception d'agents avec garde-fous, conformité sociale (CSE).
