#!/usr/bin/env bash
# Valide les factures électroniques d'un dossier généré par `intendant demo generate` avec le
# validateur officiel KoSIT : schéma XSD, Schematron EN 16931 (CII, UBL) et CIUS XRechnung.
# Le XML embarqué dans chaque Factur-X est extrait puis validé comme un CII.
#
# Usage : scripts/valider-factures-electroniques.sh <dossier généré>
# Prérequis : docker, uv. Téléchargements vérifiés par empreinte SHA-256, mis en cache.
set -euo pipefail

GENERATED="${1:?usage : $0 <dossier généré par intendant demo generate>}"
CACHE="${KOSIT_CACHE:-.cache/kosit}"

VALIDATOR_VERSION="1.6.3"
VALIDATOR_SHA256="799e64befca97d4080e03608c80b85dd5a5ecc5f4ae4f35d1116ec2855b9a7c9"
CONFIG_TAG="v2026-08-31"
CONFIG_ZIP="xrechnung-3.0.2-validator-configuration-2026-08-31.zip"
CONFIG_SHA256="2530cd107c414511c5d0462ec10f886910395abfca820db82e83d70bf01221a8"
JAVA_IMAGE="eclipse-temurin:21-jre@sha256:deee19a121792ea973a52def16ed7c845f981a594df0d6a2720023b0d1ea256b"

sha256() {
  if command -v sha256sum >/dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

fetch() {  # fetch <url> <fichier> <empreinte>
  if [[ ! -f "$2" ]]; then
    curl --fail --silent --show-error --location --output "$2.part" "$1"
    mv "$2.part" "$2"
  fi
  if [[ "$(sha256 "$2")" != "$3" ]]; then
    echo "Empreinte inattendue pour $2 : téléchargement refusé" >&2
    rm -f "$2"
    exit 1
  fi
}

mkdir -p "$CACHE"
fetch "https://github.com/itplr-kosit/validator/releases/download/v${VALIDATOR_VERSION}/validator-${VALIDATOR_VERSION}-standalone.jar" \
  "$CACHE/validator.jar" "$VALIDATOR_SHA256"
fetch "https://github.com/itplr-kosit/validator-configuration-xrechnung/releases/download/${CONFIG_TAG}/${CONFIG_ZIP}" \
  "$CACHE/config.zip" "$CONFIG_SHA256"
if [[ ! -f "$CACHE/config/scenarios.xml" ]]; then
  rm -rf "$CACHE/config"
  unzip -q "$CACHE/config.zip" -d "$CACHE/config"
fi

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/xml" "$WORK/rapports"

# XML d'accompagnement (CII, UBL, XRechnung) et XML embarqués dans les Factur-X.
uv run python - "$GENERATED" "$WORK/xml" <<'PYTHON'
import json
import shutil
import sys
from pathlib import Path

from facturx import get_xml_from_pdf

generated, target = Path(sys.argv[1]), Path(sys.argv[2])
count = 0
for line in (generated / "evaluation" / "produit-a.jsonl").read_text("utf-8").splitlines():
    case = json.loads(line)
    name = case["id"].replace("/", "__")
    if case["xml"]:
        shutil.copyfile(generated / case["xml"], target / f"{name}.xml")
        count += 1
    elif case["format"] == "factur-x":
        _, xml = get_xml_from_pdf((generated / case["fichier"]).read_bytes(), check_xsd=False)
        (target / f"{name}.xml").write_bytes(xml)
        count += 1
if count == 0:
    sys.exit("Aucune facture électronique à valider")
print(f"{count} factures électroniques à valider")
PYTHON

FILES=()
for file in "$WORK"/xml/*.xml; do FILES+=("/in/$(basename "$file")"); done

docker run --rm --user "$(id -u):$(id -g)" \
  -v "$(cd "$CACHE" && pwd):/k:ro" -v "$WORK/xml:/in:ro" -v "$WORK/rapports:/out" \
  "$JAVA_IMAGE" \
  java -jar /k/validator.jar -s /k/config/scenarios.xml -r /k/config -o /out "${FILES[@]}" \
  > "$WORK/resultat.txt" 2>&1 || {
    grep -E "REJECT|^\|" "$WORK/resultat.txt" | grep -v ACCEPTABLE | head -40 >&2
    echo "Validation KoSIT : des factures électroniques sont rejetées" >&2
    exit 1
  }
grep -E "^Acceptable" "$WORK/resultat.txt"
