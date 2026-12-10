# ADR-0002 — LangGraph pour l'orchestration, et où il s'arrête

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** `documents`, `connaissances`, `socle`

## Contexte
Les enchaînements (extraction → contrôles → validation humaine → brouillon ERP ; recherche → droits → réponse citée) doivent être persistés, reprendre après une panne et se mettre en pause pour une validation humaine (décision D2). LangGraph est l'un des frameworks d'orchestration d'agents les plus répandus en entreprise.

## Options étudiées
| Option | Pour | Contre |
|---|---|---|
| Python simple + persistance maison | Aucune dépendance | Réécrire la reprise et la pause : du travail sans valeur métier |
| Temporal | Très robuste pour les traitements longs | Un serveur de plus à exploiter, surdimensionné |
| **LangGraph** | Checkpointer Postgres, `interrupt()` pour l'humain, graphe lisible, demandé par le marché | Dépendance qui évolue vite ; tentation d'y mettre du métier |
| CrewAI, AutoGen, Semantic Kernel | Abstractions multi-agents | Moins adaptés aux enchaînements déterministes avec validation |

## Décision
- Les graphes vivent uniquement dans `<contexte>/infrastructure/orchestration/`. Leurs nœuds traduisent l'état en commande, appellent un cas d'usage, rangent le résultat : aucune règle métier.
- La pause humaine utilise `interrupt()` ; la reprise passe par un port `WorkflowRunner` (`start`, `resume`) déclaré dans `application`.
- Persistance par le checkpointer Postgres fourni par le `socle` ; l'identifiant de fil est celui du `Run`.
- Les modèles sont appelés par la passerelle LLM, jamais par les classes de modèles de LangChain.

## Conséquences
- Positives : reprise et pause sans code maison ; cas d'usage testables sans LangGraph.
- Négatives et dette acceptée : suivre les évolutions de LangGraph ; quelques tests dédiés aux graphes.
- Règles vérifiées dans `.importlinter` : `langgraph` interdit dans `domain`, `application` et `entrypoints` ; `langchain_openai`, `langchain_anthropic`, `langchain_mistralai`, `langchain_aws`, `langchain_community` interdits partout.

## Revue
Si des non-développeurs doivent modifier les enchaînements, ou si des traitements de plusieurs jours apparaissent (Temporal).
