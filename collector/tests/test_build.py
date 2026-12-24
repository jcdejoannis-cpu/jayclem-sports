import json
from datetime import datetime, timezone

import build
from providers.base import SourceIndisponible
from providers.football_data import FootballData
from providers.thesportsdb import TheSportsDB

MAINTENANT = datetime(2026, 12, 16, 12, tzinfo=timezone.utc)


def construire(fournisseurs=None):
    fixtures = build.charger_fixtures()
    fournisseurs = fournisseurs or build.fournisseurs_par_defaut(True, fixtures)
    d = build.construire(fournisseurs, build.charger_yaml("config.yaml"), build.charger_yaml("cities.yaml"),
                         build.charger_yaml("tv/broadcasters.yaml"), MAINTENANT)
    d["matchs"] = [e for e in d["evenements"] if e["type"] == "match"]
    return d


def ecrire(d, dossier):
    return build.ecrire(d, build.charger_yaml("cities.yaml"), build.charger_yaml("config.yaml"), dossier)


def test_build_hors_ligne_produit_des_matchs_valides():
    d = construire()
    assert d["matchs"], "aucun match produit"
    assert d["rejets"] == 9  # les <script> piégés (football-data, ESPN, FFHB, UCI, VTT, FIS, natation…), le rallye, le Grand Prix moto
    # et la course de cyclocross piégés
    for m in d["evenements"]:
        assert "<" not in json.dumps(m)


def test_rapaces_de_gap_a_domicile_et_a_l_exterieur():
    d = construire()
    gap = [m for m in d["matchs"] if "Gap" in (m["ville_domicile"], m["ville_exterieur"])]
    assert any(m["ville_domicile"] == "Gap" and m["statut"] == "a_venir" for m in gap)
    assert any(m["ville_exterieur"] == "Gap" and m["statut"] == "a_venir" for m in gap)
    assert any(m["statut"] == "termine" and m["score_domicile"] is not None for m in gap)


def test_doublon_entre_sources_supprime():
    d = construire()
    classiques = [m for m in d["matchs"] if m["ville_domicile"] == "Marseille" and m["ville_exterieur"] == "Paris"]
    assert len(classiques) == 1


def test_plusieurs_chaines_avec_liens():
    d = construire()
    l1 = next(m for m in d["matchs"] if m["competition_id"] == "ligue1")
    assert [c["chaine"] for c in l1["tv"]] == ["Ligue 1+"] and l1["tv"][0]["confirme"] is True
    assert all(c["url"].startswith("https://") for c in l1["tv"])
    magnus = next(m for m in d["matchs"] if m["competition_id"] == "magnus")
    assert magnus["tv"][0]["chaine"] == "Magnus.tv"


def test_matchs_a_venir_sans_limite_et_resultats_sur_6_mois():
    d = construire()
    dates = [m["debut"] for m in d["matchs"]]
    assert "2027-03-06T19:30:00Z" in dates          # à plus de 30 jours : gardé
    assert not any(x.startswith("2026-02") for x in dates)  # plus de 6 mois : écarté
    assert "2026-10-03T19:30:00Z" in dates          # moins de 6 mois : gardé


def test_genre_hommes_femmes():
    d = construire()
    assert any(m["genre"] == "femmes" and m["sport"] == "hand" for m in d["matchs"])
    assert build.genre_equipe("Gap Handball F") == "femmes"
    assert build.genre_equipe("F.C. Nantes") is None


def test_analyses_ecrites_par_sport(tmp_path):
    d = construire()
    ecrire(d, tmp_path)
    a = json.loads((tmp_path / "analyses" / "hockey.json").read_text(encoding="utf-8"))
    gap = next(x for x in a["analyses"] if x["equipe"] == "Rapaces de Gap")
    assert gap["forme"] == ["D", "V", "V"]
    foot = json.loads((tmp_path / "analyses" / "foot.json").read_text(encoding="utf-8"))
    assert all(x["equipe"] != "Rapaces de Gap" for x in foot["analyses"])
    assert "analyses" not in json.loads((tmp_path / "sports" / "hockey.json").read_text(encoding="utf-8"))


def test_source_en_panne_ne_bloque_pas_le_build():
    class EnPanne(TheSportsDB):
        def evenements(self, *a, **k):
            raise SourceIndisponible("panne simulée")

    fixtures = build.charger_fixtures()
    d = construire([EnPanne(hors_ligne=True), FootballData(hors_ligne=True, fixtures=fixtures)])
    assert any(not s["ok"] for s in d["sources"])
    assert d["matchs"]  # football-data a quand même fourni la Ligue 1


def test_resolveur_villes():
    r = build.ResolveurVilles(build.charger_yaml("cities.yaml"))
    assert r.ville("Rapaces de Gap") == "Gap"
    assert r.ville("Diables Rouges de Briançon") == "Briançon"
    assert r.ville("Stade Rennais") == "Rennes"
    assert r.ville("Olympique Lyonnais") == "Lyon"
    assert r.ville("Paulhan FC") is None  # « pau » ne doit pas matcher dans « Paulhan »


