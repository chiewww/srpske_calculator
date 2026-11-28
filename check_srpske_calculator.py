"""
check_srpske_calculator.py

Checks every destination in the Poste Srpske postage calculator for
International traffic / Stationery (Postcard) / 10 g and writes
calculator_results.txt with:

  * totals
  * ALL DESTINATIONS        (calculator order, "Local name (English name)")
  * AVAILABLE DESTINATIONS  (Postcrossing number order)
  * SUSPENDED DESTINATIONS  (Postcrossing number order, with notes)
  * MISSING DESTINATIONS    (Postcrossing destinations not in the calculator)
  * TECHNICAL ERRORS / UNRECOGNISED NAMES (only when there are any)

No timestamp is written, so the file only changes when the results change
(this keeps changedetection.io from reporting false changes).
"""

import re
import unicodedata

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

URL = "https://www.postesrpske.com/calc/kalkulator.html"
OUTPUT_FILE = "calculator_results.txt"

TRAFFIC_VALUE = "M"
SERVICE_VALUE = "DR"
WEIGHT = "10"

TRAFFIC_SELECTOR = "#vrsta_usl"
SERVICE_SELECTOR = "#uslugaM"
DESTINATION_SELECTOR = "#zemlja"
WEIGHT_SELECTOR = "#tezina"
CALCULATE_SELECTOR = "#dopisnicaU"

MODAL_SELECTOR = ".msgBox:visible"
MODAL_CONTENT_SELECTOR = ".msgBoxContent"
MODAL_CLOSE_SELECTOR = ".msgBoxButtons input.msgButton"
MODAL_BACKGROUND_SELECTOR = ".msgBoxBackGround:visible"

AVAILABLE_MARKER = "Price Stationery (postcard)"


# ---------------------------------------------------------------------------
# Postcrossing master list (248 destinations)
# Names follow your preferred spellings where you gave one.
# ---------------------------------------------------------------------------

