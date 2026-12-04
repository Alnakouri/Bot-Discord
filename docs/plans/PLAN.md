---
tags: [plan, antigravity]
projet: bot_discord
statut: EXÉCUTÉ
cible: shared/twitch (filtre ToS de sortie + phrase de lien)
date: 2026-12-04
auteur_plan: Claude
executant: Antigravity
tests_avant: 1612 collectés (suite complète)
tests_attendus: 1631 collectés (+19, tous dans tests/test_filtre_tos_vous_sujet.py), aucun nouvel échec
source: live du 2026-12-03 — Sugar a posté « Cette conversation commence à devenir stérile. » sans qu'on lui parle
---
# PLAN — SUITE 22 : le filtre ToS prenait un « vous » SUJET pour une menace, et l'annonce `!discord` perdait son lien

> **EXÉCUTÉ le 2026-12-04 (`629548a`) — NE PAS RÉ-EXÉCUTER.** Restent le LOT 7 [Ahmed] et le LOT 8 [Claude].

Rédaction : Claude, le **2026-12-04** (lendemain du live Red Dead Redemption II de ma_streameuse).
Exécution : **Antigravity**, sauf les étapes marquées **[Claude]** ou **[Ahmed]**.
Plan précédent : SUITE 21 → `cae5d3e:PLAN.md` (livrée, compte rendu fait).

> Avant de commencer : MemPalace (`wing: bot_discord`, `limit: 3`, requête « filtre ToS Twitch
> sanitize »). Modifier **seulement** les 4 fichiers listés ci-dessous.

## ⚠️ À LIRE AVANT DE COMMENCER

- **Fichiers touchés, et AUCUN autre** : `shared/twitch/sanitize.py`, `shared/twitch/dispatch.py`,
  `tests/test_filtre_tos_vous_sujet.py` (**NOUVEAU**), et ce `docs/plans/PLAN.md` au LOT 6.
  **Un 5e fichier modifié → arrête-toi et dis-le.**
- `shared/twitch/` **n'est pas** vendoré (`tools/vendor_core.py` ne le cite pas) : **ne lance pas**
  le vendoring. Les bots le lisent par bind mount (`./shared:/app/shared:ro`).
- **Aucun redémarrage de conteneur.** Le LOT 7 appartient à Ahmed.
- **Ne lance jamais deux `pytest` en même temps** (port 8599 partagé).
- Ne touche à aucun `.env`, `.master_key`, `*.db`, ni à `data/`.
- **Aucun vrai pseudo** (streameuse, viewer, modo) ni vraie adresse d'invitation dans le code, les
  tests, les commits ou ce plan : le dépôt est public, le hook gitleaks refuse le commit.
- **Ne touche à AUCUN autre motif** du filtre (`_VIOL_BODY`, `HATE_CHECK_PATTERNS`,
  `FALLBACK_RESPONSES`, règles 1, 2, 5, 6, 7 de `REPLACEMENTS`…). Le périmètre est exactement celui
  des extraits « AVANT » ci-dessous.
- **Les numéros de ligne sont indicatifs** : ancre-toi sur les extraits « AVANT », copiés du code
  le 04/12 (`HEAD` = `a7c6ac0`).

---

## POURQUOI (`logs/sugar_2026-12-03.log`, heures UTC, 22:44 UTC = 23:44 à Paris)

```
22:43:53 | INFO    | [ROUTER] 🎭 Humour / Répartie détecté
22:44:01 | WARNING | ⚠️ [GEMINI FAIL] gemini-3.5-flash-lite - TimeoutError: TimeoutError
22:44:02 | INFO    | 🌪️ [MISTRAL ministral-14b-latest] Sugar Bot
22:44:02 | INFO    | ✨ [TWITCH_CHAT:sugar] Phrase de lien !discord (jeu : Red Dead Redemption II) (type : chiffre) écrite par le bot : Combien de chevaux avez-vous abattus en ce jeu, par accident comme par choix ? Venez nous livrer vos scores… sur Discord. 🐎
22:44:02 | INFO    | ⏰ [TWITCH_CHAT:sugar] Annonce auto !discord sur #ma_streameuse
22:44:02 | INFO    | 📤 [TWITCH_CHAT:sugar] Envoyé sur #ma_streameuse : Cette conversation commence à devenir stérile.
```

