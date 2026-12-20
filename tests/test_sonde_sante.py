# -*- coding: utf-8 -*-
"""Verrou : la sonde de sante crie pour une vraie panne, et seulement pour elle.

Mesure du 2026-11-24 : quatre bots en boucle de redemarrage pendant deux jours, la
sauvegarde arretee depuis le 22/11, un lien `!discord` expire — et personne ne l'a vu.
Ces tests rejouent ces trois pannes sur la logique de decision de `tools/sonde_sante.py`,
sans Docker ni reseau, et verifient l'inverse : Docker arrete (AutoStart coupe expres)
et un service qui vient de demarrer ne sont PAS des pannes.
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

import tools.sonde_sante as sonde

MAINTENANT = datetime(2026, 11, 24, 22, 0, tzinfo=timezone.utc)


def _etat(statut="running", demarre_il_y_a=timedelta(hours=2), redemarrages=0, sante=None,
          politique=None, code=None, erreur="", oom=False):
    st = {"Status": statut, "Restarting": statut == "restarting",
          "ExitCode": code if code is not None else (1 if statut == "exited" else 0),
          "Error": erreur, "OOMKilled": oom,
          "StartedAt": (MAINTENANT - demarre_il_y_a).strftime("%Y-%m-%dT%H:%M:%S.123456789Z")}
    if sante:
        st["Health"] = {"Status": sante}
    etat = {"State": st, "RestartCount": redemarrages}
    if politique:
        etat["HostConfig"] = {"RestartPolicy": {"Name": politique}}
    return etat


# ─── Conteneurs ──────────────────────────────────────────────────────────────

def test_un_conteneur_sain_ne_dit_rien():
    assert sonde.problemes_conteneur("alfred", "bot-alfred", _etat(), MAINTENANT) == []


def test_la_boucle_de_redemarrage_du_24_11_est_vue():
    # Statut « restarting » : ce que montrait `docker ps` pour Alfred, M'aiq, Johnny, Malena.
    p = sonde.problemes_conteneur("alfred", "bot-alfred", _etat("restarting", redemarrages=14), MAINTENANT)
    assert len(p) == 1 and "boucle" in p[0]["message"]


def test_la_boucle_est_vue_meme_entre_deux_plantages():
    # Le conteneur « tourne » quelques secondes avant de retomber.
    etat = _etat("running", demarre_il_y_a=timedelta(seconds=5), redemarrages=14)
    assert "boucle" in sonde.problemes_conteneur("maiq", "bot-maiq", etat, MAINTENANT)[0]["message"]


def test_des_redemarrages_ANCIENS_ne_sont_pas_une_boucle():
    etat = _etat("running", demarre_il_y_a=timedelta(days=3), redemarrages=14)
    assert sonde.problemes_conteneur("maiq", "bot-maiq", etat, MAINTENANT) == []


def test_un_conteneur_absent_ou_arrete_ou_malade_est_signale():
    assert sonde.problemes_conteneur("laya", "bots-laya", None, MAINTENANT)
    assert sonde.problemes_conteneur("sugar", "bot-sugar", _etat("exited"), MAINTENANT)
    assert sonde.problemes_conteneur("laya", "bots-laya", _etat(sante="unhealthy"), MAINTENANT)


# Les deux etats du 2026-12-20, releves par `docker inspect` (services en unless-stopped).
_MONTAGE_REFUSE = ("failed to create task for container: OCI runtime create failed: "
                   "error mounting \"/run/desktop/mnt/host/i/IA/Bot Discord/logs\": read-only file system")


def test_un_bot_arrete_a_la_main_n_est_PAS_une_panne():
    # Cinq bots arretes expres le 17/12 (bouton Stop) : le bandeau affichait cinq
    # « est arrete » sur six problemes. Docker relance seul un service unless-stopped qui
    # plante ; s'il reste exited sans erreur, c'est un humain qui l'a arrete.
    etat = _etat("exited", politique="unless-stopped", code=137)
    assert sonde.arrete_a_la_main(etat)
    assert sonde.problemes_conteneur("alfred", "bot-alfred", etat, MAINTENANT) == []


def test_un_conteneur_qui_ne_demarre_plus_reste_une_panne():
    # bot-onizuka : montage refuse, Docker abandonne (code 128, Error rempli).
    etat = _etat("exited", politique="unless-stopped", code=128, erreur=_MONTAGE_REFUSE)
    assert not sonde.arrete_a_la_main(etat)
    assert sonde.problemes_conteneur("onizuka", "bot-onizuka", etat, MAINTENANT)


def test_un_OOM_ou_un_service_sans_relance_reste_une_panne():
    oom = _etat("exited", politique="unless-stopped", code=137, oom=True)
    sans_relance = _etat("exited", politique="no", code=137)
    for etat in (oom, sans_relance):
        assert not sonde.arrete_a_la_main(etat)
        assert sonde.problemes_conteneur("sugar", "bot-sugar", etat, MAINTENANT)


def test_le_bilan_cite_les_bots_arretes_a_la_main_sans_les_compter(monkeypatch):
    etats = {"bot-alfred": _etat("exited", politique="unless-stopped", code=137),
             "bot-sugar": _etat(politique="unless-stopped"),
             "bot-onizuka": _etat("exited", politique="unless-stopped", code=128, erreur=_MONTAGE_REFUSE)}
    monkeypatch.setattr(sonde, "services_attendus",
                        lambda: {"alfred": "bot-alfred", "sugar": "bot-sugar", "onizuka": "bot-onizuka"})
    monkeypatch.setattr(sonde, "inspecter", lambda nom: etats[nom])
    monkeypatch.setattr(sonde, "liens_configures", lambda: [])
    b = sonde.bilan(MAINTENANT)
    assert [p["cle"] for p in b["problemes"]] == ["conteneur:onizuka"]
    assert b["arretes_a_la_main"] == ["alfred"]


def test_la_cle_d_un_probleme_ne_depend_pas_du_message():
    # La deduplication des notifications compare les CLES : un compteur de redemarrages
    # qui monte ne doit pas faire re-sonner la meme panne toutes les heures.
    a = sonde.problemes_conteneur("alfred", "bot-alfred", _etat("restarting", redemarrages=3), MAINTENANT)
    b = sonde.problemes_conteneur("alfred", "bot-alfred", _etat("restarting", redemarrages=40), MAINTENANT)
    assert a[0]["cle"] == b[0]["cle"] and a[0]["message"] != b[0]["message"]


def test_docker_arrete_n_est_PAS_une_panne(monkeypatch):
    # AutoStart coupe expres : la sonde ne doit rien dire des conteneurs.
    monkeypatch.setattr(sonde, "services_attendus", lambda: None)
    monkeypatch.setattr(sonde, "liens_configures", lambda: [])
    b = sonde.bilan(MAINTENANT)
    assert b["docker"] is False and b["problemes"] == []


def test_docker_arrete_vu_par_la_VRAIE_ligne_de_commande(monkeypatch):
    # Mesure du 2026-12-04, Docker arrete : `docker compose config` rend 0 (il ne lit que le
    # fichier), `docker inspect` echoue -> les 8 conteneurs sortaient « n'existe pas ».
    # On rejoue ici la CLI, pas services_attendus : le test d'au-dessus la remplace, il
    # ne pouvait pas voir le defaut.
    compose = json.dumps({"services": {"alfred": {"container_name": "bot-alfred"}}})

    def cli(cmd, timeout=30):
        if cmd[:3] == ["docker", "compose", "config"]:
            return 0, compose
        return 1, "failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine"

    monkeypatch.setattr(sonde, "_lancer", cli)
    monkeypatch.setattr(sonde, "liens_configures", lambda: [])
    b = sonde.bilan(MAINTENANT)
    assert b["docker"] is False and b["problemes"] == []


# ─── Sauvegarde ──────────────────────────────────────────────────────────────

def test_la_sauvegarde_arretee_depuis_le_22_11_est_vue():
    derniere = datetime(2026, 11, 22, 18, 36, tzinfo=timezone.utc)
    p = sonde.problemes_sauvegarde(derniere, MAINTENANT - timedelta(days=5), MAINTENANT)
    assert len(p) == 1 and "il y a 51 h" in p[0]["message"]


def test_une_sauvegarde_du_jour_ne_dit_rien():
    assert sonde.problemes_sauvegarde(MAINTENANT - timedelta(hours=20), None, MAINTENANT) == []


def test_un_service_qui_vient_de_demarrer_a_le_temps_de_sauvegarder():
    # Docker relance apres trois jours d'arret : la derniere copie est vieille, mais le
    # service en fait une tout de suite. Ce n'est pas une panne.
    vieille = MAINTENANT - timedelta(days=3)
    assert sonde.problemes_sauvegarde(vieille, MAINTENANT - timedelta(minutes=5), MAINTENANT) == []


def test_la_derniere_sauvegarde_est_lue_dans_le_NOM_du_dossier(tmp_path):
    for nom in ("2026-11-20_1858", "2026-11-24_2202", "2026-11-22_1836", "pas-une-sauvegarde"):
        (tmp_path / nom).mkdir()
    (tmp_path / "2026-11-25_0000.partiel").mkdir()   # copie en cours : ne compte pas
    assert sonde.derniere_sauvegarde(tmp_path) == datetime(2026, 11, 24, 22, 2, tzinfo=timezone.utc)


def test_le_montage_docker_desktop_est_ramene_au_chemin_windows(monkeypatch):
    etat = {"Mounts": [{"Destination": "/app/sauvegardes", "Source": "/run/desktop/mnt/host/d/Sauvegardes/bases"}]}
    # Jamais `os.name` : patcher le module os global fait planter pathlib (CI rouge du 24/11).
    monkeypatch.setattr(sonde, "_WINDOWS", True)
    assert sonde.dossier_sauvegardes(etat) == Path("D:/Sauvegardes/bases")


# ─── Liens d'invitation ──────────────────────────────────────────────────────

def test_le_lien_mort_de_johnny_est_vu():
    p = sonde.problemes_lien("johnny", "discord", "exemple", "morte", None, MAINTENANT)
    assert len(p) == 1 and "expire ou supprime" in p[0]["message"]


def test_un_lien_qui_expire_bientot_est_signale_avant_de_mourir():
    p = sonde.problemes_lien("sugar", "discord", "exemple", "vivante", MAINTENANT + timedelta(days=3), MAINTENANT)
    assert len(p) == 1 and "invitation permanente" in p[0]["message"]


def test_un_lien_permanent_ou_lointain_ne_dit_rien():
    assert sonde.problemes_lien("sugar", "discord", "exemple", "vivante", None, MAINTENANT) == []
    assert sonde.problemes_lien("sugar", "discord", "exemple", "vivante", MAINTENANT + timedelta(days=20), MAINTENANT) == []


def test_discord_injoignable_n_est_pas_un_lien_mort():
    # Une coupure reseau ne doit pas faire croire que tous les liens sont morts.
    assert sonde.problemes_lien("sugar", "discord", "exemple", "inconnu", None, MAINTENANT) == []


def test_les_liens_sont_lus_dans_la_config_du_dashboard(tmp_path, monkeypatch):
    (tmp_path / "twitch_config.json").write_text(json.dumps({
        "sugar": {"link_commands": [{"cmd": "discord", "url": "https://discord.gg/AbC-12"},
                                    {"cmd": "site", "url": "https://exemple.org"}]},
        "johnny": {"link_commands": [{"cmd": "!serveur", "url": "https://discord.com/invite/XyZ"}]},
        "alfred": {},
    }), encoding="utf-8")
    monkeypatch.setattr(sonde, "DATA_DIR", tmp_path)
    assert sorted(sonde.liens_configures()) == [("johnny", "serveur", "XyZ"), ("sugar", "discord", "AbC-12")]


# ─── Notifications et fichier de bilan ───────────────────────────────────────

def test_seul_un_probleme_NOUVEAU_notifie():
    avant = {"problemes": [{"cle": "lien:johnny:discord", "message": "ancien"}]}
    apres = {"problemes": [{"cle": "lien:johnny:discord", "message": "ancien"},
                           {"cle": "conteneur:alfred", "message": "nouveau"}]}
    assert [p["cle"] for p in sonde.nouveaux(avant, apres)] == ["conteneur:alfred"]
    assert len(sonde.nouveaux(None, apres)) == 2


def test_le_bilan_est_ecrit_hors_du_depot_en_test(tmp_path, monkeypatch):
    monkeypatch.setattr(sonde, "FICHIER_SANTE", tmp_path / "sante.json")
    sonde.ecrire_bilan({"verifie_le": "x", "docker": True, "problemes": []})
    assert json.loads((tmp_path / "sante.json").read_text(encoding="utf-8"))["docker"] is True
    assert not (tmp_path / "sante.json.tmp").exists()


def test_le_bandeau_du_dashboard_affiche_le_bilan():
    # Un bilan que personne n'affiche ne previent personne : la route lit le fichier
    # de la sonde, et le bandeau d'alerte de l'accueil appelle la route.
    app_py = (RACINE / "dashboard" / "backend" / "app.py").read_text(encoding="utf-8")
    app_js = (RACINE / "dashboard" / "frontend" / "js" / "app.js").read_text(encoding="utf-8")
    assert '@app.get("/api/sante")' in app_py and '"sante.json"' in app_py
    assert "fetch('/api/sante')" in app_js
    bandeau = app_js[app_js.index("function updateOverviewAlertBanner"):]
    assert "globalSante" in bandeau and "perime" in bandeau


def test_la_sonde_n_importe_que_la_bibliotheque_standard():
    # Elle tourne avec le Python de l'hote, sans le venv des bots (tache planifiee).
    import ast
    arbre = ast.parse((RACINE / "tools" / "sonde_sante.py").read_text(encoding="utf-8"))
    modules = {a.name.split(".")[0] for n in ast.walk(arbre) if isinstance(n, ast.Import) for a in n.names}
    modules |= {n.module.split(".")[0] for n in ast.walk(arbre) if isinstance(n, ast.ImportFrom) and n.module}
    assert modules <= set(sys.stdlib_module_names), modules - set(sys.stdlib_module_names)


def test_la_sonde_des_cles_qu_elle_charge_n_importe_que_la_bibliotheque_standard():
    # Chargee chaque jour par mesurer_cles. Seul son niveau module compte : `cryptography`
    # n'est importe que pour un .env chiffre, et son absence ne fait qu'ignorer ce bot.
    import ast
    arbre = ast.parse((RACINE / "tools" / "sonde_cles_partagees.py").read_text(encoding="utf-8"))
    modules = {a.name.split(".")[0] for n in arbre.body if isinstance(n, ast.Import) for a in n.names}
    modules |= {n.module.split(".")[0] for n in arbre.body if isinstance(n, ast.ImportFrom) and n.module}
    assert modules <= set(sys.stdlib_module_names), modules - set(sys.stdlib_module_names)


# ─── Cles API (une fois par jour) ────────────────────────────────────────────

def _mesure(morts=(), partages=()):
    appels = []

    def mesurer():
        appels.append(1)
        return list(morts), list(partages)
    return mesurer, appels


def test_une_cle_morte_et_une_cle_partagee_sont_des_problemes():
    mesurer, _ = _mesure(morts=[("SugarBot", "GROQ_API_KEY", "HTTP 401")],
                         partages=[("GEMINI_KEY_1", ["JohnnyBot", "MalenaBot"])])
    date, pb = sonde.problemes_cles(None, MAINTENANT, mesurer)
    assert date == MAINTENANT.isoformat(timespec="seconds")
    assert {p["cle"] for p in pb} == {"cles:morte:SugarBot:GROQ_API_KEY", "cles:partage:GEMINI_KEY_1"}


def test_les_cles_ne_sont_mesurees_qu_une_fois_par_jour():
    # ~25 appels fournisseurs : pas a chaque passage horaire. Entre deux mesures, le
    # verdict precedent est reporte, sinon il quitterait le bandeau puis re-sonnerait.
    mesurer, appels = _mesure()
    ancien = {"cle": "cles:morte:SugarBot:GROQ_API_KEY", "message": "x"}
    precedent = {"cles_verifiees_le": (MAINTENANT - timedelta(hours=23)).isoformat(),
                 "problemes": [ancien, {"cle": "lien:johnny:discord", "message": "y"}]}
    date, pb = sonde.problemes_cles(precedent, MAINTENANT, mesurer)
    assert appels == [] and pb == [ancien] and date == precedent["cles_verifiees_le"]


def test_apres_24_h_les_cles_sont_remesurees():
    mesurer, appels = _mesure()
    precedent = {"cles_verifiees_le": (MAINTENANT - timedelta(hours=25)).isoformat(),
                 "problemes": [{"cle": "cles:morte:SugarBot:GROQ_API_KEY", "message": "x"}]}
    date, pb = sonde.problemes_cles(precedent, MAINTENANT, mesurer)
    assert appels == [1] and pb == [] and date == MAINTENANT.isoformat(timespec="seconds")


def test_une_mesure_qui_plante_garde_l_ancien_verdict_et_sera_retentee():
    def plante():
        raise OSError("disque")
    precedent = {"cles_verifiees_le": (MAINTENANT - timedelta(hours=30)).isoformat(),
                 "problemes": [{"cle": "cles:partage:GROQ_API_KEY", "message": "x"}]}
    date, pb = sonde.problemes_cles(precedent, MAINTENANT, plante)
    assert date == precedent["cles_verifiees_le"] and [p["cle"] for p in pb] == ["cles:partage:GROQ_API_KEY"]


def test_le_bilan_ne_mesure_les_cles_que_si_on_le_demande(monkeypatch):
    # Les tests appellent bilan() : sans ce garde-fou, ils interrogeraient les vrais
    # fournisseurs avec les vraies cles du poste.
    mesurer, appels = _mesure(morts=[("Alfred", "DISCORD_TOKEN", "HTTP 401")])
    monkeypatch.setattr(sonde, "mesurer_cles", mesurer)
    monkeypatch.setattr(sonde, "services_attendus", lambda: None)
    monkeypatch.setattr(sonde, "liens_configures", lambda: [])
    assert sonde.bilan(MAINTENANT)["problemes"] == [] and appels == []
    b = sonde.bilan(MAINTENANT, precedent=None, verifier_cles=True)
    assert appels == [1] and [p["cle"] for p in b["problemes"]] == ["cles:morte:Alfred:DISCORD_TOKEN"]
    assert b["cles_verifiees_le"] == MAINTENANT.isoformat(timespec="seconds")
