# Pack de démonstration — Exemple PME

Profil `petite-pme` du générateur (story S9) : une seule entité française, sans BU, pour vérifier que la plateforme reste simple pour une petite structure.

```bash
uv run morphic demo generate --profile petite-pme --seed 42 --out demo-pme
uv run morphic directory import packs/exemple-pme --scim demo-pme/annuaire
uv run morphic pack resolve packs/exemple-pme --ou exemple-pme
```
