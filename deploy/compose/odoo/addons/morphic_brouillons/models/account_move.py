"""Un compte « lecture et brouillons » ne valide jamais une pièce comptable (fiche produit A :
brouillon de facture dans l'ERP, jamais une facture validée)."""

from odoo import _, models
from odoo.exceptions import AccessError

DRAFTS_ONLY = "morphic_brouillons.group_drafts_only"


class AccountMove(models.Model):
    _inherit = "account.move"

    def _post(self, soft=True):
        if not self.env.su and self.env.user.has_group(DRAFTS_ONLY):
            raise AccessError(_("Ce compte ne crée que des brouillons : validation interdite."))
        return super()._post(soft=soft)
