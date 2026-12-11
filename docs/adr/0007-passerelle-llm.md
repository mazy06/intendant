# ADR-0007 — Passerelle LLM : routage par UO, réservation du coût avant l'envoi

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** `socle` (llm, audit, observabilité), `organisation`

## Contexte
Chaque appel à un modèle doit être routé selon la configuration effective de l'UO (modèle par défaut, modèle imposé aux tâches sensibles), imputé à l'UO, au produit et à l'acteur, refusé avant l'envoi s'il dépasse un budget mensuel, tracé et audité sans le contenu du prompt. Plusieurs fournisseurs coexistent : Anthropic, et des modèles compatibles OpenAI (Mistral, vLLM, Ollama, Bedrock via une passerelle). Pas de base avant S7.

## Options étudiées
| Option | Pour | Contre |
|---|---|---|
| Classes de modèles LangChain dans les produits | Rapide | Pas de point unique pour le budget, l'audit et le routage ; interdit par le contrat `modeles-par-la-passerelle` |
| Proxy externe (LiteLLM…) | Riche | Budgets par UO hiérarchique et audit chaîné à refaire autour ; une dépendance de plus à opérer |
| **Sous-contexte `socle.llm`** : port `LlmProvider`, cas d'usage `LlmGateway`, registre des coûts derrière un port | Règles testables sans réseau ; un seul chemin vers les modèles | Code à maintenir |
| Contrôle du budget après l'appel | Coût exact | Le dépassement est constaté, pas empêché ; deux appels simultanés peuvent passer ensemble |

## Décision
- `socle.llm` est hexagonal. Le domaine porte le catalogue (`ModelSpec`, prix en euros par million de jetons), le routage (`route`) et le contrôle des budgets de toute la lignée (`check_budgets`). Une tâche sensible sans modèle imposé est **refusée**, jamais repliée sur le modèle par défaut.
- Ordre d'un appel : règles de l'UO → routage → **réservation** du pire cas sous verrou exclusif → appel → **solde** au coût réel (0 si l'appel échoue). Le pire cas prend le prix le plus haut que le repli du fournisseur peut atteindre (tout modèle Anthropic du catalogue), l'entrée bornée par la taille du prompt en octets UTF-8 (un jeton fait au moins un octet) et la sortie au maximum demandé. Une réservation jamais soldée reste comptée.
- Si le coût réel dépasse malgré tout la réservation (modèle hors catalogue facturé au plafond, compte de jetons du fournisseur), le coût réel est imputé, l'événement d'audit devient `accepte_hors_reservation` avec l'écart, et les appels suivants sont refusés tant que le budget est dépassé. Le dépassement est donc borné à un appel.
- Les dépenses d'une UO comptent dans le budget de chacun de ses ancêtres. Le contrôle est en O(P × U) (niveaux de la lignée × UO ayant dépensé dans le mois).
- Registre `<pack>/.intendant/couts-AAAA-MM.jsonl` : ajout seul, `flock`, `O_NOFOLLOW`, `fsync`, 0600, hors Git. Catalogue versionné avec le produit (`models.yaml`, prix publics convertis au taux `usd_to_eur`).
- Fournisseurs : Anthropic par le SDK officiel (instructions en `system`, données en message `user`, repli côté serveur `fallbacks: "default"` ; le coût suit le modèle qui a réellement répondu) ; compatible OpenAI en `POST /chat/completions`, adresse et clé lues dans des variables nommées par le catalogue ; simulé (`INTENDANT_LLM_SIMULATION=1`) pour la démonstration. Les erreurs citent le modèle et le code HTTP, jamais le contenu.
- Audit `llm.complete` (accepte, accepte_hors_reservation, refuse_routage, refuse_budget, echec_fournisseur) avec l'UO, le produit, le modèle (nouveau champ `resource`, hors du hash quand il est vide pour garder les journaux existants vérifiables) et des compteurs (jetons, coût en micro-euros). Trace `llm.complete` avec l'UO, le produit et la tâche.
- Contrats d'architecture : le domaine et l'application de `socle.llm` n'importent ni SDK, ni `urllib`, ni OpenTelemetry ; seuls ses adaptateurs importent `anthropic` ou `openai`.

## Conséquences
- Positives : budget garanti même sous appels simultanés ; aucune donnée de prompt dans le journal, les traces, les logs ou le registre ; fournisseurs remplaçables ; tests sans aucun appel réel (serveur HTTP local et SDK réel).
- Négatives : la réservation au pire cas (repli le plus cher, entrée en octets, sortie au maximum) peut refuser un appel qui aurait tenu dans le budget restant ; le catalogue doit lister le modèle le plus cher vers lequel le fournisseur peut se replier ; les montants dépendent d'un taux de change fixé dans le catalogue ; le fichier par mois relu à chaque appel coûte O(n) lignes, acceptable jusqu'à la base de S7.

## Revue
S7 : registre et audit dans la même transaction Postgres. Produit D : tableau de bord des dépenses, alertes de seuil. Masquage des PII avant envoi et validation de sortie structurée (`structured()`), `embed()` : stories suivantes.
