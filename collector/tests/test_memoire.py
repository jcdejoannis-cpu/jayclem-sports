"""Mémoire de TheSportsDB : ce qui est fini et déjà publié n'est plus redemandé (la clé gratuite bloque après une dizaine de demandes)."""
import json
from datetime import datetime, timezone

import build
import pytest
from providers import thesportsdb
from providers.thesportsdb import TheSportsDB

NOEL = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
CONFIG = {c["id"]: c for c in build.charger_yaml("config.yaml")["competitions"]}


def _pilote(rang, nom, nation):
    return {"rang": rang, "nom": nom, "nation": nation, "ecart": None}


def _course(podium, ident="tsdb:1", jour="2026-11-01"):
    return {"id": ident, "type": "epreuve", "sport": "moto", "genre": "mixte", "competition": "MotoGP", "competition_id": "motogp",
            "nom": "Grand Prix de Malaisie", "discipline": "motogp", "categorie": "championnat", "debut": f"{jour}T07:00:00Z", "fin": None,
            "ville": "Sepang", "pays": "MAS", "statut": "termine", "etapes": [], "tv": [], "source": "thesportsdb",
            "resultat": {"podium": podium, "classement": podium, "francais": []}}


def _match(jour, dom, ext, score, ident):
    return {"id": ident, "type": "match", "sport": "hand", "niveau": "pro", "genre": "femmes", "competition": "Euro", "competition_id": "euro_hand_f",
            "debut": f"{jour}T17:00:00Z", "domicile": dom, "exterieur": ext, "statut": "termine", "score_domicile": score[0],
            "score_exterieur": score[1], "tv": [], "source": "thesportsdb"}


def _collecte(tmp_path, monkeypatch, comp, publies, maintenant=NOEL):
    """Une collecte après la publication de `publies` : les événements, et les demandes faites à la source."""
    (tmp_path / "sports").mkdir(exist_ok=True)
    (tmp_path / "sports" / f"{CONFIG[comp]['sport']}.json").write_text(json.dumps({"evenements": publies}))
    demandes = []
    monkeypatch.setattr(TheSportsDB, "_get", lambda self, page, params: demandes.append((page, params)) or {})
    source = TheSportsDB(hors_ligne=True, precedent=tmp_path)
    config = {**build.charger_yaml("config.yaml"), "competitions": [CONFIG[comp]]}
    return build.construire([source, build.Calendrier()], config, [], {}, maintenant)["evenements"], demandes


JUSTE = [_pilote(1, "Marc Márquez", "ESP"), _pilote(2, "Marco Bezzecchi", "ITA"), _pilote(3, "Fabio Quartararo", "FRA")]


def test_course_deja_publiee_gardee_sans_la_redemander(tmp_path, monkeypatch):
    evenements, demandes = _collecte(tmp_path, monkeypatch, "motogp", [_course(JUSTE)])
    gardee = next(e for e in evenements if e["id"] == "tsdb:1")
    assert [p["nation"] for p in gardee["resultat"]["podium"]] == ["ESP", "ITA", "FRA"]
    jours = [p["d"] for page, p in demandes if page == "eventsday.php"]
    assert "2026-11-01" not in jours and "2026-10-31" in jours  # le Sprint de la veille, lui, manque encore
    assert len(jours) == thesportsdb.MAX_JOURS  # le rattrapage est étalé


@pytest.mark.parametrize("nations", [("MAS", "MAS", "MAS"), ("ESP", None, "FRA")])
def test_podium_faux_ou_incomplet_redemande(tmp_path, monkeypatch, nations):
    """Avant le 25/12/2026, l'appli publiait le pays de la course à la place de celui du pilote : ces podiums sont relus."""
    faux = [{**p, "nation": n} for p, n in zip(JUSTE, nations)]
    evenements, demandes = _collecte(tmp_path, monkeypatch, "motogp", [_course(faux)])
    assert not any(e["id"] == "tsdb:1" for e in evenements)
    assert "2026-11-01" in [p["d"] for page, p in demandes if page == "eventsday.php"]


def test_tournoi_fini_ses_tours_ne_sont_plus_lus(tmp_path, monkeypatch):
    euro = [_match("2026-12-05", "France", "Pologne", (30, 17), "tsdb:1"), _match("2026-12-20", "France", "Allemagne", (28, 18), "tsdb:2")]
    def tours(maintenant):
        evenements, demandes = _collecte(tmp_path, monkeypatch, "euro_hand_f", euro, maintenant)
        return len(evenements), len([1 for page, _ in demandes if page == "eventsround.php"])
    assert tours(datetime(2027, 1, 15, tzinfo=timezone.utc)) == (2, 0)
    assert tours(datetime(2026, 12, 25, tzinfo=timezone.utc))[1] > 0  # finale trop récente : encore relu


def test_pilotes_connus():
    pilotes = build.charger_yaml("pilotes.yaml")["pilotes"]
    assert all(isinstance(i, str) and i.isdigit() and len(v) == 2 and len(v[1]) == 3 for i, v in pilotes.items())
    noms = {v[0]: v[1] for v in pilotes.values()}
    assert noms["Marco Bezzecchi"] == "ITA" and noms["Marc Márquez"] == "ESP" and len(noms) == len(pilotes) >= 30
