"""Codes pays à 3 lettres (normes CIO / ISO 3166) à partir des noms et nationalités renvoyés
par les sources (en anglais ou en français). Inconnu -> None (jamais d'invention)."""
from __future__ import annotations

import re
import unicodedata

# code : [noms et nationalités acceptés, en minuscules et sans accents]
_PAYS = {
    "FRA": ["france", "french", "francais", "francaise"],
    "MON": ["monaco", "monegasque"],
    "BEL": ["belgium", "belgique", "belgian", "belge"],
    "NED": ["netherlands", "the netherlands", "holland", "pays-bas", "dutch", "neerlandais"],
    "LUX": ["luxembourg", "luxembourgish", "luxembourgeois"],
    "GER": ["germany", "allemagne", "german", "allemand", "deu"],
    "AUT": ["austria", "autriche", "austrian", "autrichien"],
    "SUI": ["switzerland", "suisse", "swiss", "che"],
    "ITA": ["italy", "italie", "italian", "italien"],
    "ESP": ["spain", "espagne", "spanish", "espagnol"],
    "POR": ["portugal", "portuguese", "portugais", "prt"],
    "GBR": ["great britain", "britain", "united kingdom", "uk", "royaume-uni", "british", "britannique",
            "england", "angleterre", "english", "scotland", "ecosse", "scottish", "wales", "pays de galles", "welsh"],
    "IRL": ["ireland", "irlande", "irish", "irlandais"],
    "NOR": ["norway", "norvege", "norwegian", "norvegien"],
    "SWE": ["sweden", "suede", "swedish", "suedois"],
    "FIN": ["finland", "finlande", "finnish", "finlandais"],
    "DEN": ["denmark", "danemark", "danish", "danois", "dnk"],
    "EST": ["estonia", "estonie", "estonian", "estonien"],
    "LAT": ["latvia", "lettonie", "latvian", "letton", "lva"],
    "LTU": ["lithuania", "lituanie", "lithuanian"],
    "POL": ["poland", "pologne", "polish", "polonais"],
    "CZE": ["czech republic", "czechia", "republique tcheque", "tchequie", "czech", "tcheque"],
    "SVK": ["slovakia", "slovaquie", "slovak", "slovaque"],
    "SLO": ["slovenia", "slovenie", "slovenian", "slovene", "svn"],
    "CRO": ["croatia", "croatie", "croatian", "croate", "hrv"],
    "HUN": ["hungary", "hongrie", "hungarian", "hongrois"],
    "ROU": ["romania", "roumanie", "romanian", "roumain"],
    "BUL": ["bulgaria", "bulgarie", "bulgarian", "bulgare", "bgr"],
    "GRE": ["greece", "grece", "greek", "grec", "grc"],
    "TUR": ["turkey", "turkiye", "turquie", "turkish", "turc"],
    "UKR": ["ukraine", "ukrainian", "ukrainien"],
    "AND": ["andorra", "andorre"],
    "USA": ["united states", "united states of america", "usa", "etats-unis", "american", "americain"],
    "CAN": ["canada", "canadian", "canadien"],
    "MEX": ["mexico", "mexique", "mexican", "mexicain"],
    "BRA": ["brazil", "bresil", "brazilian", "bresilien"],
    "ARG": ["argentina", "argentine", "argentinian", "argentin"],
    "COL": ["colombia", "colombie", "colombian", "colombien"],
    "ECU": ["ecuador", "equateur", "ecuadorian"],
    "AUS": ["australia", "australie", "australian", "australien"],
    "NZL": ["new zealand", "nouvelle-zelande", "new zealander", "neo-zelandais"],
    "JPN": ["japan", "japon", "japanese", "japonais"],
    "CHN": ["china", "chine", "chinese", "chinois"],
    "KOR": ["south korea", "korea", "coree du sud", "korean", "coreen"],
    "SGP": ["singapore", "singapour"],
    "QAT": ["qatar"],
    "BRN": ["bahrain", "bahrein", "bhr"],
    "KSA": ["saudi arabia", "arabie saoudite", "sau"],
    "UAE": ["uae", "united arab emirates", "emirats arabes unis", "are"],
    "AZE": ["azerbaijan", "azerbaidjan"],
    "KEN": ["kenya"],
    "RSA": ["south africa", "afrique du sud", "south african", "zaf"],
    "CHI": ["chile", "chili", "chilean", "chl"],
    "THA": ["thailand", "thailande", "thai"],
    "KAZ": ["kazakhstan"],
    "PAR": ["paraguay"],
    "MAS": ["malaysia", "malaisie"],
    "INA": ["indonesia", "indonesie"],
}

