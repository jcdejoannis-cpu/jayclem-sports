from datetime import datetime, timezone

import pytest

import build
import validate
from providers import pays
from providers.base import podium_et_francais, statut_par_dates
from providers.ibu_biathlon import competition_de, saison_ibu
from providers.jolpica_f1 import JolpicaF1
from providers.thesportsdb import discipline_ski, genre_epreuve, saisons
from validate import DonneeInvalide

MAINTENANT = datetime(2026, 12, 16, 12, tzinfo=timezone.utc)


def epreuve_valide(**surcharge):
    e = {
        "id": "cal:paris-roubaix:20270411", "type": "epreuve", "sport": "cyclisme_route", "genre": "hommes",
        "competition": "Monuments du cyclisme", "competition_id": "monuments", "nom": "Paris-Roubaix",
        "discipline": "route", "categorie": "monument", "debut": "2027-04-11", "ville": "Roubaix",
        "pays": "FRA", "statut": "a_venir", "source": "calendrier",
        "etapes": [{"numero": 1, "date": "2027-04-11T10:00:00Z", "nom": "Compiègne - Roubaix",
                    "depart": "Compiègne", "arrivee": "Roubaix", "parcours": "pavés"}],
        "resultat": {"podium": [{"rang": 1, "nom": "A", "nation": "BEL", "ecart": "5:58:12"},
                                {"rang": 2, "nom": "B", "nation": "NED", "ecart": "+12"}],
                     "francais": [{"rang": 9, "nom": "C", "nation": "FRA"}]},
    }
    e.update(surcharge)
    return e


def test_epreuve_valide():
    e = validate.evenement(epreuve_valide())
    assert e["type"] == "epreuve" and e["en_france"] is True and e["date_confirmee"] is True
    assert e["debut"] == "2027-04-11T00:00:00Z"
    assert e["etapes"][0]["arrivee"] == "Roubaix"
    assert e["resultat"]["francais"] == [{"rang": 9, "nom": "C", "nation": "FRA", "ecart": None}]
    assert validate.evenement(epreuve_valide(pays="ITA"))["en_france"] is False


def test_genre_mixte_accepte_pour_une_epreuve_mais_pas_pour_un_match():
    assert validate.epreuve(epreuve_valide(genre="mixte"))["genre"] == "mixte"


@pytest.mark.parametrize("champ,valeur", [
    ("discipline", "bmx"), ("discipline", "slalom"),          # slalom : discipline du ski, pas du cyclisme
    ("categorie", "kermesse"), ("pays", "France"), ("pays", "fr"), ("pays", "FRA<"),
    ("sport", "foot"),                                        # un sport d'équipe n'a pas d'épreuves
    ("nom", "<img src=x onerror=alert(1)>"), ("nom", "x" * 81), ("genre", "enfants"),
    ("fin", "2027-04-10"),                                    # fin avant le début
    ("date_confirmee", "oui"),
    ("etapes", [{"numero": 1, "date": "2027-04-11", "nom": "x"}] * 31),
    ("etapes", [{"numero": 100, "date": "2027-04-11", "nom": "x"}]),
    ("etapes", [{"numero": 1, "date": "bientôt", "nom": "x"}]),
    ("resultat", {"podium": [{"rang": 0, "nom": "A"}]}),
    ("resultat", {"podium": [{"rang": 301, "nom": "A"}]}),
    ("resultat", {"podium": [{"rang": 1, "nom": "A"}] * 4}),
    ("resultat", {"francais": [{"rang": 4, "nom": "A", "nation": "BEL"}]}),
    ("resultat", {"podium": [{"rang": 1, "nom": "A", "ecart": "x" * 21}]}),
    ("resultat", "1. Pogačar"),
])
def test_epreuves_hors_schema_rejetees(champ, valeur):
    with pytest.raises(DonneeInvalide):
        validate.evenement(epreuve_valide(**{champ: valeur}))


def test_lien_tv_d_une_epreuve_controle():
    with pytest.raises(DonneeInvalide):
        validate.epreuve(epreuve_valide(tv=[{"chaine": "X", "url": "javascript:alert(1)"}]))


def test_classement_valide_et_piege():
    c = validate.classement({"competition_id": "f1", "saison": "2026", "tableaux": [
        {"titre": "Pilotes", "lignes": [{"rang": "1", "nom": "A", "nation": "GBR", "points": "410"},
                                        {"rang": 2, "nom": "B", "points": 395.5}]}]})
    assert c["tableaux"][0]["lignes"][0]["points"] == 410 and c["tableaux"][0]["lignes"][1]["points"] == 395.5
    for piege in ({"rang": 1, "nom": "A", "points": 1, "joues": -1}, {"rang": 1, "nom": "A", "points": 1, "joues": "x"}, {"rang": 1, "nom": "<b>", "points": 1}, {"rang": 1, "nom": "A", "points": "beaucoup"},
                  {"rang": 1, "nom": "A", "points": -3}):
        with pytest.raises(DonneeInvalide):
            validate.classement({"competition_id": "f1", "saison": "2026",
                                 "tableaux": [{"titre": "Pilotes", "lignes": [piege]}]})


