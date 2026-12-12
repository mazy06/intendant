# Étape 4 — Socle de contexte et d’intégrations

Proposition de découpage pour l’[épopée #63](https://github.com/mazy06/intendant/issues/63), après le jalon v1. Le [cadrage](../../cadrage/15-socle-contexte-agents-integrations.md) place au premier plan les besoins communs aux produits Documents, Connaissances et Commercial.

| Tranche | Scénario de sortie | Dépendances |
| --- | --- | --- |
| Référentiel sourcé | Deux sources renseignent le même fournisseur. Un lecteur ne voit que les valeurs dont il peut consulter la source. Une révocation retire la valeur à la lecture suivante. Une fusion incertaine exige une validation humaine. | Modèles du noyau partagé, droits actuels par UO et index S30. |
| Mémoire d’organisation | Une correction approuvée est disponible comme exemple dans la même UO. Son effacement la retire des usages futurs. Une règle proposée reste inactive jusqu’à son approbation. | Mémoire fournisseur, parcours S18 et référentiel sourcé. |
| Garde-fous et agents déclarés | Une UO qui interdit une action prime sur un agent qui la déclare autorisée. Une action soumise à approbation crée une demande sans exécuter l’écriture. Un agent est ajouté par configuration et validé par le schéma. | Console de gouvernance, déclaration de pack et circuit d’approbation. |
| Connecteurs et MCP | Un connecteur CRM et un connecteur collaboratif passent leur suite de contrat. Le webhook signé refuse un rejeu. Le serveur MCP applique les droits du compte et la décision effective de l’action. | Garde-fous, connecteur Drive S32, OAuth et outils MCP existants. |

Pour la première tranche, l’entité fournisseur et une valeur de référence issue d’une facture suffisent à démontrer la provenance, la séparation entre deux UO et le retrait d’un droit. La sélection des premiers connecteurs d’écriture dépend du périmètre et des systèmes retenus pour E1.
