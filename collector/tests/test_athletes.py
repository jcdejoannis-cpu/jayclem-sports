"""Athlètes des listes officielles (FIS, IBU, UCI, World Aquatics) : tri, vie privée, validation, filet, fichiers écrits.
Toutes les données viennent de tests/fixtures/athletes.json : noms inventés, dates fausses."""
import io
import json
import zipfile
from datetime import datetime, timedelta, timezone

import pytest

import build
import validate
from providers.athletes_commun import fusionner, nom_propre
from providers.athletes_fis import AthletesFIS
from providers.athletes_ibu import AthletesIBU
from providers.athletes_natation import AthletesNatation
from providers.athletes_uci import AthletesUCI, nom_uci
from providers.base import SourceIndisponible

MAINTENANT = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
CHAMPS = {"id", "nom", "sport", "nation", "genre", "categorie", "niveau", "disciplines"}


@pytest.fixture(scope="module")
def fixtures():
    return build.charger_fixtures()


@pytest.fixture(scope="module")
def reglages():
    return build.charger_yaml("config.yaml")["athletes"]


def _lire(source_cls, fixtures, reglages):
    s = source_cls(hors_ligne=True, fixtures=fixtures)
    s.maintenant = MAINTENANT
    return {a["nom"]: a for a in s.athletes(reglages)}


def _collecte(fixtures, reglages, sources=None, precedent=None, maintenant=MAINTENANT):
    return build.collecter_athletes(sources or build.sources_athletes_par_defaut(True, fixtures), reglages, maintenant,
                                    precedent)


def test_fis_francais_et_etrangers_internationaux(fixtures, reglages):
    a = _lire(AthletesFIS, fixtures, reglages)
    assert a["Alexis Fictif"]["niveau"] == "national" and a["Alexis Fictif"]["categorie"] == "senior"
    assert a["Alexis Fictif"]["disciplines"] == ["geant", "slalom"]
    assert a["Léa Essai"]["categorie"] == "junior" and a["Léa Essai"]["genre"] == "femmes"
    assert a["Jonas Exemple"]["niveau"] == "international" and a["Jonas Exemple"]["nation"] == "NOR"
    assert "Tom Petit" not in a          # 14 ans : trop jeune
    assert "Karl Lointain" not in a      # étranger hors des 100 premiers
    assert "Nina Sanspoint" not in a     # aucun point FIS


def test_fis_zip_trop_gros_refuse(fixtures, reglages, monkeypatch):
    import providers.athletes_fis as fis
    monkeypatch.setattr(fis, "TAILLE_MAX_CSV", 50)
    with pytest.raises(SourceIndisponible):
        _lire(AthletesFIS, fixtures, reglages)


def test_fis_zip_sans_les_bons_fichiers(reglages):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("../AL2527com.csv", "x")
        z.writestr("autre.txt", "x")
    with pytest.raises(SourceIndisponible):
        _lire(AthletesFIS, {"fis:liste": b.getvalue().hex()}, reglages)
    with pytest.raises(SourceIndisponible):
        _lire(AthletesFIS, {"fis:liste": b"pas un zip".hex()}, reglages)


def _fis_en_ligne(monkeypatch, codes_page, absents):
    """AthletesFIS « en ligne », sans réseau : la page cite codes_page ; les fichiers de absents répondent 404."""
    s = AthletesFIS(hors_ligne=False)
    html = " ".join(f'<a href="https://assets.fis-ski.com/DB/v2/download/fis-list/{c}.zip">' for c in codes_page)
    demandes = []
    monkeypatch.setattr(s, "get_texte", lambda url, maxi: (html, url))

    def get_octets(url, maxi):
        demandes.append(url.rsplit("/", 1)[1])
        if any(c in url for c in absents):
            raise SourceIndisponible("fis : échec de la requête (HTTPError 404)")
        return b"zip de " + url.encode()
    monkeypatch.setattr(s, "get_octets", get_octets)
    return s, demandes


def test_fis_liste_annoncee_pas_encore_en_ligne(monkeypatch):
    # Constat du 19/12/2026 : la page annonçait ALFP2627F, dont le fichier répondait 404.
    s, demandes = _fis_en_ligne(monkeypatch, ["ALFP2627F", "ALFP2627F", "ALFP2527F", "ALFP2427F"], {"ALFP2627F"})
    assert s._liste("page").endswith(b"ALFP2527F.zip")
    assert demandes == ["ALFP2627F.zip", "ALFP2527F.zip"]   # doublon de la page ignoré, on s'arrête à la 1re trouvée


