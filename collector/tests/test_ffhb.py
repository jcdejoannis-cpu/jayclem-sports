"""FFHB (site officiel du handball) : pro en entier, clubs amateurs de la zone locale seulement, pièges rejetés."""
import logging

import pytest

import build
from providers.base import SourceIndisponible
from providers.ffhb import FFHB, blocs, joli_nom, liste, slug
from test_build import construire, ecrire


def _de(d, comp):
    return [m for m in d["matchs"] if m["competition_id"] == comp]


def test_starligue_vient_de_la_federation(caplog):
    with caplog.at_level(logging.INFO, logger="collecteur"):
        d = construire()
    matchs = _de(d, "starligue")
    assert matchs and {m["source"] for m in matchs} == {"ffhb"} and {m["niveau"] for m in matchs} == {"pro"}
    assert "/starligue sauté" in caplog.text and "thesportsdb/starligue=" not in caplog.text  # source complète : les suivantes sont sautées
    noms = {m["domicile"] for m in matchs} | {m["exterieur"] for m in matchs}
    assert "USAM Nîmes Gard" in noms and "PAUC Handball" in noms  # mêmes noms qu'avant (fiches et suivis gardés)


def test_match_de_gap_heure_de_paris_et_ville():
    d = construire()
    gap = [m for m in _de(d, "n3m_hand") if m["domicile"] == "Gap Handball" and m["statut"] == "a_venir"]
    assert gap and gap[0]["debut"] == "2026-12-19T19:00:00Z"  # 20 h à Paris
    assert gap[0]["ville_domicile"] == "Gap" and gap[0]["niveau"] == "amateur"
    joue = [m for m in _de(d, "n3m_hand") if m["exterieur"] == "Gap Handball" and m["statut"] == "termine"]
    assert joue and (joue[0]["score_domicile"], joue[0]["score_exterieur"]) == (21, 27)


def test_seules_les_poules_de_la_zone_locale_sont_lues(caplog):
    with caplog.at_level(logging.INFO, logger="collecteur"):
        d = construire()
    assert "ffhb/n3m_hand : 1 poule(s) avec un club de la zone locale sur 2" in caplog.text
    assert {m["source"] for m in _de(d, "n3m_hand")} == {"ffhb"}
    honneur = _de(d, "honneur_m_sud")
    villes = {m["ville_domicile"] for m in honneur} | {m["ville_exterieur"] for m in honneur}
    assert {"Embrun", "Saint-Bonnet-en-Champsaur", "Digne-les-Bains"} <= villes


def test_pieges_score_penalite_et_match_sans_date(caplog):
    with caplog.at_level(logging.INFO, logger="collecteur"):
        d = construire()
    assert not any("<" in m["domicile"] + m["exterieur"] for m in d["matchs"])
    assert "Événement rejeté (ffhb/n3m_hand) : domicile : contient du HTML" in caplog.text
    assert "1 match(s) sans date" in caplog.text
    penalite = [m for m in _de(d, "n3m_hand") if m["domicile"] == "Draguignan Var Handball" and m["statut"] == "termine"]
    assert penalite and penalite[0]["score_exterieur"] is None  # « PE » n'est pas un score


def test_lecture_des_blocs_json():
    page = ("<smartfire-component name='a---b' attributes=\"{&quot;x&quot;: [1, 2]}\"></smartfire-component>"
            "<smartfire-component name='a---b' attributes=\"{cassé\"></smartfire-component>"
            "<script>alert(1)</script>")
    assert blocs(page) == {"a---b": [{"x": [1, 2]}]}
    assert liste("[{'id': '1'}]") == [{"id": "1"}]          # texte Python : lu comme une valeur, jamais exécuté
    assert liste('[{"id": "1"}]') == [{"id": "1"}]
    assert liste("__import__('os').system('x')") == []     # du code n'est jamais exécuté
    assert liste("{'pas': 'une liste'}") == []


def test_noms_et_adresses():
    assert slug("NATIONALE 3 MASCULINE 2026-2027") == "nationale-3-masculine-2026-2027"
    assert slug("DAIKIN STARLIGUE 2026-27") == "daikin-starligue-2026-27"
    assert joli_nom("HANDBALL CLUB EMBRUN") == "Handball Club Embrun"
    assert joli_nom("CONV. EYGUIERES ISTRES (PNF)") == "Conv. Eyguieres Istres (PNF)"
    assert joli_nom("HANDBALL VAL D'ARGENS") == "Handball Val d'Argens"
    assert joli_nom("NIMES USAM GARD") == "USAM Nîmes Gard"


