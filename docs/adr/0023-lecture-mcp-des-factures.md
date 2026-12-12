# ADR-0023 — Lecture MCP des factures

**Acceptée le 2026-12-12.** [Story S20](../stories/1c-produit-a.md#s20-serveur-mcp-du-produit-a-avec-les-droits-de-lutilisateur)

Le produit Documents expose deux outils via le SDK Python MCP et le transport Streamable HTTP sans session serveur. L'URL canonique du service sert d'audience dédiée et figure dans les métadonnées de la ressource. L'accès exige un jeton utilisateur signé par Keycloak, le scope `documents:read` et un client préenregistré identifié dans le jeton. L'URL de service exige HTTPS hors boucle locale. [Spécification d'autorisation MCP](https://modelcontextprotocol.io/specification/latest/basic/authorization)

`rechercher_factures` filtre par référence sur les unités lisibles, calcule le total sur ce périmètre et renvoie la page demandée. `lire_facture` contrôle ce même périmètre et répond de la même façon pour une pièce absente ou inaccessible. La réponse structurée contient l'identifiant, la référence, l'unité, le statut, l'état de validation et, pour la lecture, les résultats des contrôles. Les fichiers d'origine, le texte OCR, les valeurs bancaires et les liens ERP sont hors de cette projection.

Un compteur SQLite applique une limite atomique par couple sujet–client pendant 60 secondes à partir de la première lecture. Les processus qui servent le même pack partagent ce compteur via son répertoire `.intendant`. Chaque appel métier authentifié journalise le sujet, le client, l'outil, le résultat et l'unité pour une lecture autorisée. Les termes recherchés, les contenus des pièces et les jetons ne figurent pas dans le journal.

Les demandes de brouillon et l'approbation web relèvent de la deuxième tranche de S20.
