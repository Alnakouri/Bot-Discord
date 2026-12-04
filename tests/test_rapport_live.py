# -*- coding: utf-8 -*-
"""Verrou : le rapport de fin de live trie les journaux comme on les relisait a la main.

Il rejoue les cas vecus : le repli ToS envoye a la place de l'annonce `!discord` (live du
2026-12-03, sans ligne TWITCH_SAFETY dans le journal du bot), la question reposee deux
fois (30/09), l'annonce retombee sur le gabarit fixe. Et il verifie que le rapport ne
devient pas aveugle en silence si un message de journal change de mots dans shared/.
"""
import sys
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

import tools.rapport_live as rl
from shared.twitch.sanitize import FALLBACK_RESPONSES

JOUR = date(2026, 12, 3)
REPLI = FALLBACK_RESPONSES["sugar"][0]


def _journal(tmp_path, bot, jour, lignes):
    (tmp_path / f"{bot}_{jour}.log").write_text("\n".join(lignes) + "\n", encoding="utf-8")


def _live(tmp_path):
    _journal(tmp_path, "sugar", "2026-12-03", [
        "05:59:59 | INFO    | 📤 [TWITCH_CHAT:sugar] Envoyé sur #ma_streameuse : la veille au soir",
        "21:11:22 | INFO    | ✨ [TWITCH_CHAT:sugar] Phrase de lien !discord (type : chiffre) écrite par le bot : Combien d'heures ce jeu vous a-t-il volees ? Passez sur Discord.",
        "21:11:22 | INFO    | ⏰ [TWITCH_CHAT:sugar] Annonce auto !discord sur #ma_streameuse",
        "21:11:22 | INFO    | 📤 [TWITCH_CHAT:sugar] Envoyé sur #ma_streameuse : Combien d'heures ce jeu vous a-t-il volees ? Passez sur Discord. https://discord.gg/xyz",
        "21:30:00 | INFO    | ⏰ [TWITCH_CHAT:sugar] Annonce auto !discord sur #ma_streameuse",
        "21:57:10 | INFO    | ✨ [TWITCH_CHAT:sugar] Phrase de lien !discord écrite par le bot : Combien d'heures ce jeu vous a-t-il volees ? Venez en parler.",
        "21:57:10 | INFO    | ⏰ [TWITCH_CHAT:sugar] Annonce auto !discord sur #ma_streameuse",
        "22:44:02 | INFO    | 📤 [TWITCH_CHAT:sugar] Envoyé sur #ma_streameuse : " + REPLI,
        "22:45:07 | INFO    | 📥 [TWITCH_CHAT:sugar] Message reçu de bob sur #ma_streameuse : @sugar_bot mon secret a moi",
        "22:50:00 | WARNING | 🚫 [TWITCH_CHAT:sugar] Twitch signale sur #ma_streameuse (msg_duplicate) : identique",
    ])
    _journal(tmp_path, "sugar", "2026-12-04", [
        "00:10:00 | ERROR   | ❌ [TWITCH] Erreur dans la boucle Twitch : boom",
        "Traceback (most recent call last):",
        "06:00:00 | INFO    | 🧭 [ROUTER] le lendemain",
    ])


def test_le_repli_tos_envoye_est_vu_sans_la_ligne_twitch_safety(tmp_path):
    # Live du 03/12 : seule la phrase de repli, dans le chat, trahissait le remplacement.
    _live(tmp_path)
    b = rl.bilan_du_bot(rl.evenements("sugar", JOUR, tmp_path))
    assert ("tos_remplace", 22 * 3600 + 44 * 60 + 2) in {(c, t) for t, c, _ in b["a_relire"]}


def test_une_annonce_auto_sans_phrase_ecrite_est_le_gabarit_fixe(tmp_path):
    _live(tmp_path)
    b = rl.bilan_du_bot(rl.evenements("sugar", JOUR, tmp_path))
    assert b["compte"]["annonce_auto"] == 3
    assert [rl._h(t) for t in b["replis"]] == ["21:30:00"]


def test_la_meme_question_reposee_est_une_redite(tmp_path):
    # L'empreinte est celle de l'anti-redite : la question seule, pas l'invitation.
    _live(tmp_path)
    b = rl.bilan_du_bot(rl.evenements("sugar", JOUR, tmp_path))
    assert [[rl._h(t) for t, _ in g] for g in b["redites"]] == [["21:11:22", "21:57:10"]]


def test_la_journee_de_live_va_de_06h_a_06h_utc(tmp_path):
    # Un live du soir passe minuit : il doit rester d'un seul tenant.
    _live(tmp_path)
    textes = [m for _, _, m in rl.evenements("sugar", JOUR, tmp_path)]
    assert not any("la veille au soir" in m for m in textes)
    assert not any("le lendemain" in m for m in textes)
    assert any("boucle Twitch" in m for m in textes)


def test_le_rapport_compte_les_viewers_sans_recopier_leurs_messages(tmp_path):
    _live(tmp_path)
    texte, total = rl.rapport(JOUR, tmp_path)
    assert "mon secret a moi" not in texte and "bob" not in texte
    assert "1 recus" in texte
    # repli ToS + refus Twitch + erreur + une redite
    assert total == 4, texte


def test_la_journee_par_defaut_est_la_derniere_ou_un_bot_a_parle(tmp_path):
    from datetime import datetime, timezone
    _live(tmp_path)
    assert rl.journee_par_defaut(tmp_path, datetime(2026, 12, 6, 12, tzinfo=timezone.utc)) == JOUR
    # 04/12 a 03:00 UTC, le live du 03 n'est pas fini de compter : c'est toujours sa journee.
    assert rl.journee_par_defaut(tmp_path, datetime(2026, 12, 4, 3, tzinfo=timezone.utc)) == JOUR


def test_un_message_ordinaire_n_est_pas_classe():
    assert rl.classer("INFO", "🔄 [TWITCH_CHAT:sugar] Token rafraîchi avec succès.") is None
    assert rl.classer("ERROR", "n'importe quoi") == "erreur"


# ─── Le rapport ne doit pas devenir aveugle en silence ───────────────────────
# Il reconnait les lignes a leurs mots. Si un message change dans shared/, il ne
# verrait plus rien et dirait « Rien a relire » : ces mots-la sont donc verrouilles.

_SOURCES = {
    "shared/twitch/sanitize.py": ["[TWITCH_SAFETY:", "contenu ToS filtré", "contenu ToS adouci",
                                  "Doublon NON envoyé", "] Envoyé sur #"],
    "shared/twitch/connection.py": ["] Twitch signale sur #"],
    "shared/twitch/dispatch.py": ["] Phrase de lien !", " écrite par le bot : ", "] Annonce auto !",
                                  "📥 [TWITCH_CHAT:"],
    "shared/twitch_announcer.py": ["] Annonce de live envoyée"],
}


def test_les_mots_que_le_rapport_cherche_existent_dans_les_journaux_du_code():
    manquants = [(f, mot) for f, mots in _SOURCES.items()
                 for mot in mots if mot not in (RACINE / f).read_text(encoding="utf-8")]
    assert not manquants, f"message de journal change : rapport_live.py ne le verra plus : {manquants}"


def test_le_rapport_lit_les_vraies_regles_de_shared():
    assert rl._empreinte_phrase is not None and REPLI in rl.PHRASES_DE_REPLI
