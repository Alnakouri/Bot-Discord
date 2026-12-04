# -*- coding: utf-8 -*-
"""Rapport de fin de live : la relecture des journaux qui revenait apres chaque live.

SUITES 20 et 22 et l'anti-redite `9de24c5` laissaient toutes la meme consigne : « au
prochain live, relire les journaux ». A chaque fois les memes questions : le filtre ToS
a-t-il remplace une phrase, Twitch a-t-il refuse un message, un doublon a-t-il ete
retenu, la phrase de lien a-t-elle repose une question deja posee, combien d'annonces
sont retombees sur le gabarit fixe. Tout est dans logs/<bot>_<jour>.log ; ce script
fait le tri.

    python tools/rapport_live.py               # la derniere journee ou un bot a parle sur Twitch
    python tools/rapport_live.py 2026-12-03    # une journee donnee

Lecture seule. Les heures sont celles des journaux : UTC (les conteneurs), pas l'heure
de Paris. Une « journee de live » va de 06:00 a 06:00 UTC : un live du soir qui passe
minuit reste d'un seul tenant. Les messages des viewers ne sont jamais recopies, seulement
comptes.

Ce que le rapport ne peut PAS dire : le texte des annonces de live (Discord) n'est pas
journalise. Le ton d'Alfred se relit dans le salon.
"""
import argparse
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
LOGS = RACINE / "logs"
BOTS = ["alfred", "johnny", "maiq", "malena", "sheogorath", "sugar"]
DEBUT_JOURNEE_S = 6 * 3600     # 06:00 UTC
FENETRE_PHRASE_S = 10          # la phrase est journalisee juste AVANT « Annonce auto »
JOURS_CHERCHES = 15

sys.path.insert(0, str(RACINE))
try:
    # Les vraies regles, pas une copie : l'empreinte de l'anti-redite et les phrases de
    # repli du filtre ToS.
    from shared.twitch.dispatch import _empreinte_phrase
    from shared.twitch.sanitize import FALLBACK_RESPONSES
    PHRASES_DE_REPLI = {p for liste in FALLBACK_RESPONSES.values() for p in liste}
except Exception:   # shared/ absent ou dependance manquante : redites et replis non comptes
    _empreinte_phrase = None
    PHRASES_DE_REPLI = set()

_RE_LIGNE = re.compile(r"^(\d{2}):(\d{2}):(\d{2}) \| (\w+)\s*\| (.*)$")
_RE_ENVOYE = re.compile(r"^📤 \[TWITCH_CHAT:[^\]]+\] Envoyé sur #\S+ : (.*)$")

# (categorie, condition) : la premiere qui correspond l'emporte.
_MOTIFS = [
    ("tos_filtre", lambda m: "[TWITCH_SAFETY:" in m and "filtré" in m),
    ("tos_adouci", lambda m: "[TWITCH_SAFETY:" in m and "adouci" in m),
    ("notice", lambda m: "] Twitch signale sur #" in m),
    ("doublon", lambda m: "Doublon NON envoyé" in m),
    ("phrase_ecrite", lambda m: "] Phrase de lien !" in m and " écrite par le bot : " in m),
    ("phrase_rejetee", lambda m: m.startswith("🔁") and "] Phrase de lien !" in m),
    ("annonce_auto", lambda m: "] Annonce auto !" in m),
    ("annonce_live", lambda m: "] Annonce de live envoyée" in m),
    ("envoye", lambda m: m.startswith("📤 [TWITCH_CHAT:")),
    ("recu", lambda m: m.startswith("📥 [TWITCH_CHAT:")),
]
A_RELIRE = {"tos_filtre": "FILTRE ToS", "tos_adouci": "ToS adouci", "tos_remplace": "REPLI ToS ENVOYE",
            "notice": "TWITCH REFUSE", "doublon": "DOUBLON RETENU", "erreur": "ERREUR"}


def classer(niveau, message):
    for categorie, condition in _MOTIFS:
        if condition(message):
            if categorie == "envoye":
                m = _RE_ENVOYE.match(message)
                if m and m.group(1).strip() in PHRASES_DE_REPLI:
                    # Le 03/12, la ligne TWITCH_SAFETY n'arrivait pas dans ce journal : le
                    # remplacement ne se voyait qu'a la phrase de repli envoyee dans le chat.
                    return "tos_remplace"
            return categorie
    return "erreur" if niveau in ("ERROR", "CRITICAL") else None


def evenements(bot, jour, dossier=LOGS):
    """[(secondes depuis jour 00:00, niveau, message)] de jour 06:00 a lendemain 06:00 (UTC)."""
    sortie = []
    for j, decalage in ((jour, 0), (jour + timedelta(days=1), 86400)):
        try:
            texte = (dossier / f"{bot}_{j.isoformat()}.log").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for ligne in texte.splitlines():
            m = _RE_LIGNE.match(ligne)
            if not m:
                continue   # suite d'une trace : la ligne ERROR qui la precede est deja comptee
            t = decalage + int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
            if DEBUT_JOURNEE_S <= t < 86400 + DEBUT_JOURNEE_S:
                sortie.append((t, m.group(4), m.group(5)))
    return sortie