def test_codes_pays():
    assert pays.code("France") == pays.code("French") == pays.code("FRA") == "FRA"
    assert pays.code("Monégasque") == "MON" and pays.code("Netherlands") == "NED"
    assert pays.code("Atlantide") is None and pays.code(None) is None and pays.code("x" * 100) is None


def test_podium_et_francais():
    lignes = [{"rang": r, "nom": f"N{r}", "nation": n} for r, n in
              [(5, "FRA"), (1, "NOR"), (3, "FRA"), (2, "GER"), (4, "ITA"), (40, "FRA")]]
    r = podium_et_francais(lignes)
    assert [p["rang"] for p in r["podium"]] == [1, 2, 3]
    assert [p["rang"] for p in r["francais"]] == [3, 5, 40]
    assert podium_et_francais([]) is None


def test_statut_par_dates():
    d = datetime(2026, 12, 16, 10, tzinfo=timezone.utc)
    assert statut_par_dates(d, None, MAINTENANT) == "en_cours"
    assert statut_par_dates(d.replace(day=17), None, MAINTENANT) == "a_venir"
    assert statut_par_dates(d.replace(day=15), None, MAINTENANT) == "termine"


def test_genre_et_discipline_depuis_le_nom():
    assert genre_epreuve("Women's Giant Slalom", "hommes") == "femmes"
    assert genre_epreuve("Mixed Team Parallel", "hommes") == "mixte"
    assert genre_epreuve("Slalom", "hommes") == "hommes"
    assert genre_epreuve("Clement Cup", "femmes") == "femmes"  # « men » dans un mot ne compte pas
    assert discipline_ski("Men's Giant Slalom", "alpin") == "geant"
    assert discipline_ski("Super-G", "alpin") == "super_g"
    assert discipline_ski("Slalom", "alpin") == "slalom"
    assert discipline_ski("Team event", "alpin") == "alpin"


def test_saisons_annuelles_et_a_cheval():
    assert saisons(MAINTENANT) == ["2026-2027", "2025-2026"]
    assert saisons(MAINTENANT, annuelle=True) == ["2026", "2027"]
    assert saisons(datetime(2027, 3, 1, tzinfo=timezone.utc), annuelle=True) == ["2027", "2028", "2026"]


def test_ibu_saison_et_competition():
    assert saison_ibu(2026) == "2627" and saison_ibu(2099) == "9900"
    assert competition_de({"Description": "IBU World Championships Biathlon Otepää"}) == "mondiaux"
    assert competition_de({"Description": "BMW IBU World Cup Biathlon Hochfilzen"}) == "coupe_du_monde"
    assert competition_de({"Description": "Olympic Winter Games"}) == "jo"


def test_f1_seances_et_sprint():
    fixtures = build.charger_fixtures()
    f1 = JolpicaF1(hors_ligne=True, fixtures=fixtures)
    f1.maintenant = MAINTENANT
    comp = {"id": "f1", "nom": "Championnat du monde de F1", "source": "jolpica"}
    gps = {e["nom"]: e for e in f1.evenements(comp, None, 183)}
    qatar = gps["Grand Prix du Qatar"]
    assert [x["nom"] for x in qatar["etapes"]] == ["Essais libres 1", "Qualifications sprint", "Sprint",
                                                    "Qualifications", "Course"]
    assert qatar["statut"] == "termine" and qatar["resultat"]["podium"][0]["nom"] == "Mika Salonen"
    assert [p["nom"] for p in qatar["resultat"]["francais"]] == ["Lucas Martel", "Théo Garnier"]
    monaco = gps["Grand Prix de Monaco"]
    assert monaco["statut"] == "a_venir" and monaco["pays"] == "MON" and monaco["resultat"] is None
    assert len(monaco["etapes"]) == 5
    classement = f1.classements(comp)
    assert len(classement["tableaux"][0]["lignes"]) == 5  # la ligne sans position est ignorée


