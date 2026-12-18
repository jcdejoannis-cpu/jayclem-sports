"""football-data.org : source complète de la Ligue 1, repli sur TheSportsDB, noms d'équipe, clé jamais journalisée."""
import logging

import pytest

import build
from providers import base
from providers.base import SourceIndisponible
from providers.football_data import FootballData
from providers.thesportsdb import TheSportsDB
from test_build import MAINTENANT, construire, ecrire


def _ligue1(d):
    return [m for m in d["matchs"] if m["competition_id"] == "ligue1"]


def test_ligue1_vient_seulement_de_football_data(caplog):
    with caplog.at_level(logging.INFO, logger="collecteur"):
        d = construire()
    l1 = _ligue1(d)
    assert len(l1) == 6  # 7 matchs fournis, dont 1 piégé et rejeté
    assert {m["source"] for m in l1} == {"football_data"}
    assert "espn/ligue1 sauté" in caplog.text  # une ligne par compétition (la 1re source sautée)
    assert not any(s["source"] == "thesportsdb/ligue1" for s in d["sources"])
    # les autres compétitions de TheSportsDB sont toujours lues
    assert any(m["competition_id"] == "ligue2" for m in d["matchs"])


def test_football_data_en_panne_thesportsdb_reprend():
    class EnPanne(FootballData):
        def evenements(self, *a, **k):
            raise SourceIndisponible("football_data : panne simulée")

    fixtures = build.charger_fixtures()
    d = construire([EnPanne(hors_ligne=True), TheSportsDB(hors_ligne=True, fixtures=fixtures)])
    l1 = _ligue1(d)
    assert l1 and {m["source"] for m in l1} == {"thesportsdb"}


def test_pas_d_equipe_en_double(tmp_path):
    index = ecrire(construire(), tmp_path)
    noms = [(e["nom"], e["genre"]) for e in index["equipes"] if e["sport"] == "foot"]  # OM et OM féminin : deux équipes
    assert ("Paris Saint-Germain", "hommes") in noms   # « PSG » de football-data ramené au nom habituel
    assert "PSG" not in {n for n, _ in noms}
    assert len(noms) == len(set(noms))


def test_noms_ramenes_aux_noms_habituels():
    from providers.football_data import nom_equipe
    assert nom_equipe({"shortName": "Olympique Lyon"}) == "Lyon"
    assert nom_equipe({"shortName": "Stade Rennais"}) == "Rennes"
    assert nom_equipe({"name": "Paris FC"}) == "Paris FC"
    assert nom_equipe({"shortName": "Nouveau Club"}) == "Nouveau Club"


def test_piege_rejete():
    d = construire()
    assert not any("<" in (m["domicile"] + m["exterieur"]) for m in d["matchs"])


def test_cle_refusee_jamais_dans_le_journal(monkeypatch, caplog):
    # Fausse valeur fabriquée pendant le test (pas une vraie clé, et rien qui y ressemble dans le dépôt).
    secret = "-".join(["valeur", "de", "test", "a", "ne", "jamais", "journaliser"])
    monkeypatch.setenv("FOOTBALL_DATA_KEY", secret)
    monkeypatch.setattr(base.time, "sleep", lambda s: None)

    class Reponse:
        status_code, headers = 401, {}
        def raise_for_status(self):
            err = base.requests.HTTPError("401 Client Error for url avec " + secret)
            err.response = self
            raise err

    class Session:
        headers = {}
        def get(self, *a, **k):
            assert k["headers"]["X-Auth-Token"] == secret  # la clé part dans l'en-tête prévu, pas dans l'adresse
            return Reponse()

    fd = FootballData(session=Session())
    fd.maintenant = MAINTENANT
    comp = {"id": "ligue1", "nom": "Ligue 1", "football_data_code": "FL1", "genre": "hommes"}
    with caplog.at_level(logging.INFO, logger="collecteur"), pytest.raises(SourceIndisponible) as exc:
        fd.evenements(comp, None, 183)
    assert "FOOTBALL_DATA_KEY" in str(exc.value) and "401" in str(exc.value)
    assert secret not in str(exc.value) and secret not in caplog.text


def test_sans_cle_le_journal_le_dit(monkeypatch, caplog):
    monkeypatch.delenv("FOOTBALL_DATA_KEY", raising=False)
    fd = FootballData()
    fd.maintenant = MAINTENANT
    comp = {"id": "ligue1", "nom": "Ligue 1", "football_data_code": "FL1", "genre": "hommes"}
    with caplog.at_level(logging.INFO, logger="collecteur"):
        assert fd.evenements(comp, None, 183) == []
        assert fd.evenements(comp, None, 183) == []
    assert caplog.text.count("FOOTBALL_DATA_KEY absent") == 1