PC_NAMES = {
    1: "Afghanistan", 2: "Åland Islands", 3: "Albania", 4: "Algeria",
    5: "American Samoa", 6: "Andorra", 7: "Angola", 8: "Anguilla",
    9: "Antarctica", 10: "Antigua and Barbuda", 11: "Argentina",
    12: "Armenia", 13: "Aruba", 14: "Australia", 15: "Austria",
    16: "Azerbaijan", 17: "Bahamas", 18: "Bahrain", 19: "Bangladesh",
    20: "Barbados", 21: "Belarus", 22: "Belgium", 23: "Belize", 24: "Benin",
    25: "Bermuda", 26: "Bhutan", 27: "Bolivia",
    28: "Bonaire, Sint Eustatius and Saba", 29: "Bosnia-Herzegovina",
    30: "Botswana", 31: "Brazil", 32: "British Indian Ocean Territory",
    33: "Brunei", 34: "Bulgaria", 35: "Burkina Faso", 36: "Burundi",
    37: "Cabo Verde", 38: "Cambodia", 39: "Cameroon", 40: "Canada",
    41: "Cayman Islands", 42: "Central African Republic", 43: "Chad",
    44: "Chile", 45: "China", 46: "Christmas Island", 47: "Cocos Islands",
    48: "Colombia", 49: "Comoros", 50: "Congo", 51: "Congo (Dem. Rep.)",
    52: "Cook Islands", 53: "Costa Rica", 54: "Côte d'Ivoire",
    55: "Croatia", 56: "Cuba", 57: "Curaçao", 58: "Cyprus",
    59: "Czech Republic", 60: "Denmark", 61: "Djibouti", 62: "Dominica",
    63: "Dominican Republic", 64: "Ecuador", 65: "Egypt",
    66: "El Salvador", 67: "Equatorial Guinea", 68: "Eritrea",
    69: "Estonia", 70: "Eswatini", 71: "Ethiopia", 72: "Falkland Islands",
    73: "Faroe Islands", 74: "Fiji", 75: "Finland", 76: "France",
    77: "French Guiana", 78: "French Polynesia",
    79: "French Southern Territories", 80: "Gabon", 81: "Gambia",
    82: "Georgia", 83: "Germany", 84: "Ghana", 85: "Gibraltar",
    86: "Greece", 87: "Greenland", 88: "Grenada", 89: "Guadeloupe",
    90: "Guam", 91: "Guatemala", 92: "Guernsey", 93: "Guinea",
    94: "Guinea-Bissau", 95: "Guyana", 96: "Haiti", 97: "Honduras",
    98: "Hong Kong", 99: "Hungary", 100: "Iceland", 101: "India",
    102: "Indonesia", 103: "Iran", 104: "Iraq", 105: "Ireland",
    106: "Isle of Man", 107: "Israel", 108: "Italy", 109: "Jamaica",
    110: "Japan", 111: "Jersey", 112: "Jordan", 113: "Kazakhstan",
    114: "Kenya", 115: "Kiribati", 116: "Korea (North)",
    117: "Korea (South)", 118: "Kosovo", 119: "Kuwait", 120: "Kyrgyzstan",
    121: "Laos", 122: "Latvia", 123: "Lebanon", 124: "Lesotho",
    125: "Liberia", 126: "Libya", 127: "Liechtenstein", 128: "Lithuania",
    129: "Luxembourg", 130: "Macao", 131: "Madagascar", 132: "Malawi",
    133: "Malaysia", 134: "Maldives", 135: "Mali", 136: "Malta",
    137: "Marshall Islands", 138: "Martinique", 139: "Mauritania",
    140: "Mauritius", 141: "Mayotte", 142: "Mexico", 143: "Micronesia",
    144: "Moldova", 145: "Monaco", 146: "Mongolia", 147: "Montenegro",
    148: "Montserrat", 149: "Morocco", 150: "Mozambique", 151: "Myanmar",
    152: "Namibia", 153: "Naoero", 154: "Nepal", 155: "Netherlands",
    156: "New Caledonia", 157: "New Zealand", 158: "Nicaragua",
    159: "Niger", 160: "Nigeria", 161: "Niue", 162: "Norfolk Island",
    163: "Northern Mariana Islands", 164: "North Macedonia", 165: "Norway",
    166: "Oman", 167: "Pakistan", 168: "Palau", 169: "Palestine",
    170: "Panama", 171: "Papua New Guinea", 172: "Paraguay", 173: "Peru",
    174: "Philippines", 175: "Pitcairn", 176: "Poland", 177: "Portugal",
    178: "Puerto Rico", 179: "Qatar", 180: "Réunion", 181: "Romania",
    182: "Russia", 183: "Rwanda", 184: "Saint Barthélemy",
    185: "Saint Helena, Ascension and Tristan da Cunha",
    186: "Saint Kitts and Nevis", 187: "Saint Lucia", 188: "Saint Martin",
    189: "Saint Pierre & Miquelon", 190: "Saint Vincent and the Grenadines",
    191: "Samoa", 192: "San Marino", 193: "Sao Tome and Principe",
    194: "Saudi Arabia", 195: "Senegal", 196: "Serbia", 197: "Seychelles",
    198: "Sierra Leone", 199: "Singapore", 200: "Sint Maarten",
    201: "Slovakia", 202: "Slovenia", 203: "Solomon Islands",
    204: "Somalia", 205: "South Africa",
    206: "South Georgia and S. Sandwich Islands", 207: "South Sudan",
    208: "Spain", 209: "Sri Lanka", 210: "Sudan", 211: "Suriname",
    212: "Svalbard and Jan Mayen", 213: "Sweden", 214: "Switzerland",
    215: "Syria", 216: "Taiwan", 217: "Tajikistan", 218: "Tanzania",
    219: "Thailand", 220: "Timor-Leste", 221: "Togo", 222: "Tokelau",
    223: "Tonga", 224: "Trinidad and Tobago", 225: "Tunisia",
    226: "Türkiye", 227: "Turkmenistan", 228: "Turks and Caicos Islands",
    229: "Tuvalu", 230: "Uganda", 231: "Ukraine",
    232: "United Arab Emirates", 233: "United Kingdom", 234: "Uruguay",
    235: "U.S.A.", 236: "U.S. Minor Outlying Islands", 237: "Uzbekistan",
    238: "Vanuatu", 239: "Vatican", 240: "Venezuela", 241: "Vietnam",
    242: "Virgin Islands (British)", 243: "Virgin Islands of the USA",
    244: "Wallis & Futuna", 245: "Western Sahara", 246: "Yemen",
    247: "Zambia", 248: "Zimbabwe",
}

# Postcrossing destinations made of several parts. If any part is
# suspended, the whole destination is suspended and a note is added.
COMPOUND_NUMBERS = {10, 28, 185, 186, 204, 224}


# ---------------------------------------------------------------------------
# Calculator names -> (English name, Postcrossing number)
#
# Each row: (Postcrossing number, English name, "alias | alias | ...")
# Aliases cover Serbian (ekavian + ijekavian, with or without diacritics)
# and the English spellings from your rules. Matching ignores case,
# diacritics and punctuation.
# ---------------------------------------------------------------------------