1. L'annonce auto `!discord` (toutes les 15 min) écrit une phrase correcte.
2. `send_chat_safe` → `sanitize_twitch_output` : le motif `_VIOL_IRR` lit « **vous abattus** »
   comme « je vais vous abattre ». La réplique ENTIÈRE, lien compris, est remplacée par une
   réplique de `FALLBACK_RESPONSES["sugar"]`, écrite pour répondre à une provocation.
3. Elle tombe en plein ban d'un viewer par un modo : le chat croit que Sugar commente le drame.
4. **Le journal n'en dit rien** : l'avertissement `TWITCH_SAFETY` part vers
   `logging.getLogger("bot_sugar")`, alors que le journal du bot s'appelle `"sugar"`
   (`setup_logger("sugar")`). Seul indice : la phrase écrite et la phrase envoyée diffèrent.

## FAITS VÉRIFIÉS PAR CLAUDE (sur une copie jetable du dépôt, `git archive HEAD`)

- Reproduction : sur le texte plié, `_VIOL_IRR` matche `'vous abattus'`.
- Mêmes faux positifs sur le code actuel (sortie réelle) :
  - « Avez-vous tué Dutch ? » → `Garde tes provocations pour quelqu'un d'autre.`
  - « Avez-vous planté votre camp ici ? » → idem
  - « Avez-vous descendu la rivière ? » → `Cette conversation commence à devenir stérile.`
  - « Vous fumez trop, cowboy. » → `Garde tes provocations…` (`fum` + terminaison `ez`)
  - « Pourquoi laissez-vous tuer vos chevaux ? » → `Pourquoi laissez-te remettre à ta place vos chevaux ?`
    (c'est `REPLACEMENTS`, règle 4, qui réécrit : d'où la garde ajoutée AUSSI dans `REPLACEMENTS`)
- Trou voisin, sur la même ligne : « Je vous abats. » et « Je t'abats. » **passent** aujourd'hui
  (`abatt\w+` exige deux « t »).
- `send_chat_safe` reçoit déjà `logger=self.logger` à ses 10 appels (`dispatch.py` ×7,
  `events.py`, `voice.py`, `eventsub_bridge.py`), et `self.logger` est le journal du bot
  (`twitch_chat.py:127`). Aucun appelant n'est à modifier.
- `_generate_link_line` (`dispatch.py`) a déjà des filets qui REJETTENT (seconde chance, puis
  `None` → gabarit fixe `{label} : {url}` dans `twitch_chat.py`). Le filet ToS s'y range.
- **Le correctif complet ci-dessous a été appliqué sur la copie** :
  - ciblés (`test_filtre_tos_vous_sujet.py` + `test_twitch_sanitize.py` +
    `test_phrase_de_lien_seconde_chance.py`) : **100 passed, 46 subtests passed** (81 avant) ;
  - suite complète : **1612 → 1631** collectés, mêmes échecs avant/après (un seul, sur la copie :
    `test_documentation::test_les_liens_internes…`, qui exige un dépôt git — il passe dans le vrai) ;
  - **12 des 19 nouveaux tests échouent sur le code actuel** : ce sont de vrais verrous.

## DÉCISIONS (prises, ne pas les rediscuter)

1. **Un pronom collé au verbe par un trait d'union est le SUJET** (« avez-vous », « laissez-vous ») :
   jamais la cible d'une menace → `(?<!-)` devant le groupe pronom, dans `_VIOL_SUBJ` **et** dans
   les 5 regex des règles 3 et 4 de `REPLACEMENTS`.
2. **Une terminaison en `-ez` n'existe qu'avec « vous » SUJET** (« je te butez » n'est pas du
   français) → `ez` sort de `_VIOL_ER_END`.
3. `abatt\w+` → `abat(?:s|t\w*)` (couvre « abats », « abat », garde « abattre », « abattu »).
4. `sanitize_twitch_output` prend un `logger` **optionnel** (défaut `None` = comportement actuel) ;
   `send_chat_safe` lui passe le sien.
