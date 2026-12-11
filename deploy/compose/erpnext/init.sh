#!/bin/sh
# Initialisation d'ERPNext pour Exemple Deutschland GmbH, rejouable : configuration du banc,
# site, assistant de configuration (société, exercice), puis setup.py (champs de référence,
# centres de coût des UO, comptes techniques et leurs clés d'API).
set -eu
. /run/demo/erpnext.env
SITE=exemple-deutschland
cd /home/frappe/frappe-bench
ls -1 apps > sites/apps.txt
bench set-config -g db_host erpnext-db
bench set-config -gp db_port 3306
bench set-config -g redis_cache redis://erpnext-redis:6379/0
bench set-config -g redis_queue redis://erpnext-redis:6379/1
bench set-config -g redis_socketio redis://erpnext-redis:6379/1
bench set-config -gp socketio_port 9000
if [ ! -f "sites/$SITE/site_config.json" ]; then
  bench new-site "$SITE" --mariadb-user-host-login-scope='%' --db-root-username root \
    --db-root-password "$DB_ROOT_PASSWORD" --admin-password "$ADMIN_PASSWORD" \
    --install-app erpnext --set-default
fi
cd sites
/home/frappe/frappe-bench/env/bin/python /init/setup.py "$SITE"