NAME_TABLE = [
    (1, "Afghanistan", "Avganistan | Afganistan"),
    (2, "Åland Islands", "Alandska ostrva | Olandska ostrva | Aland | Alandi | Aland Islands"),
    (3, "Albania", "Albanija"),
    (4, "Algeria", "Alžir"),
    (5, "American Samoa", "Američka Samoa | Samoa (Američka) | Samoa Američka"),
    (6, "Andorra", "Andora"),
    (7, "Angola", "Angola"),
    (8, "Anguilla", "Angvila | Anguila"),
    (9, "Antarctica", "Antarktik | Antarktika | Antarktida"),
    (10, "Antigua and Barbuda", "Antigva i Barbuda | Antigua i Barbuda | Antigua & Barbuda"),
    (10, "Antigua", "Antigva | Antigua"),
    (10, "Barbuda", "Barbuda"),
    (11, "Argentina", "Argentina"),
    (12, "Armenia", "Jermenija | Armenija"),
    (13, "Aruba", "Aruba"),
    (14, "Australia", "Australija"),
    (15, "Austria", "Austrija"),
    (16, "Azerbaijan", "Azerbejdžan | Azerbajdžan"),
    (17, "Bahamas", "Bahami | Bahamska ostrva | Bahama"),
    (18, "Bahrain", "Bahrein | Bahrejn"),
    (19, "Bangladesh", "Bangladeš"),
    (20, "Barbados", "Barbados"),
    (21, "Belarus", "Bjelorusija | Belorusija"),
    (22, "Belgium", "Belgija"),
    (23, "Belize", "Beliz"),
    (24, "Benin", "Benin"),
    (25, "Bermuda", "Bermudi | Bermudska ostrva | Bermude"),
    (26, "Bhutan", "Butan"),
    (27, "Bolivia", "Bolivija"),
    (28, "Bonaire, Sint Eustatius and Saba",
     "Bonaire, Sint Eustatius i Saba | Bonaire Sint Eustatius Saba | Karipska Holandija | Caribbean Netherlands"),
    (28, "Bonaire", "Bonaire | Boner | Bonair"),
    (28, "Sint Eustatius", "Sint Eustatius | Sveti Eustatius | Sveti Eustahije | Eustatius"),
    (28, "Saba", "Saba"),
    (29, "Bosnia and Herzegovina", "Bosna i Hercegovina | BiH | Bosnia and Herzegovina"),
    (30, "Botswana", "Bocvana"),
    (31, "Brazil", "Brazil"),
    (32, "British Indian Ocean Territory",
     "Britanska teritorija Indijskog okeana | Britanska teritorija u Indijskom okeanu | Britanska prekomorska teritorija Indijskog okeana"),
    (33, "Brunei", "Brunej | Brunej Darusalam | Brunei Darussalam"),
    (34, "Bulgaria", "Bugarska"),
    (35, "Burkina Faso", "Burkina Faso"),
    (36, "Burundi", "Burundi"),
    (37, "Cape Verde", "Zelenortska ostrva | Zelenortska Republika | Kabo Verde | Kape Verde | Cape Verde"),
    (37, "Cabo Verde", "Cabo Verde"),
    (38, "Cambodia", "Kambodža"),
    (39, "Cameroon", "Kamerun"),
    (40, "Canada", "Kanada"),
    (41, "Cayman Islands", "Kajmanska ostrva | Kajmanska ostrva (UK)"),
    (42, "Central African Republic",
     "Centralnoafrička Republika | Centralna Afrička Republika | Srednjoafrička Republika"),
    (43, "Chad", "Čad"),
    (44, "Chile", "Čile"),
    (45, "China", "Kina"),
    (46, "Christmas Island", "Božićno ostrvo | Ostrvo Božić | Božićna ostrva"),
    (47, "Cocos Islands", "Kokosova ostrva | Kokos ostrva | Kokosova (Kiling) ostrva | Cocos (Keeling) Islands"),
    (48, "Colombia", "Kolumbija"),
    (49, "Comoros", "Komori | Komorska ostrva | Komorska Ostrva"),
    (52, "Cook Islands", "Kukova ostrva"),
    (53, "Costa Rica", "Kostarika | Kosta Rika"),
    (54, "Côte d'Ivoire",
     "Obala Slonovače | Obala Slonovace | Cote dIvoire | Cote dIvoir | Ivory Coast | Kot Divoar"),
    (55, "Croatia", "Hrvatska"),
    (56, "Cuba", "Kuba"),
    (57, "Curaçao", "Kurasao | Kirasao | Curacao"),
    (58, "Cyprus", "Kipar"),
    (59, "Czech Republic", "Češka | Češka Republika | Česko | Czechia"),
    (60, "Denmark", "Danska"),
    (61, "Djibouti", "Džibuti"),
    (62, "Dominica", "Dominika"),
    (63, "Dominican Republic", "Dominikanska Republika"),
    (64, "Ecuador", "Ekvador"),
    (65, "Egypt", "Egipat"),
    (66, "El Salvador", "Salvador"),
    (67, "Equatorial Guinea", "Ekvatorijalna Gvineja"),
    (68, "Eritrea", "Eritreja"),
    (69, "Estonia", "Estonija"),
    (70, "Eswatini", "Svazilend | Esvatini | Swaziland"),
    (71, "Ethiopia", "Etiopija"),
    (72, "Falkland Islands",
     "Foklandska ostrva | Folklandska ostrva | Falklandska ostrva | Malvini | Malvinska ostrva | Falkland Islands (Malvinas)"),
    (73, "Faroe Islands", "Farska ostrva | Farerska ostrva | Ferojska ostrva | Farska Ostrva"),
    (74, "Fiji", "Fidži"),
    (75, "Finland", "Finska"),
    (76, "France", "Francuska"),
    (77, "French Guiana", "Francuska Gvajana"),
    (78, "French Polynesia", "Francuska Polinezija"),
    (78, "Tahiti", "Tahiti"),
    (79, "French Southern Territories",
     "Francuske južne teritorije | Francuske južne i antarktičke teritorije | Francuske Južne i Antarktičke Zemlje"),
    (80, "Gabon", "Gabon"),
    (81, "Gambia", "Gambija"),
    (82, "Georgia", "Gruzija"),
    (83, "Germany", "Njemačka | Nemačka"),
    (84, "Ghana", "Gana"),
    (85, "Gibraltar", "Gibraltar"),
    (86, "Greece", "Grčka"),
    (87, "Greenland", "Grenland"),
    (88, "Grenada", "Grenada"),
    (89, "Guadeloupe", "Gvadalupe | Gvadelup | Gvadalup"),
    (90, "Guam", "Guam | Gvam"),
    (91, "Guatemala", "Gvatemala"),
    (92, "Guernsey", "Gernzi | Gernsi | Gernzej"),
    (93, "Guinea", "Gvineja"),
    (94, "Guinea-Bissau", "Gvineja Bisao | Gvineja-Bisao | Gvineja Bisau | Gvineja-Bisau"),
    (95, "Guyana", "Gvajana"),
    (96, "Haiti", "Haiti"),
    (97, "Honduras", "Honduras"),
    (98, "Hong Kong", "Hong Kong | Hongkong"),
    (99, "Hungary", "Mađarska"),
    (100, "Iceland", "Island"),
    (101, "India", "Indija"),
    (102, "Indonesia", "Indonezija"),
    (103, "Iran", "Iran"),
    (104, "Iraq", "Irak"),
    (105, "Ireland", "Irska"),
    (106, "Isle of Man", "Ostrvo Man | Man"),
    (107, "Israel", "Izrael"),
    (108, "Italy", "Italija"),
    (109, "Jamaica", "Jamajka"),
    (110, "Japan", "Japan"),
    (111, "Jersey", "Džersi | Džerzi"),
    (112, "Jordan", "Jordan"),
    (113, "Kazakhstan", "Kazahstan"),
    (114, "Kenya", "Kenija"),
    (115, "Kiribati", "Kiribati"),
    (118, "Kosovo", "Kosovo"),
    (119, "Kuwait", "Kuvajt"),
    (120, "Kyrgyzstan", "Kirgistan | Kirgizija | Kirgizstan"),
    (121, "Laos", "Laos"),
    (122, "Latvia", "Letonija | Latvija"),
    (123, "Lebanon", "Liban"),
    (124, "Lesotho", "Lesoto"),
    (125, "Liberia", "Liberija"),
    (126, "Libya", "Libija"),
    (127, "Liechtenstein", "Lihtenštajn"),
    (128, "Lithuania", "Litvanija"),
    (129, "Luxembourg", "Luksemburg"),
    (130, "Macao", "Makao | Macau"),
    (131, "Madagascar", "Madagaskar"),
    (132, "Malawi", "Malavi"),
    (133, "Malaysia", "Malezija"),
    (134, "Maldives", "Maldivi | Maldivska ostrva"),
    (135, "Mali", "Mali"),
    (136, "Malta", "Malta"),
    (137, "Marshall Islands", "Maršalska ostrva | Maršalova ostrva"),
    (138, "Martinique", "Martinik"),
    (139, "Mauritania", "Mauritanija"),
    (140, "Mauritius", "Mauricijus"),
    (141, "Mayotte", "Majot | Majote"),
    (142, "Mexico", "Meksiko"),
    (143, "Micronesia", "Mikronezija"),
    (144, "Moldova", "Moldavija"),
    (145, "Monaco", "Monako"),
    (146, "Mongolia", "Mongolija"),
    (147, "Montenegro", "Crna Gora"),
    (148, "Montserrat", "Monserat | Montserat"),
    (149, "Morocco", "Maroko"),
    (150, "Mozambique", "Mozambik"),
    (151, "Myanmar", "Mjanmar | Mijanmar | Burma"),
    (152, "Namibia", "Namibija"),
    (153, "Nauru", "Nauru"),
    (153, "Naoero", "Naoero"),
    (154, "Nepal", "Nepal"),
    (155, "Netherlands", "Holandija | Nizozemska | Holland"),
    (156, "New Caledonia", "Nova Kaledonija"),
    (157, "New Zealand", "Novi Zeland"),
    (158, "Nicaragua", "Nikaragva"),
    (159, "Niger", "Niger"),
    (160, "Nigeria", "Nigerija"),
    (161, "Niue", "Niue"),
    (162, "Norfolk Island", "Norfolk | Ostrvo Norfolk | Norfolška ostrva"),
    (163, "Northern Mariana Islands",
     "Sjeverna Marijanska ostrva | Severna Marijanska ostrva | Marijanska ostrva | Sjeverna Marijanska Ostrva"),
    (164, "North Macedonia", "Makedonija | Sjeverna Makedonija | Severna Makedonija | Macedonia"),
    (165, "Norway", "Norveška"),
    (166, "Oman", "Oman"),
    (167, "Pakistan", "Pakistan"),
    (168, "Palau", "Palau"),
    (169, "Palestine", "Palestina"),
    (170, "Panama", "Panama"),
    (171, "Papua New Guinea", "Papua Nova Gvineja"),
    (172, "Paraguay", "Paragvaj"),
    (173, "Peru", "Peru"),
    (174, "Philippines", "Filipini"),
    (175, "Pitcairn", "Pitkern | Pitkern ostrva | Pitkernova ostrva | Pitcairn Islands"),
    (176, "Poland", "Poljska"),
    (177, "Portugal", "Portugal"),
    (178, "Puerto Rico", "Portoriko | Porto Riko"),
    (179, "Qatar", "Katar"),
    (180, "Réunion", "Reunion | Reinion"),
    (181, "Romania", "Rumunija"),
    (182, "Russia", "Rusija | Ruska Federacija"),
    (183, "Rwanda", "Ruanda"),
    (184, "Saint Barthélemy", "Sveti Bartolomej | Sen Bartelemi | Saint Barthelemy"),
    (185, "Saint Helena", "Sveta Jelena | Sveta Helena | Saint Helena | St Helena | St. Helena"),
    (185, "Ascension", "Asension | Ascension | Ostrvo Uznesenja | Uznesenje | Asenšn"),
    (185, "Tristan da Cunha", "Tristan da Kuna | Tristan da Kunja | Tristan da Cunha"),
    (186, "Saint Kitts and Nevis",
     "Sveti Kits i Nevis | Sent Kits i Nevis | Saint Kitts i Nevis | St Kitts and Nevis"),
    (186, "Saint Kitts", "Sveti Kits | Sent Kits | Saint Kitts | St Kitts | Kits"),
    (186, "Nevis", "Nevis"),
    (187, "Saint Lucia", "Sveta Lucija | Sent Lusija | St Lucia"),
    (188, "Saint Martin", "Sveti Martin | Sen Marten | Sveti Martin (Francuski)"),
    (189, "Saint Pierre and Miquelon",
     "Sen Pjer i Mikelon | Sveti Petar i Mikelon | Sveti Pjer i Mikelon | Saint Pierre et Miquelon"),
    (190, "Saint Vincent and the Grenadines",
     "Sveti Vinsent i Grenadini | Sent Vinsent i Grenadini | St Vincent and the Grenadines | Sveti Vincent i Grenadini"),
    (191, "Samoa", "Samoa"),
    (191, "Western Samoa", "Zapadna Samoa | Western Samoa"),
    (192, "San Marino", "San Marino"),
    (193, "Sao Tome and Principe", "Sao Tome i Principe | Sao Tome | Sveti Toma i Princip"),
    (194, "Saudi Arabia", "Saudijska Arabija"),
    (195, "Senegal", "Senegal"),
    (196, "Serbia", "Srbija"),
    (197, "Seychelles", "Sejšeli | Sejšelska ostrva"),
    (198, "Sierra Leone", "Sijera Leone | Sijera Leon"),
    (199, "Singapore", "Singapur"),
    (200, "Sint Maarten", "Sint Marten | Sveti Martin (Holandski) | Sint Maarten (Dutch part)"),
    (201, "Slovakia", "Slovačka"),
    (202, "Slovenia", "Slovenija"),
    (203, "Solomon Islands", "Solomonska ostrva | Solomonova ostrva"),
    (204, "Somalia", "Somalija"),
    (204, "Somaliland", "Somaliland | Somalilend"),
    (205, "South Africa", "Južna Afrika | Južnoafrička Republika | JAR"),
    (206, "South Georgia and S. Sandwich Islands",
     "Južna Džordžija i Južna Sendvička ostrva | Južna Džordžija i Južna Sendvič ostrva | Južna Džordžija | South Georgia and the South Sandwich Islands"),
    (207, "South Sudan", "Južni Sudan"),
    (208, "Spain", "Španija"),
    (209, "Sri Lanka", "Šri Lanka | Sri Lanka"),
    (210, "Sudan", "Sudan"),
    (211, "Suriname", "Surinam"),
    (212, "Svalbard and Jan Mayen", "Svalbard i Jan Majen | Svalbard"),
    (213, "Sweden", "Švedska"),
    (214, "Switzerland", "Švajcarska"),
    (215, "Syria", "Sirija"),
    (216, "Taiwan", "Tajvan"),
    (217, "Tajikistan", "Tadžikistan"),
    (218, "Tanzania", "Tanzanija"),
    (219, "Thailand", "Tajland"),
    (220, "Timor-Leste", "Istočni Timor | Timor Leste | East Timor"),
    (221, "Togo", "Togo"),
    (222, "Tokelau", "Tokelau"),
    (223, "Tonga", "Tonga"),
    (224, "Trinidad and Tobago", "Trinidad i Tobago | Trinidad & Tobago"),
    (224, "Trinidad", "Trinidad"),
    (224, "Tobago", "Tobago"),
    (225, "Tunisia", "Tunis"),
    (226, "Türkiye", "Turska | Turkey | Turkiye"),
    (227, "Turkmenistan", "Turkmenistan"),
    (228, "Turks and Caicos Islands",
     "Ostrva Turks i Kaikos | Turks i Kaikos | Turks i Kajkos | Turks i Kaikos ostrva | Turks i Kejkos"),
    (229, "Tuvalu", "Tuvalu"),
    (230, "Uganda", "Uganda"),
    (231, "Ukraine", "Ukrajina"),
    (232, "United Arab Emirates", "Ujedinjeni Arapski Emirati | UAE | UAE (Dubai)"),
    (232, "Dubai", "Dubai | Dubaj"),
    (233, "United Kingdom", "Ujedinjeno Kraljevstvo | Velika Britanija | Great Britain | UK"),
    (234, "Uruguay", "Urugvaj"),
    (235, "United States", "SAD | Sjedinjene Američke Države | Sjedinjene Americke Drzave | USA | United States of America | Amerika"),
    (236, "U.S. Minor Outlying Islands",
     "Mala spoljna ostrva SAD | Spoljna ostrva SAD | United States Minor Outlying Islands"),
    (237, "Uzbekistan", "Uzbekistan"),
    (238, "Vanuatu", "Vanuatu"),
    (239, "Vatican", "Vatikan | Holy See | Sveta Stolica | Vatican City"),
    (240, "Venezuela", "Venecuela"),
    (241, "Vietnam", "Vijetnam"),
    (244, "Wallis and Futuna", "Valis i Futuna | Volis i Futuna | Wallis i Futuna"),
    (245, "Western Sahara", "Zapadna Sahara"),
    (246, "Yemen", "Jemen"),
    (247, "Zambia", "Zambija"),
    (248, "Zimbabwe", "Zimbabve"),
]


