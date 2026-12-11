# Système de design Intendant

L’accueil et l’espace de travail partagent une palette noir et blanc, des angles courts et des composants Angular Material. Les couleurs, hauteurs et rayons se règlent dans `src/design/_theme.scss`. Les motifs communs se trouvent dans `src/styles.scss`. Le thème s’applique aussi aux menus ouverts par-dessus la page.

Dans l’espace de travail, la page **Design System** permet de manipuler les variantes de boutons, de vérifier les états de saisie, de trier et filtrer le tableau, et de changer le type des badges et alertes. Les interactions de cette galerie restent locales à la page.

## Référence visuelle

La [présentation publique de Morphic Workspace](https://morphic.io/fr/products/workspace) montre des actions compactes, une hiérarchie noire et gris clair, des contours légers et des états intégrés à des tableaux denses. Intendant applique ces principes à son thème partagé. Les boutons et champs font 32 px sur ordinateur, les panneaux sont plats et les états restent lisibles par leur libellé.

## Surfaces et états

| Élément                              | Convention                                                                                             |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------ |
| `--paper`, `--canvas`, `--wash`      | Surface principale, fond de l’espace de travail, survol ou sélection.                                  |
| `--ink`, `--muted`                   | Texte principal et texte secondaire.                                                                   |
| `--line`, `--line-strong`            | Séparation de surfaces et contour de contrôle.                                                         |
| `--radius-control`, `--radius-panel` | Rayon des contrôles et des panneaux.                                                                   |
| `--control-height`                   | Hauteur de 32 px pour les boutons et les champs. Sur écran tactile, elle passe à 44 px.                |
| `ui-panel`, `ui-status`              | Panneau de contenu et état textuel compact. Ajouter `ui-status-muted` pour une information secondaire. |

Le contour de focus clavier mesure 2 px sur les boutons et les onglets. Sur les onglets, le trait se place à l’intérieur pour rester visible dans la barre défilante. Chaque état de contrôle, de chargement ou d’erreur est accompagné d’un texte ou d’un libellé accessible.

Les titres de page utilisent 22 px sur ordinateur et 20 px en vue étroite. Les titres de section utilisent 14 px. Les titres et les boutons utilisent la graisse normale (400). La taille et la position distinguent les titres, tandis que le fond met en évidence l’action principale. Dans la galerie, le texte courant, les contrôles, les cellules de tableau et les messages d’alerte utilisent 13 px. Les libellés de champ, les en-têtes de colonne, les badges et les libellés d’alerte utilisent 12 px en graisse normale.

Le texte sous le titre utilise 15 px à l’accueil et 13 px dans les en-têtes de l’espace de travail.

## Boutons

Utiliser `mat-flat-button` pour l’action principale sur fond noir, `matButton="tonal"` pour une action secondaire sur fond gris clair et `mat-button` pour une action discrète. Un lien de navigation reste un lien.

Les variantes à fond ou à contour utilisent 18 px d’espace de chaque côté du libellé. Le bouton texte utilise 14 px.

```html
<button mat-flat-button type="button">Se connecter</button>
<button matButton="tonal" type="button">Se déconnecter</button>
```

## Champs et sélecteurs

Utiliser un contour `outline` continu et un libellé visible au-dessus avec `ui-field-label`. Le contour mesure 1 px au repos et 2 px au focus. Lier le libellé à un champ natif avec `for` et `id`, ou à un `mat-select` avec `aria-labelledby`. Le contenu du champ ou du sélecteur dispose de 20 px de retrait de chaque côté. Les contraintes et erreurs de saisie se présentent sous le champ.

```html
<div class="ui-field">
  <label for="recherche" class="ui-field-label">Rechercher un paramètre</label>
  <mat-form-field appearance="outline" subscriptSizing="dynamic">
    <input id="recherche" matInput type="search" />
  </mat-form-field>
</div>
```

## Navigation et tableaux

`app-workspace` contient la navigation commune et le point de sortie des routes authentifiées. Sur ordinateur, l’icône de panneau latéral bascule entre la barre complète et les icônes seules. La largeur de la barre et le retrait du contenu évoluent ensemble en 190 ms, selon la préférence de mouvement réduit. Le choix reste mémorisé dans le navigateur. Sur petit écran, la navigation s’ouvre depuis le bouton Menu. Ajouter chaque écran disponible au menu avec un lien Angular et `ariaCurrentWhenActive="page"`.

Les tableaux de données utilisent `mat-table`. Un panneau peut présenter le titre et le nombre de résultats au-dessus du tableau. Sur écran étroit, le défilement horizontal se limite à la région du tableau, accessible au clavier.

Dans le tableau de la galerie et les tableaux de Configuration, les valeurs et noms des paramètres utilisent la couleur principale. Les en-têtes utilisent un gris intermédiaire. La pagination, les compteurs de résultats et les origines utilisent un gris plus clair.

## Badges et alertes

Utiliser `ui-status` pour un état lisible. `ui-status-muted` convient aux états secondaires et `ui-status-strong` rend un état prioritaire plus visible. Le texte doit suffire pour comprendre l’état. Le badge laisse 11 px d’espace de chaque côté du libellé.

`app-ui-alert` affiche un message d’information, de succès, d’avertissement ou d’erreur. Les variantes sont identifiées par leur libellé en gris clair et distinguées en noir et blanc. Le message utilise la couleur principale. Utiliser `dismissible` pour une alerte que l’utilisateur peut fermer.

## États d’écran

Utiliser `app-ui-view-state` dans la zone des résultats. L’état `loading` affiche la progression et le texte de chargement. L’état `empty` décrit l’absence de données et `no-results` indique qu’aucune donnée ne correspond aux filtres. En cas d’erreur, préciser l’action possible avec `actionLabel` et `(action)` lorsqu’un nouvel essai peut aboutir. Utiliser `embedded` dans un panneau ou un tableau existant. Les erreurs locales d’un formulaire utilisent `app-ui-alert` près des champs concernés.

L’onglet « Tableaux » permet de simuler le chargement, l’absence de données et l’erreur. Une recherche sans correspondance affiche l’état de filtrage vide.

## Motifs métier

Les sous-onglets « Rapprochement », « Rapport », « Revue » et « Justificatifs » de la galerie présentent chacun un exemple interactif avec des données fictives. Chaque composant reçoit ses données de l’écran qui l’utilise. Les variantes `ui-status-success`, `ui-status-warning` et `ui-status-error` signalent une réussite, une attente ou une anomalie. Le libellé reste visible dans chaque badge.

| Composant                  | Usage                                                                                                                                                                     |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `app-ui-reconciliation`    | Comparer les montants d’une facture et d’une transaction, puis filtrer les écarts et les transactions manquantes. Les montants sont exprimés en centimes d’euro.          |
| `app-ui-report-preview`    | Afficher les sources à valider et les chiffres d’un rapport. Le composant émet `sourceChanged` quand une source est cochée ou décochée.                                   |
| `app-ui-review-summary`    | Présenter une répartition et préparer une revue. La légende affiche les parts calculées à partir des poids. Le composant émet `taskChanged` pour la liste de préparation. |
| `app-ui-evidence-progress` | Suivre les pièces reçues, manquantes, demandées ou vérifiées. Le composant émet `verificationChanged` pour les pièces déjà disponibles.                                   |

## Visuels animés

L’onglet « Visuels animés » présente une courbe de prévision, une frise d’étapes interactive, une carte de justificatifs et des cartes de fiabilité. Les exemples « Autorisation d’agent » et « Charge de revue » réutilisent la frise et la courbe. Chaque état possède un libellé et les données de la courbe restent lisibles dans sa légende. Les animations accompagnent l’affichage et la sélection. La directive `appReplayOnHover` les relance à chaque nouveau survol du graphique ou de la carte. Elles respectent la préférence de réduction des animations.

Dans une carte fournisseur, le pourcentage et son libellé sont centrés en deux lignes dans un anneau d’environ 84 px de diamètre apparent. Le pourcentage utilise 18 px et le libellé 12 px. Le trait fin laisse une marge autour de la valeur, y compris à trois chiffres.

Les cartes animées et les motifs métier partagent trois niveaux de contraste. Les titres, noms et valeurs clés utilisent la couleur principale. Les résumés, libellés de montants, détails d’étape et justifications utilisent le gris secondaire. Les catégories, périodes, échéances et références de pièces utilisent le gris plus clair.

L’écran « Pièces reçues » utilise `app-ui-evidence-card` sans décision et affiche l’état de traitement avec `showState`. Les pièces et leurs états viennent de l’API, dans le périmètre des unités accessibles au compte connecté.

## Construction d’un écran

La galerie répartit les exemples dans les onglets Boutons, Champs et sélecteurs, Tableaux, Badges, Alertes, Motifs métier et Gabarit d’écran. L’onglet Gabarit d’écran permet de comparer les vues Large et Étroit sur le même exemple. L’aperçu prend la hauteur disponible sous ses contrôles.

Dans le parcours liste–fiche, ouvrir une pièce place le focus sur le titre de la fiche. Le retour se trouve au-dessus du titre. Il ramène le focus à la pièce dans la liste, ou au titre de la liste si la pièce est filtrée. Le statut accompagne le titre et les actions passent de la droite de l’en-tête à une ligne sous le contexte en vue étroite. Le mode d’affichage conserve la pièce sélectionnée, les filtres et les modifications de la démonstration.

| Zone               | Position et adaptation                                                                                                                                                                                                                                                                                                                                                                                   |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Navigation globale | Barre latérale de 15 rem, réductible à 3,5 rem en mode icônes. La navigation reste hors du défilement du contenu. À 760 px et en dessous, le bouton Menu ouvre le tiroir.                                                                                                                                                                                                                                |
| En-tête            | Titre et contexte en haut à gauche. Le gabarit applique un retrait supérieur commun de 12 à 16 px avec `--workspace-content-top`. Avec `ui-page-heading-with-actions`, les actions se placent à droite et passent sous le titre si la largeur disponible l’exige. L’en-tête défile avec le contenu. Dans Configuration, le choix de l’unité reste dans l’en-tête et la recherche précède les paramètres. |
| Onglets            | Utiliser `mat-tab-group` avec `ui-tabs`, sous l’en-tête et aligné à gauche. Placer les filtres propres à une vue dans `ui-view-filters`, avant les résultats. Utiliser des liens de navigation si les vues correspondent à des routes distinctes.                                                                                                                                                        |
| Panneaux           | La zone principale prend toute la largeur disponible après la navigation. Les marges latérales vont de 12 à 24 px. Grouper les panneaux si la largeur le permet et les empiler sur une colonne en vue étroite.                                                                                                                                                                                           |

## Cases à cocher et boutons radio

Utiliser `mat-checkbox` pour activer une option indépendante et `mat-radio-group` pour choisir une seule option. La galerie montre leurs états dans « Champs et sélecteurs ». Le pictogramme mesure 16 px, avec un contour de 1 px et un repère de focus clavier de 2 px. `ui-choice-group` dispose les options côte à côte et les laisse revenir à la ligne.

Les cadres utilisent `ui-panel` et leurs séparateurs utilisent `--border-subtle`. Ces styles sont communs aux motifs métier et au gabarit d’écran.

## Recherche et sélections multiples

Utiliser `app-ui-search-field` avec un libellé et un identifiant par champ. La valeur se lie avec `[(value)]`. L’action d’effacement vide la recherche et rend le focus au champ. Les recherches de Configuration, du tableau de démo et du gabarit utilisent ce composant.

Utiliser `mat-select` pour une sélection simple et sa variante `multiple` pour plusieurs choix. Les listes partagent un panneau à bordure fine, des options compactes et un repère de sélection. `ui-option-detail` affiche un contexte secondaire, par exemple le chemin parent d’une unité. Pour plusieurs valeurs, `ui-select-summary` affiche la première sélection et le nombre de choix supplémentaires.

Dans Configuration, les libellés de recherche et du sélecteur d’unité, ainsi que le chemin parent dans les options, utilisent le gris plus clair. La saisie et le nom de l’unité gardent la couleur principale.

L’onglet « Champs et sélecteurs » applique la même hiérarchie. Les libellés, les exemples de saisie et le compteur du multisélecteur utilisent le gris plus clair. Les indications de validation utilisent le gris intermédiaire.

## Composants complémentaires

« Champs et sélecteurs » montre aussi l’autocomplétion, la date, la saisie numérique, le choix d’un fichier, la saisie multiligne et les interrupteurs. La pagination du tableau de démo permet de changer de page et de taille de page. Les libellés de pagination en français sont fournis par `frenchPaginatorIntl`.

L’onglet « Interactions » regroupe le menu d’actions, l’infobulle, la notification, les sections repliables et les barres de progression. Les exemples utilisent des données fictives.

## Modales

L’onglet « Modales » présente quatre exemples interactifs. Utiliser `app-ui-modal` pour le titre, le contenu et le pied d’actions. Ouvrir la fenêtre avec `UI_MODAL_OPTIONS` pour partager la largeur et le retrait sur petits écrans.

La surface reprend le rayon des panneaux, avec un contour discret et un voile léger. Un espace sépare le contenu du pied d’actions. Le contour des champs mesure 1 px au repos et 2 px au focus.

| Usage | Actions |
| --- | --- |
| Information | Une action « Fermer ». |
| Confirmation | « Annuler » puis un verbe qui nomme l’action. |
| Formulaire | « Annuler » puis « Enregistrer ». Placer le focus sur le premier champ et activer l’enregistrement lorsque la saisie est valide. |
| Action destructive | « Annuler » puis un verbe explicite sur un fond rouge pâle. Décrire la conséquence et donner le focus initial à « Annuler ». |

## Animations

Les transitions courtes signalent un changement de vue ou l’apparition d’une action. Utiliser les classes CSS `ui-enter` et `ui-fade-in` sur les éléments insérés par Angular. Les apparitions simples durent 160 ms. Les menus, les sélecteurs et les sections repliables s’ouvrent et se referment en 190 ms. Les listes de suggestions apparaissent en 190 ms. Ces animations respectent la préférence de mouvement réduit. Les états restent lisibles au repos.

[Animations d’entrée et de sortie Angular](https://angular.dev/guide/animations)
