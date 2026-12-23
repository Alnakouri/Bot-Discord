# -*- coding: utf-8 -*-
"""Le login du dashboard doit supporter un mot de passe accentue.

Audit du 2026-12-23 : `hmac.compare_digest` refuse deux chaines `str` non ASCII
(`TypeError`). Un accent tape par erreur rendait une erreur 500 au lieu du 401, et un
DASHBOARD_PASSWORD accentue interdisait toute connexion.

La fonction est extraite du VRAI fichier par AST : importer `app.py` ouvrirait les bases
de `data/`.
"""
import ast
import hmac
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parent.parent / "dashboard" / "backend" / "app.py"


def _password_ok(attendu: str, tape: str) -> bool:
    arbre = ast.parse(APP.read_text(encoding="utf-8"))
    noeuds = [n for n in arbre.body
              if isinstance(n, ast.FunctionDef) and n.name == "_password_ok"]
    assert len(noeuds) == 1, "_password_ok introuvable dans app.py"
    espace = {"hmac": hmac, "DASHBOARD_PASSWORD": attendu}
    exec(compile(ast.Module(body=noeuds, type_ignores=[]), str(APP), "exec"), espace)
    return espace["_password_ok"](tape)


@pytest.mark.parametrize("attendu, tape, ok", [
    ("secret", "secret", True),
    ("secret", "autre", False),
    ("secret", "sécret", False),       # l'accent tape par erreur : 401, pas 500
    ("clé-été", "clé-été", True),      # le vrai mot de passe en contient un
    ("clé-été", "cle-ete", False),
    ("secret", "\ud800", False),       # demi-caractere, possible dans un corps JSON
    ("", "", False),                   # aucun mot de passe pose : toujours verrouille
])
def test_password_ok(attendu, tape, ok):
    assert _password_ok(attendu, tape) is ok
