# -*- coding: utf-8 -*-
"""Verrou : seul un bot qui a du code vocal declare les dependances vocales.

Mesure du 2026-12-04 : la voix de Sheogorath est retiree depuis le 28/09, mais son
requirements.txt tirait encore `discord.py[voice]` et `PyNaCl<1.6` — donc la faille
CVE-2025-69277 (PyNaCl 1.5.0, que discord.py[voice] impose) pour rien, a chaque
deploiement seul. Seul Alfred en a besoin (`!surveille`, discord-ext-voice-recv).

Dans l'autre sens : un bot qui a du code vocal sans PyNaCl plante a la connexion au
salon vocal, une fois deploye seul.
"""
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
BOTS = ["Alfred", "JohnnyBot", "MaiqBot", "MalenaBot", "Sheogorath", "SugarBot"]

_DEP_VOCALE = re.compile(r"^\s*(discord\.py\[voice\]|pynacl|discord-ext-voice-recv)", re.I | re.M)
_CODE_VOCAL = re.compile(r"voice_recv|\bvoice_clients?\b|VoiceClient")


def _a_du_code_vocal(bot):
    for f in (RACINE / bot).rglob("*.py"):
        if "__pycache__" in f.parts:
            continue
        if _CODE_VOCAL.search(f.read_text(encoding="utf-8", errors="replace")):
            return True
    return False


def _deps_vocales(bot):
    texte = (RACINE / bot / "requirements.txt").read_text(encoding="utf-8")
    return sorted(m.group(1).lower() for m in _DEP_VOCALE.finditer(texte))


def test_les_six_bots_sont_verifies():
    assert len(BOTS) == 6 and all((RACINE / b / "requirements.txt").is_file() for b in BOTS)


def test_une_dependance_vocale_sans_code_vocal_est_refusee():
    inutiles = {b: _deps_vocales(b) for b in BOTS if _deps_vocales(b) and not _a_du_code_vocal(b)}
    assert not inutiles, f"dependances vocales sans code vocal (faille PyNaCl pour rien) : {inutiles}"


def test_un_bot_vocal_declare_pynacl():
    sans = [b for b in BOTS if _a_du_code_vocal(b) and "pynacl" not in _deps_vocales(b)]
    assert not sans, f"code vocal sans PyNaCl (plante seul a la connexion vocale) : {sans}"
