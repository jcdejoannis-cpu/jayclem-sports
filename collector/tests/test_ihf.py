"""Mondial de hand : site officiel de l'IHF (fausses pages de fixtures/ihf.json, pièges fabriqués ici)."""
import copy
from datetime import datetime, timezone

import pytest
import yaml

import build
import validate
from providers.base import SourceIndisponible
from providers.ihf import IHF, phase_fr

MAINTENANT = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
CONFIG = yaml.safe_load((build.ICI / "config.yaml").read_text(encoding="utf-8"))
MONDIAL = next(c for c in CONFIG["competitions"] if c["id"] == "mondial_hand")
MONDIAL_F = next(c for c in CONFIG["competitions"] if c["id"] == "mondial_hand_f")
ACCUEIL = "ihf:/competitions/men/308/30th-ihf-mens-handball-world-championship-2027-germany/263667"


def lecteur(fixtures=None):
    f = IHF(hors_ligne=True, fixtures=fixtures if fixtures is not None else build.charger_fixtures())
    f.maintenant = MAINTENANT
    return f


def matchs(f=None, comp=MONDIAL):
    return {m["id"]: m for m in (f or lecteur()).evenements(comp, None, 183)}


def test_phases():
    assert phase_fr("Preliminary round Group D") == "Tour préliminaire, groupe D"
    assert phase_fr("Semi-finals") == "Demi-finale" and phase_fr("Bronze Medal Match") == "Match pour la 3e place"
    assert phase_fr("Something else") is None


def test_matchs():
    ms = matchs()
    # 911 : une équipe pas encore connue (« A3 ») ; 920 : finale sans équipes ni heure
    assert set(ms) == {"ihf:900", "ihf:901", "ihf:910"}
    for m in ms.values():
        validate.match(m)
    fini = ms["ihf:900"]
    assert (fini["domicile"], fini["exterieur"], fini["score_domicile"], fini["score_exterieur"]) == ("France", "Koweït", 35, 22)
    assert fini["statut"] == "termine" and fini["debut"] == "2026-12-10T19:30:00Z"  # 20:30 à Berlin = 19:30 UTC
    assert fini["competition"] == "Championnat du monde de handball – Tour préliminaire, groupe D"
    assert fini["lieu"] == "Stuttgart / Porsche-Arena"
    assert (ms["ihf:901"]["score_domicile"], ms["ihf:901"]["score_exterieur"]) == (28, 28)
    a_venir = ms["ihf:910"]
    assert a_venir["statut"] == "a_venir" and a_venir["score_domicile"] is None and a_venir["exterieur"] == "France"


def test_pieges():
    fx = copy.deepcopy(build.charger_fixtures())
    cle = next(k for k in fx if k.endswith("/matches/2026-12-10"))
    fx[cle] = (fx[cle].replace(">Kuwait<", ">&lt;script&gt;alert(1)&lt;/script&gt;<")
               .replace(">Brazil<", "><b>Brésil</b><").replace("35-22", "35-<b>22</b>"))
    ms = matchs(lecteur(fx))
    assert ms["ihf:900"]["score_domicile"] is None  # score illisible : rien d'inventé
    with pytest.raises(validate.DonneeInvalide):
        validate.match(ms["ihf:900"])  # balise cachée (écrite &lt;…&gt;) dans un nom : refusée par la validation
    assert ms["ihf:901"]["domicile"] == "Brésil"  # vraies balises : retirées, seul le texte reste
    assert lecteur(fx).evenements({"id": "x", "nom": "X"}, None, 183) == []


def test_adresse_et_fuseau_controles():
    f = lecteur()
    with pytest.raises(SourceIndisponible):
        f.evenements({**MONDIAL, "ihf": {**MONDIAL["ihf"], "fuseau": "Mars/Olympus"}}, None, 183)
    fx = copy.deepcopy(build.charger_fixtures())
    fx[ACCUEIL] = "<html>rien</html>"
    assert matchs(lecteur(fx)) == {}  # édition annoncée, programme pas encore publié
    fx["ihf:/competitions"] = '<a href="https://ailleurs.example/competitions/men/308/30th-ihf-mens-handball-world-championship-2027-x/1">x</a>'
    with pytest.raises(SourceIndisponible):
        matchs(lecteur(fx))


def test_edition_trouvee_toute_seule():
    def editions(annee, mois, comp):
        f = lecteur()
        f.maintenant = datetime(annee, mois, 15, tzinfo=timezone.utc)
        return [c.split("-championship-")[1][:4] for c in f._editions(comp["ihf"]["recherche"], comp["id"])]
    assert editions(2026, 12, MONDIAL) == ["2027"] and editions(2027, 6, MONDIAL) == ["2027"] and editions(2028, 12, MONDIAL) == ["2029"]
    assert editions(2026, 2, MONDIAL_F) == ["2025"] and editions(2026, 12, MONDIAL_F) == []  # ni clubs, ni fauteuil
    assert lecteur().evenements(MONDIAL_F, None, 183) == []
