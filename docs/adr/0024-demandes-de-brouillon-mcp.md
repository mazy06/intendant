# ADR-0024 — Demandes de brouillon MCP

**Acceptée le 2026-12-12.** [Story S20](../stories/1c-produit-a.md#s20-serveur-mcp-du-produit-a-avec-les-droits-de-lutilisateur)

Le client MCP reçoit une permission de brouillon distincte de la lecture. Le serveur vérifie le scope `documents:draft`, la liste des clients habilités, le quota dédié, l'unité visible par l'utilisateur et le rôle de demande défini dans le pack. L'outil accepte l'identifiant d'une facture déjà validée. Les champs et la destination proviennent du traitement S19 et de la configuration effective.

Les unités configurées en mode `direct` ou `validation` attendent une autorisation avant l'envoi S19. Le mode `direct` l'accorde lors de la demande d'un compte habilité. Le mode `validation` attend la décision d'un compte web dont le rôle permet de valider la facture à son montant selon le pack. L'action se trouve dans **Pièces reçues**. Les unités sans politique d'envoi MCP conservent le parcours S19 habituel.

Une politique de mode ou de rôle déclarée par une unité s’applique à ses descendantes. Une unité peut exiger une approbation lorsque la demande directe était autorisée. Le validateur refuse les autres changements du mode hérité et tout remplacement du rôle hérité. Une unité peut déclarer ces paramètres si sa lignée ne les fixe pas encore. [ADR-0003](0003-politique-de-fusion-declarative.md)

La demande et son verdict sont persistés dans une table SQLite unique par unité, identité de pièce et version. L'API et le worker partagent le répertoire `.intendant` du pack. La décision conditionnelle ne modifie qu'une demande encore en attente. Le traitement vérifie l'autorisation sur la version courante au moment d'envoyer. La reprise utilise le verrou du workflow, les connecteurs et l'identifiant stable S19. Un refus ne débloque aucune écriture. Un brouillon créé avant une réponse perdue est retrouvé à la reprise par son identifiant S19.

Les statuts et décisions sont audités avec le sujet, l'outil, le client et l'unité lors d'une opération autorisée. Les contenus de facture et les jetons restent hors du journal des appels MCP.
