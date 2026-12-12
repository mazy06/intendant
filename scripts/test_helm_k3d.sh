#!/usr/bin/env bash
# Installe le profil k3d dans un nouveau namespace et rejoue les scénarios S24.
set -euo pipefail

namespace="${INTENDANT_HELM_TEST_NAMESPACE:-intendant-s24}"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
chart=deploy/helm/intendant
python_bin="${INTENDANT_HELM_TEST_PYTHON:-.venv/bin/python}"
origin=http://localhost:4420

: "${KUBECONFIG:?Indiquer le kubeconfig dédié au cluster k3d de test}"
case "$(kubectl config current-context)" in
  k3d-intendant-s24) ;;
  *) echo "Contexte k3d-intendant-s24 requis pour ce test." >&2; exit 1 ;;
esac
umask 077
scratch="$(mktemp -d)"
forward=""
cleanup() {
  if [[ -n "$forward" ]]; then
    kill "$forward" 2>/dev/null || true
    wait "$forward" 2>/dev/null || true
  fi
  rm -f "$scratch/credentials" "$scratch/forward.log" "$scratch/bedrock-config"
  rmdir "$scratch"
}
trap cleanup EXIT

helm lint "$chart" --strict -f "$chart/values-k3d.yaml"
kubectl create namespace "$namespace"
# Le kubelet applique le profil restreint à chaque nouveau Pod, initContainer compris.
kubectl label namespace "$namespace" pod-security.kubernetes.io/enforce=restricted
for key in postgres-password api-db-password keycloak-db-password keycloak-admin-password \
    redis-password demo-admin-password demo-user-password; do
  printf '%s=%s\n' "$key" "$(openssl rand -hex 24)"
done > "$scratch/credentials"
kubectl -n "$namespace" create secret generic intendant-credentials \
  --from-env-file="$scratch/credentials"
helm_profile=(-f "$chart/values-k3d.yaml")
if [[ ${INTENDANT_HELM_TEST_PROFILE:-local} == bedrock ]]; then
  # Aucun appel AWS pendant le test du pack et de la connexion.
  printf '[default]\n' > "$scratch/bedrock-config"
  kubectl -n "$namespace" create secret generic intendant-bedrock \
    --from-file=config="$scratch/bedrock-config"
  rm "$scratch/bedrock-config"
  helm_profile+=(--set bedrock.enabled=true --set-string bedrock.demoExpiresAt=2099-12-12T12:00:00Z)
fi
helm upgrade --install intendant "$chart" -n "$namespace" "${helm_profile[@]}" --wait --timeout 7m
vector_extension="$(kubectl -n "$namespace" exec deploy/intendant-postgres --   psql -U postgres -d intendant -tA -c "SELECT extname FROM pg_extension WHERE extname='vector'")"
[[ "$vector_extension" == vector ]]

kubectl -n "$namespace" port-forward --address 127.0.0.1 svc/intendant-web 4420:8080 \
  > "$scratch/forward.log" 2>&1 &
forward=$!
for _ in $(seq 30); do
  if grep -q '^Forwarding from 127.0.0.1:4420 ' "$scratch/forward.log"; then break; fi
  kill -0 "$forward" 2>/dev/null || { cat "$scratch/forward.log" >&2; exit 1; }
  sleep 1
done
grep '^Forwarding from 127.0.0.1:4420 ' "$scratch/forward.log"

export PYTHONPATH="$root/src${PYTHONPATH:+:$PYTHONPATH}"
export INTENDANT_HELM_TEST_ORIGIN="$origin"
export INTENDANT_HELM_TEST_ADMIN_PASSWORD
INTENDANT_HELM_TEST_ADMIN_PASSWORD="$(awk -F= '$1=="demo-admin-password" {print $2}' "$scratch/credentials")"
"$python_bin" -m pytest -q --tb=short tests/bdd/steps/test_deploiement_helm.py
