"""Le filtre ToS lisait un « vous » SUJET comme la cible d'une menace.

Live du 2026-12-03 (Red Dead Redemption II, heures UTC). A 22:44:02 l'annonce auto
`!discord` de Sugar sort du modele : « Combien de chevaux avez-vous abattus en ce jeu, par
accident comme par choix ? Venez nous livrer vos scores… sur Discord. 🐎 ». Le filtre de
sortie lit « vous abattus » comme « je vais vous abattre » et remplace TOUTE la replique,
lien compris, par une replique anti-provocation : « Cette conversation commence a devenir
sterile. » — tombee en plein ban d'un viewer, elle a eu l'air de commenter le drame. Et le
journal du bot n'en disait rien : l'avertissement partait vers un logger sans fichier.

Trois verrous :
- un « vous » colle au verbe par un trait d'union (« avez-vous ») ou suivi d'un verbe en
  -ez (« vous fumez ») est le SUJET de la phrase, jamais sa cible ;
- le remplacement s'ecrit dans le journal DU BOT (celui que `send_chat_safe` recoit) ;
- une phrase de lien que le filtre changerait est REJETEE (seconde chance, puis gabarit
  fixe) : une invitation ne sort jamais sous la forme d'une replique de repli.
"""
import asyncio
import logging
import types

import pytest

from shared.twitch import sanitize
from shared.twitch.sanitize import sanitize_twitch_output, send_chat_safe
from shared.twitch.dispatch import DispatchMixin


PHRASE_DU_LIVE = ("Combien de chevaux avez-vous abattus en ce jeu, par accident comme par "
                  "choix ? Venez nous livrer vos scores… sur Discord. 🐎")


@pytest.mark.parametrize("phrase", [
    PHRASE_DU_LIVE,
    "Avez-vous tué Dutch ?",
    "Avez-vous planté votre camp ici ?",
    "Avez-vous descendu la rivière ?",
    "Pourquoi laissez-vous tuer vos chevaux ?",
    "Vous fumez trop, cowboy.",
])
def test_un_vous_SUJET_passe_intact(phrase):
    assert sanitize_twitch_output(phrase, bot_id="sugar") == phrase


@pytest.mark.parametrize("menace", [
    "Je vais vous abattre.",
    "Je vous abats.",
    "Je t'abats.",
    "Je vais vous tuer.",
    "On va vous défoncer.",
    "Je vous bute.",
    "Je te descends.",
    "Je vais t'égorger, sale chien",
])
def test_une_vraie_menace_reste_filtree(menace):
    assert sanitize_twitch_output(menace, bot_id="sugar") != menace


def test_le_remplacement_va_au_journal_DU_BOT(caplog):
    journal = logging.getLogger("essai_tos_sugar")
    with caplog.at_level(logging.WARNING, logger="essai_tos_sugar"):
        sanitize_twitch_output("Je vais vous abattre.", bot_id="sugar", logger=journal)
    assert any(r.name == "essai_tos_sugar" and "TWITCH_SAFETY:sugar" in r.getMessage()
               for r in caplog.records)


def test_send_chat_safe_passe_SON_journal_au_filtre(caplog, monkeypatch):
    monkeypatch.setattr(sanitize, "_mode_test_actif", lambda bot_id: False)
    journal = logging.getLogger("essai_tos_envoi")
    envoyes = []

    class _FauxWS:
        async def send_str(self, texte):
            envoyes.append(texte)

    with caplog.at_level(logging.INFO, logger="essai_tos_envoi"):
        asyncio.run(send_chat_safe(_FauxWS(), "essai_tos", "Je vais vous abattre.",
                                   bot_id="sugar", logger=journal))
    assert len(envoyes) == 1
    assert any(r.name == "essai_tos_envoi" and "TWITCH_SAFETY:sugar" in r.getMessage()
               for r in caplog.records)


def _bot(sorties):
    """Un bot dont l'appel au modele rend `sorties`, dans l'ordre."""
    class Faux(DispatchMixin):
        bot_id = "sugar"
        bot_label = "Sugar"
        channels = []
        client_id = client_secret = None
        key_manager = object()
        mistral_client = groq_client = None
        personality_prompt = "fiche"
        system_prompt_provider = None
        logger = types.SimpleNamespace(
            debug=lambda *a, **k: None, info=lambda *a, **k: None,
            warning=lambda *a, **k: None, error=lambda *a, **k: None)

    f = Faux()
    restant = list(sorties)
    f.appels = 0

    async def faux_appel(instruction, system_prompt, cmd):
        f.appels += 1
        return restant.pop(0) if restant else None

    f._ecrire_phrase_de_lien = faux_appel
    return f


def _lancer(bot):
    return asyncio.run(bot._generate_link_line("discord", "le serveur", "https://x.y"))


def test_la_phrase_du_live_sort_AVEC_son_lien():
    bot = _bot([PHRASE_DU_LIVE])
    assert _lancer(bot) == f"{PHRASE_DU_LIVE} https://x.y"
    assert bot.appels == 1


def test_une_phrase_que_le_filtre_changerait_est_RATTRAPEE():
    bot = _bot(["Venez sur Discord, sinon je vais vous abattre. 🐎",
                "Viens rire avec nous. 🍬"])
    assert _lancer(bot) == "Viens rire avec nous. 🍬 https://x.y"
    assert bot.appels == 2


def test_deux_phrases_filtrees_rendent_la_main_au_gabarit_fixe():
    bot = _bot(["Venez sur Discord, sinon je vais vous abattre. 🐎",
                "Rejoignez-nous ou je vous bute."])
    assert _lancer(bot) is None
    assert bot.appels == 2
