# ADR-0008 — Orchestration : port `WorkflowRunner`, checkpointer Postgres, pause humaine

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** `socle` (orchestration, audit, observabilité), `organisation`
- **Précise :** [ADR-0002](0002-langgraph-pour-l-orchestration.md)

## Contexte
ADR-0002 retient LangGraph et le cantonne à l'infrastructure. Il faut maintenant le socle commun : lancer un traitement, le mettre en pause pour une décision humaine, le reprendre après un redémarrage, tracer et auditer chaque étape avec l'UO. Postgres n'est pas encore fourni par `docker compose` (S7).

## Options étudiées
| Option | Pour | Contre |
|---|---|---|
| **Checkpointer Postgres, SQLite pour la démonstration locale** | Même code ; démonstration sans infrastructure ; Postgres testé en CI | Deux bases à garder cohérentes |
| Postgres seulement | Une seule cible | La démonstration exige une base dès maintenant |
| Persistance maison | Contrôle total | Réécrire ce que LangGraph fournit |

## Décision
- Sous-contexte hexagonal `socle.orchestration`. Le domaine porte l'état d'un traitement (`en_attente`, `termine`, `echec`), les décisions (`approuve`, `rejete`) et le droit de décider : l'UO du traitement ou l'un de ses ancêtres, jamais une UO sœur ou descendante.
- Port `WorkflowRunner` (`start`, `resume`, `state`) ; adaptateur `LangGraphRunner`, un graphe compilé par traitement, un fil persisté par identifiant de traitement. Écriture synchrone de chaque étape (`durability="sync"`) : une étape terminée n'est jamais perdue, et l'état relu juste après un appel est le dernier.
- Base : Postgres si `INTENDANT_DATABASE_URL` est défini, sinon SQLite dans `<pack>/.intendant/traitements.sqlite` (0600, hors Git, lien symbolique refusé). Une base Postgres qui n'est pas en UTF8 est refusée : en SQL_ASCII, le checkpointer perd les reprises sans erreur (constaté pendant le développement). L'adresse de la base n'apparaît dans aucun message.
- Les nœuds sont minces : règle du domaine et `StepJournal` (trace `workflow.step`, puis audit de l'étape terminée avec `<traitement>/<étape>`). `interrupt()` est la première instruction du nœud humain, car LangGraph rejoue le nœud depuis son début à la reprise.
- Audit : `workflow.start` (issue), `workflow.resume` (décision, écrite avant la reprise ; refus audité avec l'UO qui a tenté), `workflow.step` par étape. Aucune entrée libre n'est demandée à l'humain.
- Contrat d'architecture : `langgraph`, `langchain_core` et `psycopg` ne sont importés que par l'infrastructure d'orchestration. La racine de composition les charge à la demande (démarrage de la CLI : 0,6 s au lieu de 3,3 s).

## Conséquences
- Positives : reprise vérifiée entre deux processus, sur SQLite et sur Postgres ; cas d'usage testés sans LangGraph ; graphe d'exemple multi-BU (plafond d'approbation de l'UO).
- Négatives : deux décisions simultanées sur le même traitement peuvent toutes deux passer le contrôle avant la reprise (pas de verrou par traitement) ; un traitement en échec reste en échec (pas de relance).

## Revue
S7 : Postgres par `docker compose`, SQLite réservé aux tests. Verrou par traitement (verrou consultatif Postgres) avant les produits A et C. File de tâches humaines avec délai et escalade (cadrage 01).
