# 07 — Module Évaluations et observabilité

## 1. Problème et valeur
Les organisations bloquent la mise en production de l'IA faute de preuve qu'elle fonctionne et qu'elle ne régresse pas. Changer de prompt ou de modèle sans mesure est un pari.

**Valeur :** une décision de mise en production fondée sur des chiffres, des régressions détectées avant les utilisateurs, et des coûts maîtrisés. C'est le module qui transforme un prototype en outil d'entreprise.

## 2. Utilisateurs

| Persona | Besoin |
|---|---|
| Ingénieur (toi, l'équipe IT du client) | Savoir si un changement améliore ou dégrade |
| Responsable métier | Voir la qualité et le ROI dans le temps |
| Sécurité / conformité | Preuves de tests de sécurité et d'audit |
| Direction financière | Coûts par module, par équipe |

## 3. Périmètre fonctionnel

### MVP
- Jeux de référence versionnés par module et par pack (JSONL : entrée, sortie attendue, métadonnées).
- Évaluateurs :
  - **déterministes** : égalité de champs, tolérance numérique, résultat SQL identique, présence de citations ;
  - **LLM juge** avec grille explicite (fidélité aux sources, complétude, ton), calibré sur un échantillon noté par un humain ;
  - **sécurité** : suites d'injection, de fuite et d'isolation.
- Exécution en CLI et en CI : `cli eval run --pack acme --module extraction`.
- **Porte de mise en production** : échec si un score passe sous le seuil du pack ou régresse au-delà d'une tolérance.
- Rapport comparatif entre deux versions (prompt, modèle, paramètres) : qualité, coût, latence.

### V1
- Tableau de bord en production : volumes, taux d'automatisation, corrections humaines, coût, latence p50/p95, erreurs.
- Boucle de retour : chaque correction humaine devient un cas candidat pour le jeu de référence (après revue).
- Alertes : chute de qualité, hausse de coût, hausse des escalades.

### V2
- Évaluation en ligne par échantillonnage sur le trafic réel.
- Tests A/B de prompts ou de modèles.

## 4. Points d'adaptation (pack client)
- Jeux de référence, seuils, tolérances, grilles du LLM juge, alertes et destinataires.

## 5. Sécurité spécifique
- Les jeux de référence contiennent souvent des données réelles : anonymisation obligatoire avant intégration, accès restreint.

## 6. Indicateurs
| Indicateur | Cible |
|---|---|
| Couverture : modules avec jeu de référence | 100 % |
| Accord LLM juge / humain | ≥ 85 % sur l'échantillon de calibration |
| Durée d'une évaluation complète en CI | < 15 min |

## 7. Compétences FDE développées
Méthodologie d'évaluation, statistiques simples (intervalles, taille d'échantillon), observabilité, argumentation chiffrée face à un comité de mise en production.

## 8. Lien avec `workflow-agent`
Appliquer ce module à `workflow-agent` en premier client interne : il valide le module et renforce le projet existant.
