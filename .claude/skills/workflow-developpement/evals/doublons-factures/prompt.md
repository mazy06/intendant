---
tags: [skill-creator]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Dans notre plateforme (produit A Documents), implémente la détection des factures en double : une facture est un doublon probable si elle a le même fournisseur, le même numéro (normalisé : casse, espaces, tirets) et le même montant qu'une facture déjà reçue dans la même unité organisationnelle. Un doublon probable doit partir en validation humaine. Il n'y a pas encore de code dans le projet.
