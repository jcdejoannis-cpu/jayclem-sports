"""Analyse automatique des 3 derniers matchs de chaque équipe (sans IA, sans coût).

Pour chaque équipe ayant au moins un résultat : forme (ex. V-V-D, du plus ancien au plus
récent), buts marqués / encaissés, écart moyen, tendance, série en cours et une phrase claire.
"""
from __future__ import annotations

NB_MATCHS = 3
POINTS = {"V": 3, "N": 1, "D": 0}
MOTS = {"V": ("victoire", "victoires"), "N": ("match nul", "matchs nuls"), "D": ("défaite", "défaites")}
# Vocabulaire selon le sport : « buts » (foot, hand, hockey), « points » au rugby.
MARQUES = {"rugby": ("point marqué", "points marqués")}


def _issue(pour: int, contre: int) -> str:
    return "V" if pour > contre else "D" if pour < contre else "N"


def _pluriel(n: int, mots: tuple[str, str]) -> str:
    return f"{n} {mots[0] if n == 1 else mots[1]}"


def analyser_equipe(equipe: str, matchs: list[dict]) -> dict | None:
    """matchs : résultats validés (statut « termine ») où l'équipe a joué, dans n'importe quel ordre."""
    joues = sorted(
        (m for m in matchs if m["statut"] == "termine"
         and m["score_domicile"] is not None and m["score_exterieur"] is not None
         and equipe in (m["domicile"], m["exterieur"])),
        key=lambda m: m["debut"],
    )[-NB_MATCHS:]
    if not joues:
        return None

    lignes = []
    for m in joues:
        a_domicile = m["domicile"] == equipe
        pour = m["score_domicile"] if a_domicile else m["score_exterieur"]
        contre = m["score_exterieur"] if a_domicile else m["score_domicile"]
        lignes.append({"id": m["id"], "adversaire": m["exterieur"] if a_domicile else m["domicile"],
                       "pour": pour, "contre": contre, "issue": _issue(pour, contre)})

    n = len(lignes)
    forme = [l["issue"] for l in lignes]
    bp = sum(l["pour"] for l in lignes)
    bc = sum(l["contre"] for l in lignes)
    ecart_moyen = round((bp - bc) / n, 1)

    # Tendance : dernier match comparé à la moyenne des précédents (points, puis écart).
    tendance = "stable"
    defense = None
    if n >= 2:
        dernier, avant = lignes[-1], lignes[:-1]
        pts_avant = sum(POINTS[l["issue"]] for l in avant) / len(avant)
        ecart_avant = sum(l["pour"] - l["contre"] for l in avant) / len(avant)
        ecart_dernier = dernier["pour"] - dernier["contre"]
        if POINTS[dernier["issue"]] > pts_avant or ecart_dernier > ecart_avant + 1:
            tendance = "en progrès"
        elif POINTS[dernier["issue"]] < pts_avant or ecart_dernier < ecart_avant - 1:
            tendance = "en baisse"
        contre_avant = sum(l["contre"] for l in avant) / len(avant)
        if dernier["contre"] < contre_avant:
            defense = "défense en progrès"
        elif dernier["contre"] > contre_avant:
            defense = "défense en difficulté"

    serie_issue, serie = forme[-1], 0
    for f in reversed(forme):
        if f != serie_issue:
            break
        serie += 1
    serie_txt = None
    if serie >= 2:
        serie_txt = {"V": f"{serie} victoires de suite", "D": f"{serie} défaites de suite",
                     "N": f"{serie} nuls de suite"}[serie_issue]

    nv = forme.count("V")
    bilan = f"{_pluriel(nv, MOTS['V'])} sur {n}" if n > 1 else {"V": "victoire", "N": "match nul", "D": "défaite"}[forme[0]]
    buts = f"{_pluriel(bp, MARQUES.get(joues[-1]['sport'], ('but marqué', 'buts marqués')))}, {_pluriel(bc, ('encaissé', 'encaissés'))}"
    morceaux = [bilan, buts]
    if serie_txt:
        morceaux.append(serie_txt)
    elif defense:
        morceaux.append(defense)
    phrase = ", ".join(morceaux)
    phrase = phrase[0].upper() + phrase[1:] + "."

    return {
        "equipe": equipe,
        "sport": joues[-1]["sport"],
        "genre": joues[-1]["genre"],
        "nb_matchs": n,
        "forme": forme,
        "buts_pour": bp,
        "buts_contre": bc,
        "ecart_moyen": ecart_moyen,
        "tendance": tendance,
        "serie": serie_txt,
        "phrase": phrase,
        "matchs": lignes,
    }


def analyser(matchs: list[dict]) -> list[dict]:
    """Une analyse par équipe, sport et genre : « France » en foot hommes, en rugby femmes…
    sont des équipes différentes."""
    groupes: dict[tuple, list[dict]] = {}
    for m in matchs:
        groupes.setdefault((m["sport"], m["genre"]), []).append(m)
    resultats = []
    for cle in sorted(groupes):
        lot = groupes[cle]
        equipes = sorted({m[c] for m in lot if m["statut"] == "termine" for c in ("domicile", "exterieur")})
        resultats += [analyser_equipe(e, lot) for e in equipes]
    return [r for r in resultats if r]