# ---------------------------------------------------------------------------
# Destinations to ignore completely
# ---------------------------------------------------------------------------

# Matched as whole names only (so "RIA" does not hit "Syria" or "Nigeria").
IGNORE_EXACT = {"ria"}

# Matched anywhere in the (normalized) name.
IGNORE_KEYWORDS = [
    "azor",                      # Azori / Azores
    "bouvet", "buve",            # Bouvet Island
    "canary island", "kanarsk",  # Canary Islands / Kanarska ostrva
    "channel island", "kanalska ostrva",
    "heard", "mcdonald", "makdonald",
    "italijansk",                # Italijanske poste
    "madeir",                    # Madeira
]


# ---------------------------------------------------------------------------
# Name matching helpers
# ---------------------------------------------------------------------------

def normalize(text):
    """
    Lowercase, remove diacritics/apostrophes/punctuation, collapse spaces.
    """

    text = text.replace("đ", "dj").replace("Đ", "Dj")
    text = re.sub(r"['’`´]", "", text)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)

    return " ".join(text.split())


LOOKUP = {}


def add_alias(alias, english, number):
    key = normalize(alias)

    if key and key not in LOOKUP:
        LOOKUP[key] = (english, number)


for _number, _english, _aliases in NAME_TABLE:
    add_alias(_english, _english, _number)

    for _alias in _aliases.split("|"):
        add_alias(_alias.strip(), _english, _number)

