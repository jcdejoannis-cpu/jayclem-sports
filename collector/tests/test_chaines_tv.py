"""Chaînes TV : tableau vérifié, limites par jour ou par épreuve, et fin des droits."""
import re
from datetime import date

import agenda
import build
from providers.uci_resultats import NOMS_ROUTE

TABLEAU = build.charger_yaml("tv/broadcasters.yaml")
CHAMPS = {"chaine", "acces", "url", "confirme", "jusqu_au", "partiel", "jour", "noms"}


def noms(comp, nom=None, debut="2027-01-08T19:00:00Z"):
    return [c["chaine"] for c in build.chaines_evenement(TABLEAU, comp, nom, debut)]


def test_tableau_bien_rempli():
    connus = {c["id"] for c in build.charger_yaml("config.yaml")["competitions"]}
    epreuves = {e["nom"] for f in (build.ICI / "calendriers").glob("*.yaml") for e in build.charger_yaml(f"calendriers/{f.name}").get("epreuves", [])} | {n for _, n in NOMS_ROUTE}
    for comp, liste in TABLEAU.items():
        assert comp in connus, comp
        for c in liste:
            assert set(c) <= CHAMPS and isinstance(c["confirme"], bool), (comp, c)
            if c["confirme"]:  # une confirmation a toujours une date de fin
                assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", c["jusqu_au"]) and date.fromisoformat(c["jusqu_au"])
            assert c.get("jour") in (None, *build.JOURS_SEMAINE) and set(c.get("noms") or []) <= epreuves


def test_hockey_sport_en_france_le_vendredi_seulement():
    assert noms("magnus", debut="2027-01-08T19:00:00Z") == ["Magnus.tv", "Sport en France"]  # vendredi
    assert noms("magnus", debut="2027-01-10T17:30:00Z") == ["Magnus.tv"]
    assert noms("magnus", debut="2027-01-07T23:30:00Z") == ["Magnus.tv", "Sport en France"]  # déjà vendredi à Paris
    assert noms("magnus", debut="2027-01-08T00:00:00Z") == ["Magnus.tv", "Sport en France"]  # sans heure publiée


def test_tour_de_france_gratuit_mais_pas_le_giro():
    assert noms("grands_tours", "Tour de France", "2027-07-02") == ["France TV", "Eurosport"]
    assert noms("grands_tours", "Tour d'Italie", "2027-05-08") == ["Eurosport"]
    assert noms("monuments", "Paris-Roubaix · Élite femmes", "2027-04-11") == ["Eurosport", "France TV"]


def test_chaines_fausses_retirees():
    assert "TF1" not in noms("mondial_hand") and "L'Équipe" not in noms("ski_alpin_cdm") and noms("ligue1") == ["Ligue 1+"]


def test_fin_des_droits_redevient_a_verifier():
    def confirme(debut):
        return build.chaines_evenement(TABLEAU, "top14", None, debut)[0]["confirme"]
    assert confirme("2027-06-26T19:00:00Z") is True and confirme("2027-09-04T19:00:00Z") is False
    sans_fin = {"x": [{"chaine": "A", "acces": "gratuit", "url": None, "confirme": True}]}
    assert build.chaines_evenement(sans_fin, "x", None, "2027-01-01")[0]["confirme"] is False
    assert build.chaines_evenement(TABLEAU, "top14", None, "n'importe quoi") == [] == build.chaines_evenement(TABLEAU, "inconnue", None, "2027-01-01")


def test_calendrier_du_telephone_ecrit_certains_matchs():
    e = {"competition": "Mondial", "type": "match", "etapes": [], "tv": build.chaines_evenement(TABLEAU, "champions_cup", None, "2027-01-08T19:00:00Z")}
    texte = agenda._description(e)
    assert "beIN Sports (payant) ; France TV (gratuit), certains matchs" in texte and "à vérifier" not in texte
    assert "certaines courses" in agenda._description(dict(e, type="epreuve"))
