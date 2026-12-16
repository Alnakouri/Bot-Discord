# -*- coding: utf-8 -*-
"""Verrous SUITE 23 : la reserve des phrases de lien.

Mesure du 2026-12-16 (40 lives de Sugar) : 44 annonces sur 401 au gabarit fixe, 37 lives
sur 40 avec une question reposee au meme debut, alors que les journaux tenaient deja 105
phrases distinctes pour Red Dead Redemption II. La reserve les garde et les ressort.

Verifie que :
1. la reserve ressort la phrase lue il y a le plus longtemps ;
2. jamais une phrase dont le DEBUT a deja ete lu pendant le live ;
3. jamais une phrase que les filets actuels refusent ;
4. elle survit a un redemarrage, un fichier illisible donne une reserve vide, elle est bornee ;
5. le cas du 15/12 : la 2e « Combien d'heures… » cede la place a la reserve, sans essai 2 ;
6. une panne franche du modele prend la reserve au lieu du gabarit fixe ;
7. reserve sans candidate : le comportement d'avant (la phrase du jour est envoyee) ;
8. le vrai TwitchChat persiste sa reserve dans DATA_DIR ;
9. l'amorce ne prend que les phrases intactes, depuis la date, du bon bot, et complete.
"""
import asyncio
import json
from datetime import date
from pathlib import Path

import pytest

import shared.twitch.reserve_lien as rl_mod
from shared.twitch.dispatch import DispatchMixin, _ouverture_question
from shared.twitch.reserve_lien import FENETRE_LIVE_S, ReserveDeLien

RACINE = Path(__file__).resolve().parent.parent
URL = "https://discord.gg/exemple"
CLE = "discord|"
HEURES_1 = "Combien d'heures ce jeu vous a-t-il volées ? Venez en parler sur Discord."
HEURES_2 = "Combien d'heures avez-vous perdues dans ce jeu ? Venez nous raconter ça sur Discord."
HORS_LA_LOI = "Quel hors-la-loi de ce jeu vous a le plus marqués ? Venez en discuter sur Discord."
CHOIX = "Les grands espaces ou les braquages, que préférez-vous ? Venez en parler sur Discord."
TOUJOURS = lambda p: True  # noqa: E731
HIER = -86400.0


# ─── 1 à 4 : la reserve seule ────────────────────────────────────────────────

def test_1_la_reserve_ressort_la_phrase_lue_il_y_a_le_plus_longtemps():
    r = ReserveDeLien()
    r.noter(CLE, CHOIX, HIER + 200)
    r.noter(CLE, HORS_LA_LOI, HIER)
    r.noter(CLE, HEURES_1, HIER + 100)
    assert r.tirer(CLE, _ouverture_question, 0.0, TOUJOURS) == HORS_LA_LOI


def test_2_un_debut_deja_lu_pendant_le_live_n_est_jamais_ressorti():
    r = ReserveDeLien()
    r.noter(CLE, HEURES_2, HIER)          # vieille, mais...
    r.noter(CLE, HEURES_1, 0.0)           # ... « Combien d'heures » vient d'etre lu
    assert r.tirer(CLE, _ouverture_question, 900.0, TOUJOURS) is None
    # Le live suivant, elle redevient disponible.
    assert r.tirer(CLE, _ouverture_question, FENETRE_LIVE_S + 1.0, TOUJOURS) == HEURES_2


def test_3_une_phrase_que_les_filets_refusent_n_est_pas_ressortie():
    r = ReserveDeLien()
    r.noter(CLE, HORS_LA_LOI, HIER)
    r.noter(CLE, CHOIX, HIER + 1)
    assert r.tirer(CLE, _ouverture_question, 0.0, lambda p: p != HORS_LA_LOI) == CHOIX


def test_4_la_reserve_survit_au_redemarrage_et_resiste_a_un_fichier_illisible(tmp_path):
    chemin = str(tmp_path / "twitch_phrases_lien_sugar.json")
    ReserveDeLien(chemin).noter(CLE, HORS_LA_LOI, HIER)
    relue = ReserveDeLien(chemin)
    assert relue.tirer(CLE, _ouverture_question, 0.0, TOUJOURS) == HORS_LA_LOI
    assert not Path(chemin + ".tmp").exists()       # ecriture atomique

    Path(chemin).write_text("{pas du json", encoding="utf-8")
    avertissements = []

    class _J:
        def warning(self, m):
            avertissements.append(m)
    assert ReserveDeLien(chemin, _J()).tirer(CLE, _ouverture_question, 0.0, TOUJOURS) is None
    assert avertissements and "illisible" in avertissements[0]


def test_4bis_la_reserve_est_bornee(monkeypatch):
    monkeypatch.setattr(rl_mod, "MAX_PAR_CLE", 2)
    r = ReserveDeLien()
    r.noter(CLE, HORS_LA_LOI, 1.0)
    r.noter(CLE, CHOIX, 2.0)
    r.noter(CLE, HEURES_1, 3.0)
    assert not r.connue(CLE, HORS_LA_LOI, lambda p: p)   # la plus anciennement lue est partie
    assert r.connue(CLE, CHOIX, lambda p: p) and r.connue(CLE, HEURES_1, lambda p: p)


# ─── 5 à 7 : dans _generate_link_line ────────────────────────────────────────

class _Journal:
    def __init__(self):
        self.lignes = []

    def info(self, msg):
        self.lignes.append(msg)

    warning = error = debug = info