for _number, _name in PC_NAMES.items():
    add_alias(_name, _name, _number)


def is_ignored(normalized_name):
    if normalized_name in IGNORE_EXACT:
        return True

    return any(keyword in normalized_name for keyword in IGNORE_KEYWORDS)


def resolve_special(n):
    """
    Names that need rules rather than a simple lookup.
    Returns (English name, Postcrossing number) or None.
    """

    tokens = n.split()

    # Zaire -> Congo (Dem. Rep.)
    if "zair" in n:
        return ("Zaire", 51)

    # Congo / Kongo
    if "kongo" in n or "congo" in n:
        if any(marker in n for marker in ("dem", "kinsas", "kinshasa", "drc")):
            return ("Congo (Dem. Rep.)", 51)

        return ("Congo", 50)

    # Korea / Koreja
    if "kore" in n:
        north_markers = ("dem", "dnr", "dprk", "sjever", "sever", "north", "narodn")

        if any(marker in n for marker in north_markers):
            return ("Korea (North)", 116)

        return ("Korea (South)", 117)

    # Virgin Islands / Djevicanska (Devicanska) ostrva
    if "virgin" in n or "evicansk" in n:
        british = (
            any(token.startswith("brit") for token in tokens)
            or any(token in ("uk", "gb", "vb", "velika") for token in tokens)
        )

        if british:
            return ("Virgin Islands (British)", 242)

        return ("Virgin Islands of the USA", 243)

    return None


