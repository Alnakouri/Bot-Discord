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
