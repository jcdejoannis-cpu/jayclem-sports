"""Cohérence des suivis (audit du 18/12/2026) : noms des biathlètes, relais, équipes féminines, équipes réserves."""
from build import equipes_connues, id_equipe, numeroter_reserves
from providers.ibu_biathlon import IBUBiathlon, nom_ibu


def test_nom_biathlete_comme_la_liste_des_athletes():
    # La liste des athlètes dit « Julia Simon » : les résultats doivent dire pareil, sinon elle n'a « aucun résultat ».
    assert nom_ibu({"FamilyName": "SIMON", "GivenName": "Julia", "Name": "SIMON Julia"}) == "Julia Simon"
    assert nom_ibu({"Name": "SIMON Julia"}) == "Julia Simon"
    assert nom_ibu({"Name": "BRAISAZ-BOUCHET Justine"}) == "Justine Braisaz-Bouchet"
    assert nom_ibu({"Name": "Camille ROUSSEL"}) == "Camille Roussel"
    assert nom_ibu({"Name": "SWEDEN"}) == "Sweden"  # relais : une nation
    assert nom_ibu({}) is None


def test_relais_une_ligne_par_nation():
    f = IBUBiathlon(hors_ligne=True, fixtures={"ibu:Results?RaceId=R1": {"Results": [
        {"Rank": "1", "Name": "Norway", "Nat": "NOR", "IsTeam": True, "TotalTime": "1:10:00"},
        {"Rank": "1", "Name": "ROUSSEL Camille", "Nat": "NOR", "IsTeam": False, "Leg": 1},
        {"Rank": "2", "Name": "France", "Nat": "FRA", "IsTeam": True, "Behind": "+10.0"},
        {"Rank": "2", "Name": "SIMON Julia", "Nat": "FRA", "IsTeam": False, "Leg": 1},
        {"Rank": "2", "Name": "SIMON Julia", "Nat": "FRA", "IsTeam": False, "Leg": 3},
    ]}})
    r = f._resultat("R1")
    assert [p["nom"] for p in r["podium"]] == ["Norvège", "France"]
    assert [p["nom"] for p in r["francais"]] == ["France"]  # plus de relayeuse en double


def match(dom, ext, comp, genre="hommes", source="ffhb"):
    return {"type": "match", "sport": "hand", "genre": genre, "competition_id": comp, "domicile": dom, "exterieur": ext,
            "ville_domicile": "Gap", "ville_exterieur": None, "source": source}


def test_reserves_numerotees():
    comps = [{"id": "n3m_hand"}, {"id": "excellence_m_sud"}, {"id": "n3f_hand_sud"}]
    evts = [match("Gap Handball", "Narbonne Handball", "n3m_hand"),
            match("Gap Handball", "Handball Club Arlesien", "excellence_m_sud"),
            match("Avignon Handball", "Gap Handball", "excellence_m_sud"),
            match("Gap Handball", "Pays Apt Handball", "n3f_hand_sud", genre="femmes"),  # équipe féminine : pas une réserve
            match("Pays Aubagne Handball 1", "Gap Handball", "n3m_hand")]
    assert numeroter_reserves(evts, comps) == 1
    assert evts[0]["domicile"] == "Gap Handball" and evts[1]["domicile"] == "Gap Handball 2"
    assert evts[2]["exterieur"] == "Gap Handball 2"
    assert evts[3]["domicile"] == "Gap Handball"
    assert evts[4]["domicile"] == "Pays Aubagne Handball 1"  # déjà numérotée par la FFHB
    # Seulement la FFHB : l'OM en Ligue 1 et en Coupe d'Europe reste l'OM.
    autres = [match("Marseille", "Lens", "ligue1", source="espn"), match("Marseille", "Inter", "coupe", source="espn")]
    assert numeroter_reserves(autres, [{"id": "ligue1"}, {"id": "coupe"}]) == 0


def test_equipe_feminine_a_son_identifiant():
    assert id_equipe("foot", "Marseille", "hommes") == "foot:marseille"
    assert id_equipe("foot", "Marseille", "femmes") == "foot:marseille-f"
    equipes = equipes_connues([
        {"type": "match", "sport": "foot", "genre": "hommes", "domicile": "Marseille", "exterieur": "Lens",
         "ville_domicile": "Marseille", "ville_exterieur": "Lens"},
        {"type": "match", "sport": "foot", "genre": "femmes", "domicile": "Marseille", "exterieur": "Montpellier",
         "ville_domicile": "Marseille", "ville_exterieur": "Montpellier"}])
    assert {(e["id"], e["genre"]) for e in equipes if e["nom"] == "Marseille"} == {
        ("foot:marseille", "hommes"), ("foot:marseille-f", "femmes")}