def resolve(label):
    """
    Returns (English name, Postcrossing number, kind)
    kind is "ok", "unknown" or "ignored".
    """

    n = normalize(label)

    if is_ignored(n):
        return ("", None, "ignored")

    special = resolve_special(n)

    if special:
        return (special[0], special[1], "ok")

    candidates = [
        n,
        normalize(label.split("(")[0]),
        normalize(label.split(",")[0]),
        re.sub(r"^the ", "", n),
        n.replace(" i ", " and "),
        n.replace(" and ", " i "),
    ]

    for candidate in candidates:
        if candidate and candidate in LOOKUP:
            english, number = LOOKUP[candidate]
            return (english, number, "ok")

    return ("?", None, "unknown")


def display_name(destination):
    """
    "Local name (English name)" for the ALL DESTINATIONS list.
    """

    label = destination["label"]
    english = destination["english"]

    if normalize(label) == normalize(english):
        return label

    return f"{label} ({english})"


def join_names(names):
    if len(names) == 1:
        return f"{names[0]} is suspended"

    return f"{', '.join(names[:-1])} and {names[-1]} are suspended"


# ---------------------------------------------------------------------------
# Calculator (browser) helpers
# ---------------------------------------------------------------------------

def close_result_modal(page):
    """
    Close the calculator result modal and wait for its overlay to disappear.
    """

    modal = page.locator(MODAL_SELECTOR)

    if modal.count() == 0:
        return

    if not modal.first.is_visible():
        return

    close_button = modal.first.locator(MODAL_CLOSE_SELECTOR)

    if close_button.count() > 0 and close_button.first.is_visible():
        close_button.first.click(timeout=5000)

        try:
            page.locator(MODAL_BACKGROUND_SELECTOR).wait_for(
                state="hidden",
                timeout=5000
            )
        except PlaywrightTimeoutError:
            page.wait_for_timeout(300)

    else:
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)