def test_fis_liste_essais_limites(monkeypatch):
    codes = ["ALFP2627F", "ALFP2527F", "ALFP2427F", "ALFP2327F"]
    s, demandes = _fis_en_ligne(monkeypatch, codes, set(codes))
    with pytest.raises(SourceIndisponible):
        s._liste("page")
    assert len(demandes) == 3                                 # 3 essais au plus
    s, _ = _fis_en_ligne(monkeypatch, [], set())
    with pytest.raises(SourceIndisponible):
        s._liste("page")


def test_ibu_ages_et_categories(fixtures, reglages):
    a = _lire(AthletesIBU, fixtures, reglages)
    assert set(a) == {"Camille Fictive", "Hugo Junior"}  # enfant, ancien et âge inconnu écartés
    assert a["Hugo Junior"]["categorie"] == "junior"
    assert a["Camille Fictive"]["disciplines"] == ["biathlon"] and a["Camille Fictive"]["sport"] == "biathlon"


def test_uci_francais_et_elite_mondiale(fixtures, reglages):
    a = _lire(AthletesUCI, fixtures, reglages)
    assert a["Tomas Exemplaire"]["niveau"] == "international"
    assert a["Julien Fictif"]["niveau"] == "international"      # 150e : dans les 200 premiers
    assert a["Chloé Modele"]["niveau"] == "national"            # Française 400e : gardée, niveau national
    assert a["Anouk Van Der Essai"]["genre"] == "femmes"
    assert "Pedro Inconnu" not in a                              # étranger 900e


def test_natation(fixtures, reglages):
    a = _lire(AthletesNatation, fixtures, reglages)
    assert a["Ivan Rapide"]["niveau"] == "international"
    assert a["Noé Jeune"]["categorie"] == "junior"
    assert "Eli Tropjeune" not in a                              # 13 ans


def test_noms():
    assert nom_propre("POGAČAR", "Tadej") == "Tadej Pogačar"
    assert nom_uci("VAN DER POEL Mathieu") == "Mathieu Van Der Poel"
    assert nom_uci("O'CONNOR Ben") == "Ben O'Connor"


def test_validation_champs_fermes():
    brut = {"sport": "ski_alpin", "nom": "Alexis Fictif", "nation": "FRA", "genre": "hommes", "categorie": "senior",
            "niveau": "national", "disciplines": ["slalom"], "naissance": "1998-01-01", "club": "Club", "photo": "x"}
    a = validate.athlete(brut)
    assert set(a) == CHAMPS and a["id"] == "ski_alpin:alexis-fictif"
    for piege in ({"nom": "<img src=x>"}, {"nation": "France"}, {"genre": "mixte"}, {"sport": "foot"},
                  {"disciplines": ["piscine"]}, {"nom": "x" * 81}, {"categorie": "cadet"}):
        with pytest.raises(validate.DonneeInvalide):
            validate.athlete({**brut, **piege})


def test_collecte_complete_sans_donnee_personnelle(fixtures, reglages):
    r = _collecte(fixtures, reglages)
    tous = [a for liste in r["par_sport"].values() for a in liste]
    assert {a["sport"] for a in tous} == {"ski_alpin", "ski_nordique", "biathlon", "cyclisme_route", "vtt", "natation"}
    assert all(set(a) == CHAMPS for a in tous)
    texte = json.dumps(tous, ensure_ascii=False)
    for interdit in ("1998", "2008", "Birth", "naissance", "CLUB FICTIF", "9000001", "BTFRA", "UciId"):
        assert interdit not in texte
    assert r["rejets"] >= 1  # le nom piégé « <SCRIPT> »
    assert len({a["id"] for a in tous}) == len(tous)
    # Max Fictif est dans le classement mondial et dans le classement français : une seule fois, niveau international
    nat = [a for a in r["par_sport"]["natation"] if a["nom"] == "Max Fictif"]
    assert len(nat) == 1 and nat[0]["niveau"] == "international"
    # les Français d'abord
    assert r["par_sport"]["cyclisme_route"][0]["nation"] == "FRA"


def test_fusion_homonymes_de_nations_differentes(reglages):
    r = build.collecter_athletes([], reglages, MAINTENANT)
    assert r["par_sport"] == {}
    a = {"sport": "ski_alpin", "nom": "Jean Martin", "genre": "hommes", "categorie": "senior", "niveau": "national",
         "disciplines": ["slalom"]}
    f = fusionner([{**a, "nation": "FRA"}], [{**a, "nation": "SUI", "disciplines": ["geant"]},
                                             {**a, "nation": "FRA", "niveau": "international", "disciplines": ["geant"]}])
    fra = [x for x in f if x["nation"] == "FRA"][0]
    assert fra["niveau"] == "international" and fra["disciplines"] == ["geant", "slalom"]
    assert len(f) == 2


