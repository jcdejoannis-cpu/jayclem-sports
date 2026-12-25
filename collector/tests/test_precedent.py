"""Filet « collecte précédente » : une compétition dont la source est en panne garde ses matchs publiés la fois d'avant."""
import json

import pytest

import build
from providers.base import SourceIndisponible
from providers.calendrier import Calendrier
from providers.espn import ESPN
from providers.ffhg import FFHG
from providers.football_data import FootballData
from providers.precedent import Precedent
from providers.thesportsdb import TheSportsDB
from test_build import construire, ecrire


class MagnusEnPanne(TheSportsDB):
    def evenements(self, competition, *a, **k):
        if competition["id"] == "magnus":
            raise SourceIndisponible("thesportsdb : échec de la requête (HTTPError 429)")
        return super().evenements(competition, *a, **k)


def _publier_avant(tmp_path):
    """Une première collecte normale, écrite comme sur le site (mêmes sources que les tests ci-dessous)."""
    dossier = tmp_path / "precedent"
    fixtures = build.charger_fixtures()
    ecrire(construire([FootballData(hors_ligne=True, fixtures=fixtures), ESPN(hors_ligne=True, fixtures=fixtures),
                       TheSportsDB(hors_ligne=True, fixtures=fixtures), Calendrier()]), dossier)
    return dossier


def _sources(fixtures, dossier):
    return [FootballData(hors_ligne=True, fixtures=fixtures), ESPN(hors_ligne=True, fixtures=fixtures),
            MagnusEnPanne(hors_ligne=True, fixtures=fixtures),
            Precedent(dossier), Calendrier()]


def test_source_en_panne_matchs_repris(tmp_path, caplog):
    dossier = _publier_avant(tmp_path)
    avant = [e for e in json.loads((dossier / "sports" / "hockey.json").read_text())["evenements"] if e["competition_id"] == "magnus"]
    assert avant
    d = construire(_sources(build.charger_fixtures(), dossier))
    apres = [m for m in d["matchs"] if m["competition_id"] == "magnus"]
    assert {m["id"] for m in apres} == {e["id"] for e in avant}
    assert "repris de la collecte précédente" in caplog.text
    # les autres compétitions ne sont pas reprises : elles viennent de leur source du jour
    assert not any(s["source"].startswith("precedent/") and s["source"] != "precedent/magnus" for s in d["sources"])


def test_sans_panne_rien_n_est_repris(tmp_path):
    dossier = _publier_avant(tmp_path)
    fixtures = build.charger_fixtures()
    d = construire([FootballData(hors_ligne=True, fixtures=fixtures), ESPN(hors_ligne=True, fixtures=fixtures),
                    TheSportsDB(hors_ligne=True, fixtures=fixtures),
                    Precedent(dossier), Calendrier()])
    assert not any(s["source"].startswith("precedent/") for s in d["sources"])


def test_fichier_precedent_piege_ou_absent(tmp_path):
    dossier = tmp_path / "precedent"
    (dossier / "sports").mkdir(parents=True)
    piege = {"id": "x1", "type": "match", "sport": "hockey", "niveau": "pro", "genre": "hommes", "competition": "Ligue Magnus",
             "competition_id": "magnus", "debut": "2026-12-20T19:00:00Z", "domicile": "<script>alert(1)</script>",
             "exterieur": "Gap", "statut": "a_venir", "tv": [], "source": "thesportsdb"}
    (dossier / "sports" / "hockey.json").write_text(json.dumps({"evenements": [piege, "pas un objet"]}))
    d = construire(_sources(build.charger_fixtures(), dossier))
    assert not any("<" in json.dumps(m) for m in d["matchs"])  # repassé par la validation : rejeté
    vide = construire(_sources(build.charger_fixtures(), tmp_path / "absent"))  # premier jour : aucun fichier
    assert not any(m["competition_id"] == "magnus" for m in vide["matchs"])


class PrincipaleEnPanne(ESPN):
    """La source « complète » de la Ligue Magnus (la fédération) refuse le robot."""
    def evenements(self, competition, *a, **k):
        if competition["id"] == "magnus":
            raise SourceIndisponible("ffhg : échec de la requête (HTTPError 403)")
        return super().evenements(competition, *a, **k)


