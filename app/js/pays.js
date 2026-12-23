// Codes de pays des fédérations -> noms en français (« BRN » -> « Bahreïn »). Code inconnu : gardé tel quel.
const PAYS = {
  AFG: 'Afghanistan', ALB: 'Albanie', ALG: 'Algérie', AND: 'Andorre', ARG: 'Argentine', AUS: 'Australie', AUT: 'Autriche', AZE: 'Azerbaïdjan',
  BDI: 'Burundi', BEL: 'Belgique', BEN: 'Bénin', BIH: 'Bosnie-Herzégovine', BLR: 'Biélorussie', BOT: 'Botswana', BRA: 'Brésil', BRN: 'Bahreïn',
  BUL: 'Bulgarie', CAN: 'Canada', CHI: 'Chili', CHN: 'Chine', COL: 'Colombie', CRC: 'Costa Rica', CRO: 'Croatie', CUB: 'Cuba', CYP: 'Chypre',
  CZE: 'Tchéquie', DEN: 'Danemark', ECU: 'Équateur', EGY: 'Égypte', ERI: 'Érythrée', ESP: 'Espagne', EST: 'Estonie', ETH: 'Éthiopie',
  FIN: 'Finlande', FRA: 'France', GBR: 'Royaume-Uni', GER: 'Allemagne', GRE: 'Grèce', GUA: 'Guatemala', HKG: 'Hong Kong', HUN: 'Hongrie',
  INA: 'Indonésie', IND: 'Inde', IRL: 'Irlande', ISL: 'Islande', ISR: 'Israël', ITA: 'Italie', JPN: 'Japon', KAZ: 'Kazakhstan', KEN: 'Kenya',
  KGZ: 'Kirghizistan', KOR: 'Corée du Sud', KSA: 'Arabie saoudite', LAT: 'Lettonie', LES: 'Lesotho', LIE: 'Liechtenstein', LTU: 'Lituanie',
  LUX: 'Luxembourg', MAR: 'Maroc', MAS: 'Malaisie', MEX: 'Mexique', MKD: 'Macédoine du Nord', MON: 'Monaco', MRI: 'Maurice', NAM: 'Namibie',
  NED: 'Pays-Bas', NGR: 'Nigeria', NOR: 'Norvège', NZL: 'Nouvelle-Zélande', PAR: 'Paraguay', PER: 'Pérou', PHI: 'Philippines', POL: 'Pologne',
  POR: 'Portugal', PUR: 'Porto Rico', QAT: 'Qatar', ROU: 'Roumanie', RSA: 'Afrique du Sud', RUS: 'Russie', RWA: 'Rwanda', SEN: 'Sénégal',
  SGP: 'Singapour', SIN: 'Singapour', SLO: 'Slovénie', SRB: 'Serbie', SUI: 'Suisse', SVK: 'Slovaquie', SWE: 'Suède', THA: 'Thaïlande',
  TPE: 'Taïwan', TUN: 'Tunisie', TUR: 'Turquie', UAE: 'Émirats arabes unis', UGA: 'Ouganda', UKR: 'Ukraine', URU: 'Uruguay', USA: 'États-Unis',
  UZB: 'Ouzbékistan', VEN: 'Venezuela', ZAM: 'Zambie', ZIM: 'Zimbabwe',
};
export const nomPays = (code) => (Object.hasOwn(PAYS, code || '') ? PAYS[code] : code || '');
