#!/bin/sh
# Secrets de la démonstration, générés au premier lancement de `docker compose up`.
# Un fichier par service, lisible par ce seul service (propriétaire = son UID, droits 0400).
# Rien n'est écrit dans le dépôt ; `docker compose down -v` les efface avec les données.
set -eu
umask 077
cd /secrets
hex() { head -c "$1" /dev/urandom | od -An -tx1 | tr -d ' \n'; }

# ERP du profil `erp` (S12) : générés aussi dans un volume créé avant leur arrivée.
# Les clés d'API d'Odoo sont créées par Odoo lui-même (odoo-init) dans ce même volume.
if [ ! -f erpnext.env ]; then
  odoo_db=$(hex 16); odoo_admin=$(hex 12); erpnext_db=$(hex 16); erpnext_admin=$(hex 12)
  echo "export POSTGRES_PASSWORD=$odoo_db" > odoo-db.env
  echo "export PASSWORD=$odoo_db ODOO_ADMIN_PASSWORD=$odoo_admin" > odoo.env
  echo "export MARIADB_ROOT_PASSWORD=$erpnext_db" > erpnext-db.env
  # Clés d'API des deux comptes techniques d'ERPNext, posées sur les comptes par erpnext-init.
  injection_key=$(hex 8); injection_secret=$(hex 16); produit_key=$(hex 8); produit_secret=$(hex 16)
  cat > erpnext.env <<FIN
export DB_ROOT_PASSWORD=$erpnext_db ADMIN_PASSWORD=$erpnext_admin
export INJECTION_KEY=$injection_key INJECTION_SECRET=$injection_secret
export PRODUIT_A_KEY=$produit_key PRODUIT_A_SECRET=$produit_secret
FIN
  # À charger sur l'hôte avant `intendant demo inject` (compte d'injection) ou pour le produit A.
  cat > erpnext-injection.env <<FIN
export INTENDANT_ERPNEXT_URL=http://localhost:8090
export INTENDANT_ERPNEXT_API_KEY=$injection_key INTENDANT_ERPNEXT_API_SECRET=$injection_secret
FIN
  cat > erpnext-produit-a.env <<FIN
export INTENDANT_ERPNEXT_URL=http://localhost:8090
export INTENDANT_ERPNEXT_API_KEY=$produit_key INTENDANT_ERPNEXT_API_SECRET=$produit_secret
FIN
  cat > erp-connexion.txt <<FIN
Odoo (Exemple France) : http://localhost:8069  compte admin / $odoo_admin
ERPNext (Exemple Deutschland) : http://localhost:8090  compte Administrator / $erpnext_admin
FIN
  chown 70 odoo-db.env; chown 100 odoo.env; chown 999 erpnext-db.env; chown 1000 erpnext.env
  chmod 0400 odoo-db.env odoo.env erpnext-db.env erpnext.env erpnext-*.env erp-connexion.txt
fi

# Ingestion des documents, profil `documents` (S14) : même logique que les ERP.
if [ ! -f documents.env ]; then
  documents_s3=$(hex 24)
  echo "export MINIO_ROOT_PASSWORD=$documents_s3" > documents-s3.env
  echo "export INTENDANT_S3_SECRET_KEY=$documents_s3" > documents.env
  chown 65532 documents-s3.env; chown 10001 documents.env
  chmod 0400 documents-s3.env documents.env
fi

# Compte d'administration de l'interface, indépendant de l'administration Keycloak.
# Ajout idempotent, y compris si le volume de la démonstration existe déjà.
if [ ! -f intendant-admin.env ]; then
  intendant_admin=$(hex 16)
  echo "export INTENDANT_LOCAL_ADMIN_PASSWORD=$intendant_admin" > intendant-admin.env
  chown 1000 intendant-admin.env
  chmod 0400 intendant-admin.env
fi

[ -f .genere ] && exit 0

# Keycloak : administrateur et mot de passe commun des comptes de démonstration.
admin=$(hex 16); demo=$(hex 8)
cat > keycloak.env <<FIN
export KC_BOOTSTRAP_ADMIN_PASSWORD=$admin INTENDANT_DEMO_PASSWORD=$demo
FIN

# Langfuse (profil `langfuse`).
nextauth=$(hex 32); salt=$(hex 32); encryption=$(hex 32)
clickhouse=$(hex 24); minio=$(hex 24); redis=$(hex 24); password=$(hex 12)
public_key="pk-lf-$(hex 16)"; secret_key="sk-lf-$(hex 24)"
basic=$(printf '%s:%s' "$public_key" "$secret_key" | base64 | tr -d '\n')
cat > langfuse.env <<FIN
export NEXTAUTH_SECRET=$nextauth SALT=$salt ENCRYPTION_KEY=$encryption
export CLICKHOUSE_PASSWORD=$clickhouse REDIS_AUTH=$redis
export LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY=$minio LANGFUSE_S3_MEDIA_UPLOAD_SECRET_ACCESS_KEY=$minio
export LANGFUSE_INIT_PROJECT_PUBLIC_KEY=$public_key LANGFUSE_INIT_PROJECT_SECRET_KEY=$secret_key
export LANGFUSE_INIT_USER_PASSWORD=$password
FIN
echo "export CLICKHOUSE_PASSWORD=$clickhouse" > clickhouse.env
echo "export MINIO_ROOT_PASSWORD=$minio" > minio.env
echo "export REDIS_AUTH=$redis" > redis.env
# Export des traces de l'API : lu seulement si Langfuse est joignable (profil actif).
cat > langfuse-api.env <<FIN
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://langfuse-web:3000/api/public/otel/v1/traces
export OTEL_EXPORTER_OTLP_HEADERS="Authorization=Basic%20$basic"
export INTENDANT_LANGFUSE_URL=http://langfuse-web:3000
FIN

cat > connexion.txt <<FIN
Interface Intendant : http://localhost:4200
  Comptes : alice.martin, bruno.petit, clara.weber, invite (@exemple-industries.test)
  Mot de passe commun : $demo
Keycloak (administration) : http://localhost:8080/admin  compte admin / $admin
Langfuse (profil langfuse) : http://localhost:3000  compte admin@intendant.test / $password
FIN

chown 1000 keycloak.env; chown 1001 langfuse.env; chown 101 clickhouse.env
chown 65532 minio.env; chown 10001 langfuse-api.env
chmod 0400 ./*.env connexion.txt
touch .genere
