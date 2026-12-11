# Exécuté par `odoo shell` (variable `env`) : comptes techniques, plan analytique, clés d'API.
# Rejouable : rien n'est recréé ; une clé d'API n'est émise que si son fichier n'existe pas.
import os
from pathlib import Path

SECRETS = Path(os.environ["ODOO_SECRETS"])
URL = "http://localhost:8069"
DATABASE = env.cr.dbname  # noqa: F821 - fourni par odoo shell

admin = env.ref("base.user_admin")  # noqa: F821
admin.password = os.environ["ODOO_ADMIN_PASSWORD"]

plan = env["account.analytic.plan"].search([("name", "=", "Unités organisationnelles")])  # noqa: F821
if not plan:
    plan = env["account.analytic.plan"].create({"name": "Unités organisationnelles"})  # noqa: F821
# Comptabilité analytique visible des utilisateurs internes (BU portée par les commandes).
env.ref("base.group_user").implied_ids |= env.ref("analytic.group_analytic_accounting")  # noqa: F821

ACCOUNTS = {
    "intendant-injection": [
        "base.group_user",
        "base.group_partner_manager",
        "product.group_product_manager",
        "purchase.group_purchase_manager",
        "stock.group_stock_manager",
        "analytic.group_analytic_accounting",
    ],
    "intendant-produit-a": ["base.group_user", "intendant_brouillons.group_drafts_only"],
}
FILES = {"intendant-injection": "odoo-injection.env", "intendant-produit-a": "odoo-produit-a.env"}

for login, groups in ACCOUNTS.items():
    users = env["res.users"].with_context(active_test=False)  # noqa: F821
    user = users.search([("login", "=", login)])
    group_ids = [env.ref(xml_id).id for xml_id in groups]  # noqa: F821
    values = {"name": f"Compte technique {login}", "login": login, "group_ids": [(6, 0, group_ids)]}
    if user:
        user.write(values)
    else:
        user = users.create(values)
    target = SECRETS / FILES[login]
    if not target.exists():
        # Odoo 19 n'émet une clé sans expiration qu'en mode superutilisateur ; la clé reste au
        # nom du compte technique (env.user), dont elle a exactement les droits.
        key = env["res.users.apikeys"].with_user(user).sudo()._generate(  # noqa: F821
            None, "intendant", None
        )
        target.write_text(
            f"export INTENDANT_ODOO_URL={URL} INTENDANT_ODOO_DATABASE={DATABASE}\n"
            f"export INTENDANT_ODOO_API_KEY={key}\n",
            encoding="utf-8",
        )
        target.chmod(0o400)
env.cr.commit()  # noqa: F821
print("Odoo prêt : société, plan analytique, comptes techniques")