class _BotFactice(DispatchMixin):
    bot_id = "sugar"
    bot_label = "Sugar"
    personality_prompt = "tu es Sugar"
    system_prompt_provider = None
    key_manager = object()
    mistral_client = groq_client = nvidia_client = None

    def __init__(self):
        self.logger = _Journal()

    async def _canal_en_direct(self, chan):
        return True

    async def _jeu_en_cours(self):
        return None

    async def _fiche_du_jeu(self):
        return None


@pytest.fixture
def bot(monkeypatch):
    """Un bot dont le modele rend, dans l'ordre, les textes de `bot.textes`."""
    import shared.llm_cascade as cascade
    b = _BotFactice()
    b.textes, b.appels = [], 0
    t = [0.0]
    b.horloge = t
    monkeypatch.setattr("shared.twitch.dispatch.time.time", lambda: t[0])

    async def _faux(**kwargs):
        b.appels += 1
        return b.textes.pop(0) if b.textes else None
    monkeypatch.setattr(cascade, "generate_response", _faux)
    return b


def _annonce(b):
    return asyncio.run(b._generate_link_line("discord", "discord", URL))


def test_5_le_cas_du_15_12_la_deuxieme_combien_d_heures_cede_a_la_reserve(bot):
    bot._reserve_de_lien().noter(CLE, HORS_LA_LOI, HIER)    # un autre soir
    bot.textes = [HEURES_1, HEURES_2]
    assert _annonce(bot) == f"{HEURES_1} {URL}"              # neuve : envoyee
    bot.horloge[0] = 901.0
    assert _annonce(bot) == f"{HORS_LA_LOI} {URL}"           # debut deja lu : la reserve
    assert bot.appels == 2                                   # et pas d'essai 2
    assert any("(tirée de la réserve) écrite par le bot : " + HORS_LA_LOI in l
               for l in bot.logger.lignes)


def test_6_une_panne_franche_prend_la_reserve_au_lieu_du_gabarit_fixe(bot):
    bot._reserve_de_lien().noter(CLE, CHOIX, HIER)
    bot.textes = [None]
    assert _annonce(bot) == f"{CHOIX} {URL}"
    assert bot.appels == 1


def test_7_sans_candidate_en_reserve_la_phrase_du_jour_part_comme_avant(bot):
    bot.textes = [HEURES_1, HEURES_2]
    assert _annonce(bot) == f"{HEURES_1} {URL}"
    bot.horloge[0] = 901.0
    # Meme debut, mais la reserve n'a rien d'autre : avant la SUITE 23, elle partait aussi.
    assert _annonce(bot) == f"{HEURES_2} {URL}"
    assert bot.appels == 2


# ─── 8 : le branchement en production ────────────────────────────────────────

def test_8_le_vrai_twitchchat_persiste_sa_reserve_dans_data_dir():
    # Les faux bots (tests, sonde) n'ont pas de chemin : reserve en memoire, pas de fuite
    # d'un test a l'autre par le DATA_DIR commun de la session.
    code = (RACINE / "shared/twitch_chat.py").read_text(encoding="utf-8")
    assert 'self.chemin_reserve_lien = os.path.join(DATA_DIR, f"twitch_phrases_lien_{bot_id}.json")' in code
    assert getattr(_BotFactice(), "chemin_reserve_lien", None) is None


# ─── 9 : l'amorce depuis les journaux ────────────────────────────────────────

def _ligne(heure, bot_id, phrase, jeu="Un Jeu"):
    return (f"{heure} | INFO    | ✨ [TWITCH_CHAT:{bot_id}] Phrase de lien !discord (jeu : {jeu}) "
            f"(type : chiffre) écrite par le bot : {phrase}")


def test_9_l_amorce_ne_prend_que_les_phrases_intactes_depuis_la_date(tmp_path, monkeypatch):
    import tools.amorcer_reserve_lien as amorce
    logs, data = tmp_path / "logs", tmp_path / "data"
    logs.mkdir()
    data.mkdir()
    (logs / "sugar_2026-11-10.log").write_text(_ligne("21:00:00", "sugar", HEURES_2) + "\n", encoding="utf-8")
    (logs / "sugar_2026-11-20.log").write_text("\n".join([
        _ligne("21:00:00", "sugar", HORS_LA_LOI),
        _ligne("21:15:00", "sugar", "Vous avez préféré les chevaux ? » Venez sur Discord."),  # « » » parasite
        _ligne("21:30:00", "johnny", CHOIX),                                                  # pas ce bot
        _ligne("00:10:00", "sugar", HEURES_1),                                                # le 21/11
    ]) + "\n", encoding="utf-8")

    trouvees = amorce.phrases_des_journaux("sugar", date(2026, 11, 16), logs)
    assert list(trouvees) == ["discord|Un Jeu"]
    assert set(trouvees["discord|Un Jeu"]) == {HORS_LA_LOI, HEURES_1}
    assert trouvees["discord|Un Jeu"][HEURES_1] > trouvees["discord|Un Jeu"][HORS_LA_LOI]

    # Une reserve deja la est completee, jamais ecrasee.
    chemin = data / "twitch_phrases_lien_sugar.json"
    ReserveDeLien(str(chemin)).noter("discord|Un Jeu", CHOIX, 0.0)
    monkeypatch.setenv("DATA_DIR", str(data))
    monkeypatch.setattr(amorce.rapport_live, "LOGS", logs)
    assert amorce.main(["--ecrire"]) == 0
    phrases = {e["phrase"] for e in json.loads(chemin.read_text(encoding="utf-8"))["cles"]["discord|Un Jeu"]}
    assert phrases == {CHOIX, HORS_LA_LOI, HEURES_1}