def test_aucune_cle_dans_la_sortie(tmp_path, monkeypatch):
    monkeypatch.setenv("FOOTBALL_DATA_KEY", "cle-secrete-de-test")
    d = construire()
    ecrire(d, tmp_path)
    for f in tmp_path.rglob("*.json"):
        assert "cle-secrete-de-test" not in f.read_text(encoding="utf-8")


def test_match_a_venir_perime_ecarte():
    """Un match « à venir » dont la date a plus de 3 jours (score jamais publié) n'est plus publié ; un récent reste."""
    from providers.base import Fournisseur

    def match(ident, jours):
        debut = (MAINTENANT - __import__("datetime").timedelta(days=jours)).strftime("%Y-%m-%dT%H:%M:%SZ")
        return {"type": "match", "id": ident, "sport": "foot", "niveau": "pro", "competition": "Ligue 1", "competition_id": "ligue1",
                "genre": "hommes", "debut": debut, "domicile": "Equipe Alpha", "exterieur": "Equipe Beta", "statut": "a_venir",
                "source": "test"}

    class Fausse(Fournisseur):
        nom = "fausse"

        def evenements(self, competition, *a, **k):
            return [match("vieux", 10), match("recent", 1), match("futur", -5)] if competition["id"] == "ligue1" else []

    d = construire([Fausse(hors_ligne=True)])
    assert sorted(e["id"] for e in d["evenements"]) == ["futur", "recent"]


def test_familles_de_sports_dans_l_index(tmp_path):
    index = ecrire(construire(), tmp_path)
    assert [f["id"] for f in index["familles"]] == ["football", "equipe", "cyclisme", "ski", "mecanique", "natation"]
    ids_sports = {s["id"] for s in index["sports"]}
    for f in index["familles"]:
        assert f["icone"] in ids_sports and f["nom"] and f["nom_court"]
    assert all(s["famille"] in {f["id"] for f in index["familles"]} for s in index["sports"])
    assert {s["id"] for s in index["sports"] if s["famille"] == "cyclisme"} == {"cyclisme_route", "cyclocross", "vtt"}


def test_un_fichier_par_sport_et_index_coherent(tmp_path):
    d = construire()
    index = ecrire(d, tmp_path)
    assert not (tmp_path / "matchs.json").exists()  # ancien gros fichier supprimé
    ids = [s["id"] for s in index["sports"]]
    assert ids == ["foot", "hand", "hockey", "rugby", "cyclisme_route", "cyclocross", "vtt", "ski_alpin", "ski_nordique",
                   "biathlon", "natation", "f1", "rallye", "moto", "motocross"]
    for s in index["sports"]:
        fichier = tmp_path / s["fichier"]
        assert fichier.stat().st_size == s["octets"]
        contenu = json.loads(fichier.read_text(encoding="utf-8"))
        assert len(contenu["evenements"]) == s["nombre"]
        assert all(e["sport"] == s["id"] for e in contenu["evenements"])
    # l'index reste petit : c'est le seul fichier chargé à l'ouverture
    assert (tmp_path / "index.json").stat().st_size < 40_000  # 15 sports depuis l’étape 13
    assert any(e["nom"] == "Rapaces de Gap" and e["ville"] == "Gap" for e in index["equipes"])
    assert any(a["nom"] == "Camille Roussel" and a["nation"] == "FRA" for a in index["athletes"])
    f1 = next(c for c in index["competitions"] if c["id"] == "f1")
    assert f1["classement"] == "competitions/f1.json" and (tmp_path / f1["classement"]).exists()


def test_epreuves_de_toutes_les_sources():
    d = construire()
    epreuves = [e for e in d["evenements"] if e["type"] == "epreuve"]
    assert {e["source"] for e in epreuves} == {"jolpica", "ibu", "thesportsdb", "calendrier", "uci", "fis", "worldaquatics"}
    sprint = next(e for e in epreuves if e["id"] == "ibu:bt2627swrlcp02swsp")
    assert sprint["resultat"]["podium"][0]["nom"] == "Ingrid Lundberg"
    assert [p["nom"] for p in sprint["resultat"]["francais"]] == ["Camille Roussel", "Léa Boyer"]
    bornand = [e for e in epreuves if e["ville"] == "Le Grand-Bornand"]
    assert bornand and all(e["en_france"] for e in bornand)
    assert any(e["discipline"] == "biathlon_relais_mixte" and e["genre"] == "mixte" for e in bornand)
    roubaix = next(e for e in epreuves if e["nom"] == "Paris-Roubaix")
    assert roubaix["date_confirmee"] is True and roubaix["source"] == "uci" and roubaix["en_france"]
    assert [c["chaine"] for c in roubaix["tv"]] == ["Eurosport", "France TV"]


