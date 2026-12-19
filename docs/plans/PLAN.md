---
tags: [plan, antigravity]
projet: bot_discord
statut: EXÉCUTÉ
cible: tools/rapport_live.py (dates des journaux) + shared/twitch (réserve des phrases de lien)
date: 2026-12-16
auteur_plan: Claude
executant: Antigravity
tests_avant: 1655 collectés (suite complète, HEAD da033b7)
tests_attendus: 1659 après la PARTIE A (+4), 1670 après la PARTIE B (+11), aucun nouvel échec
source: relecture du live du 2026-12-15 — le rapport rangeait la fin des lives dans la veille, et Sugar reposait trois fois « Combien d'heures… » ; décisions d'Ahmed du 16/12 (réserve de phrases, amorcée depuis le 16/11)
---
# PLAN — SUITE 23 : le rapport date ses lignes, et Sugar ne repose plus ses questions (réserve de phrases)

> **EXÉCUTÉ le 2026-12-16 (`bdea77b`, `b748609`) — NE PAS RÉ-EXÉCUTER.** LOT 12 fait le 17/12. LOT 13 validé le 19/12 sur un live Red Dead Redemption II (voir la fin du plan). **SUITE 23 close.**

Rédaction : Claude, le **2026-12-16** (lendemain du live Red Dead Redemption II de ma_streameuse).
Exécution : **Antigravity**, LOTS 1 à 11. Les LOTS 12 **[Ahmed]** et 13 **[Claude]** ne sont pas pour toi.
Plan précédent : SUITE 22 → `0210bd0:docs/plans/PLAN.md` (livrée, vérifiée).

> Avant de commencer : MemPalace (`wing: bot_discord`, `limit: 3`, requête « phrase de lien
> anti-redite réserve »). Deux parties, **deux commits** : la PARTIE A (LOTS 1-3) est commitée et
> poussée, CI verte, AVANT de commencer la PARTIE B (LOTS 4-10).

## ⚠️ À LIRE AVANT DE COMMENCER

- **Fichiers touchés, et AUCUN autre** :
  - PARTIE A : `tools/rapport_live.py`, `tests/test_rapport_live.py`.
  - PARTIE B : `shared/twitch/reserve_lien.py` (**NOUVEAU**), `shared/twitch/dispatch.py`,
    `shared/twitch_chat.py`, `tools/rapport_live.py`, `tools/amorcer_reserve_lien.py` (**NOUVEAU**),
    `tests/test_reserve_lien.py` (**NOUVEAU**), `tests/test_rapport_live.py`.
  - Et ce `docs/plans/PLAN.md` au LOT 11. **Un fichier de plus → arrête-toi et dis-le.**
- **Ne touche PAS à `shared/bot_logger.py`** (vendoré dans 7 copies, sert aux 6 bots).
- `shared/twitch/`, `shared/twitch_chat.py` et `tools/` **ne sont pas** vendorés
  (`tools/vendor_core.py` ne les cite pas) : **ne lance pas** le vendoring.
- **Aucun conteneur à redémarrer, rien à écrire dans `data/` ni dans `logs/`.** Le script
  d'amorçage du LOT 8 est **écrit et testé**, mais **jamais lancé** par toi : c'est le LOT 12 d'Ahmed.
- **Ne lance jamais deux `pytest` en même temps** (port 8599 partagé).
- Ne touche à aucun `.env`, `.master_key`, `*.db`.
- **Aucun vrai pseudo** (streameuse, viewer) dans le code, les tests, les commits ou ce plan : le
  dépôt est public, le hook gitleaks refuse le commit.
