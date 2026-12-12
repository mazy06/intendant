# ADR-0029 — Catalogue local de connaissances contrôlé

**Statut** — Accepté pour S29

Le dossier local est décrit par un manifeste explicite. Chaque entrée identifie une pièce, son unité de rattachement et ses groupes lecteurs. Les groupes sont résolus sur un export SCIM contrôlé avec les correspondances du pack. Les pièces de BU acceptent seulement les groupes mappés à leur unité ou à une descendante. Un groupe global sur une pièce de BU, un groupe inconnu, une ACL vide ou l’appartenance imbriquée entraînent un refus d’admission. L’audit évalue le périmètre déclaré dans le manifeste. La qualification métier d’un document comme document du groupe appartient au propriétaire du dossier.

Le catalogue SQLite stocke le texte et les métadonnées séparément des ACL et des identifiants SCIM actifs. Le changement de droits est ainsi distinct d’un changement de contenu. La synchronisation relit l’instantané source et applique uniquement les différences. La lecture source, la décision d’admission et la mise à jour s’effectuent sous un verrou SQLite. Une transaction publie le lot. Un export ou dossier illisible suspend l’admission et retire l’état précédent. En mode strict, une anomalie suspend tout le dossier. En mode conformes, chaque pièce signalée est retirée individuellement.

Le journal d’audit contient la décision d’admission et des compteurs. Le catalogue est interne au pack et sera utilisé pour la phase d’indexation. La phase de recherche devra appliquer ses ACL avant d’accéder aux passages.