def test_epreuve_ancienne_ecartee_mais_longue_epreuve_gardee_jusqu_a_sa_fin():
    class Fausse(build.Calendrier):
        def evenements(self, comp, *a):
            if comp["id"] != "grands_tours":
                return []
            base = {"type": "epreuve", "sport": "cyclisme_route", "genre": "hommes", "competition": "Grands Tours",
                    "competition_id": "grands_tours", "discipline": "route", "categorie": "grand_tour",
                    "statut": "termine", "source": "calendrier"}
            return [dict(base, id="cal:vieux", nom="Très vieux tour", debut="2026-03-01", fin="2026-03-20"),
                    dict(base, id="cal:long", nom="Long tour", debut="2026-05-20", fin="2026-06-20")]

    d = construire([Fausse()])
    noms = [e["nom"] for e in d["evenements"]]
    assert "Long tour" in noms and "Très vieux tour" not in noms


def test_clubs_rattaches_a_leur_ville():
    """« Près de chez moi » a besoin de la ville de chaque club (rugby surtout), sans confondre deux villes."""
    r = build.ResolveurVilles(build.charger_yaml("cities.yaml"))
    attendu = {"RC Toulonnais": "Toulon", "Section Paloise": "Pau", "Stade Rochelais": "La Rochelle",
               "Stade Toulousain": "Toulouse", "Aviron Bayonnais": "Bayonne", "Racing Métro 92": "Nanterre",
               "USA Perpignan": "Perpignan", "Olympique de Marseille": "Marseille", "OL Lyonnes": "Lyon",
               "Diables Rouges de Briançon": "Briançon", "Club Inconnu": None}
    assert {nom: r.ville(nom) for nom in attendu} == attendu
    noms = [v["nom"] for v in build.charger_yaml("cities.yaml")]
    assert len(noms) == len(set(noms))


def test_noms_longs_pas_confondus_par_l_anti_doublon():
    """« Mondiaux de cyclisme sur route · contre-la-montre · Élite hommes » et « … Espoirs hommes » : deux courses."""
    base = {"type": "epreuve", "sport": "cyclisme_route", "competition_id": "cyclisme_mondiaux", "genre": "hommes",
            "discipline": "route", "debut": "2026-09-20T00:00:00Z"}
    a = build.cles_doublon(dict(base, id="uci:1", nom="Mondiaux de cyclisme sur route · contre-la-montre · Élite hommes"))
    b = build.cles_doublon(dict(base, id="uci:2", nom="Mondiaux de cyclisme sur route · contre-la-montre · Espoirs hommes"))
    assert not set(a) & set(b)


class _Source:
    """Fausse source : donne les épreuves reçues, sans Internet."""
    def __init__(self, nom, *dates, complet=False):
        self.nom, self.dates, self.complet = nom, dates, complet

    def evenements(self, comp, jours_a_venir, jours_resultats):
        return [{"id": f"{self.nom}:{i}", "type": "epreuve", "sport": comp["sport"], "genre": "hommes", "competition": comp["nom"],
                 "competition_id": comp["id"], "nom": "Paris-Essai", "discipline": comp["discipline"], "categorie": comp["categorie"],
                 "debut": f"{d}T00:00:00Z", "statut": "a_venir", "source": self.nom} for i, d in enumerate(self.dates)]

    def classements(self, comp):
        return None


def test_meme_nom_dans_l_annee_une_source_ou_deux():
    config = {**build.charger_yaml("config.yaml")}
    config["competitions"] = [next(c for c in config["competitions"] if c["id"] == "vtt_cdm")]
    maintenant = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
    def dates(*sources):
        return [(e["source"], e["debut"][:10]) for e in build.construire(list(sources), config, [], {}, maintenant)["evenements"]]
    # une source : deux manches du même nom sont deux courses ; le même jour, c'est un doublon
    assert dates(_Source("a", "2027-05-01", "2027-06-01", "2027-06-01")) == [("a", "2027-05-01"), ("a", "2027-06-01")]
    # deux sources : même nom à deux dates proches = la même course, la première source gagne
    assert dates(_Source("a", "2027-05-01", "2027-06-01"), _Source("b", "2027-05-02")) == [("a", "2027-05-01"), ("a", "2027-06-01")]


def test_un_pays_de_relais_n_est_pas_un_athlete():
    relais = {"type": "epreuve", "sport": "biathlon", "resultat": {"leader": None, "francais": [{"nom": "Camille Roussel", "nation": "FRA"}],
              "podium": [{"nom": "Norway", "nation": "NOR"}, {"nom": "France 1", "nation": "FRA"}, {"nom": "Suède 2", "nation": "SWE"}]}}
    assert [a["nom"] for a in build.athletes_connus([relais], {})] == ["Camille Roussel"]
