# ADR-0031 — Répondre par extrait autorisé

**Statut** Accepté pour la démonstration C1.

La recherche S30 vérifie les droits et la révision avant de retourner les passages. Le service de réponse travaille sur ces seuls résultats. Il écarte les notes locales, les documents expirés et les passages au-delà du seuil de distance initial de 0,46. Dans cet ensemble, la source de l’unité du lecteur passe en premier, puis la distance départage les sources.

Une réponse dans la langue de sa source reprend l’extrait avec ses positions. L’extrait omet les lignes de consigne identifiées. Une réponse dans une autre langue conserve l’extrait original comme citation. La passerelle reçoit cet extrait comme donnée non fiable et applique la politique des tâches sensibles de l’unité. L’assistant émet un refus si le corpus est insuffisant ou si la traduction est indisponible.

L’API obtient l’identité du jeton OIDC et résout l’unité dans SCIM. Les retours écrits sont rattachés au compte qui a reçu la réponse dans le stockage privé du pack. Le corpus C1 et l’échantillon public vérifient des aspects complémentaires. La porte rejoue le classement enregistré pour tester la fidélité, les refus et l’isolation. L’échantillon public vérifie l’alignement FR/DE du modèle d’embedding.
