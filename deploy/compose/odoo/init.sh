#!/bin/sh
# Initialisation d'Odoo pour Exemple France SAS, rejouable : base, modules, société, plan
# analytique des UO, comptes techniques et leurs clés d'API (écrites dans le volume des
# secrets). Lancé en root pour écrire ces clés ; Odoo n'y sert que des commandes ponctuelles.
set -eu
. /run/demo/odoo.env
DB=exemple-france
set -- --db_host=odoo-db --db_user=odoo --db_password="$PASSWORD" \
  --addons-path=/usr/lib/python3/dist-packages/odoo/addons,/mnt/extra-addons \
  --data-dir=/var/lib/odoo -d "$DB" --no-http
MODULES=purchase,stock,account,analytic,l10n_fr_account,intendant_brouillons

if [ ! -f /var/lib/odoo/.intendant-base ]; then
  odoo server "$@" -i base --load-language=fr_FR --stop-after-init
  # Pays et devise avant le module de comptabilité : il charge le plan comptable français.
  odoo shell "$@" <<'PYTHON'
company = env.ref("base.main_company")
company.write({"name": "Exemple France SAS", "country_id": env.ref("base.fr").id,
               "currency_id": env.ref("base.EUR").id})
env.ref("base.EUR").active = True
env.cr.commit()
PYTHON
  touch /var/lib/odoo/.intendant-base
fi
# -u : le module d'Intendant est mis à jour à chaque initialisation (règles, droits).
odoo server "$@" -i "$MODULES" -u intendant_brouillons --stop-after-init
ODOO_SECRETS=/secrets odoo shell "$@" < /init/setup.py
chown -R odoo:odoo /var/lib/odoo
