"""Filet « collecte précédente » : une compétition dont la source est en panne garde ses matchs publiés la fois d'avant."""
import json

import build
from providers.base import SourceIndisponible
from providers.calendrier import Calendrier
from providers.espn import ESPN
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
