# ADR-0030 — Recherche pgvector sur les révisions autorisées

**Statut** — Accepté pour S30

Les passages conservent leurs positions dans le texte source. Un modèle MiniLM multilingue Sentence Transformers, chargé sur CPU depuis un dossier ONNX local, produit les embeddings. Le modèle est livré en option et ses poids sont obtenus séparément. La recherche et l’indexation fonctionnent hors réseau pour l’encodage.

Le catalogue S29 reste la référence d’admission et porte un identifiant persistant propre à son instance. Chaque passage en base porte cet identifiant et l’empreinte de sa révision. Avant chaque recherche, le service relit le dossier et l’export SCIM. Un document est éligible lorsque sa révision correspond encore à celle admise, que sa permission courante est conforme et que le lecteur est autorisé à la fois dans l’instantané admis et dans la source courante. Une révocation s’applique à la recherche suivante après mise à jour des fichiers de référence. Un nouveau droit nécessite une synchronisation S29. Un changement de contenu nécessite également une réindexation.

La requête PostgreSQL joint d’abord la liste des révisions éligibles et filtre le catalogue et le modèle dans un résultat matérialisé. La distance cosinus et la limite s’appliquent à ce seul résultat. La recherche est exacte. L’application continue à relire l’instantané borné du dossier, un coût acceptable pour le corpus local. Une prise en charge d’un flux de changements dédié pourra éviter cette relecture pour un volume plus important. [Documentation pgvector](https://github.com/pgvector/pgvector#filtering)

L’index est remplacé dans une transaction PostgreSQL. La CLI est un outil d’opérateur local qui permet de simuler un identifiant SCIM. Une future API devra dériver le lecteur de l’identité authentifiée côté serveur.
