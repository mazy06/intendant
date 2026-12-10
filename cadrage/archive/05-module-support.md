# 05 — Module Support N1

## 1. Problème et valeur
Une grande part des demandes de support (clients externes ou helpdesk interne IT/RH) sont répétitives et déjà documentées. Les délais de première réponse s'allongent et les agents N2 sont sollicités pour des cas simples.

**Valeur :** réponse immédiate et sourcée aux demandes courantes, tri automatique, escalade avec un résumé exploitable.

## 2. Utilisateurs

| Persona | Besoin | Interaction |
|---|---|---|
| Demandeur (client ou salarié) | Réponse rapide et juste | Chat, email, portail |
| Agent support N1/N2 | Moins de répétitif, meilleur contexte | Relit les brouillons, reçoit les escalades résumées |
| Responsable support | Qualité, délais, volumes | Tableau de bord, thèmes émergents, lacunes de documentation |
| Rédacteur de la base de connaissances | Savoir quoi documenter | Rapport des questions sans réponse |

## 3. Périmètre fonctionnel

### MVP
- Ingestion de la base de connaissances (Markdown, Notion ou Confluence) avec synchronisation incrémentale.
- Connexion à **n'importe quel outil de ticketing** selon ce qu'il permet (webhook, polling, proxy, agent relais, email, fichiers), via le cadre d'intégration décrit dans [17-integration-ticketing.md](17-integration-ticketing.md). Le module travaille uniquement sur le modèle canonique `Ticket` et s'adapte aux capacités déclarées par l'adaptateur.
- Classification : catégorie, urgence, langue, sentiment.
- **Brouillon de réponse avec citations** déposé en note interne ; l'agent humain envoie.
- Refus explicite quand aucune source ne suffit (« je ne sais pas » plutôt qu'une invention).
- Escalade : résumé, historique, pistes, routage vers l'équipe définie dans le pack.

### V1
- Réponse automatique pour les catégories autorisées par le pack, au-dessus du seuil de confiance.
- Chat web et intégration Teams ou Slack pour le support interne.
- Actions outillées simples et bornées (consulter le statut d'une commande, réinitialiser un mot de passe via le processus existant), chacune soumise à la politique d'action.
- Rapport des lacunes de documentation.

### V2
- Multilingue complet ; suggestions d'articles à créer ; analyse des causes de contact.

### Hors périmètre
- Décisions à impact sur la personne (remboursement au-delà d'un plafond, sanction, décision RH).

## 4. Flux principal
```
Nouveau ticket → classification → recherche (filtrée par droits et par tenant)
→ [sources suffisantes] brouillon cité → [auto autorisé et confiance ≥ seuil] envoi / [sinon] validation agent
→ [sources insuffisantes ou urgence] escalade avec résumé → audit + métriques
```

## 5. Points d'adaptation (pack client)
- Sources de connaissance et leurs droits.
- Un ou plusieurs outils de ticketing par UO : adaptateur (natif, déclaratif ou pont), modes d'entrée et de sortie, mapping des statuts, priorités, catégories et champs personnalisés.
- Catégories, règles d'urgence, équipes d'escalade, horaires.
- Ton, signature, langue, mentions obligatoires (transparence IA).
- Catégories éligibles à la réponse automatique et seuils.

## 6. Sécurité spécifique
- Les tickets et emails sont du contenu non fiable (injection indirecte).
- Ne jamais révéler une information sur un autre client ou un autre ticket.
- Données personnelles masquées dans les logs ; durée de conservation des conversations configurable.
- Mention obligatoire qu'une réponse est générée par IA (AI Act, transparence).

## 7. Indicateurs et ROI
| Indicateur | Cible MVP |
|---|---|
| Taux de brouillons envoyés sans modification majeure | ≥ 50 % |
| Fidélité aux sources (réponses entièrement appuyées sur les citations) | ≥ 95 % |
| Temps de première réponse | −50 % |
| Escalades jugées pertinentes par le N2 | ≥ 90 % |

## 8. Critères d'acceptation MVP
- Base de connaissances d'au moins 150 articles dont certains contradictoires ou obsolètes.
- Jeu de référence d'au moins 100 tickets, y compris hors sujet, agressifs et piégés.
- Trois outils de ticketing branchés par trois modes d'intégration différents (critères détaillés dans [17-integration-ticketing.md](17-integration-ticketing.md)).

## 9. Compétences FDE développées
RAG en production (fraîcheur, droits, contradictions), conception de l'escalade, mesure de la qualité perçue, conduite du changement auprès d'équipes support.
