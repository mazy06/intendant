"""Un compte « lecture et brouillons » ne crée et ne modifie que des brouillons de facture ou
d'avoir fournisseur, et ne valide, n'annule ni ne remet en brouillon aucune pièce (fiche
produit A : brouillon de facture dans l'ERP, jamais une facture validée).

Deux barrières : les règles d'enregistrement (security/intendant_security.xml) limitent l'écriture
aux brouillons fournisseur existants ; ces surcharges refusent ce que les règles ne voient pas,
c'est-à-dire la valeur écrite (`state`, `move_type`, validation automatique `auto_post`) et les
actions de changement d'état. Un humain valide ensuite ces brouillons avec son propre compte."""

from odoo import _, api, fields, models
from odoo.exceptions import AccessError

DRAFTS_ONLY = "intendant_brouillons.group_drafts_only"
SUPPLIER_TYPES = ("in_invoice", "in_refund")


def _restricted(env):
    return not env.su and env.user.has_group(DRAFTS_ONLY)


def _check_values(values):
    if values.get("state", "draft") != "draft":
        raise AccessError(_("Ce compte ne crée que des brouillons : changement d'état interdit."))
    if values.get("move_type", SUPPLIER_TYPES[0]) not in SUPPLIER_TYPES:
        raise AccessError(_("Ce compte ne crée que des factures et avoirs fournisseur."))
    # Validation différée : la tâche planifiée d'Odoo validerait la pièce en superutilisateur.
    if values.get("auto_post", "no") not in ("no", False) or values.get("auto_post_until"):
        raise AccessError(_("Ce compte ne programme aucune validation automatique."))


def _check_records(moves):
    """Contrôle des pièces telles qu'enregistrées, valeurs par défaut et contexte compris
    (`default_auto_post`…) : ce que la vérification des valeurs reçues ne voit pas. Une
    exception annule toute la transaction."""
    for move in moves:
        _check_values(
            {
                "state": move.state,
                "move_type": move.move_type,
                "auto_post": move.auto_post,
                "auto_post_until": move.auto_post_until,
            }
        )


class AccountMove(models.Model):
    _inherit = "account.move"

    x_intendant_draft_key = fields.Char(copy=False, readonly=True)
    _intendant_draft_key_unique = models.Constraint(
        "UNIQUE(x_intendant_draft_key)", "Cette pièce Intendant a déjà été importée."
    )

    @api.model_create_multi
    def create(self, vals_list):
        if _restricted(self.env):
            for values in vals_list:
                if "move_type" not in values and "default_move_type" not in self.env.context:
                    raise AccessError(_("Ce compte doit préciser le type de pièce (fournisseur)."))
                _check_values(
                    {"move_type": self.env.context.get("default_move_type")} | values
                )
        moves = super().create(vals_list)
        if _restricted(self.env):
            _check_records(moves)
        return moves

    def write(self, vals):
        if not _restricted(self.env):
            return super().write(vals)
        if "x_intendant_draft_key" in vals:
            raise AccessError(_("La référence d'import Intendant est immuable."))
        _check_values(vals)
        result = super().write(vals)
        _check_records(self)
        return result

    def _post(self, soft=True):
        if _restricted(self.env):
            raise AccessError(_("Ce compte ne crée que des brouillons : validation interdite."))
        return super()._post(soft=soft)

    def button_draft(self):
        if _restricted(self.env):
            raise AccessError(_("Ce compte ne remet aucune pièce en brouillon."))
        return super().button_draft()

    def button_cancel(self):
        if _restricted(self.env):
            raise AccessError(_("Ce compte n'annule aucune pièce."))
        return super().button_cancel()
