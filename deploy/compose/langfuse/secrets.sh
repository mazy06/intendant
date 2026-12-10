#!/bin/sh
# Secrets de la démonstration Langfuse, générés au premier lancement du profil `langfuse`.
# Un fichier par service, lisible par ce seul service (propriétaire = son UID, droits 0400).
# Rien n'est écrit dans le dépôt ; `docker compose down -v` les efface avec les données.
set -eu
umask 077
cd /secrets
[ -f .genere ] && exit 0

hex() { head -c "$1" /dev/urandom | od -An -tx1 | tr -d ' \n'; }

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
cat > api.env <<FIN
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://langfuse-web:3000/api/public/otel/v1/traces
export OTEL_EXPORTER_OTLP_HEADERS="Authorization=Basic%20$basic"
export MORPHIC_LANGFUSE_URL=http://langfuse-web:3000
FIN
printf 'Langfuse : http://localhost:3000\nCompte : %s\nMot de passe : %s\n' \
  "admin@morphic.test" "$password" > connexion.txt

chown 1001 langfuse.env; chown 101 clickhouse.env; chown 65532 minio.env
chown 10001 api.env; chmod 0400 ./*.env connexion.txt
touch .genere
