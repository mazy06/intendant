# 06 — Module Réponse aux appels d'offres

## 1. Problème et valeur
Répondre à un appel d'offres ou à un questionnaire de sécurité mobilise des profils seniors (avant-vente, juristes, experts techniques) pendant des jours. Beaucoup de réponses existent déjà dans des dossiers précédents, mais sont difficiles à retrouver.

**Valeur :** produire en quelques heures un premier jet complet, sourcé et au format attendu, et identifier tout de suite les exigences non couvertes pour décider d'y aller ou non.

## 2. Utilisateurs

| Persona | Besoin | Interaction |
|---|---|---|
| Responsable avant-vente | Décider vite, répondre vite | Lance l'analyse, arbitre, assemble |
| Expert métier ou technique | Ne répondre qu'au nouveau | Reçoit uniquement les questions qui lui sont assignées |
| Juriste | Repérer les clauses à risque | Consulte l'analyse des clauses |
| Direction commerciale | Taux de succès, charge | Tableau de bord |

## 3. Périmètre fonctionnel

### MVP
- Import du dossier de consultation (règlement, cahier des charges, questionnaire en Word, Excel ou PDF).
- **Découpage en exigences** : identifiant, texte, type (obligatoire, souhaité, information), critère de notation si présent.
- Recherche dans la bibliothèque de réponses passées et dans la documentation produit.
- Brouillon de réponse par exigence **avec citations** et niveau de couverture (couvert, partiel, non couvert).
- Matrice de conformité exportée en Excel ; réponse exportée dans le **gabarit du client** (Word ou Excel).
- Assignation des exigences non couvertes à des experts.

### V1
- Aide à la décision go / no-go : score de couverture, exigences éliminatoires, effort estimé.
- Analyse des clauses à risque (pénalités, responsabilité, propriété intellectuelle) pour revue juridique.
- Enrichissement de la bibliothèque à partir des réponses finales validées.
- Questionnaires de sécurité (formats standards) pré-remplis.

### V2
- Veille sur les plateformes de marchés publics avec filtre de pertinence.
- Analyse gagnés / perdus.

### Hors périmètre
- Dépôt automatique d'une offre. Engagement contractuel sans validation humaine.

## 4. Flux principal
```
Dossier → découpage en exigences → pour chaque exigence : recherche → brouillon cité + couverture
→ assignation des lacunes → revue humaine → assemblage dans le gabarit → export → enrichissement de la bibliothèque
```

## 5. Points d'adaptation (pack client)
- Bibliothèque de réponses, documentation, certifications et références clients (avec dates de validité).
- Gabarits de sortie, charte de rédaction, ton.
- Règles d'assignation par thème vers les experts.
- Faits interdits ou à confirmer (prix, délais, engagements de niveau de service).

## 6. Sécurité spécifique
- Pas d'affirmation sans source : toute certification, chiffre ou référence citée doit exister dans la bibliothèque et être en cours de validité.
- Réponses passées confidentielles (prix d'autres clients) : filtrage par niveau de confidentialité.
- Dossiers de consultation : contenu non fiable.

## 7. Indicateurs et ROI
| Indicateur | Cible MVP |
|---|---|
| Exigences correctement extraites | ≥ 95 % |
| Brouillons acceptés avec modifications mineures | ≥ 60 % |
| Affirmations non sourcées | 0 |
| Temps de production d'un premier jet | −60 % |

## 8. Critères d'acceptation MVP
- 3 dossiers de consultation réalistes (public et privé, formats différents).
- Bibliothèque d'au moins 300 réponses passées, avec doublons et versions obsolètes.
- Export fidèle à 2 gabarits différents.

## 9. Compétences FDE développées
Documents longs et structurés, traçabilité, génération de livrables bureautiques, compréhension d'un processus commercial et de ses enjeux de chiffre d'affaires.
