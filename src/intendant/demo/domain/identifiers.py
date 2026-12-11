"""Identifiants fictifs aux clés de contrôle valides (SIREN, TVA, IBAN).

Les banques sont fictives (codes commençant par 999) : un IBAN généré passe le contrôle
de clé mais ne désigne aucun compte réel.
"""

from __future__ import annotations

import random
import re
import unicodedata

_FICTITIOUS_BANK = "999"
_GERMAN = str.maketrans(
    {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue"}
)


def luhn_is_valid(number: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(number)):
        digit = int(char) * (2 if index % 2 else 1)
        total += sum(divmod(digit, 10))
    return total % 10 == 0


def siren(rng: random.Random) -> str:
    body = f"{rng.randrange(10**7, 10**8):08d}"
    for check in range(10):
        if luhn_is_valid(body + str(check)):
            return body + str(check)
    raise AssertionError("clé de Luhn introuvable")  # pragma: no cover - impossible


def fr_vat_number(siren_number: str) -> str:
    key = (12 + 3 * (int(siren_number) % 97)) % 97
    return f"FR{key:02d}{siren_number}"


def de_vat_number(rng: random.Random) -> str:
    """USt-IdNr : 8 chiffres et une clé ISO 7064 MOD 11,10."""
    digits = f"{rng.randrange(10**7, 10**8):08d}"
    product = 10
    for char in digits:
        total = (int(char) + product) % 10 or 10
        product = (2 * total) % 11
    return f"DE{digits}{(11 - product) % 10}"


def iban_is_valid(iban: str) -> bool:
    rearranged = iban[4:] + iban[:4]
    return int("".join(str(int(c, 36)) for c in rearranged)) % 97 == 1


def _iban(country: str, bban: str) -> str:
    numeric = "".join(str(int(c, 36)) for c in bban + country + "00")
    return f"{country}{98 - int(numeric) % 97:02d}{bban}"


def fr_iban(rng: random.Random) -> str:
    bank = f"{_FICTITIOUS_BANK}{rng.randrange(100):02d}"
    branch = f"{rng.randrange(10**5):05d}"
    account = f"{rng.randrange(10**11):011d}"
    rib_key = 97 - (89 * int(bank) + 15 * int(branch) + 3 * int(account)) % 97
    return _iban("FR", f"{bank}{branch}{account}{rib_key:02d}")


def de_iban(rng: random.Random) -> str:
    blz = f"{_FICTITIOUS_BANK}{rng.randrange(10**5):05d}"
    return _iban("DE", f"{blz}{rng.randrange(10**10):010d}")


def user_name_part(name: str) -> str:
    """Partie d'identifiant en ASCII minuscule : `Jürgen` → `juergen`, `Le Gall` → `le-gall`."""
    plain = unicodedata.normalize("NFKD", name.translate(_GERMAN))
    ascii_only = plain.encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", ascii_only).strip("-")


def fictitious_phone(country: str, index: int) -> str:
    """Numéro des plages réservées à la fiction (ARCEP 01 99 00, BNetzA 030 23125)."""
    if country == "FR":
        return f"+33 1 99 00 {index // 100 % 100:02d} {index % 100:02d}"
    return f"+49 30 23125{index % 1000:03d}"
