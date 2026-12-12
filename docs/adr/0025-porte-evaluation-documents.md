# ADR-0025 — Porte d’évaluation déterministe des documents

**Acceptée le 2026-12-12.** [Story S21](../stories/1d-gouvernance.md#s21--évaluation-déterministe-et-porte-de-mise-en-production)

Le contexte Gouvernance compare des valeurs scalaires par égalité de type et de valeur ou par écart décimal inférieur ou égal à une tolérance. Un champ absent échoue même si la référence attend un champ présent de valeur nulle. Chaque comparaison alimente le score global, le score de sa langue et celui de son unité. Les scores sont pondérés par le nombre de comparaisons.

Un corpus JSONL et une référence versionnés dans le pack fixent les entrées, les réponses LLM ordonnées, les champs vérifiés, le seuil minimal et la régression maximale. Une durée de rejeu stable et un passage systématique sur chaque pull request et avant le déploiement couvrent les modifications du corpus, des prompts et des modèles. Une référence ne peut pas valider une réduction du nombre de comparaisons ni un groupe manquant.

Le même code produit lit les factures électroniques et extrait les PDF. Le mode par défaut rejoue les réponses à travers la passerelle LLM, avec routage, schémas et vérification de preuves effectifs. L’option `--reel` appelle les fournisseurs du pack à la demande et journalise le lancement dans le pack. Les deux modes utilisent un espace temporaire pour les fichiers du corpus et la comptabilité de leurs appels. L’évaluation n’ouvre aucun circuit d’envoi ERP.

La commande produit un rapport JSON avec les compteurs, les écarts et les identifiants de cas, en excluant les valeurs source, les prompts et les réponses. Elle retourne 0 au passage de la porte, 1 si un critère échoue et 2 si l’évaluation est inexploitable.
