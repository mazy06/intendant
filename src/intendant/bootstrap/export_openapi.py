"""Écrit le contrat OpenAPI de l'API sur la sortie standard (`make openapi`)."""

from __future__ import annotations

import json
import sys

from intendant.bootstrap.api import create_app


def openapi_document() -> str:
    app = create_app({"OTEL_SDK_DISABLED": "true"})
    return json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    sys.stdout.write(openapi_document())