def redites(phrases):
    """[[(t, phrase), ...]] : la meme question posee plusieurs fois (empreinte de l'anti-redite)."""
    if _empreinte_phrase is None:
        return None
    groupes = defaultdict(list)
    for t, phrase in phrases:
        groupes[_empreinte_phrase(phrase)].append((t, phrase))
    return [g for g in groupes.values() if len(g) > 1]


def bilan_du_bot(evts):
    compte, a_relire, phrases, replis = Counter(), [], [], []
    derniere_phrase = None
    for t, niveau, message in evts:
        categorie = classer(niveau, message)
        if categorie is None:
            continue
        compte[categorie] += 1
        if categorie == "phrase_ecrite":
            phrases.append((t, message.split(" écrite par le bot : ", 1)[1]))
            derniere_phrase = t
        elif categorie == "annonce_auto":
            # Une annonce auto ne prend jamais la phrase en cache (_ANNONCE_AUTO) : sans
            # phrase ecrite a l'instant, c'est le gabarit fixe.
            if derniere_phrase is None or t - derniere_phrase > FENETRE_PHRASE_S:
                replis.append(t)
            derniere_phrase = None
        if categorie in A_RELIRE:
            a_relire.append((t, categorie, message))
    return {"compte": compte, "a_relire": a_relire, "phrases": phrases,
            "replis": replis, "redites": redites(phrases)}


def a_parle_sur_twitch(bilan):
    c = bilan["compte"]
    return bool(c["envoye"] or c["tos_remplace"] or c["annonce_live"] or c["annonce_auto"])


def journee_par_defaut(dossier=LOGS, maintenant=None):
    """La derniere journee de live (06:00 -> 06:00 UTC) ou un bot a parle, ou None."""
    maintenant = maintenant or datetime.now(timezone.utc)
    jour = (maintenant - timedelta(seconds=DEBUT_JOURNEE_S)).date()
    for k in range(JOURS_CHERCHES):
        j = jour - timedelta(days=k)
        if any(a_parle_sur_twitch(bilan_du_bot(evenements(b, j, dossier))) for b in BOTS):
            return j
    return None


def _h(t):
    t %= 86400
    return f"{t // 3600:02d}:{t % 3600 // 60:02d}:{t % 60:02d}"


def rapport(jour, dossier=LOGS):
    """(texte, nombre de points a relire)."""
    lignes = [f"=== Rapport de live : journee du {jour.isoformat()} "
              f"(06:00 -> 06:00 UTC, heures des conteneurs) ==="]
    total = 0
    for bot in BOTS:
        b = bilan_du_bot(evenements(bot, jour, dossier))
        c = b["compte"]
        if not any(c.values()):
            continue
        lignes.append(f"\n{bot}")
        if c["recu"] or c["envoye"] or c["annonce_auto"] or c["tos_remplace"]:
            lignes.append(
                f"  Twitch : {c['recu']} recus, {c['envoye'] + c['tos_remplace']} envoyes, "
                f"{c['annonce_auto']} annonces auto dont {len(b['replis'])} au gabarit fixe, "
                f"{c['phrase_ecrite']} phrases de lien ecrites, {c['phrase_rejetee']} rejets de phrase")
        if b["replis"]:
            lignes.append("  Gabarit fixe a : " + ", ".join(_h(t) for t in b["replis"]))
        if b["redites"] is None:
            lignes.append("  Redites de question : non mesurees (shared/ introuvable)")
        elif b["phrases"]:
            if b["redites"]:
                for groupe in b["redites"]:
                    lignes.append(f"  REDITE x{len(groupe)} ({', '.join(_h(t) for t, _ in groupe)}) : "
                                  f"« {groupe[0][1][:100]} »")
                total += len(b["redites"])
            else:
                lignes.append(f"  Redites de question : aucune sur {len(b['phrases'])} phrases")
        if c["annonce_live"]:
            lignes.append(f"  Annonces de live envoyees sur Discord : {c['annonce_live']}")
        if b["a_relire"]:
            lignes.append("  A relire :")
            for t, categorie, message in b["a_relire"]:
                lignes.append(f"    {_h(t)}  {A_RELIRE[categorie]:16}  {message[:220]}")
            total += len(b["a_relire"])
    lignes.append("")
    lignes.append(f"{total} point(s) a relire." if total else "Rien a relire.")
    lignes.append("Non journalise : le texte des annonces de live (ton d'Alfred) se relit dans le salon Discord.")
    return "\n".join(lignes), total


def main():
    ap = argparse.ArgumentParser(description="Rapport de fin de live, tire des journaux (lecture seule).")
    ap.add_argument("jour", nargs="?", help="AAAA-MM-JJ (defaut : la derniere journee de live)")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # emoji des journaux
    jour = date.fromisoformat(args.jour) if args.jour else journee_par_defaut()
    if jour is None:
        print(f"Aucun bot n'a parle sur Twitch ces {JOURS_CHERCHES} derniers jours.")
        return 0
    texte, _ = rapport(jour)
    print(texte)
    return 0


if __name__ == "__main__":
    sys.exit(main())
