# -*- coding: utf-8 -*-
"""Amorce la reserve des phrases de lien avec les phrases deja envoyees (journaux).

SUITE 23 : sans amorce, la reserve d'un bot part vide et le premier live de chaque jeu se
comporte comme avant. Rejeu hors ligne du 16/12 (lives du 01/12 au 15/12, reserve amorcee
avec les phrases du 16/11 au 30/11) : gabarits fixes 4 -> 0 sur 37 annonces, debuts de
question repetes dans le live 15 -> 0.

    python tools/amorcer_reserve_lien.py              # apercu : rien n'est ecrit
    python tools/amorcer_reserve_lien.py --ecrire     # remplit data/twitch_phrases_lien_<bot>.json

⚠️ A lancer AVANT de redemarrer les bots sur le code de la SUITE 23 : un bot qui tourne
garde sa reserve en memoire et reecrit son fichier a chaque annonce, l'amorce serait
perdue. Une reserve deja presente est COMPLETEE, jamais ecrasee.

N'entrent que les phrases que les filets ACTUELS laissent intactes (nettoyeur et filtre
ToS ; l'epoque est rejouee par le bot au tirage, avec la fiche du jeu en cours). Depuis le
16/11 seulement par defaut (decision d'Ahmed du 16/12) : les phrases plus anciennes datent
d'avant des correctifs que les filets ne reconnaissent pas, comme le tutoiement (SUITE 8-ter).
"""
import argparse
import os
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

from shared.twitch.dispatch import _nettoyer_phrase_de_lien  # noqa: E402
from shared.twitch.reserve_lien import ReserveDeLien  # noqa: E402
from shared.twitch.sanitize import sanitize_twitch_output  # noqa: E402
import tools.rapport_live as rapport_live  # noqa: E402

DEPUIS_DEFAUT = date(2026, 11, 16)
_RE_FICHIER = re.compile(r"^(\w+)_(\d{4}-\d{2}-\d{2})\.log$")
_RE_PHRASE = re.compile(
    r"\[TWITCH_CHAT:(\w+)\] Phrase de lien !(\w+)(?: \(jeu : (.*?)\))?"
    r"(?: \(type : \w+\)| \(tirée de la réserve\))? écrite par le bot : (.*)$")


def phrases_des_journaux(bot, depuis, dossier):
    """{cle: {phrase: heure de diffusion (timestamp UTC)}} des phrases de `bot` depuis `depuis`.

    Les dates viennent de `rapport_live._lignes_datees` : le nom d'un journal est le jour de
    DEMARRAGE du processus, pas celui de ses lignes.
    """
    debut = datetime.combine(depuis, datetime.min.time())
    sortie = {}
    for chemin in sorted(dossier.glob(f"{bot}_*.log")):
        m = _RE_FICHIER.match(chemin.name)
        if not m or m.group(1) != bot:
            continue
        st = chemin.stat()
        lignes = rapport_live._lignes_datees(chemin, date.fromisoformat(m.group(2)), st.st_size, st.st_mtime_ns)
        for quand, _niveau, message in lignes:
            p = _RE_PHRASE.search(message)
            if quand < debut or not p or p.group(1) != bot:
                continue
            phrase = p.group(4)
            if (_nettoyer_phrase_de_lien(phrase, bot) != phrase
                    or sanitize_twitch_output(phrase, bot_id=bot) != phrase):
                continue
            cle = f"{p.group(2)}|{p.group(3) or ''}"
            vue = quand.replace(tzinfo=timezone.utc).timestamp()
            entrees = sortie.setdefault(cle, {})
            entrees[phrase] = max(vue, entrees.get(phrase, 0.0))
    return sortie


def main(argv=None):
    ap = argparse.ArgumentParser(description="Amorce la reserve des phrases de lien depuis les journaux.")
    ap.add_argument("--depuis", type=date.fromisoformat, default=DEPUIS_DEFAUT,
                    help="AAAA-MM-JJ, inclus (defaut : 2026-11-16)")
    ap.add_argument("--ecrire", action="store_true", help="ecrire les reserves (sinon : apercu)")
    args = ap.parse_args(argv)
    data = Path(os.getenv("DATA_DIR", str(RACINE / "data")))
    for bot in rapport_live.BOTS:
        trouvees = phrases_des_journaux(bot, args.depuis, rapport_live.LOGS)
        if not trouvees:
            continue
        chemin = data / f"twitch_phrases_lien_{bot}.json"
        reserve = ReserveDeLien(str(chemin))
        for cle, phrases in trouvees.items():
            for phrase, vue in phrases.items():
                reserve.fusionner(cle, phrase, vue)
        detail = ", ".join(f"{cle} : {len(p)}" for cle, p in sorted(trouvees.items()))
        print(f"{bot} : {sum(len(p) for p in trouvees.values())} phrases ({detail})")
        if args.ecrire:
            reserve.sauver()
            print(f"  -> {chemin}")
    if not args.ecrire:
        print("Apercu seulement : relancer avec --ecrire pour remplir les reserves.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