class UCIEnPanne(AthletesUCI):
    def athletes(self, reglages):
        raise SourceIndisponible("uci : échec de la requête vers dataride.uci.ch (HTTPError 500)")


def test_ecriture_puis_filet_et_relecture_quotidienne(fixtures, reglages, tmp_path):
    from test_build import construire
    d = construire()
    d["athletes"] = _collecte(fixtures, reglages)
    dossier = tmp_path / "precedent"
    index = build.ecrire(d, build.charger_yaml("cities.yaml"), build.charger_yaml("config.yaml"), dossier)
    cyclisme = next(s for s in index["sports"] if s["id"] == "cyclisme_route")
    assert cyclisme["athletes"] == "athletes/cyclisme_route.json" and cyclisme["nombre_athletes"] == 4
    assert not (dossier / "athletes" / "foot.json").exists()
    publie = json.loads((dossier / "athletes" / "cyclisme_route.json").read_text())
    assert publie["collecte_le"] == "2026-12-18T12:00:00Z"

    # moins de 24 h après : les listes ne sont pas relues, la liste publiée est reprise
    sources = [UCIEnPanne(hors_ligne=True, fixtures=fixtures)]
    r = _collecte(fixtures, reglages, sources, dossier, MAINTENANT + timedelta(hours=3))
    assert len(r["par_sport"]["cyclisme_route"]) == 4
    assert r["sources"][0]["source"] == "precedent/athletes-cyclisme_route"

    # plus de 24 h après, source en panne : filet, la liste garde sa date d'origine (relue dès que possible)
    r = _collecte(fixtures, reglages, sources, dossier, MAINTENANT + timedelta(hours=30))
    assert len(r["par_sport"]["cyclisme_route"]) == 4
    assert r["collecte_le"]["cyclisme_route"] == "2026-12-18T12:00:00Z"
    assert any(s["source"] == "uci/athletes" and not s["ok"] for s in r["sources"])


def test_fichier_precedent_piege_revalide(fixtures, reglages, tmp_path):
    (tmp_path / "athletes").mkdir()
    (tmp_path / "athletes" / "cyclisme_route.json").write_text(json.dumps({"collecte_le": "2026-12-18T10:00:00Z", "athletes": [
        {"nom": "<script>x</script>", "nation": "FRA", "genre": "hommes", "categorie": "senior", "niveau": "national",
         "disciplines": ["route"]},
        {"nom": "Julien Fictif", "nation": "FRA", "genre": "hommes", "categorie": "senior", "niveau": "national",
         "disciplines": ["route"], "naissance": "1990-01-01"}]}))
    r = _collecte(fixtures, reglages, [UCIEnPanne(hors_ligne=True, fixtures=fixtures)], tmp_path)
    assert [a["nom"] for a in r["par_sport"]["cyclisme_route"]] == ["Julien Fictif"]
    assert "naissance" not in r["par_sport"]["cyclisme_route"][0]


def test_etrangers_tires_des_resultats_biathlon_et_nordique():
    """Biathlon, saut, combiné : pas de liste officielle des étrangers, les 30 premiers d'une course la complètent."""
    classement = [{"rang": 1, "nom": "Johannes Fictifsen", "nation": "NOR"},
                  {"rang": 2, "nom": "Camille Fictive", "nation": "FRA"},
                  {"rang": 3, "nom": "<script>x</script>", "nation": "GER"}]
    base = {"type": "epreuve", "genre": "femmes", "discipline": "biathlon_sprint",
            "resultat": {"podium": classement, "classement": classement, "francais": [], "leader": None}}
    evenements = [dict(base, sport="biathlon", nom="Sprint femmes"),
                  dict(base, sport="biathlon", nom="Relais femmes", resultat=dict(base["resultat"], classement=[
                      {"rang": 1, "nom": "Norvège", "nation": "NOR"}])),
                  dict(base, sport="ski_alpin", nom="Géant femmes", discipline="geant")]  # alpin : liste officielle
    officiels = {"biathlon": [validate.athlete({"sport": "biathlon", "nom": "Camille Fictive", "nation": "FRA",
                                                "genre": "femmes", "categorie": "senior", "niveau": "national",
                                                "disciplines": ["biathlon"]})]}
    assert build.ajouter_athletes_des_resultats(officiels, evenements) == 1
    assert [(a["nom"], a["niveau"]) for a in officiels["biathlon"]] == [("Camille Fictive", "national"),
                                                                       ("Johannes Fictifsen", "international")]
    assert "ski_alpin" not in officiels and all(set(a) == CHAMPS for a in officiels["biathlon"])