def test_source_de_secours_trop_maigre_completee(tmp_path):
    """23/12/2026 : la fédération refuse, TheSportsDB ne donne que quelques matchs ; ceux déjà publiés ne doivent pas disparaître."""
    fixtures = build.charger_fixtures()
    dossier = _publier_avant(tmp_path)
    fichier = dossier / "sports" / "hockey.json"
    data = json.loads(fichier.read_text())
    modele = next(e for e in data["evenements"] if e["competition_id"] == "magnus" and e["statut"] == "a_venir")
    anciens = [{**modele, "id": f"ffhg:{i}", "source": "ffhg", "debut": f"2027-01-{i:02d}T19:00:00Z",
                "tv": [{"chaine": "Ancienne chaîne", "acces": "gratuit", "url": None}]} for i in range(1, 21)]
    data["evenements"] += anciens
    fichier.write_text(json.dumps(data))
    classement = {"competition_id": "magnus", "saison": "2026-2027", "source": "ffhg",
                  "tableaux": [{"titre": "Ligue Magnus", "lignes": [{"rang": 1, "nom": "Dragons de Rouen", "points": 60}]}]}
    (dossier / "competitions").mkdir(exist_ok=True)
    (dossier / "competitions" / "magnus.json").write_text(json.dumps(classement))
    d = construire([PrincipaleEnPanne(hors_ligne=True, fixtures=fixtures), TheSportsDB(hors_ligne=True, fixtures=fixtures), Precedent(dossier), Calendrier()])
    magnus = [m for m in d["matchs"] if m["competition_id"] == "magnus"]
    assert {e["id"] for e in anciens} <= {m["id"] for m in magnus}              # rien n'est perdu
    assert not any(c["chaine"] == "Ancienne chaîne" for m in magnus for c in m["tv"])  # chaînes remises à jour
    assert any(m["source"] == "thesportsdb" for m in magnus)                     # les matchs frais du secours sont gardés
    assert len({(m["debut"][:10], m["domicile"]) for m in magnus}) == len(magnus)  # sans doublon
    assert d["classements"]["magnus"]["tableaux"][0]["lignes"][0]["nom"] == "Dragons de Rouen"


def test_source_de_secours_suffisante_rien_n_est_repris(tmp_path):
    fixtures = build.charger_fixtures()
    dossier = _publier_avant(tmp_path)
    d = construire([PrincipaleEnPanne(hors_ligne=True, fixtures=fixtures), TheSportsDB(hors_ligne=True, fixtures=fixtures), Precedent(dossier), Calendrier()])
    assert not any(s["source"] == "precedent/magnus" for s in d["sources"])


class ClassementEnPanne(FFHG):
    """Les matchs arrivent, mais la page du classement ne répond pas."""
    def classements(self, competition):
        raise SourceIndisponible("ffhg : classement refusé (essai)")


@pytest.mark.parametrize("jour, repris", [("2026-12-15", True), ("2026-11-01", False)])
def test_classement_seul_en_panne_repris_trois_semaines_au_plus(tmp_path, jour, repris):
    (tmp_path / "competitions").mkdir()
    (tmp_path / "competitions" / "magnus.json").write_text(json.dumps({
        "competition_id": "magnus", "saison": "2026-2027", "collecte_le": f"{jour}T08:00:00Z",
        "tableaux": [{"titre": "Saison régulière", "lignes": [{"rang": 1, "nom": "Dragons de Rouen", "points": 60, "joues": 24}]}]}))
    d = construire([ClassementEnPanne(hors_ligne=True, fixtures=build.charger_fixtures()), Precedent(tmp_path)])
    assert ("magnus" in d["classements"]) is repris
    if repris:
        assert d["classements"]["magnus"]["collecte_le"] == f"{jour}T08:00:00Z"   # l'appli peut écrire de quand il date
    assert any(m["competition_id"] == "magnus" for m in d["matchs"]) and not any(m["source"] == "precedent" for m in d["matchs"])


def test_saisie_a_la_main_jamais_reprise(tmp_path):
    """Une date corrigée à la main ne doit pas réapparaître avec l'ancienne si la source est en panne ce jour-là."""
    (tmp_path / "sports").mkdir()
    ancien = {"id": "cal:vieux", "competition_id": "six_nations_f", "source": "calendrier"}
    (tmp_path / "sports" / "rugby.json").write_text(json.dumps({"evenements": [ancien, {**ancien, "id": "tsdb:1", "source": "thesportsdb"}]}))
    p = Precedent(tmp_path)
    p.a_reprendre.add("six_nations_f")
    assert [e["id"] for e in p.evenements({"id": "six_nations_f", "sport": "rugby"}, None, 183)] == ["tsdb:1"]
