# Pack de démonstration — Exemple PME

Profil `petite-pme` du générateur (story S9) : une seule entité française, sans BU, pour vérifier que la plateforme reste simple pour une petite structure.

```bash
uv run intendant demo generate --profile petite-pme --seed 42 --out demo-pme
uv run intendant directory import packs/exemple-pme --scim demo-pme/annuaire
uv run intendant pack resolve packs/exemple-pme --ou exemple-pme
```
