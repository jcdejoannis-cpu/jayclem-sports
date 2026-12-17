from analyse import analyser_equipe

EQ = "Rapaces de Gap"


def m(jour, dom, ext, sd, se, statut="termine"):
    return {"id": f"t:{jour}", "sport": "hockey", "genre": "hommes", "debut": f"2026-12-{jour:02d}T19:00:00Z",
            "domicile": dom, "exterieur": ext, "score_domicile": sd, "score_exterieur": se, "statut": statut}


def test_trois_victoires():
    a = analyser_equipe(EQ, [m(1, EQ, "A", 3, 1), m(5, "B", EQ, 0, 2), m(9, EQ, "C", 5, 4)])
    assert a["forme"] == ["V", "V", "V"]
    assert (a["buts_pour"], a["buts_contre"]) == (10, 5)
    assert a["serie"] == "3 victoires de suite"
    assert a["phrase"] == "3 victoires sur 3, 10 buts marqués, 5 encaissés, 3 victoires de suite."


def test_trois_defaites_et_tendance():
    a = analyser_equipe(EQ, [m(1, EQ, "A", 2, 3), m(5, EQ, "B", 1, 3), m(9, "C", EQ, 6, 0)])
    assert a["forme"] == ["D", "D", "D"]
    assert a["serie"] == "3 défaites de suite"
    assert a["tendance"] == "en baisse"
    assert a["ecart_moyen"] == -3.0


def test_match_nul_et_seulement_les_3_derniers():
    matchs = [m(1, EQ, "Z", 0, 9), m(3, EQ, "A", 1, 2), m(5, EQ, "B", 2, 2), m(9, EQ, "C", 4, 1)]
    a = analyser_equipe(EQ, matchs)
    assert a["nb_matchs"] == 3
    assert a["forme"] == ["D", "N", "V"]
    assert a["tendance"] == "en progrès"
    assert a["serie"] is None
    assert "défense en progrès" in a["phrase"]


def test_moins_de_trois_matchs_et_matchs_a_venir_ignores():
    a = analyser_equipe(EQ, [m(1, "A", EQ, 1, 1), m(20, EQ, "B", None, None, "a_venir")])
    assert a["nb_matchs"] == 1
    assert a["phrase"] == "Match nul, 1 but marqué, 1 encaissé."
    assert analyser_equipe("Inconnue", [m(1, "A", "B", 1, 0)]) is None