- **Compter les tests** : `python -m pytest --collect-only -q -o addopts="" | Select-Object -Last 1`
  (sans `-o addopts=""`, il n'y a pas de ligne de total).
- **Les numéros de ligne sont indicatifs** : ancre-toi sur les extraits « AVANT », copiés du code le
  16/12 (`HEAD` = `da033b7`). Les fichiers NOUVEAUX sont à recopier **tels quels**.

---

# PARTIE A — le rapport de fin de live date ses lignes

## A — POURQUOI

`shared/bot_logger.py:363` nomme le journal **au démarrage du processus** :

```python
log_filename = os.path.join(log_dir, f"{bot_name}_{datetime.now().strftime('%Y-%m-%d')}.log")
```

Donc `logs/sugar_2026-11-02.log` va de **19:37:57 le 02/11 à 00:38:05 le 03/11**, et
`logs/sugar_2026-11-03.log` (bot redémarré le 03/11 à 22:14) contient :

```
00:00:42 | INFO    | 🕛 [TWITCH_CHAT:sugar] Passage à un nouveau jour (2026-11-04). Mise à jour du profil...
```

Un bot qui ne redémarre pas écrit même **le live du lendemain** dans le fichier de la veille.

`tools/rapport_live.py` (`49ecefc`) suppose l'inverse : « fichier du jour J = lignes du jour J ».
Pour la journée J, il lit les fichiers J et J+1 et :

1. **perd la fin du live J** : les lignes 00:xx du fichier J (vraiment J+1 00:xx) tombent avant
   06:00 et sont jetées ;
2. **range cette fin dans la journée J-1** : lues depuis le fichier J avec un décalage de 24 h,
   elles entrent dans la fenêtre de J-1 ;
3. **ne voit rien** d'un live écrit dans le fichier d'un processus démarré plus tôt.

Mesure du 16/12 : **21 envois Twitch de Sugar**, dans **11 journaux**, sont écrits après minuit dans
leur fichier. Effet visible sur les vrais journaux (sortie de `HEAD`) :

| journée | `HEAD` (faux) | correctif (vérifié) |
|---|---|---|
| 2026-11-01 | gabarit fixe à `23:20:19, 00:34:38` ← le `00:34:38` vient du fichier du 02/11 | `23:20:19, 00:08:11` (sa propre fin de live) |
| 2026-11-02 | 10 envois, 3 gabarits fixes, une **fausse redite** (une phrase du 02/11 appariée à une du 04/11, deux lives différents) | 12 envois, 4 gabarits fixes (dont `00:34:38`), aucune redite |
| 2026-11-03 | 5 envois | 6 envois |
| 2026-12-15 | 8 envois, 7 annonces, 0 gabarit | identique (live fini à 22:00 UTC) |

## A — FAITS VÉRIFIÉS PAR CLAUDE (sur une copie jetable du dépôt, `git archive HEAD`)

- Le correctif complet ci-dessous a été appliqué sur la copie :
  - `python -m pytest tests/test_rapport_live.py` → **13 passed** (9 avant) ;
  - **2 des 4 nouveaux tests échouent sur `HEAD`** (`…passe_minuit…` et `…n_a_pas_redemarre…`) :
    ce sont de vrais verrous. Les 2 autres sont des garde-fous (recul d'1 s, nom du journal) ;
  - suite complète : **1655 → 1659** collectés ; un seul échec, **propre à la copie** :
    `test_documentation::test_les_liens_internes…` exige un dépôt git (il passe dans le vrai).
    Pyflakes, qui joue dans la suite, passe ;
  - sur les vrais journaux : le tableau ci-dessus ; `journee_par_defaut` en **0,02 s** (cache).
- Aucun fichier `logs/*.log.N` (rotation à 5 Mo) n'existe : 41,7 Mo pour 768 journaux.
- Les 9 tests actuels restent verts **sans être modifiés** : aucun de leurs journaux ne franchit
  minuit, et la première ligne d'un fichier est toujours datée du jour du fichier.

## A — DÉCISIONS (prises, ne pas les rediscuter)

1. **On corrige le lecteur, pas l'écrivain.** `shared/bot_logger.py` est vendoré (7 copies) ;
   le renommage quotidien toucherait les 6 bots pour un besoin d'outil.
2. **La date se reconstruit** : jour du fichier, **+1 jour chaque fois que l'heure recule de plus
   d'une heure** (`RECUL_MINUIT_S = 3600`). En dessous, ce sont deux fils qui se croisent à
   l'écriture dans la même seconde : compter un jour pour 1 s de recul décalerait toute la suite du
   fichier de 24 h. Limite connue, écrite dans l'en-tête : un processus muet 23 h ou plus perd un jour.
3. Pour la journée J, on lit **tous les journaux démarrés de J-15 à J+1** (`JOURS_CHERCHES`, déjà
   défini), chacun parsé **une seule fois** (`functools.lru_cache`, clé = chemin, jour, taille, mtime).
4. Les fichiers tournés `*.log.N` restent ignorés (aucun n'existe).
5. Un test verrouille le **nom** du journal dans `shared/bot_logger.py` : s'il change, le rapport
   dirait « Rien à relire » pour chaque live, sans erreur.

---

## LOT 1 — `tools/rapport_live.py` (4 remplacements)

### 1.1 — En-tête du module (~l. 14-17)

AVANT :
```python
Lecture seule. Les heures sont celles des journaux : UTC (les conteneurs), pas l'heure
de Paris. Une « journee de live » va de 06:00 a 06:00 UTC : un live du soir qui passe
minuit reste d'un seul tenant. Les messages des viewers ne sont jamais recopies, seulement
comptes.
```

APRÈS :
```python
Lecture seule. Les heures sont celles des journaux : UTC (les conteneurs), pas l'heure
de Paris. Une « journee de live » va de 06:00 a 06:00 UTC : un live du soir qui passe
minuit reste d'un seul tenant. Les messages des viewers ne sont jamais recopies, seulement
comptes.

⚠️ Le nom d'un journal est le jour ou le PROCESSUS a demarre (`shared/bot_logger.py`,
`datetime.now()` a l'installation du logger), pas le jour de ses lignes : apres minuit, un
bot ecrit encore dans le fichier de la veille, et dans le meme fichier le lendemain soir
s'il n'a pas redemarre. La v1 de ce script lisait « fichier du jour J = lignes du jour J » :
elle perdait la fin de chaque live passe minuit UTC et la rangeait dans la journee
d'AVANT (mesure du 16/12 : 21 envois de Sugar dans 11 journaux). Les lignes ne portant que l'heure, la date
est reconstruite : le jour du fichier, +1 chaque fois que l'heure recule de plus d'une
heure. Limite connue : un processus muet 23 h d'affilee ou plus perd le compte d'un jour.
```

### 1.2 — Imports (~l. 22-24)

AVANT :
```python
import argparse
import re
import sys
```

APRÈS :
```python
import argparse
import functools
import re
import sys
```

### 1.3 — Constante (~l. 34)

AVANT :
```python
JOURS_CHERCHES = 15
```

APRÈS :
```python
JOURS_CHERCHES = 15
# L'heure qui recule de PLUS que ce seuil, c'est minuit franchi. En dessous, ce sont deux
# fils qui ont journalise dans la meme seconde et se sont croises a l'ecriture : compter un
# jour pour 1 s de recul decalerait toute la suite du fichier de 24 h.
RECUL_MINUIT_S = 3600
```

### 1.4 — `evenements` (~l. 78-93), remplacée ENTIÈREMENT

AVANT :
```python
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
```

APRÈS :
```python
@functools.lru_cache(maxsize=None)
def _lignes_datees(chemin, jour_du_fichier, _taille, _mtime_ns):
    """((datetime, niveau, message), ...) d'un journal, la date reconstruite (cf. en-tete).

    `_taille` et `_mtime_ns` ne servent qu'a la cle du cache : un journal qui grossit est
    relu. Sans ce cache, `journee_par_defaut` relirait chaque fichier jusqu'a 17 fois.
    """
    try:
        texte = chemin.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ()
    jour, precedente, sortie = jour_du_fichier, None, []
    for ligne in texte.splitlines():
        m = _RE_LIGNE.match(ligne)
        if not m:
            continue   # suite d'une trace : la ligne ERROR qui la precede est deja comptee
        s = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        if precedente is not None and s < precedente - RECUL_MINUIT_S:
            jour += timedelta(days=1)
        precedente = s
        sortie.append((datetime.combine(jour, datetime.min.time()) + timedelta(seconds=s),
                       m.group(4), m.group(5)))
    return tuple(sortie)


def evenements(bot, jour, dossier=LOGS):
    """[(secondes depuis jour 00:00, niveau, message)] de jour 06:00 a lendemain 06:00 (UTC).

    Lit tous les journaux demarres de jour-JOURS_CHERCHES a jour+1 : un processus lance
    plus tot peut encore ecrire la journee demandee dans le fichier de son demarrage.
    """
    minuit = datetime.combine(jour, datetime.min.time())
    sortie = []
    for k in range(-JOURS_CHERCHES, 2):
        j = jour + timedelta(days=k)
        chemin = dossier / f"{bot}_{j.isoformat()}.log"
        try:
            st = chemin.stat()
        except OSError:
            continue
        for quand, niveau, message in _lignes_datees(chemin, j, st.st_size, st.st_mtime_ns):
            t = int((quand - minuit).total_seconds())
            if DEBUT_JOURNEE_S <= t < 86400 + DEBUT_JOURNEE_S:
                sortie.append((t, niveau, message))
    sortie.sort(key=lambda e: e[0])   # stable : a la meme seconde, l'ordre du journal
    return sortie
```

Rien d'autre ne change dans ce fichier (`bilan_du_bot`, `journee_par_defaut`, `rapport` appellent
`evenements` avec la même signature et le même format de retour).

## LOT 2 — `tests/test_rapport_live.py` : 4 tests, contenu EXACT

Insérer ce bloc **entre** `test_la_journee_par_defaut_est_la_derniere_ou_un_bot_a_parle` et
`test_un_message_ordinaire_n_est_pas_classe`. Ne modifier aucun test existant.

```python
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
```


## LOT 3 — Vérification et commit de la PARTIE A

1. **AVANT de toucher au code** : `python -m pytest --collect-only -q -o addopts="" | Select-Object -Last 1`
   → attendu : **1655 tests collected**.
2. Après les LOTS 1 et 2 : `python -m pytest tests/test_rapport_live.py` → attendu : **13 passed**.
   Un seul échec → arrête-toi et rapporte la sortie BRUTE, ne « corrige » pas le test.
3. Suite complète : `python -m pytest` → **1659** collectés, **aucun échec nouveau** (pyflakes joue
   dans la suite : un import inutilisé la ferait échouer).
4. Contrôle sur les vrais journaux (lecture seule) :
   `python tools/rapport_live.py 2026-11-01` → la ligne `Gabarit fixe a :` vaut **`23:20:19, 00:08:11`** ;
   `python tools/rapport_live.py 2026-11-02` → **`12 envoyes`** et **`4 au gabarit fixe`**.
5. `git status --short` → exactement ` M tools/rapport_live.py`, ` M tests/test_rapport_live.py`,
   ` M docs/plans/PLAN.md`.
6. `git add tools/rapport_live.py tests/test_rapport_live.py` (**pas** le plan : il part au LOT 11), puis :
   `fix(outils): le rapport de fin de live date les lignes de journal au lieu de croire le nom du fichier`
7. `git push`, puis **`gh run list --limit 3`** : attends `completed success`. Rouge → arrête-toi,
   rapporte la sortie brute de `gh run view <id> --log-failed`, ne commence pas la PARTIE B.

---

# PARTIE B — la réserve des phrases de lien

## B — POURQUOI

Toutes les 15 min, Sugar poste une invitation `!discord` qui pose une question sur le jeu, en
tournant sur trois types (choix, personnage, chiffre). Pour un jeu et un type donnés,
gemini-3.5-flash-lite ne connaît qu'**environ trois phrases**, mot pour mot les mêmes d'un live à
l'autre. Live du 15/12 (heures UTC) :

```
19:49  Combien d'heures ce jeu vous a-t-il volées ? On attend vos comptes sur Discord.
21:02  Combien d'heures avez-vous perdues dans les grands espaces de ce jeu avant de comprendre… ?
21:48  Combien d'heures ce jeu vous a-t-il volées avant que vous ne lâchiez la manette ?
```

Trois empreintes différentes pour l'anti-redite (`_empreinte_phrase` compare la question entière),
une seule question pour qui lit le chat. Et quand l'anti-redite bloque, l'essai 2 refait une phrase
déjà dite **42 fois sur 67** → gabarit fixe `Discord : <lien>`.

Mesures du 16/12 (40 lives de Sugar, un journal = un live) :

- **44 annonces sur 401 au gabarit fixe (11 %)** ; 131 questions dont le début avait déjà servi
  dans le même live ; **37 lives sur 40** touchés.
- Mais la variété existe ENTRE les lives : **105 phrases distinctes** pour Red Dead Redemption II,
  28 débuts différents (médiane : 10 annonces par live, maximum 19). La mémoire de l'anti-redite vit
  en RAM (`deque(maxlen=20)`) et meurt à chaque redémarrage.
- Quatre correctifs « sur le prompt » essayés et **écartés** (18 tirages chacun) : type suivant à
  l'essai 2 (gain marginal) ; liste des questions déjà posées dans l'instruction (nouveau tic :
  11/12 « Combien de fois vos… », types ignorés) ; 6 types au lieu de 3 (les nouveaux s'épuisent
  aussi) ; invitation sans jeu à l'essai 2 (tutoiement, « là-bas », salon inventé).

## B — FAITS VÉRIFIÉS PAR CLAUDE (même copie jetable, PARTIE A déjà appliquée)

- **Rejeu hors ligne des journaux** (aucun appel API), réserve amorcée avec les phrases du 16/11 au
  30/11, lives du 01/12 au 15/12 : **gabarits fixes 4 → 0** sur 37 annonces, **débuts répétés dans
  le live 15 → 0**. Sans amorçage (réserve vide le 16/11) : gabarits 9 → 3, débuts répétés 42 → 13
  sur 102 annonces. Trois mots de début plutôt que quatre : quatre laissaient passer la 2e
  « Combien d'heures » du 15/12.
- **52 des 53** phrases distinctes de Sugar depuis le 16/11 repassent les filets ACTUELS inchangées ;
  la 53e garde un `»` parasite qu'un nettoyeur plus récent enlève → elle est écartée, c'est voulu.
- **Passe de bout en bout** (code de la copie, clé et fiche de Sugar, vraie fiche IGDB de RDR2,
  réserve amorcée, 18 annonces à 6 s) : **18/18 avec phrase, 0 gabarit fixe** malgré un timeout et un
  503 de Gemini pendant la passe, 10 tirées de la réserve, 8 neuves, **18 appels au modèle** (22 pour
  la prod sur la même passe), 1 seul début répété (contre « Combien d'heures » ×4 en prod).
- `python tools/amorcer_reserve_lien.py` sur les vrais journaux (vers un dossier jetable) :
  `sugar : 78 phrases (discord|Red Dead Redemption II : 78)`.
- Tests : les **191** tests des phrases de lien, du rapport et de la réserve passent ; **tous les
  tests existants des phrases de lien passent SANS modification** (réserve vide = comportement
  d'avant). Suite complète : **1670** collectés, **1668 passed, 1 skipped**, un seul échec propre à
  la copie (`test_documentation`, qui exige un dépôt git).
- La session `pytest` partage UN `DATA_DIR` temporaire (`tests/conftest.py:14`) : la persistance
  n'est donc branchée QUE par le constructeur de `TwitchChat` ; les faux bots des tests et la sonde
  gardent une réserve en mémoire, sans fuite d'un test à l'autre.

## B — DÉCISIONS (prises par Ahmed et Claude le 16/12, ne pas les rediscuter)

1. **Une réserve par bot, par commande et par jeu**, persistée dans
   `data/twitch_phrases_lien_<bot>.json` (même modèle que `twitch_viewers_<bot>.json`), écrite par ce
   seul bot, de façon atomique (`.tmp` puis `os.replace`). 200 phrases au plus par clé.
2. **Le début d'une question = ses 3 premiers mots** (`_ouverture_question`). Un début lu dans les
   **6 dernières heures** (`FENETRE_LIVE_S`) est « déjà servi pendant le live ».
3. **La phrase du jour part si elle est NEUVE** : valide, jamais envoyée (empreinte), début pas
   encore lu pendant le live. Sinon, la réserve donne la phrase **lue il y a le plus longtemps**
   dont le début n'a pas servi, **après l'avoir repassée dans les filets actuels** (elle doit en
   sortir inchangée). L'essai 2 n'a lieu que si la réserve n'a rien.
4. **Réserve sans candidate = exactement le comportement d'avant** (la phrase du jour part, l'essai
   2, puis le gabarit fixe).
5. **Une panne franche du modèle prend la réserve** avant le gabarit fixe.
6. **Aucun changement de prompt, ni d'intervalle d'annonce.** L'anti-redite en RAM
   (`MEMOIRE_PHRASES_DE_LIEN`) reste tel quel.
7. **Amorçage depuis le 16/11** (décision d'Ahmed) : les phrases plus anciennes datent d'avant des
   correctifs que les filets ne reconnaissent pas (le tutoiement). Le script complète une réserve
   existante sans l'écraser, et se lance AVANT le redémarrage des bots (LOT 12).
8. **Le rapport compte les redites par DÉBUT de question**, avec la règle importée du bot (pas
   recopiée), et le nombre de phrases tirées de la réserve.

## LOT 4 — `shared/twitch/reserve_lien.py` (NOUVEAU), contenu EXACT

```python
# -*- coding: utf-8 -*-
"""Reserve des phrases de lien deja envoyees par un bot, par commande et par jeu.

⚠️ POURQUOI (SUITE 23, mesure du 2026-12-16). Pour un jeu et un type de question donnes,
gemini-3.5-flash-lite ne connait qu'environ trois phrases, mot pour mot les memes d'un
live a l'autre. Sur 40 lives de Sugar : 44 annonces sur 401 retombaient sur le gabarit
fixe (l'essai 2 refaisait une phrase deja dite 42 fois sur 67), et 37 lives sur 40
reposaient une question au meme debut. La variete existait pourtant ENTRE les lives —
105 phrases distinctes pour Red Dead Redemption II — mais la memoire de l'anti-redite
vivait en RAM et mourait a chaque redemarrage.

La reserve garde chaque phrase ENVOYEE et l'heure de sa derniere diffusion. Quand la
phrase du jour n'est pas neuve, on ressort celle qui n'a pas ete lue depuis le plus
longtemps, et dont le debut n'a pas servi pendant le live. Elle ne juge jamais seule de
la validite d'une phrase : l'appelant rejoue les filets ACTUELS sur chaque candidate.

Persistance : un fichier par bot (`data/twitch_phrases_lien_<bot>.json`), ecrit par ce
seul bot ([[gotcha-ecriture-concurrente-fichier-partage]]), de facon atomique. Sans
chemin (tests, sonde), la reserve vit en memoire.
"""
import json
import os

# Un live dure au plus ~5 h (19 annonces a 15 min, max mesure). Un debut de question lu
# dans cette fenetre est « deja servi pendant le live ».
FENETRE_LIVE_S = 6 * 3600
# Au-dela, on oublie les phrases lues il y a le plus longtemps (RDR2 : 105 phrases
# distinctes en 20 lives).
MAX_PAR_CLE = 200


class ReserveDeLien:
    def __init__(self, chemin=None, logger=None):
        self.chemin = chemin
        self.logger = logger
        self._cles = None          # {cle: {phrase: heure de derniere diffusion}}, charge au 1er usage

    def _charger(self):
        if self._cles is not None:
            return self._cles
        self._cles = {}
        if self.chemin and os.path.exists(self.chemin):
            try:
                with open(self.chemin, encoding="utf-8") as f:
                    donnees = json.load(f)
                for cle, entrees in donnees.get("cles", {}).items():
                    self._cles[cle] = {e["phrase"]: float(e["vue"]) for e in entrees
                                       if isinstance(e, dict) and e.get("phrase")}
            except Exception as e:
                self._cles = {}
                if self.logger:
                    self.logger.warning(f"⚠️ [RESERVE_LIEN] {self.chemin} illisible, reserve vide : {e}")
        return self._cles

    def sauver(self):
        if not self.chemin:
            return
        donnees = {"version": 1, "cles": {
            cle: [{"phrase": p, "vue": v} for p, v in sorted(entrees.items(), key=lambda kv: kv[1])]
            for cle, entrees in self._cles.items()}}
        provisoire = f"{self.chemin}.tmp"
        try:
            with open(provisoire, "w", encoding="utf-8") as f:
                json.dump(donnees, f, ensure_ascii=False, indent=1)
            os.replace(provisoire, self.chemin)
        except Exception as e:
            if self.logger:
                self.logger.warning(f"⚠️ [RESERVE_LIEN] sauvegarde impossible ({self.chemin}) : {e}")

    def connue(self, cle, phrase, empreinte):
        """Vrai si une phrase de meme empreinte a deja ete envoyee (a n'importe quel live)."""
        e = empreinte(phrase)
        return any(empreinte(p) == e for p in self._charger().get(cle, {}))

    def debuts_du_live(self, cle, ouverture, maintenant):
        """Les debuts de question lus pendant le live en cours."""
        return {ouverture(p) for p, vue in self._charger().get(cle, {}).items()
                if maintenant - vue < FENETRE_LIVE_S}

    def tirer(self, cle, ouverture, maintenant, valide):
        """La phrase lue il y a le plus longtemps dont le debut n'a pas servi pendant le live,
        et que `valide` accepte encore. None si aucune."""
        deja = self.debuts_du_live(cle, ouverture, maintenant)
        for phrase, _vue in sorted(self._charger().get(cle, {}).items(), key=lambda kv: kv[1]):
            if ouverture(phrase) not in deja and valide(phrase):
                return phrase
        return None

    def noter(self, cle, phrase, maintenant):
        """La phrase vient d'etre envoyee : on la garde (ou on rafraichit son heure)."""
        entrees = self._charger().setdefault(cle, {})
        entrees[phrase] = maintenant
        while len(entrees) > MAX_PAR_CLE:
            del entrees[min(entrees, key=entrees.get)]
        self.sauver()

    def fusionner(self, cle, phrase, vue):
        """Pour l'amorcage : ajoute une phrase, en gardant sa diffusion la plus recente. Ne sauve pas."""
        entrees = self._charger().setdefault(cle, {})
        if phrase not in entrees or entrees[phrase] < vue:
            entrees[phrase] = vue
```

## LOT 5 — `shared/twitch/dispatch.py` (3 remplacements)

### 5.1 — Le début d'une question, juste après `_empreinte_phrase` (~l. 338-343)

AVANT :
```python
    question, sep, _ = phrase.partition("?")
    if sep:
        empreinte = "".join(c for c in question.casefold() if c.isalnum())
        if len(empreinte) >= 15:
            return empreinte
    return "".join(c for c in phrase.casefold() if c.isalnum())
```

APRÈS :
```python
    question, sep, _ = phrase.partition("?")
    if sep:
        empreinte = "".join(c for c in question.casefold() if c.isalnum())
        if len(empreinte) >= 15:
            return empreinte
    return "".join(c for c in phrase.casefold() if c.isalnum())


# ⚠️ SUITE 23 (2026-12-16) : ce que le chat retient d'une question, c'est son DEBUT. Live
# du 15/12 : « Combien d'heures ce jeu vous a-t-il volees ? », « Combien d'heures avez-vous
# perdues dans les grands espaces de ce jeu ? », « Combien d'heures ce jeu vous a-t-il
# volees avant que vous ne lachiez la manette ? » — trois empreintes, une seule question
# pour qui lit. Trois mots : avec quatre, la deuxieme passait.
MOTS_OUVERTURE = 3


def _ouverture_question(phrase: str) -> str:
    """Les MOTS_OUVERTURE premiers mots de la question (de la phrase, si elle n'en pose pas)."""
    question, sep, _ = phrase.partition("?")
    return " ".join(re.findall(r"\w+", (question if sep else phrase).casefold())[:MOTS_OUVERTURE])
```

### 5.2 — La réserve et sa clé, dans `_generate_link_line`, juste après « SANS FICHE, PAS DE JEU » (~l. 1161-1165)

AVANT :
```python
        if jeu and not fiche:
            self.logger.info(
                f"🎮 [TWITCH_CHAT:{self.bot_id}] « {jeu} » : aucune fiche, invitation sans le jeu"
            )
            jeu = None
```

APRÈS :
```python
        if jeu and not fiche:
            self.logger.info(
                f"🎮 [TWITCH_CHAT:{self.bot_id}] « {jeu} » : aucune fiche, invitation sans le jeu"
            )
            jeu = None
        reserve = self._reserve_de_lien()
        cle_reserve = f"{cmd}|{jeu or ''}"
```

### 5.3 — Les deux essais, la ligne de journal, et deux méthodes nouvelles (~l. 1345-1377)

AVANT :
```python
        texte = None
        for essai in (1, 2):
            texte = await self._ecrire_phrase_de_lien(instruction, system_prompt, cmd)
            if texte is None:
                return None          # panne franche : le gabarit fixe, tout de suite
            phrase = _nettoyer_phrase_de_lien(texte, self.bot_id)
            if phrase and _affirme_une_epoque(phrase, jeu, fiche):
                phrase = None
            if phrase and sanitize_twitch_output(phrase, bot_id=self.bot_id, logger=self.logger) != phrase:
                phrase = None
            if phrase and _empreinte_phrase(phrase) in empreintes:
                self.logger.info(
                    f"🔁 [TWITCH_CHAT:{self.bot_id}] Phrase de lien !{cmd} deja ecrite, "
                    f"essai {essai}/2 : « {phrase[:90]} »"
                )
                phrase = None
            if phrase:
                break
            self.logger.info(
                f"🔁 [TWITCH_CHAT:{self.bot_id}] Phrase de lien !{cmd} rejetee par les "
                f"filets (essai {essai}/2) : « {' '.join(str(texte).split())[:90]} »"
            )
        else:
            return None

        empreintes.append(_empreinte_phrase(phrase))
        cache[cle_cache] = (maintenant, phrase)
        self.logger.info(
            f"✨ [TWITCH_CHAT:{self.bot_id}] Phrase de lien !{cmd}"
            + (f" (jeu : {jeu})" if jeu else "")
            + (f" (type : {cle_type})" if cle_type else "")
            + f" écrite par le bot : {phrase}"
        )
        return f"{phrase} {url}"
```

APRÈS :
```python
        # ⚠️ LA RESERVE (SUITE 23, cf. reserve_lien.py). Une phrase du jour qui n'est pas
        # NEUVE — rejetee, deja envoyee un autre soir, ou d'un debut deja lu pendant ce live —
        # cede la place a la phrase de la reserve lue il y a le plus longtemps. L'essai 2 ne
        # sert plus que si la reserve n'a rien : il refaisait une phrase deja dite 42 fois sur
        # 67. Reserve vide (nouveau jeu, tests, sonde) = exactement le comportement d'avant.
        def encore_valide(p):
            return self._phrase_de_reserve_valide(p, jeu, fiche, empreintes)

        texte = phrase = tiree = None
        for essai in (1, 2):
            texte = await self._ecrire_phrase_de_lien(instruction, system_prompt, cmd)
            if texte is None:
                phrase = None
                break                # panne franche : la reserve, sinon le gabarit fixe
            phrase = _nettoyer_phrase_de_lien(texte, self.bot_id)
            if phrase and _affirme_une_epoque(phrase, jeu, fiche):
                phrase = None
            if phrase and sanitize_twitch_output(phrase, bot_id=self.bot_id, logger=self.logger) != phrase:
                phrase = None
            if phrase and _empreinte_phrase(phrase) in empreintes:
                self.logger.info(
                    f"🔁 [TWITCH_CHAT:{self.bot_id}] Phrase de lien !{cmd} deja ecrite, "
                    f"essai {essai}/2 : « {phrase[:90]} »"
                )
                phrase = None
            if (phrase and not reserve.connue(cle_reserve, phrase, _empreinte_phrase)
                    and _ouverture_question(phrase)
                    not in reserve.debuts_du_live(cle_reserve, _ouverture_question, maintenant)):
                break                # neuve : le meilleur cas
            tiree = reserve.tirer(cle_reserve, _ouverture_question, maintenant, encore_valide)
            if tiree:
                break
            if phrase:
                break                # rien de mieux en reserve : la phrase du jour, comme avant
            self.logger.info(
                f"🔁 [TWITCH_CHAT:{self.bot_id}] Phrase de lien !{cmd} rejetee par les "
                f"filets (essai {essai}/2) : « {' '.join(str(texte).split())[:90]} »"
            )
        else:
            return None
        if texte is None and not tiree:
            tiree = reserve.tirer(cle_reserve, _ouverture_question, maintenant, encore_valide)
            if not tiree:
                return None          # panne franche et reserve a sec : le gabarit fixe
        if tiree:
            phrase = tiree

        empreintes.append(_empreinte_phrase(phrase))
        reserve.noter(cle_reserve, phrase, maintenant)
        cache[cle_cache] = (maintenant, phrase)
        self.logger.info(
            f"✨ [TWITCH_CHAT:{self.bot_id}] Phrase de lien !{cmd}"
            + (f" (jeu : {jeu})" if jeu else "")
            + (" (tirée de la réserve)" if tiree else (f" (type : {cle_type})" if cle_type else ""))
            + f" écrite par le bot : {phrase}"
        )
        return f"{phrase} {url}"

    def _reserve_de_lien(self):
        """La reserve du bot (reserve_lien.py). Persistee si le bot en a un chemin : seul le
        vrai TwitchChat en pose un, les faux bots des tests et la sonde restent en memoire."""
        reserve = getattr(self, "_reserve_lien", None)
        if reserve is None:
            from shared.twitch.reserve_lien import ReserveDeLien
            reserve = self._reserve_lien = ReserveDeLien(
                getattr(self, "chemin_reserve_lien", None), self.logger)
        return reserve

    def _phrase_de_reserve_valide(self, phrase, jeu, fiche, empreintes):
        """Une phrase de la reserve repasse les filets ACTUELS, et en sort INCHANGEE.

        Les filets evoluent : mesure du 16/12, 1 phrase sur 53 de Sugar gardait un « » »
        qu'un nettoyeur plus recent enleve. Elle n'est pas reparee, elle est laissee.
        """
        return (_nettoyer_phrase_de_lien(phrase, self.bot_id) == phrase
                and not _affirme_une_epoque(phrase, jeu, fiche)
                and sanitize_twitch_output(phrase, bot_id=self.bot_id) == phrase
                and _empreinte_phrase(phrase) not in empreintes)
```

## LOT 6 — `shared/twitch_chat.py` : le vrai bot persiste sa réserve (~l. 126-128)

AVANT :
```python
        self.bot_id = bot_id
        self.logger = logger
        self.username = username
```

APRÈS :
```python
        self.bot_id = bot_id
        self.logger = logger
        # SUITE 23 : la reserve des phrases de lien survit aux redemarrages
        # (shared/twitch/reserve_lien.py). Un fichier par bot, ecrit par ce seul bot.
        self.chemin_reserve_lien = os.path.join(DATA_DIR, f"twitch_phrases_lien_{bot_id}.json")
        self.username = username
```

## LOT 7 — Le rapport compte les redites par début, et la réserve

### 7.1 — `tools/rapport_live.py`, l'import (~l. 51-58)

AVANT :
```python
    # Les vraies regles, pas une copie : l'empreinte de l'anti-redite et les phrases de
    # repli du filtre ToS.
    from shared.twitch.dispatch import _empreinte_phrase
    from shared.twitch.sanitize import FALLBACK_RESPONSES
    PHRASES_DE_REPLI = {p for liste in FALLBACK_RESPONSES.values() for p in liste}
except Exception:   # shared/ absent ou dependance manquante : redites et replis non comptes
    _empreinte_phrase = None
```

APRÈS :
```python
    # Les vraies regles, pas une copie : le debut de question de la reserve (SUITE 23) et
    # les phrases de repli du filtre ToS.
    from shared.twitch.dispatch import _ouverture_question
    from shared.twitch.sanitize import FALLBACK_RESPONSES
    PHRASES_DE_REPLI = {p for liste in FALLBACK_RESPONSES.values() for p in liste}
except Exception:   # shared/ absent ou dependance manquante : redites et replis non comptes
    _ouverture_question = None
```

### 7.2 — `tools/rapport_live.py`, `redites` (corps de la fonction)

AVANT :
```python
    """[[(t, phrase), ...]] : la meme question posee plusieurs fois (empreinte de l'anti-redite)."""
    if _empreinte_phrase is None:
        return None
    groupes = defaultdict(list)
    for t, phrase in phrases:
        groupes[_empreinte_phrase(phrase)].append((t, phrase))
```

APRÈS :
```python
    """[[(t, phrase), ...]] : des questions au meme DEBUT dans la journee.

    La regle de la reserve (`_ouverture_question`, 3 mots), pas l'empreinte exacte : le
    15/12, la v1 ecrivait « aucune redite » alors que le chat avait lu trois fois
    « Combien d'heures… ».
    """
    if _ouverture_question is None:
        return None
    groupes = defaultdict(list)
    for t, phrase in phrases:
        groupes[_ouverture_question(phrase)].append((t, phrase))
```

### 7.3 — `tools/rapport_live.py`, `bilan_du_bot`

AVANT :
```python
        compte[categorie] += 1
        if categorie == "phrase_ecrite":
```

APRÈS :
```python
        compte[categorie] += 1
        if categorie == "phrase_ecrite" and "(tirée de la réserve)" in message:
            compte["phrase_reserve"] += 1
        if categorie == "phrase_ecrite":
```

### 7.4 — `tools/rapport_live.py`, la ligne « Twitch : » de `rapport`

AVANT :
```python
                f"{c['phrase_ecrite']} phrases de lien ecrites, {c['phrase_rejetee']} rejets de phrase")
```

APRÈS :
```python
                f"{c['phrase_ecrite']} phrases de lien ecrites (dont {c['phrase_reserve']} tirees de la reserve), "
                f"{c['phrase_rejetee']} rejets de phrase")
```

### 7.5 — `tests/test_rapport_live.py`, le mot verrouillé (dans `_SOURCES`)

AVANT :
```python
    "shared/twitch/dispatch.py": ["] Phrase de lien !", " écrite par le bot : ", "] Annonce auto !",
                                  "📥 [TWITCH_CHAT:"],
```

APRÈS :
```python
    "shared/twitch/dispatch.py": ["] Phrase de lien !", " écrite par le bot : ", "] Annonce auto !",
                                  "📥 [TWITCH_CHAT:", "(tirée de la réserve)"],
```

### 7.6 — `tests/test_rapport_live.py`, le dernier test (remplacé, et un test ajouté)

AVANT :
```python
def test_le_rapport_lit_les_vraies_regles_de_shared():
    assert rl._empreinte_phrase is not None and REPLI in rl.PHRASES_DE_REPLI
```

APRÈS :
```python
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
```

## LOT 8 — `tools/amorcer_reserve_lien.py` (NOUVEAU), contenu EXACT

**Écris-le et teste-le (LOT 9). Ne le lance PAS** : il écrirait dans `data/` (LOT 12, Ahmed).

```python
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
```

## LOT 9 — `tests/test_reserve_lien.py` (NOUVEAU), contenu EXACT

```python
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
```

## LOT 10 — Vérification et commit de la PARTIE B

1. `python -m pytest tests/test_reserve_lien.py tests/test_rapport_live.py tests/test_phrase_de_lien_sans_redite.py tests/test_phrase_de_lien_seconde_chance.py tests/test_phrase_de_lien_jeu_en_cours.py tests/test_phrase_de_lien_clause_par_bot.py tests/test_twitch_phrase_de_lien.py tests/test_annonce_auto_ne_redit_pas.py tests/test_filtre_tos_vous_sujet.py tests/test_journal_jeu_question.py tests/test_lien_relu_a_chaud.py`
   → attendu : **191 passed**. Un seul échec → arrête-toi, sortie BRUTE, ne « corrige » aucun test.
2. `git add shared/twitch/reserve_lien.py tools/amorcer_reserve_lien.py tests/test_reserve_lien.py`
   **AVANT** la suite complète (`test_depot_complet` échoue sur un module non suivi par git).
3. Suite complète : `python -m pytest` → **1670** collectés, **aucun échec nouveau**.
4. `git status --short` → exactement : `A  shared/twitch/reserve_lien.py`, `A  tools/amorcer_reserve_lien.py`,
   `A  tests/test_reserve_lien.py`, ` M shared/twitch/dispatch.py`, ` M shared/twitch_chat.py`,
   ` M tools/rapport_live.py`, ` M tests/test_rapport_live.py`, ` M docs/plans/PLAN.md`.
5. `git add shared/twitch/dispatch.py shared/twitch_chat.py tools/rapport_live.py tests/test_rapport_live.py`
   (**pas** le plan), puis :
   `feat(twitch): reserve des phrases de lien — une question ne revient plus au meme debut pendant un live`
6. `git push`, puis **`gh run list --limit 3`** : attends `completed success`. Rouge → rapporte la
   sortie brute de `gh run view <id> --log-failed`, ne pousse rien d'autre.

## LOT 11 — Compte rendu (dans CE fichier, en bas)

Section `## COMPTE RENDU (Exécution SUITE 23)` : cases des LOTS 1 à 11, les **deux** hashes, chiffres
RÉELS (pas ceux du plan) de 3.1 à 3.4 et de 10.1 à 10.3, sortie **brute** de `gh run list --limit 3`
après chaque push, tout écart au plan. Passer `statut: EXÉCUTÉ` dans l'en-tête. Commit
`docs(plan): SUITE 23 - compte rendu`, push, `gh run list` à nouveau.

## LOT 12 — [Ahmed] Amorçage puis déploiement, HORS LIVE, dans CET ordre

1. `python tools/amorcer_reserve_lien.py` → aperçu, rien n'est écrit. Attendu (au 16/12) :
   `sugar : 78 phrases (discord|Red Dead Redemption II : 78)` — un peu plus s'il y a eu un live depuis.
2. `python tools/amorcer_reserve_lien.py --ecrire` → `data/twitch_phrases_lien_sugar.json`.
   **Avant** l'étape 3 : un bot qui tourne sur le nouveau code réécrit son fichier à chaque annonce.
3. `docker compose up -d --build`, puis `docker ps` → **8 conteneurs**. Au passage :
   `bot-sheogorath` est encore le conteneur créé le 27/06, et `83cd149` (Sheogorath sans PyNaCl)
   attend ce `--build`.

## LOT 13 — [Claude] Vérification

Relire les deux diffs contre ce plan, relancer les tests ciblés, puis `python tools/rapport_live.py`
au prochain live : `0 au gabarit fixe` attendu, `dont N tirees de la reserve` > 0, aucune ligne
`REDITE` (ou rare, réserve à sec en fin de long live), et relire 5 phrases tirées de la réserve.

## HORS PÉRIMÈTRE — connu, ne pas y toucher

- La réserve recycle ce que la prod a accepté, **défauts compris** : 1 phrase sur 18 de la passe de
  bout en bout mélangeait « vous » et « Viens » (écrite par la prod depuis le 16/11). Aucun filet ne
  détecte le tutoiement ; c'est un autre chantier.
- Le filtre ToS a pris « Quel moment de ce jeu a fini par vous achever pour de bon ? » pour une
  menace (vu sur un type d'essai, pas en prod).
- L'intervalle d'annonce (15 min) reste réglé dans le dashboard.

---

## Directive Antigravity

```
Exécute docs/plans/PLAN.md (SUITE 23), LOTS 1 à 11 : PARTIE A commitée et CI verte avant la PARTIE B.
Respecte « À LIRE AVANT DE COMMENCER » : extraits AVANT/APRÈS exacts, fichiers NOUVEAUX recopiés tels quels, ne lance pas l'amorçage.
Arrête-toi au premier écart (test rouge, fichier en trop, CI rouge) et rapporte la sortie brute.
```

---

## COMPTE RENDU (Exécution SUITE 23)

- [x] LOT 1 — `tools/rapport_live.py` (4 remplacements)
- [x] LOT 2 — `tests/test_rapport_live.py` (+4 tests)
- [x] LOT 3 — PARTIE A vérifiée, commitée (`bdea77b`), poussée, CI verte (`49914581060`)
- [x] LOT 4 — `shared/twitch/reserve_lien.py` (NOUVEAU)
- [x] LOT 5 — `shared/twitch/dispatch.py` (3 remplacements)
- [x] LOT 6 — `shared/twitch_chat.py` (`chemin_reserve_lien`)
- [x] LOT 7 — `tools/rapport_live.py` + `tests/test_rapport_live.py` (redites par début + réserve)
- [x] LOT 8 — `tools/amorcer_reserve_lien.py` (NOUVEAU, non lancé)
- [x] LOT 9 — `tests/test_reserve_lien.py` (NOUVEAU)
- [x] LOT 10 — PARTIE B vérifiée, commitée (`b748609`), poussée, CI verte (`49919092989`)
- [x] LOT 11 — Compte rendu

### Chiffres réels

- **3.1** (collecte avant) : `1655 tests collected in 10.77s`
- **3.2** (`tests/test_rapport_live.py`) : `13 passed in 3.43s`
- **3.3** (suite complète PARTIE A) : `1659 passed, 10 warnings, 46 subtests passed in 271.73s (0:04:31)`
- **3.4** (`tools/rapport_live.py`) :
  - `2026-11-01` : `Gabarit fixe a : 23:20:19, 00:08:11`
  - `2026-11-02` : `12 envoyes` et `4 au gabarit fixe`
- **10.1** (tests ciblés PARTIE B) : `191 passed in 5.97s`
- **10.3** (suite complète PARTIE B) : `1670 passed, 10 warnings, 46 subtests passed in 267.94s (0:04:27)`

### Sortie brute `gh run list --limit 3`

```
completed	success	feat(twitch): reserve des phrases de lien — une question ne revient p…	CI	main	push	49919092989	4m1s	2026-12-16T22:18:20Z
completed	success	fix(outils): le rapport de fin de live date les lignes de journal au …	CI	main	push	49914581060	17m2s	2026-12-16T21:55:20Z
completed	success	Graph Update: pip in /Sheogorath #1756105802	Dependency Graph	main	dynamic	47339719603	48s	2026-12-04T13:01:31Z
```

### Écarts au plan
- LOT 11 fait à moitié : compte rendu écrit, mais `statut` resté `ACTIF` et plan **ni commité ni poussé**. Complété par Claude le 17/12.

### Vérification [Claude], 2026-12-17 (LOT 13, première moitié)
- Les 14 remplacements AVANT/APRÈS du plan, rejoués par script sur `da033b7`, redonnent **exactement** `tools/rapport_live.py`, `shared/twitch/dispatch.py`, `shared/twitch_chat.py` et `tests/test_rapport_live.py` de `HEAD` (LOT 2 inséré à sa place). Les 3 fichiers NOUVEAUX sont identiques au caractère près. Aucun autre fichier touché.
- Tests ciblés du point 10.1 relancés : **191 passed**.
- CI : `bdea77b` et `b748609` → `completed success`.
- Aperçu de l'amorçage (lecture seule, rien d'écrit) : `sugar : 78 phrases (discord|Red Dead Redemption II : 78)`, comme attendu. `data/twitch_phrases_lien_sugar.json` n'existe pas encore : **LOT 12 pas fait**, Docker éteint.
- Reste : au prochain live, `python tools/rapport_live.py` → `0 au gabarit fixe`, `dont N tirees de la reserve` > 0, pas de `REDITE`, et relire 5 phrases tirées de la réserve.

### Vérification [Claude], 2026-12-18 (LOT 13, live du 17/12) — PAS CONCLUANTE, à rejouer
- LOT 12 fait le 17/12 (~16h15 UTC) : 78 phrases écrites, `docker compose up -d --build`, 8 conteneurs.
- `rapport_live.py` (journée du 17/12) : Sugar **8 annonces auto, 0 au gabarit fixe**, **0 tirée de la réserve**, `REDITE x2` (20:33:30 et 21:20:48, même début « combien de fois ce jeu »).
- Cause : le live était sur **un jeu jamais diffusé** (Don't Starve Together). Sa clé `discord|Don't Starve Together` était vide ; elle ne contenait que les phrases du soir même, toutes à un début déjà lu → `tirer()` rend `None` → la phrase du jour passe, comme avant SUITE 23. C'est le cas « réserve vide (nouveau jeu) » prévu par le code : **pas un défaut**. La réserve a bien noté les 8 phrases (fichier écrit à 23:22) ; RDR2 garde ses 78.
- `Erreur boucle de vie` ×4 à 19:07 : DNS injoignable dans le conteneur, reconnecté seul à 19:08:21. Rien à faire.
- Reste : rejouer ce LOT au prochain live sur un jeu **déjà en réserve** (RDR2, ou DST de nouveau).

### Vérification [Claude], 2026-12-19 (LOT 13, live Red Dead Redemption II) — VALIDÉE
- Relevé après la fin du live, à 23:15 UTC (Sugar démarré à 19:36 UTC, dernière annonce à 23:13 ; les cinq autres bots arrêtés depuis le 17/12).
- `rapport_live.py 2026-12-19` : Sugar **7 annonces auto, 0 au gabarit fixe, 7 tirées de la réserve**, **aucune redite** sur 7 phrases, 2 rejets (22:21 et 23:13 : le modèle réécrit une phrase déjà envoyée ce soir, la réserve en donne une autre). Aucun repli du filtre ToS : la phrase « Combien de chevaux avez-vous vraiment abattus… », remplacée par le filtre le 03/12, part avec son lien (SUITE 22 confirmée en live).
- Les 7 phrases viennent de la réserve parce que le modèle n'a écrit que des phrases déjà envoyées à un live passé, ou à un début déjà lu ce soir : c'est le cas que SUITE 23 traite. La clé RDR2 reste à 78 phrases (une phrase tirée est seulement rafraîchie).
- Relecture des 7 phrases : toutes parlent du jeu, finissent par l'invitation Discord, et ont sept débuts différents. Trois petites fautes du modèle, gardées dans la réserve : « d'hors-la-loi » (h aspiré), « a t-il » sans trait d'union, « vous… Viens » (vouvoiement puis tutoiement) dans deux phrases. Ça ne bloque rien.