_INDEX = {}
for _code, _noms in _PAYS.items():
    _INDEX[_code.lower()] = _code
    for _n in _noms:
        _INDEX[_n] = _code


def _normaliser(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s.replace("_", " ")).strip()


def code(nom) -> str | None:
    """« France », « French », « FRA » -> "FRA". Inconnu -> None."""
    if not isinstance(nom, str) or not nom.strip() or len(nom) > 60:
        return None
    return _INDEX.get(_normaliser(nom))


# Noms des sélections nationales, de l'anglais (sources) vers le français (affichage).
_SELECTIONS_FR = {
    "france": "France", "netherlands": "Pays-Bas", "holland": "Pays-Bas", "germany": "Allemagne",
    "spain": "Espagne", "italy": "Italie", "portugal": "Portugal", "belgium": "Belgique",
    "switzerland": "Suisse", "austria": "Autriche", "england": "Angleterre", "scotland": "Écosse",
    "wales": "Pays de Galles", "ireland": "Irlande", "republic of ireland": "Irlande",
    "northern ireland": "Irlande du Nord", "denmark": "Danemark", "norway": "Norvège", "sweden": "Suède",
    "finland": "Finlande", "iceland": "Islande", "poland": "Pologne", "czech republic": "Tchéquie",
    "czechia": "Tchéquie", "slovakia": "Slovaquie", "slovenia": "Slovénie", "croatia": "Croatie",
    "serbia": "Serbie", "hungary": "Hongrie", "romania": "Roumanie", "greece": "Grèce", "turkey": "Turquie",
    "turkiye": "Turquie", "ukraine": "Ukraine", "georgia": "Géorgie", "russia": "Russie",
    "united states": "États-Unis", "united states of america": "États-Unis", "usa": "États-Unis", "canada": "Canada", "mexico": "Mexique",
    "brazil": "Brésil", "argentina": "Argentine", "uruguay": "Uruguay", "chile": "Chili",
    "colombia": "Colombie", "morocco": "Maroc", "algeria": "Algérie", "tunisia": "Tunisie",
    "egypt": "Égypte", "senegal": "Sénégal", "ivory coast": "Côte d'Ivoire", "cameroon": "Cameroun",
    "nigeria": "Nigeria", "japan": "Japon", "south korea": "Corée du Sud", "korea republic": "Corée du Sud",
    "australia": "Australie", "new zealand": "Nouvelle-Zélande", "south africa": "Afrique du Sud",
    "fiji": "Fidji", "samoa": "Samoa", "tonga": "Tonga", "qatar": "Qatar", "luxembourg": "Luxembourg",
    # handball (IHF)
    "angola": "Angola", "bahrain": "Bahreïn", "cape verde": "Cap-Vert", "cabo verde": "Cap-Vert",
    "faroe islands": "Îles Féroé", "kuwait": "Koweït", "north macedonia": "Macédoine du Nord",
    "saudi arabia": "Arabie saoudite", "montenegro": "Monténégro", "bosnia and herzegovina": "Bosnie-Herzégovine",
    "iran": "Iran", "ir iran": "Iran", "guinea": "Guinée", "cuba": "Cuba", "china": "Chine", "paraguay": "Paraguay",
    "kazakhstan": "Kazakhstan", "lithuania": "Lituanie", "latvia": "Lettonie", "estonia": "Estonie",
    "israel": "Israël", "iraq": "Irak", "india": "Inde", "dr congo": "RD Congo", "congo": "Congo",
    "kosovo": "Kosovo", "uzbekistan": "Ouzbékistan", "libya": "Libye", "jordan": "Jordanie",
    "united arab emirates": "Émirats arabes unis", "bahamas": "Bahamas", "greenland": "Groenland",
    "puerto rico": "Porto Rico", "venezuela": "Venezuela", "peru": "Pérou", "chinese taipei": "Taïwan",
    "p.r. china": "Chine", "moldova": "Moldavie", "republic of moldova": "Moldavie", "liechtenstein": "Liechtenstein", "andorra": "Andorre", "bulgaria": "Bulgarie",
    "ecuador": "Équateur", "singapore": "Singapour", "azerbaijan": "Azerbaïdjan", "thailand": "Thaïlande", "monaco": "Monaco",  # FIS
    "great britain": "Grande-Bretagne", "people's republic of china": "Chine",  # relais de natation
    "korea": "Corée du Sud", "kenya": "Kenya", "cameroun": "Cameroun", "belarus": "Biélorussie",
    # football (ESPN)
    "albania": "Albanie", "armenia": "Arménie", "cyprus": "Chypre", "malta": "Malte", "gibraltar": "Gibraltar", "san marino": "Saint-Marin",
    "bosnia-herzegovina": "Bosnie-Herzégovine", "jamaica": "Jamaïque", "haiti": "Haïti", "panama": "Panama", "costa rica": "Costa Rica",
    "honduras": "Honduras", "el salvador": "Salvador", "guatemala": "Guatemala", "curaçao": "Curaçao", "curacao": "Curaçao",
    "trinidad and tobago": "Trinité-et-Tobago", "dominican republic": "République dominicaine", "bolivia": "Bolivie", "ghana": "Ghana",
    "mali": "Mali", "burkina faso": "Burkina Faso", "benin": "Bénin", "togo": "Togo", "gabon": "Gabon", "gambia": "Gambie", "zambia": "Zambie",
    "tanzania": "Tanzanie", "uganda": "Ouganda", "malawi": "Malawi", "madagascar": "Madagascar", "comoros": "Comores", "mauritania": "Mauritanie",
    "namibia": "Namibie", "zimbabwe": "Zimbabwe", "congo dr": "RD Congo", "equatorial guinea": "Guinée équatoriale", "indonesia": "Indonésie",
    "malaysia": "Malaisie", "philippines": "Philippines", "vietnam": "Viêt Nam", "north korea": "Corée du Nord", "lebanon": "Liban", "oman": "Oman",
    "syria": "Syrie", "papua new guinea": "Papouasie-Nouvelle-Guinée", "hong kong": "Hong Kong",
}
_SUFFIXE_FEMININ = re.compile(r"\s+(women|w|ladies|femmes)$")


def nom_selection(nom: str) -> str:
    """« Netherlands » -> « Pays-Bas », « Spain Women » -> « Espagne ». Nom inconnu : inchangé."""
    cle = _SUFFIXE_FEMININ.sub("", _normaliser(nom))
    return _SELECTIONS_FR.get(cle, nom)


_NUMERO_EQUIPE = re.compile(r"\s+(\d{1,2})$")


def nom_equipe_nationale(nom: str) -> str:
    """« SWEDEN 1 » -> « Suède 1 », « Norway » -> « Norvège » (relais et courses par équipes). Nom inconnu : inchangé."""
    nom = " ".join(nom.split())
    numero = _NUMERO_EQUIPE.search(nom)
    base = nom[:numero.start()] if numero else nom
    return nom_selection(base) + (f" {numero.group(1)}" if numero else "")


_NATIONS_FR = {_normaliser(n) for n in _SELECTIONS_FR.values()}


def est_nation(nom) -> bool:
    """« France », « Suède 1 » : une équipe nationale, pas un athlète."""
    if not isinstance(nom, str):
        return False
    base = _NUMERO_EQUIPE.sub("", nom)
    return code(base) is not None or _normaliser(base) in _NATIONS_FR