def test_saison_introuvable_ou_reglage_invalide():
    f = FFHB(hors_ligne=True, fixtures={"ffhb:/competitions/": "", "ffhb-redirection:/competitions/": "https://x.fr/"})
    with pytest.raises(SourceIndisponible):
        f.saison()
    f = FFHB(hors_ligne=True, fixtures=build.charger_fixtures())
    comp = {"id": "x", "nom": "X", "sport": "hand", "genre": "hommes", "ffhb": {"type": "regional", "ligue": "../../etc"}}
    with pytest.raises(SourceIndisponible):
        f.evenements(comp, None, 183)
    assert f.evenements({"id": "y", "nom": "Y", "sport": "hand"}, None, 183) == []  # pas de champ ffhb : rien


def test_pas_d_equipe_de_hand_en_double(tmp_path):
    index = ecrire(construire(), tmp_path)
    noms = [(e["nom"], e["genre"]) for e in index["equipes"] if e["sport"] == "hand"]  # Brésil hommes et Brésil femmes : deux équipes
    assert len(noms) == len(set(noms))


# --- Clubs locaux (clubs.yaml) ------------------------------------------------
import validate  # noqa: E402

VILLES = {"Gap", "Embrun"}


def _club(**champs):
    brut = {"nom": "Gap Handball", "sport": "hand", "ville": "Gap", "liens": []}
    brut.update(champs)
    return brut


def test_clubs_publies_dans_l_index(tmp_path):
    index = ecrire(construire(), tmp_path)
    gap = next(c for c in index["clubs"] if c["nom"] == "Gap Handball")
    assert gap["id"] == "hand:gap-handball" and gap["ville"] == "Gap"
    assert {l["type"] for l in gap["liens"]} == {"site", "facebook", "instagram", "youtube"}
    assert all(l["url"].startswith("https://") for c in index["clubs"] for l in c["liens"])


@pytest.mark.parametrize("liens", [
    [{"type": "site", "url": "http://gap-handball.com/"}],               # pas https
    [{"type": "site", "url": "javascript:alert(1)"}],
    [{"type": "facebook", "url": "https://faux-facebook.example/GapHandball"}],  # réseau social sur un autre site
    [{"type": "tiktok", "url": "https://www.tiktok.com/@x"}],            # type inconnu
    [{"type": "site", "url": "https://gap-handball.com/<script>"}],
])
def test_lien_de_club_refuse(liens):
    with pytest.raises(validate.DonneeInvalide):
        validate.club(_club(liens=liens), VILLES)


def test_club_ville_ou_sport_inconnus_refuses():
    with pytest.raises(validate.DonneeInvalide):
        validate.club(_club(ville="Atlantis"), VILLES)
    with pytest.raises(validate.DonneeInvalide):
        validate.club(_club(sport="curling"), VILLES)
    clubs = build.clubs_valides([_club(ville="Atlantis"), _club()], [{"nom": "Gap"}])
    assert [c["nom"] for c in clubs] == ["Gap Handball"]  # le club invalide est écarté, les autres restent


def test_classement_de_la_poule_sans_page_de_plus():
    d = construire()
    tableaux = d["classements"]["n3m_hand"]["tableaux"]
    assert [t["titre"] for t in tableaux] == ["Poule 8"] and d["classements"]["n3m_hand"]["saison"] == "2026-2027"
    gap = [l for l in tableaux[0]["lignes"] if l["nom"] == "Gap Handball"][0]
    assert (gap["rang"], gap["points"], gap["joues"], gap["equipe"]) == (8, 20, 10, "5 V · 0 N · 5 D")
    assert "starligue" not in d["classements"]   # pas de bloc classement dans la page : rien, et la collecte continue


def test_classement_illisible_ou_d_une_autre_poule_ignore():
    ligne = {"pouleId": "7", "place": "1", "point": "3", "joue": "1", "gagne": "1", "nul": "0", "perdu": "0", "equipe_libelle": "GAP HANDBALL"}
    page = lambda *l: {"competitions---mini-classement-or-ads": [{"classements": list(l)}]}
    poule = {"id": "7", "libelle": "POULE 2"}
    assert FFHB._tableau(page(ligne), poule)["titre"] == "Poule 2"
    assert FFHB._tableau(page(ligne), {"id": "8"}) is None
    assert FFHB._tableau(page(ligne, dict(ligne, point="?")), poule) is None        # une ligne illisible : pas de classement à trous
    assert FFHB._tableau(page(dict(ligne, joue="0", gagne="0")), poule) is None      # championnat pas commencé
    assert FFHB._tableau({}, poule) is None


def test_reserve_renommee_aussi_dans_le_classement():
    def match(comp):
        return {"type": "match", "source": "ffhb", "sport": "hand", "genre": "hommes", "competition_id": comp, "domicile": "Gap Handball", "exterieur": "Autre " + comp}
    classements = {c: {"tableaux": [{"lignes": [{"nom": "Gap Handball"}, {"nom": "Autre"}]}]} for c in ("haut", "bas")}
    build.numeroter_reserves([match("haut"), match("bas")], [{"id": "haut"}, {"id": "bas"}], classements)
    assert [classements[c]["tableaux"][0]["lignes"][0]["nom"] for c in ("haut", "bas")] == ["Gap Handball", "Gap Handball 2"]