def calculate_destination(page, destination):
    """
    Select a destination, enter 10 g, calculate, read the result and
    return "available", "suspended" or "error".
    """

    destination_select = page.locator(DESTINATION_SELECTOR)

    try:
        destination_select.select_option(value=destination["value"])
    except Exception:
        destination_select.select_option(label=destination["label"])

    # The weight field is created dynamically after selecting a destination.
    weight = page.locator(WEIGHT_SELECTOR)
    weight.wait_for(state="visible", timeout=10000)
    weight.fill(WEIGHT)

    # Make sure a previous result modal is not still open.
    close_result_modal(page)

    page.locator(CALCULATE_SELECTOR).click(timeout=10000)

    modal = page.locator(MODAL_SELECTOR)

    try:
        modal.wait_for(state="visible", timeout=10000)
    except PlaywrightTimeoutError:
        print("  ERROR: Calculation result modal did not appear.")
        return "error"

    content = modal.first.locator(MODAL_CONTENT_SELECTOR)

    if content.count() > 0:
        result_text = content.first.inner_text()
    else:
        result_text = modal.first.inner_text()

    print("  Result:")
    print("  " + result_text.replace("\n", "\n  "))

    if AVAILABLE_MARKER.lower() in result_text.lower():
        status = "available"
    else:
        status = "suspended"

    print(f"  {status.upper()}")

    close_result_modal(page)

    return status


def read_calculator_options(page):
    """
    Open the calculator, choose International / Postcard and return the
    raw destination options as a list of {"value", "label"}.
    """

    print("Opening calculator...")
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(2000)

    print("Selecting International traffic...")
    page.locator(TRAFFIC_SELECTOR).select_option(TRAFFIC_VALUE)
    page.wait_for_timeout(1000)

    print("Selecting Stationery (Postcard)...")
    page.locator(SERVICE_SELECTOR).select_option(SERVICE_VALUE)
    page.wait_for_timeout(1000)

    options = page.locator(DESTINATION_SELECTOR).locator("option")
    raw = []

    for i in range(options.count()):
        option = options.nth(i)
        value = option.get_attribute("value")
        label = " ".join(option.inner_text().split())

        # Ignore the empty placeholder option.
        if value and label:
            raw.append({"value": value, "label": label})

    return raw


def prepare_destinations(raw_options):
    """
    Apply the ignore list, remove repeats, translate names, map to
    Postcrossing numbers and apply the Zaire rule.
    """

    destinations = []
    seen = set()

    for option in raw_options:
        key = normalize(option["label"])

        if key in seen:
            continue

        seen.add(key)

        english, number, kind = resolve(option["label"])

        if kind == "ignored":
            print(f"Ignoring: {option['label']}")
            continue

        destinations.append(
            {
                "value": option["value"],
                "label": option["label"],
                "english": english,
                "number": number,
                "is_zaire": "zair" in key,
                "status": None,
            }
        )

    # If both Zaire and Congo (Dem. Rep.) are listed, drop Zaire.
    has_drc = any(
        d["number"] == 51 and not d["is_zaire"] for d in destinations
    )

    if has_drc:
        for d in destinations:
            if d["is_zaire"]:
                print(f"Ignoring: {d['label']} (Congo (Dem. Rep.) is also listed)")

        destinations = [d for d in destinations if not d["is_zaire"]]

    return destinations


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------