def test_calendrier_reference_valide_entierement():
    """Toutes les entrées saisies à la main dans collector/calendriers/ passent la validation."""
    config = build.charger_yaml("config.yaml")
    cal = build.Calendrier()
    cal.maintenant = MAINTENANT
    total = 0
    for comp in [c for c in config["competitions"] if c.get("type") == "epreuve"]:  # les matchs à la main : test_equipes_france.py
        for brut in cal.evenements(comp, None, 183):
            validate.epreuve(brut)
            total += 1
    # une entrée « competitions: [motogp, moto2, moto3] » donne une épreuve par catégorie, plus le Sprint du samedi
    attendu = sum(len(e.get("competitions") or [None]) + ("sprint" in (e.get("heures") or {})) for e in cal.entrees)
    assert total == attendu > len(cal.entrees) > 0


def test_noms_ibu_en_minuscules():
    from providers.ibu_biathlon import nom_lisible
    assert nom_lisible("Camille Roussel") == "Camille Roussel"
    assert nom_lisible("Jean-Marc DE LA ROCHE") == "Jean-Marc De La Roche"
    assert nom_lisible("Lou JEANMONNOT-LAURENT") == "Lou Jeanmonnot-Laurent"


def test_noms_des_grands_prix_en_francais():
    from providers.jolpica_f1 import nom_grand_prix
    assert nom_grand_prix("Monaco Grand Prix") == "Grand Prix de Monaco"
    assert nom_grand_prix("Australian Grand Prix") == "Grand Prix d'Australie"
    assert nom_grand_prix("Atlantis Grand Prix") == "Atlantis Grand Prix"  # inconnu : inchangé


def test_trop_de_requetes_pause_puis_un_seul_nouvel_essai(monkeypatch):
    """Réponse 429 : pauses croissantes et bornées, 3 nouveaux essais au plus, puis la source est déclarée indisponible."""
    import pytest
    from providers import base

    class Reponse:
        def __init__(self, code):
            self.status_code, self.headers = code, {"Retry-After": "999"}
        def raise_for_status(self):
            if self.status_code >= 400:
                err = base.requests.HTTPError("erreur")
                err.response = self
                raise err
        def json(self):
            return {"ok": True}

    pauses, appels = [], []
    monkeypatch.setattr(base.time, "sleep", pauses.append)

    class Session:
        headers = {}
        def __init__(self, codes):
            self.codes = codes
        def get(self, *a, **k):
            appels.append(1)
            return Reponse(self.codes.pop(0))

    f = base.Fournisseur(session=Session([429, 200]))
    assert f.get_json("https://exemple.test/a") == {"ok": True}
    assert base.ATTENTE_MAX_429 in pauses  # Retry-After de 999 s ramené à 120 s
    f = base.Fournisseur(session=Session([429, 429, 429, 200]))
    assert f.get_json("https://exemple.test/c") == {"ok": True}  # réussit au 4e essai
    f = base.Fournisseur(session=Session([429] * 4))
    pauses.clear(); appels.clear()
    with pytest.raises(base.SourceIndisponible, match="HTTPError 429"):
        f.get_json("https://exemple.test/b")
    assert len(appels) == 4  # jamais plus de 4 essais par adresse
    assert pauses[-3:] == [120, 120, 120]  # Retry-After de 999 s ramené au plafond
    assert base.Fournisseur._pause_429(None, 1) == 20 and base.Fournisseur._pause_429(None, 2) == 40
    # budget épuisé : plus de nouvel essai, la source est déclarée en panne tout de suite
    f = base.Fournisseur(session=Session([429, 200]))
    f._attente_429 = base.BUDGET_ATTENTE_429
    with pytest.raises(base.SourceIndisponible):
        f.get_json("https://exemple.test/d")


def test_aucune_source_ne_remplace_les_requetes_communes():
    """Régression du 17/12 : base.py appelait self._get, que TheSportsDB redéfinit -> la collecte réelle plantait."""
    import inspect
    import build
    from providers import base
    for f in build.fournisseurs_par_defaut(True, {}):
        for nom in ("_requete_http", "_erreur_source_http", "get_json", "get_texte"):
            assert getattr(type(f), nom) is getattr(base.Fournisseur, nom), f"{type(f).__name__} redéfinit {nom}"
    source = inspect.getsource(base.Fournisseur)
    assert "self._get(" not in source  # les sources gardent leur propre _get sans conflit


def test_get_json_marche_pour_chaque_source():
    """Chaque source passe vraiment par la requête commune (sans Internet : fausse session)."""
    import build

    class Reponse:
        status_code, headers, content, text, url = 200, {}, b"{}", "{}", "https://exemple.fr/"
        def raise_for_status(self): pass
        def json(self): return {"ok": True}

    class Session:
        headers = {}
        def get(self, *a, **k): return Reponse()

    for f in build.fournisseurs_par_defaut(False, {}):
        if hasattr(f, "session"):
            f.session, f.delai = Session(), 0
            assert f.get_json("https://exemple.fr/x") == {"ok": True}
            assert f.get_texte("https://exemple.fr/x")[0] == "{}"