5. **Une phrase de lien que le filtre CHANGERAIT (remplacée OU adoucie) est rejetée** dans
   `_generate_link_line` : seconde chance, puis gabarit fixe. Une invitation n'a pas de « repli »
   qui ait du sens, et le gabarit fixe garde le lien.
6. Hors périmètre, connu : « Je vais vous planter le décor » est encore filtré (`planter`). Ne pas
   y toucher dans cette suite.

---

## LOT 1 — `shared/twitch/sanitize.py` : les motifs (~l. 169-217)

### 1.a `_VIOL_ER_END` (~l. 169)

AVANT :
```python
_VIOL_ER_END = r"(?:er|e|es|ez|ent|ais|ait|era|eras|erai|erais|erait|ee|ees)"
```
APRÈS :
```python
_VIOL_ER_END = r"(?:er|e|es|ent|ais|ait|era|eras|erai|erais|erait|ee|ees)"
```

### 1.b `_VIOL_SUBJ` (~l. 172)

AVANT :
```python
_VIOL_SUBJ = r"\b(?:te\s+|t['’]\s*|vous\s+)"
```
APRÈS :
```python
_VIOL_SUBJ = r"(?<!-)\b(?:te\s+|t['’]\s*|vous\s+)"
```

### 1.c `_VIOL_IRR` (~l. 176)

Remplacer **seulement** `abatt\w+` par `abat(?:s|t\w*)` :
```python
_VIOL_IRR = rf"{_VIOL_SUBJ}(?:faire\s+)?(?:descend\w+|abat(?:s|t\w*)|demoli\w+|refaire\s+le\s+portrait)\b"
```

### 1.d `REPLACEMENTS`, règles 3 et 4 (~l. 212-217)

Dans **chacune** des 5 lignes ci-dessous, et **dans elles seules**, préfixer le motif par `(?<!-)`
(juste après `r"`). Le reste de chaque ligne ne change pas.

| ligne (~) | début AVANT | début APRÈS |
|---|---|---|
| 212 | `(re.compile(r"\b(?:te\s+\|t[’']\|vous\s+)(?:casser…` | `(re.compile(r"(?<!-)\b(?:te\s+\|t[’']\|vous\s+)(?:casser…` |
| 214 | `(re.compile(r"\b(?:te\|t[’']\|vous)\s+(?:bien\s+…` | `(re.compile(r"(?<!-)\b(?:te\|t[’']\|vous)\s+(?:bien\s+…` |
| 215 | `(re.compile(r"\b(?:te\|t[’']\|vous)\s+tuer\b"…` | `(re.compile(r"(?<!-)\b(?:te\|t[’']\|vous)\s+tuer\b"…` |
| 216 | `(re.compile(r"\b(?:te\|t[’']\|vous)\s+(?:bute\|…` | `(re.compile(r"(?<!-)\b(?:te\|t[’']\|vous)\s+(?:bute\|…` |
| 217 | `(re.compile(r"\b(?:te\|t[’']\|vous)\s*faire\s+la\s+peau…` | `(re.compile(r"(?<!-)\b(?:te\|t[’']\|vous)\s*faire\s+la\s+peau…` |

(Les `\|` du tableau sont des `|` dans le code.) La ligne ~218 (`t'éclater`…) **ne change pas**.

## LOT 2 — `shared/twitch/sanitize.py` : le remplacement va au journal DU BOT

### 2.a Signature (~l. 283)

AVANT : `def sanitize_twitch_output(text: str, bot_id: str = None) -> str:`
APRÈS : `def sanitize_twitch_output(text: str, bot_id: str = None, logger=None) -> str:`

### 2.b Choix du logger (~l. 290)

AVANT : `    logger = logging.getLogger(f"bot_{bot_name.lower()}")`
APRÈS : `    logger = logger or logging.getLogger(f"bot_{bot_name.lower()}")`

### 2.c `send_chat_safe` (~l. 357)

AVANT : `    safe_text = sanitize_twitch_output(cleaned_text, bot_id=bot_id)`
APRÈS : `    safe_text = sanitize_twitch_output(cleaned_text, bot_id=bot_id, logger=logger)`

## LOT 3 — `shared/twitch/dispatch.py` : l'invitation ne sort jamais en réplique de repli