def build_results(destinations):
    groups = {}

    for d in destinations:
        if d["number"] is not None:
            groups.setdefault(d["number"], []).append(d)

    available = []
    suspended = []
    group_errors = []

    for number in sorted(groups):
        entries = groups[number]
        name = PC_NAMES[number]
        suspended_entries = [e for e in entries if e["status"] == "suspended"]

        if suspended_entries:
            note = ""

            if number in COMPOUND_NUMBERS:
                parts = []

                for e in suspended_entries:
                    part = e["english"]

                    if (len(entries) > 1 or normalize(part) != normalize(name)) \
                            and part not in parts:
                        parts.append(part)

                if parts:
                    note = f" ({join_names(parts)})"

            suspended.append(f"{number}. {name}{note}")

        elif any(e["status"] != "available" for e in entries):
            group_errors.append(number)

        else:
            available.append(f"{number}. {name}")

    missing = [
        f"{number}. {PC_NAMES[number]}"
        for number in sorted(PC_NAMES)
        if number not in groups
    ]

    errors = [d for d in destinations if d["status"] != "available"
              and d["status"] != "suspended"]

    unrecognised = [d for d in destinations if d["number"] is None]

    return {
        "groups": groups,
        "available": available,
        "suspended": suspended,
        "missing": missing,
        "errors": errors,
        "unrecognised": unrecognised,
    }


def write_section(output, title, lines):
    output.write(title + "\n")
    output.write("=" * len(title) + "\n")

    for line in lines:
        output.write(line + "\n")

    output.write("\n")


def write_results(destinations, results):
    with open(OUTPUT_FILE, "w", encoding="utf-8") as output:
        output.write(f"TOTAL ALL DESTINATIONS: {len(destinations)}\n")
        output.write(
            f"TOTAL POSTCROSSING DESTINATIONS FOUND: "
            f"{len(results['groups'])} of {len(PC_NAMES)}\n"
        )
        output.write(f"TOTAL AVAILABLE DESTINATIONS: {len(results['available'])}\n")
        output.write(f"TOTAL SUSPENDED DESTINATIONS: {len(results['suspended'])}\n")
        output.write(f"TOTAL MISSING DESTINATIONS: {len(results['missing'])}\n")

        if results["errors"]:
            output.write(f"TOTAL TECHNICAL ERRORS: {len(results['errors'])}\n")

        output.write("\n")

        write_section(
            output,
            "ALL DESTINATIONS",
            [display_name(d) for d in destinations]
        )

        write_section(output, "AVAILABLE DESTINATIONS", results["available"])
        write_section(output, "SUSPENDED DESTINATIONS", results["suspended"])
        write_section(output, "MISSING DESTINATIONS", results["missing"])

        # Kept separate so errors are never counted as suspended.
        if results["errors"]:
            write_section(
                output,
                "TECHNICAL ERRORS",
                [display_name(d) for d in results["errors"]]
            )

        # Names the script could not match to a Postcrossing number.
        if results["unrecognised"]:
            write_section(
                output,
                "UNRECOGNISED NAMES",
                [d["label"] for d in results["unrecognised"]]
            )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("=" * 70)
    print("Poste Srpske calculator checker")
    print("=" * 70)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.set_default_timeout(10000)

        raw_options = read_calculator_options(page)
        destinations = prepare_destinations(raw_options)
        total = len(destinations)

        print(f"Found {len(raw_options)} options, {total} destinations to check.")
        print()

        for index, destination in enumerate(destinations, start=1):
            print(f"[{index}/{total}] {display_name(destination)}")

            try:
                destination["status"] = calculate_destination(page, destination)

            except Exception as exc:
                print(f"  ERROR while checking {destination['label']}: {exc}")
                destination["status"] = "error"

                try:
                    close_result_modal(page)
                except Exception:
                    pass

            print()

        browser.close()

    results = build_results(destinations)
    write_results(destinations, results)

    print("=" * 70)
    print("CHECK COMPLETE")
    print("=" * 70)
    print(f"All destinations:          {total}")
    print(f"Postcrossing found:        {len(results['groups'])} of {len(PC_NAMES)}")
    print(f"Available:                 {len(results['available'])}")
    print(f"Suspended:                 {len(results['suspended'])}")
    print(f"Missing:                   {len(results['missing'])}")
    print(f"Technical errors:          {len(results['errors'])}")
    print(f"Unrecognised names:        {len(results['unrecognised'])}")
    print(f"Results written to:        {OUTPUT_FILE}")
    print("=" * 70)

    if results["unrecognised"]:
        print()
        print("Unrecognised names (add them to NAME_TABLE):")

        for d in results["unrecognised"]:
            print(f"  - {d['label']}")


if __name__ == "__main__":
    main()
