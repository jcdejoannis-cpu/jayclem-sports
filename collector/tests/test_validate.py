import pytest

import validate
from validate import DonneeInvalide


def match_valide(**surcharge):
    m = {
        "id": "tsdb:1", "sport": "hockey", "niveau": "pro", "competition": "Ligue Magnus",
        "competition_id": "magnus", "debut": "2026-12-19T19:30:00", "domicile": "Rapaces de Gap",
        "exterieur": "Diables Rouges de Briançon", "statut": "a_venir", "source": "thesportsdb",
        "genre": "hommes",
        "tv": [{"chaine": "Sport en France", "acces": "gratuit", "url": "https://www.sportenfrance.com/"},
               {"chaine": "Ligue Magnus TV", "acces": "payant", "url": None}],
    }
    m.update(surcharge)
    return m


def test_match_valide_normalise_la_date():
    m = validate.match(match_valide())
    assert m["debut"] == "2026-12-19T19:30:00Z"
    assert m["tv"] == [
        {"chaine": "Sport en France", "acces": "gratuit", "url": "https://www.sportenfrance.com/", "confirme": False, "partiel": False},
        {"chaine": "Ligue Magnus TV", "acces": "payant", "url": None, "confirme": False, "partiel": False},
    ]


def test_fuseau_horaire_converti_en_utc():
    assert validate.date_utc("2026-12-19T20:30:00+01:00") == "2026-12-19T19:30:00Z"


@pytest.mark.parametrize("valeur", [
    "<script>alert(1)</script>",
    "Gap <img src=x onerror=alert(1)>",
    "Gap&lt;b>",
    "a" * 81,
])
def test_textes_dangereux_ou_trop_longs_rejetes(valeur):
    with pytest.raises(DonneeInvalide):
        validate.match(match_valide(domicile=valeur))


def test_caracteres_de_controle_supprimes():
    assert validate.texte("Rapaces\x00 de\n Gap", "x") == "Rapaces de Gap"


@pytest.mark.parametrize("champ,valeur", [
    ("sport", "curling"), ("niveau", "elite"), ("statut", "fini"), ("id", "../../etc/passwd"),
    ("debut", "demain"), ("debut", "1900-01-01T00:00:00"), ("score_domicile", "-1"),
    ("score_domicile", "abc"), ("tv", [{"chaine": "X", "acces": "peut-etre"}]), ("tv", "beIN"),
    ("tv", {"chaine": "beIN"}), ("tv", [{"chaine": "X"}] * 7), ("tv", ["beIN"]),
    ("tv", [{"chaine": "X", "url": "javascript:alert(1)"}]), ("tv", [{"chaine": "X", "url": "http://exemple.fr"}]),
    ("genre", "mixte"), ("genre", None),
    ("domicile", {"nom": "Gap"}), ("domicile", None),
])
def test_valeurs_hors_schema_rejetees(champ, valeur):
    with pytest.raises(DonneeInvalide):
        validate.match(match_valide(**{champ: valeur}))


def test_equipe_contre_elle_meme_rejetee():
    with pytest.raises(DonneeInvalide):
        validate.match(match_valide(exterieur="Rapaces de Gap"))


@pytest.mark.parametrize("url", ["javascript:alert(1)", "http://exemple.fr", "data:text/html,x", "https://"])
def test_liens_non_https_rejetes(url):
    with pytest.raises(DonneeInvalide):
        validate.url_https(url, "lien")


def test_lien_https_accepte():
    assert validate.url_https("https://www.facebook.com/GapHandball/", "lien")


def test_lien_tv_vers_site_non_autorise_rejete():
    autorises = {"www.sportenfrance.com"}
    validate.match(match_valide(), autorises)  # le site autorisé passe
    with pytest.raises(DonneeInvalide):
        validate.match(match_valide(tv=[{"chaine": "Piège", "url": "https://site-pirate.example/"}]), autorises)


def test_sans_chaine_liste_vide():
    assert validate.match(match_valide(tv=None))["tv"] == []
