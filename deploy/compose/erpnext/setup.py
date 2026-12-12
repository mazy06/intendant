"""Configuration rejouable du site ERPNext de démonstration (lancé par init.sh).

Rien n'est recréé : chaque étape vérifie d'abord ce qui existe. Les clés d'API des comptes
techniques viennent de erpnext.env (générées par secrets.sh)."""

import os
import sys

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.permissions import add_permission, update_permission_property

COMPANY = "Exemple Deutschland GmbH"
ABBR = "EDG"
DOMAIN = "exemple-deutschland.test"
# Clé métier d'Intendant sur les documents sans identifiant naturel (ADR-0014).
REFERENCED = ("Supplier", "Purchase Order", "Purchase Receipt", "Purchase Invoice")
DRAFTS_ROLE = "Intendant Brouillons"
READ_ONLY = (
    "Company", "Supplier", "Item", "Item Group", "UOM", "Warehouse", "Cost Center", "Account",
    "Bank Account", "Purchase Order", "Purchase Receipt", "Purchase Taxes and Charges Template",
    # Lus par ERPNext pour préparer une facture d'achat (adresse, contact, prix, échéances).
    "Address", "Contact", "Supplier Group", "Price List", "Currency", "Payment Terms Template",
)
ACCOUNTS = {
    "intendant-injection": (
        ("Purchase Manager", "Purchase Master Manager", "Purchase User", "Stock Manager", "Stock User", "Item Manager",
         "Accounts Manager", "Accounts User"),
        "INJECTION",
    ),
    "intendant-produit-a": ((DRAFTS_ROLE,), "PRODUIT_A"),
}


def setup_wizard() -> None:
    if frappe.db.get_single_value("System Settings", "setup_complete"):
        return
    from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

    setup_complete(
        {
            "language": "English",
            "country": "Germany",
            "timezone": "Europe/Berlin",
            "currency": "EUR",
            "full_name": "Administrator",
            "email": f"admin@{DOMAIN}",
            "company_name": COMPANY,
            "company_abbr": ABBR,
            "chart_of_accounts": "Standard",
            "fy_start_date": "2026-01-01",
            "fy_end_date": "2026-12-31",
            "setup_demo": 0,
        }
    )


def reference_fields() -> None:
    field = {
        "fieldname": "intendant_ref",
        "label": "Référence Intendant",
        "fieldtype": "Data",
        "unique": 1,
        "no_copy": 1,
        "insert_after": "naming_series",
    }
    create_custom_fields({doctype: [field] for doctype in REFERENCED}, update=True)


def drafts_role() -> None:
    if not frappe.db.exists("Role", DRAFTS_ROLE):
        frappe.get_doc({"doctype": "Role", "role_name": DRAFTS_ROLE, "desk_access": 1}).insert()
    for doctype in (*READ_ONLY, "Purchase Invoice"):
        add_permission(doctype, DRAFTS_ROLE, 0)
    # Brouillons de facture seulement : ni validation (submit), ni annulation, ni suppression.
    for ptype in ("write", "create"):
        update_permission_property("Purchase Invoice", DRAFTS_ROLE, 0, ptype, 1)


def technical_accounts() -> None:
    for login, (roles, prefix) in ACCOUNTS.items():
        email = f"{login}@{DOMAIN}"
        if frappe.db.exists("User", email):
            user = frappe.get_doc("User", email)
        else:
            user = frappe.get_doc(
                {"doctype": "User", "email": email, "first_name": f"Compte technique {login}",
                 "user_type": "System User", "send_welcome_email": 0}
            )
        user.set("roles", [{"role": role} for role in roles])
        user.api_key = os.environ[f"{prefix}_KEY"]
        user.api_secret = os.environ[f"{prefix}_SECRET"]
        user.save() if not user.is_new() else user.insert()


def fictitious_bank_and_suppliers() -> None:
    # Fournisseurs numérotés (SUP-…) plutôt que nommés par leur raison sociale : deux
    # fournisseurs homonymes doivent pouvoir coexister ; la clé d'Intendant est intendant_ref.
    buying = frappe.get_single("Buying Settings")
    if buying.supp_master_name != "Naming Series" or (
        frappe.defaults.get_global_default("supp_master_name") != "Naming Series"
    ):
        buying.supp_master_name = "Naming Series"
        buying.save()  # on_update reporte le choix dans les valeurs par défaut globales
    if not frappe.db.exists("Bank", "Fiktivbank"):
        frappe.get_doc({"doctype": "Bank", "bank_name": "Fiktivbank"}).insert()
    if not frappe.db.exists("Supplier Group", "Fiktive Lieferanten"):
        frappe.get_doc(
            {"doctype": "Supplier Group", "supplier_group_name": "Fiktive Lieferanten",
             "parent_supplier_group": "All Supplier Groups"}
        ).insert()


def main() -> None:
    frappe.set_user("Administrator")
    setup_wizard()
    reference_fields()
    drafts_role()
    technical_accounts()
    fictitious_bank_and_suppliers()
    frappe.db.commit()
    print("ERPNext prêt : société, champs de référence, comptes techniques")


frappe.init(site=sys.argv[1], sites_path=".")
frappe.connect()
try:
    main()
finally:
    frappe.destroy()