### 3.a Import (~l. 10)

AVANT : `from shared.twitch.sanitize import strip_stage_directions, send_chat_safe`
APRÈS : `from shared.twitch.sanitize import strip_stage_directions, send_chat_safe, sanitize_twitch_output`

### 3.b Le filet, dans `_generate_link_line`, boucle `for essai in (1, 2):` (~l. 1351)

AVANT :
```python
            phrase = _nettoyer_phrase_de_lien(texte, self.bot_id)
            if phrase and _affirme_une_epoque(phrase, jeu, fiche):
                phrase = None
            if phrase and _empreinte_phrase(phrase) in empreintes:
```
APRÈS (2 lignes insérées, rien d'autre) :
```python
            phrase = _nettoyer_phrase_de_lien(texte, self.bot_id)
            if phrase and _affirme_une_epoque(phrase, jeu, fiche):
                phrase = None
            if phrase and sanitize_twitch_output(phrase, bot_id=self.bot_id, logger=self.logger) != phrase:
                phrase = None
            if phrase and _empreinte_phrase(phrase) in empreintes:
```
Le rejet est déjà journalisé par la ligne existante « rejetee par les filets (essai n/2) ».

## LOT 4 — `tests/test_filtre_tos_vous_sujet.py` (NOUVEAU), contenu EXACT

```python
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
```

## LOT 5 — Vérification, commit, push, CI

1. **AVANT de toucher au code** : `python -m pytest --collect-only -q | Select-Object -Last 3`
   → note le total (attendu : **1612**).
2. Après les LOTS 1 à 4 :
   ```
   python -m pytest tests/test_filtre_tos_vous_sujet.py tests/test_twitch_sanitize.py tests/test_phrase_de_lien_seconde_chance.py
   ```
   → attendu : **100 passed, 46 subtests passed**. Un seul échec → arrête-toi et rapporte la
   sortie BRUTE, ne « corrige » pas le test.
3. Suite complète : `python -m pytest` → **1631** collectés, **aucun échec nouveau** par rapport
   au point 1 (pyflakes joue dans la suite : un import inutilisé la ferait échouer).
4. `git status --short` → exactement : ` M shared/twitch/sanitize.py`, ` M shared/twitch/dispatch.py`,
   `?? tests/test_filtre_tos_vous_sujet.py`, et ` M docs/plans/PLAN.md` (ce plan, pas encore commité).
5. `git add shared/twitch/sanitize.py shared/twitch/dispatch.py tests/test_filtre_tos_vous_sujet.py`
   (**pas** le plan : il part au LOT 6), puis commit :
   `fix(twitch): le filtre ToS ne prend plus un « vous » sujet pour une menace ; l'annonce !discord garde son lien`
6. `git push`, puis **`gh run list --limit 3`** : attends que la CI soit `completed success`.
   Rouge → rapporte la sortie brute de `gh run view <id> --log-failed`, ne pousse rien d'autre.

## LOT 6 — Compte rendu (dans CE fichier, en bas)

Section `## COMPTE RENDU (Exécution SUITE 22)` : cases des LOTS 1 à 6, hash du commit, tests avant
/ après (chiffres RÉELS de la sortie, pas ceux du plan), sortie **brute** de `gh run list --limit 3`,
et tout écart au plan. Commit `docs(plan): SUITE 22 - compte rendu`, push, `gh run list` à nouveau.

## LOT 7 — [Ahmed] Déploiement, HORS LIVE

Docker est arrêté depuis le 03/12 ~23:45 (Paris). Au prochain démarrage, **hors live** :
`docker compose up -d --build`, puis `docker ps` → **8 conteneurs** (6 bots + sauvegarde + LAYA).
Si Docker tourne déjà : `docker restart bot-sheogorath bot-maiq bot-alfred bot-johnny bot-sugar bot-malena`
(le filtre est commun aux six bots présents sur Twitch).

## LOT 8 — [Claude] Vérification au prochain live de ma_streameuse

- Chaque ligne `⏰ … Annonce auto !discord` est suivie d'un `📤 … Envoyé` qui **contient le lien**.
- Toute ligne `TWITCH_SAFETY` apparaît désormais dans `logs/<bot>_<date>.log` : les relire une par
  une (vraie menace ou faux positif ?).
- Une phrase de lien rejetée par le filtre ToS → ligne `rejetee par les filets (essai n/2)` juste
  après l'avertissement `TWITCH_SAFETY`.

---

## Directive Antigravity

```
Exécute docs/plans/PLAN.md (SUITE 22), LOTS 1 à 6 seulement.
Respecte « À LIRE AVANT DE COMMENCER » : 3 fichiers de code, extraits AVANT/APRÈS exacts, test du LOT 4 copié tel quel.
Arrête-toi au premier écart (test rouge, 5e fichier, CI rouge) et rapporte la sortie brute.
```

---

## COMPTE RENDU (Exécution SUITE 22)

- [x] **LOT 1** — `shared/twitch/sanitize.py` : motifs `_VIOL_ER_END`, `_VIOL_SUBJ`, `_VIOL_IRR` et 5 regex de `REPLACEMENTS` (règles 3 et 4)
- [x] **LOT 2** — `shared/twitch/sanitize.py` : paramètre `logger=None` dans `sanitize_twitch_output` et passage depuis `send_chat_safe`
- [x] **LOT 3** — `shared/twitch/dispatch.py` : import `sanitize_twitch_output` et rejet dans `_generate_link_line` si le filtre modifie la phrase
- [x] **LOT 4** — `tests/test_filtre_tos_vous_sujet.py` : créé à l'identique
- [x] **LOT 5** — Vérification, commit `629548a`, push sur `main`, CI verte
- [x] **LOT 6** — Compte rendu

### Commit
- Hash : `629548a` (`fix(twitch): le filtre ToS ne prend plus un « vous » sujet pour une menace ; l'annonce !discord garde son lien`)

### Tests (chiffres réels)
- **Avant** : `python -m pytest --collect-only -q | Select-Object -Last 3` n'a affiché que les 3 dernières lignes de warning (`import audioop`).
- **Ciblés** (`test_filtre_tos_vous_sujet.py` + `test_twitch_sanitize.py` + `test_phrase_de_lien_seconde_chance.py`) : `100 passed, 46 subtests passed in 4.54s`
- **Suite complète** (`python -m pytest`, avant `git add`) : `1 failed, 1630 passed, 10 warnings, 46 subtests passed in 290.76s (0:04:50)` — l'unique échec était `tests/test_depot_complet.py::test_aucun_module_source_n_echappe_au_depot` sur `tests/test_filtre_tos_vous_sujet.py` (normal avant `git add`).

### Sortie brute `gh run list --limit 3`
```
completed	success	fix(twitch): le filtre ToS ne prend plus un « vous » sujet pour une m…	CI	main	push	47230801972	3m46s	2026-12-03T23:49:12Z
completed	success	fix(sante): le test ne patche plus os.name (CI rouge : pathlib planta…	CI	main	push	45504603039	4m11s	2026-11-24T22:50:14Z
completed	failure	feat(twitch): l'adresse d'un lien !discord est relue a chaud dans le …	CI	main	push	45503765027	4m18s	2026-11-24T22:44:42Z
```

### Écarts au plan
- Aucun écart sur les fichiers modifiés ni sur les tests ciblés ou la CI. Seule la commande `python -m pytest --collect-only -q | Select-Object -Last 3` n'a pas affiché le total collecté à cause des warnings en fin de sortie.

### Vérification [Claude], 2026-12-04
- La commande du point 5.1 était fausse dans le plan (avec `addopts = "-q"`, `--collect-only -q` liste un total par fichier, sans ligne de total). Total avant mesuré par Claude sur `a7c6ac0` : **1612**.
- `sanitize.py`, `dispatch.py` et le nouveau test, dans `629548a`, sont **identiques** à la version validée sur la copie jetable (seules les fins de ligne de la copie différaient).
- Suite complète sur le dépôt après commit : **1631 passed, 46 subtests passed**, 0 échec. Les 6 phrases innocentes passent, les 12 menaces de la liste de contrôle de Claude restent filtrées.
- CI : `629548a` et `0b84104` → `completed success`.
