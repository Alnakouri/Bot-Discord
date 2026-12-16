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


# ─── Le nom d'un journal est le jour de DEMARRAGE du processus ───────────────
# Pas le jour de ses lignes (shared/bot_logger.py). La v1 lisait « fichier J = jour J » :
# la fin d'un live passe minuit etait perdue, et rangee dans la journee d'avant.

def _envoi(heure, texte):
    return f"{heure} | INFO    | 📤 [TWITCH_CHAT:sugar] Envoyé sur #ma_streameuse : {texte}"


def test_la_fin_d_un_live_passe_minuit_reste_dans_sa_journee(tmp_path):
    # Live du 02/11 : le bot demarre a 19:37 et ecrit jusqu'a 00:38 dans sugar_2026-11-02.log.
    _journal(tmp_path, "sugar", "2026-12-03", [
        _envoi("21:00:00", "avant minuit"),
        _envoi("23:59:59", "juste avant"),
        _envoi("00:20:00", "apres minuit"),
    ])
    t = {m.rsplit(": ", 1)[1]: t for t, _, m in rl.evenements("sugar", JOUR, tmp_path)}
    assert t == {"avant minuit": 21 * 3600, "juste avant": 86399, "apres minuit": 86400 + 20 * 60}
    assert rl.evenements("sugar", date(2026, 12, 2), tmp_path) == []


def test_un_processus_qui_n_a_pas_redemarre_ecrit_le_live_suivant_dans_le_meme_fichier(tmp_path):
    from datetime import datetime, timezone
    _journal(tmp_path, "sugar", "2026-12-03", [
        _envoi("21:00:00", "premier live"),
        "00:00:42 | INFO    | 🕛 [TWITCH_CHAT:sugar] Passage à un nouveau jour (2026-12-04).",
        _envoi("20:30:00", "second live"),
    ])
    assert [m.rsplit(": ", 1)[1] for _, _, m in rl.evenements("sugar", date(2026, 12, 4), tmp_path)
            if "Envoyé" in m] == ["second live"]
    assert not any("second live" in m for _, _, m in rl.evenements("sugar", JOUR, tmp_path))
    assert rl.journee_par_defaut(tmp_path, datetime(2026, 12, 5, 12, tzinfo=timezone.utc)) == date(2026, 12, 4)


def test_une_heure_qui_recule_d_une_seconde_n_est_pas_minuit(tmp_path):
    # Deux fils qui journalisent dans la meme seconde peuvent se croiser a l'ecriture.
    _journal(tmp_path, "sugar", "2026-12-03", [_envoi("21:33:36", "un"), _envoi("21:33:35", "deux")])
    assert sorted(t for t, _, _ in rl.evenements("sugar", JOUR, tmp_path)) == [77615, 77616]


def test_le_journal_porte_toujours_le_jour_de_demarrage_du_processus():
    # Toute la reconstruction des dates repose sur ce nom : s'il change, le rapport
    # dirait « Rien a relire » pour chaque live, sans erreur.
    code = (RACINE / "shared/bot_logger.py").read_text(encoding="utf-8")
    assert "f\"{bot_name}_{datetime.now().strftime('%Y-%m-%d')}.log\"" in code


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
                                  "📥 [TWITCH_CHAT:", "(tirée de la réserve)"],
    "shared/twitch_announcer.py": ["] Annonce de live envoyée"],
}


def test_les_mots_que_le_rapport_cherche_existent_dans_les_journaux_du_code():
    manquants = [(f, mot) for f, mots in _SOURCES.items()
                 for mot in mots if mot not in (RACINE / f).read_text(encoding="utf-8")]
    assert not manquants, f"message de journal change : rapport_live.py ne le verra plus : {manquants}"


def test_le_rapport_lit_les_vraies_regles_de_shared():
    from shared.twitch.dispatch import _ouverture_question
    assert rl._ouverture_question is _ouverture_question and REPLI in rl.PHRASES_DE_REPLI


def test_trois_questions_au_meme_debut_sont_une_redite(tmp_path):
    # Live du 15/12 : trois empreintes differentes, la v1 ecrivait « aucune redite ».
    _journal(tmp_path, "sugar", "2026-12-03", [
        "19:49:49 | INFO    | ✨ [TWITCH_CHAT:sugar] Phrase de lien !discord (jeu : X) (type : chiffre) écrite par le bot : Combien d'heures ce jeu vous a-t-il volées ? On attend vos comptes sur Discord.",
        "21:02:11 | INFO    | ✨ [TWITCH_CHAT:sugar] Phrase de lien !discord (jeu : X) (type : chiffre) écrite par le bot : Combien d'heures avez-vous perdues dans ce jeu ? Venez nous raconter tout ça.",
        "21:33:36 | INFO    | ✨ [TWITCH_CHAT:sugar] Phrase de lien !discord (jeu : X) (tirée de la réserve) écrite par le bot : Quel hors-la-loi de ce jeu vous a attendris ? Venez en parler.",
        "21:48:59 | INFO    | ✨ [TWITCH_CHAT:sugar] Phrase de lien !discord (jeu : X) (type : chiffre) écrite par le bot : Combien d'heures ce jeu vous a-t-il volées avant que vous ne lâchiez la manette ? Venez.",
    ])
    b = rl.bilan_du_bot(rl.evenements("sugar", JOUR, tmp_path))
    assert [[rl._h(t) for t, _ in g] for g in b["redites"]] == [["19:49:49", "21:02:11", "21:48:59"]]
    assert b["compte"]["phrase_reserve"] == 1
