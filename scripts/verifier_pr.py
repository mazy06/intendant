"""Vérifie qu'une pull request est liée à une user story et que sa DoD est remplie.

Usage en CI : `PR_BODY="..." python scripts/verifier_pr.py .github/definition-of-done.md`
Code de sortie : 0 si la PR peut être relue, 1 sinon (la liste des manques est affichée).

Un point non coché est accepté seulement s'il est déclaré non applicable avec une raison :
`- [ ] <point> — N/A : <raison>`. Aucune dépendance hors bibliothèque standard.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

_ITEM = re.compile(r"^\s*- \[(?P<box>[ xX])\] (?P<text>.+?)\s*$")
_NOT_APPLICABLE = re.compile(r"\s+—\s+N/A(?:\s*:\s*(?P<reason>.*))?$")
_LINKED_STORY = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#\d+", re.IGNORECASE)


def dod_items(text: str) -> list[str]:
    """Points de la DoD d'un texte Markdown : les cases de la section « Definition of Done »."""
    _, found, section = text.partition("## Definition of Done")
    if not found:
        return []
    items = []
    for line in section.splitlines():
        if line.startswith("## "):
            break
        if match := _ITEM.match(line):
            items.append(_NOT_APPLICABLE.sub("", match["text"]))
    return items


def check(body: str, reference: list[str]) -> list[str]:
    """Liste des manques de la description `body` par rapport à la DoD de référence.

    Complexité : O(L + R) pour L lignes de description et R points de référence.
    """
    errors = []
    if not _LINKED_STORY.search(body):
        errors.append("Aucune user story liée : ajouter « Closes #<numéro de l'issue> ».")
    states = _states(body)
    for item in reference:
        if item not in states:
            errors.append(f"Point de la DoD absent de la description : {item}")
        elif not states[item]:
            errors.append(f"Point de la DoD non coché : {item}")
    return errors


def _states(body: str) -> dict[str, bool]:
    """Pour chaque point trouvé : True s'il est coché ou déclaré N/A avec une raison."""
    _, _, section = body.partition("## Definition of Done")
    states: dict[str, bool] = {}
    for line in section.splitlines():
        match = _ITEM.match(line)
        if match is None:
            continue
        text = match["text"]
        not_applicable = _NOT_APPLICABLE.search(text)
        item = _NOT_APPLICABLE.sub("", text)
        reason = (not_applicable["reason"] or "").strip() if not_applicable else ""
        states[item] = match["box"] in "xX" or bool(reason)
    return states


def main(argv: list[str]) -> int:
    reference = dod_items(Path(argv[0]).read_text(encoding="utf-8"))
    errors = check(os.environ.get("PR_BODY", ""), reference)
    if not errors:
        print("Definition of Done complète, user story liée.")
        return 0
    print(f"La pull request ne respecte pas la Definition of Done ({len(errors)} manque(s)) :")
    for error in errors:
        print(f"- {error}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
