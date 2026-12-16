"""The label parser: text boxes and lines into values per 100 g."""
from lupa_ocr import parser as lp
from lupa_ocr.lines import group_lines


def box(text, x0, y0, x1, y1):
    return {"text": text, "quad": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "score": 1.0}


def test_glued_words_and_units():
    v = lp.parse(["Proteine", "20,1gSare2,2g", "Grasimi Og"])["values"]
    assert v["proteins_g"] == 20.1 and v["salt_g"] == 2.2 and v["fat_g"] == 0


def test_digits_inside_garbled_words_are_not_values():
    # A Lidl label in 6 languages: Cyrillic "Мазнини" read as "Ma3Hn", "kJ" read as "k3".
    v = lp.parse(["Energija/Valoare energetica/Energija/ 2031k3/", " / 487kcal",
                  "Masti/Grasimi/Masti/Ma3Hn/Aapa 28,5g"])["values"]
    assert (v["energy_kj"], v["energy_kcal"], v["fat_g"]) == (2031, 487, 28.5)


def test_values_after_other_languages_and_croatian_fibre():
    # Same label: the value sits on the next row after Cyrillic/Greek words, and
    # "Fibre" is misread while "Vlakna" (hr/sr/sl) survives.
    v = lp.parse(["od kojih seceri/din care zaharuri/od kojih seceri/",
                  "om koumo 3axapu/ek twv onowv aaxxapa 43,9g",
                  "Vlakn/F/Vlakn/B/uv 7,1g"])["values"]
    assert v["sugars_g"] == 43.9 and v["fiber_g"] == 7.1


def test_unit_column_before_the_values():
    # A "UM" column: the unit comes first, "kJ 1083,8" / "kcal 255,4".
    v = lp.parse(["Valoare energetica kJ 1083,8", "kcal 255,4", "Grasimi g 0,8"])["values"]
    assert (v["energy_kj"], v["energy_kcal"], v["fat_g"]) == (1083.8, 255.4, 0.8)


def test_reference_intake_is_not_the_energy():
    v = lp.parse(["Valoare energetica 1520 kJ / 363 kcal",
                  "*Doza de referinta pentru un adult (8400 kJ / 2000 kcal)"])["values"]
    assert (v["energy_kj"], v["energy_kcal"]) == (1520, 363)


def test_repair_puts_back_a_dropped_decimal_comma():
    # 9,0 g fat read as 90: the calories (kcal 4*12 + 4*60 + 9*9 = 369) say which one is wrong
    v = lp.repair({"energy_kcal": 369, "fat_g": 90, "carbohydrates_g": 60, "proteins_g": 12})
    assert v["fat_g"] == 9.0


def test_parse_table_matches_values_offset_from_their_rows():
    # A multilingual table: each keyword cell spans two lines, values sit half a row lower.
    rows = [("Energie / Energy", "1520 kJ"), ("Grasimi / Fat", "12,5 g"),
            ("din care acizi grasi saturati / of which saturates", "3,1 g"),
            ("Glucide / Carbohydrate", "60 g"), ("Proteine / Protein", "8,2 g"), ("Sare / Salt", "1,1 g")]
    boxes = []
    for i, (name, value) in enumerate(rows):
        y = 40 * i
        boxes.append(box(name, 10, y, 300, y + 16))
        boxes.append(box(value, 400, y + 10, 460, y + 26))
    v = lp.parse_table(boxes)
    assert v["fat_g"] == 12.5 and v["saturated_fat_g"] == 3.1 and v["carbohydrates_g"] == 60
    assert v["proteins_g"] == 8.2 and v["salt_g"] == 1.1


def _rect(text, x0, x1, y0, y1):
    return {"text": text, "quad": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "score": 0.99}


def test_values_printed_half_a_row_higher_are_taken_from_the_table():
    # A real cheese label: every value sits a little above its name, so the lines
    # glue each value to the row below; "sare" also appears in the ingredients.
    boxes = [_rect("sare, culturi lactice, cheag microbian.", 44, 464, 199, 252),
             _rect("Informații nutriționale", 72, 323, 246, 292), _rect("Per 100 g", 397, 506, 237, 282),
             _rect("Valoare energetică:", 75, 280, 278, 325), _rect("420 kJ/ 100 kcal", 326, 505, 267, 320),
             _rect("4,0g", 444, 505, 299, 338), _rect("Grăsimi", 79, 169, 308, 348),
             _rect("2,7g", 443, 503, 331, 368), _rect("-din care acizi grași saturați", 85, 378, 339, 386),
             _rect("3,5g", 443, 500, 360, 398), _rect("Glucide", 86, 173, 369, 408),
             _rect("3,5g", 442, 499, 391, 428), _rect("-din care zaharuri", 90, 279, 399, 447),
             _rect("12,5g", 433, 499, 420, 458), _rect("Proteine", 92, 189, 428, 470),
             _rect("0,8g", 441, 498, 450, 488), _rect("Sare", 94, 155, 458, 500)]
    got = lp.parse_boxes(boxes, group_lines(boxes))["values"]
    assert got == {"energy_kj": 420, "energy_kcal": 100, "fat_g": 4.0, "saturated_fat_g": 2.7,
                   "carbohydrates_g": 3.5, "sugars_g": 3.5, "proteins_g": 12.5, "salt_g": 0.8}


def test_values_printed_half_a_row_lower_are_matched_by_order():
    # A real phone photo (tube of a powder drink, two columns): every 100 g value
    # sits half a row below its name, so the lines give each field the next
    # field's value and the bands the previous one; one value per field row, so
    # matching by order adds up with the kcal.
    boxes = [_rect("Valoare", 183, 324, 867, 950), _rect("ø/100 g", 746, 922, 860, 925),
             _rect("1051kJ", 978, 1148, 901, 974), _rect("energetică", 188, 373, 923, 1007),
             _rect("1618kJ/", 746, 915, 922, 981), _rect("13%", 1186, 1296, 935, 1009),
             _rect("Grăsimi", 191, 333, 970, 1054), _rect("384kcal", 742, 925, 977, 1036),
             _rect("250 kcal", 973, 1164, 957, 1029), _rect("8%", 1199, 1294, 995, 1064),
             _rect("din care acizi grași saturați", 198, 687, 1020, 1166), _rect("5,6 g", 1045, 1164, 1021, 1084),
             _rect("8,6g", 808, 931, 1032, 1102), _rect("10%", 1183, 1294, 1049, 1121),
             _rect("Glucide", 203, 344, 1077, 1161), _rect("3,1g", 818, 934, 1086, 1158),
             _rect("2,0 g", 1045, 1162, 1075, 1136), _rect("15%", 1185, 1297, 1095, 1182),
             _rect("din care zaharuri", 213, 504, 1129, 1247), _rect("38,2g", 1025, 1163, 1134, 1197),
             _rect("58,8 g", 788, 938, 1144, 1215), _rect("9%", 1199, 1295, 1159, 1230),
             _rect("Fibre", 209, 318, 1180, 1263), _rect("12,6g", 796, 938, 1198, 1267),
             _rect("8,2g", 1050, 1164, 1189, 1248), _rect("Proteine", 215, 370, 1243, 1330),
             _rect("7,1g", 1063, 1164, 1247, 1308), _rect("10,9g", 798, 942, 1258, 1330),
             _rect("Sare", 220, 317, 1297, 1372), _rect("16%", 1184, 1299, 1278, 1357),
             _rect("8,1g", 1062, 1167, 1307, 1368), _rect("12,5g", 806, 944, 1320, 1386),
             _rect("<1%", 1190, 1295, 1340, 1409), _rect("0,01g", 1032, 1168, 1365, 1432),
             _rect("0,02g", 796, 958, 1379, 1447)]
    got = lp.parse_boxes(boxes, group_lines(boxes))["values"]
    assert got == {"energy_kj": 1618, "energy_kcal": 384, "fat_g": 8.6, "saturated_fat_g": 3.1,
                   "carbohydrates_g": 58.8, "sugars_g": 12.6, "fiber_g": 10.9, "proteins_g": 12.5, "salt_g": 0.02}


def test_a_line_value_taken_from_the_row_above_gives_way_to_the_table():
    lines = {"fat_g": 34.0, "sugars_g": 53.0, "proteins_g": 5.8, "salt_g": 54.0, "energy_kcal": 555.0}
    table = {"fat_g": 34.0, "saturated_fat_g": 20.0, "carbohydrates_g": 54.0, "sugars_g": 53.0,
             "proteins_g": 5.8, "salt_g": 0.31}
    assert lp._fill(lines, table)["salt_g"] == 0.31
    # a small value that repeats (0 g fibre, 0 g salt) stays as the lines read it
    assert lp._fill({"fiber_g": 0.0, "salt_g": 0.0, "fat_g": 1.0},
                    {"fiber_g": 0.5, "salt_g": 0.0, "fat_g": 1.0})["fiber_g"] == 0.0


def test_central_european_lidl_rows():
    rows = ["Energija 1709 kJ/ 405 kcal", "Tuky/Zsír/Maščobe/Masti/Grăsimi 6,6 g",
            "z toho nasycené mastné kyseliny/amelyből telített zsírsavak/od tega nasičene maščobe 3,4 g",
            "Sacharidy/Szénhidrát/Ogljikovi hidrati/Glucide 73,5 g",
            "z toho cukry/amelyből cukrok/od tega sladkorji/ot kouto 3axapu 16,6 g",
            "Vláknina/Rost/Fibre 6,7 g", "Bílkoviny/Fehérje/Beljakovine/Proteine 9,5 g", "Sůl/Só/Sare 0,69 g"]
    assert lp.parse(rows)["values"] == {"energy_kj": 1709, "energy_kcal": 405, "fat_g": 6.6, "saturated_fat_g": 3.4,
                                        "carbohydrates_g": 73.5, "sugars_g": 16.6, "fiber_g": 6.7,
                                        "proteins_g": 9.5, "salt_g": 0.69}


def test_numbers_inside_words_are_not_values():
    found = [m.group(2) for m in lp.NUMBER.finditer("ma3huhu 3axapu 13cuteu 8,6g 0.70a 12gr 384kcal")]
    assert found == ["8,6", "0.70", "12", "384"]
    # a lost leading 1 of the kJ is put back when the kcal says so
    assert lp.repair({"energy_kj": 504, "energy_kcal": 359})["energy_kj"] == 1504


def test_consistency_checks():
    good = {"energy_kcal": 100, "fat_g": 4.0, "saturated_fat_g": 2.7, "carbohydrates_g": 3.5, "proteins_g": 12.5}
    assert lp.inconsistency(good) < 0.05
    assert lp.inconsistency(dict(good, fat_g=2.7, saturated_fat_g=3.5)) > 1     # saturates above fat
    assert lp.inconsistency({"fat_g": 3.0}) is None


def test_more_row_names_and_value_forms():
    rows = ["Valoare energetica 185 kJ / 44 kcal", "Grăsime, din care: 1,5 g", "din care acizi graș 1 g",
            "Glucide 4,5 g", "di cui zucheri 4,5 g", "PROTENE 3,1 g", "Sare 0,1 g"]
    assert lp.parse(rows)["values"] == {"energy_kj": 185, "energy_kcal": 44, "fat_g": 1.5, "saturated_fat_g": 1,
                                        "carbohydrates_g": 4.5, "sugars_g": 4.5, "proteins_g": 3.1, "salt_g": 0.1}
    assert lp.parse(["Grăsimni 2.1g"])["values"] == {"fat_g": 2.1}
    # values in the table column: four decimals, "Max", sodium in brackets
    for text, value in (("<0.0125g", "0.0125"), ("max0,15g", "0,15")):
        assert lp._VALUE.match(text).group(1) == value
    # energy written kcal first: "(kcal/KJ) 45,5/189,5"
    assert lp._energy(["val. energetica (kcal/kj) 45,5/189,5"]) == {"energy_kj": 189.5, "energy_kcal": 45.5}
    # "364 kcal" read as "64", no kJ: the macros say which digit was lost
    assert lp.repair({"energy_kcal": 64, "fat_g": 33, "carbohydrates_g": 0.8, "proteins_g": 15})["energy_kcal"] == 364


def test_values_a_row_higher_than_their_names_follow_the_table():
    # a real label: the names slope down to the right, so every line from
    # the saturates on took the value of the row below; the lines still add up
    # within 5 %, the table read by bands adds up within 3 %
    boxes = [{"text": "Valori medii pentru:", "quad": [[29, 19], [134, 19], [134, 36], [29, 36]]}, {"text": "100 g", "quad": [[182, 12], [217, 12], [217, 31], [182, 31]]}, {"text": "545 kJ", "quad": [[179, 36], [218, 33], [219, 50], [180, 53]]}, {"text": "Valoarea energetică", "quad": [[34, 48], [131, 49], [131, 67], [34, 66]]}, {"text": "132 kcal", "quad": [[176, 50], [222, 47], [223, 63], [177, 66]]}, {"text": "Grăsimi", "quad": [[39, 70], [76, 72], [76, 88], [38, 86]]}, {"text": "12g", "quad": [[188, 70], [215, 70], [215, 88], [188, 88]]}, {"text": "-din care acizi", "quad": [[42, 84], [107, 86], [106, 100], [41, 98]]}, {"text": "grași saturați", "quad": [[44, 94], [102, 97], [101, 112], [43, 109]]}, {"text": "7,8 g", "quad": [[185, 88], [214, 88], [214, 105], [185, 105]]}, {"text": "Glucide", "quad": [[47, 112], [83, 115], [82, 129], [46, 127]]}, {"text": "3,4 g", "quad": [[185, 112], [214, 112], [214, 127], [185, 127]]}, {"text": "-din care zaharuri", "quad": [[49, 125], [128, 129], [128, 143], [48, 140]]}, {"text": "2,6g", "quad": [[186, 124], [214, 124], [214, 140], [186, 140]]}, {"text": "Fibre", "quad": [[52, 140], [78, 143], [76, 158], [50, 155]]}, {"text": "<0,5g", "quad": [[180, 143], [213, 142], [213, 157], [181, 158]]}, {"text": "Proteine", "quad": [[56, 158], [93, 164], [91, 179], [53, 173]]}, {"text": "3,2g", "quad": [[186, 162], [213, 161], [213, 176], [186, 176]]}, {"text": "Sare*", "quad": [[59, 176], [84, 180], [82, 194], [57, 191]]}, {"text": "0,1 g", "quad": [[187, 180], [213, 180], [213, 195], [187, 195]]}, {"text": "*Coi", "quad": [[54, 195], [86, 197], [86, 207], [53, 206]]}]
    lines = ["Valori medii pentru: 100 g", "545 kJ", "Valoarea energetică 132 kcal", "Grăsimi 12g", "-din care acizi 7,8 g",
             "grași saturați", "3,4 g", "Glucide 2,6g", "-din care zaharuri", "<0,5g", "Fibre 3,2g", "Proteine 0,1 g",
             "Sare*", "*Coi"]
    assert lp.parse(lines)["values"]["carbohydrates_g"] == 2.6                   # the slide
    assert lp.parse_boxes(boxes, lines)["values"] == {
        "energy_kj": 545, "energy_kcal": 132, "fat_g": 12, "saturated_fat_g": 7.8, "carbohydrates_g": 3.4,
        "sugars_g": 2.6, "fiber_g": 0.5, "proteins_g": 3.2, "salt_g": 0.1}
    # a table that is itself a row off (rows without a value) is not followed:
    # it would put the sugars above the carbohydrates
    assert lp._shifted({"saturated_fat_g": 2.3, "carbohydrates_g": 4.5},
                       {"saturated_fat_g": 3.5, "carbohydrates_g": 2.3, "sugars_g": 4.5}) == 2


def test_horizontal_tables_take_the_value_under_each_name():
    # names side by side in two bands, "of which" rows as columns of their own
    boxes = [{'text': 'ENERGETICĂ', 'quad': [[58, 90], [119, 90], [119, 109], [58, 109]]},
             {'text': 'VALOARE', 'quad': [[62, 74], [116, 74], [116, 94], [62, 94]]},
             {'text': 'GRĂSIMI', 'quad': [[126, 79], [183, 79], [183, 103], [126, 103]]},
             {'text': 'GRASI SATURATI', 'quad': [[190, 92], [250, 93], [250, 113], [190, 112]]},
             {'text': 'DINCAREACIZI', 'quad': [[191, 76], [247, 76], [247, 95], [191, 95]]},
             {'text': 'GLUCIDE', 'quad': [[259, 82], [315, 82], [315, 102], [259, 102]]},
             {'text': '1566kJ', 'quad': [[62, 109], [115, 109], [115, 128], [62, 128]]},
             {'text': '377kcal', 'quad': [[62, 126], [113, 126], [113, 144], [62, 144]]},
             {'text': '29,2 g', 'quad': [[129, 114], [179, 116], [178, 141], [128, 139]]},
             {'text': '12,5 g', 'quad': [[195, 115], [245, 117], [244, 141], [195, 140]]},
             {'text': '8,9 g', 'quad': [[266, 117], [307, 117], [307, 139], [266, 139]]},
             {'text': 'în medie', 'quad': [[324, 138], [372, 138], [372, 158], [324, 158]]},
             {'text': 'pentru', 'quad': [[325, 157], [363, 157], [363, 176], [325, 176]]},
             {'text': 'ZAHARURI', 'quad': [[59, 193], [115, 193], [115, 211], [59, 211]]},
             {'text': 'DIN CARE', 'quad': [[60, 177], [114, 177], [114, 197], [60, 197]]},
             {'text': 'FIBRE', 'quad': [[134, 184], [174, 184], [174, 205], [134, 205]]},
             {'text': 'PROTEINE', 'quad': [[189, 184], [250, 186], [249, 206], [189, 204]]},
             {'text': 'SARE', 'quad': [[267, 185], [306, 185], [306, 206], [267, 206]]},
             {'text': '100g', 'quad': [[325, 172], [358, 172], [358, 197], [325, 197]]},
             {'text': '1,0 g', 'quad': [[67, 219], [107, 219], [107, 243], [67, 243]]},
             {'text': '1,6 g', 'quad': [[134, 218], [175, 219], [174, 245], [133, 243]]},
             {'text': '18,9 g', 'quad': [[195, 219], [244, 219], [244, 244], [195, 244]]},
             {'text': '0,98 g', 'quad': [[261, 219], [312, 219], [312, 244], [261, 244]]}]
    v = lp.parse_boxes(boxes, group_lines(boxes))["values"]
    assert [v.get(f) for f in lp.FIELDS] == [1566, 377, 29.2, 12.5, 8.9, 1.0, 1.6, 18.9, 0.98]


def test_the_energy_of_a_portion_column_gives_way_to_the_one_the_macros_fit():
    rows = ['Nutrition Declaration 1 1 serving: 25 g / Servings per container: 90',
            '100g RI* (100 g) 25g 50g',
            '389 kJ/ 778 kJ/',
            '1557 kJ/ 18% 92 kcal 183 kcal',
            'Energy 367 kcal',
            'Fat 1.8 g 3% <0.5 g 0.9 g',
            '- of which saturates 1.4 g 7% 0.4 g 0.7 g',
            'Carbohydrate 3.4 g 1% 0.9 g 1.7 g',
            '- of which sugars 1.4 g 2% <0.5g 0.7g',
            'Protein 84 g 167% 21g 42g',
            'Salt 1.2 g 20% 0.30 g 0.60 g']
    v = lp.parse_boxes([], rows)["values"]
    assert (v["energy_kj"], v["energy_kcal"], v["fat_g"], v["proteins_g"]) == (1557, 367, 1.8, 84)
    assert "salt_g" in lp.parse(["Clorură de sodiu 1,00 g"])["values"]


def test_a_lidl_value_column_takes_the_eu_order_with_the_unread_names():
    # values on the first line of each cell, names read on the last; the fibre
    # name ("BalaststofeFbre") is not read, its value fills the gap
    boxes = [{'text': '0/100g', 'quad': [[762, 687], [836, 687], [836, 736], [762, 736]]},
             {'text': 'Energie/Valoare energetică/Ενεργεια', 'quad': [[240, 746], [587, 749], [587, 792], [240, 790]]},
             {'text': '1447 kJ/340 kcal', 'quad': [[684, 738], [834, 729], [837, 773], [687, 783]]},
             {'text': '<0,5g', 'quad': [[780, 774], [837, 774], [837, 819], [780, 819]]},
             {'text': 'Fett/Grăsimi/ιταρá', 'quad': [[244, 786], [417, 793], [416, 838], [242, 831]]},
             {'text': '<0,1g', 'quad': [[785, 841], [841, 841], [841, 890], [785, 890]]},
             {'text': 'εκ των οποιων κορεσμενα', 'quad': [[246, 859], [473, 869], [471, 911], [244, 901]]},
             {'text': 'Kohlenhydrate/Glucide/Yδaτáνρακεσ', 'quad': [[247, 895], [613, 910], [611, 957], [245, 942]]},
             {'text': '85,0g', 'quad': [[781, 886], [842, 883], [844, 930], [784, 933]]},
             {'text': '85,0g', 'quad': [[784, 923], [843, 923], [843, 967], [784, 967]]},
             {'text': 'BalaststofeFbre/Εδúδuμεσ ινεσ', 'quad': [[248, 969], [562, 992], [559, 1041], [244, 1018]]},
             {'text': '<0,5g', 'quad': [[787, 963], [847, 963], [847, 1011], [787, 1011]]},
             {'text': 'Eiweiß/Poteine/Πpωτεινεσ', 'quad': [[249, 1008], [501, 1037], [495, 1087], [244, 1059]]},
             {'text': '<0,5g', 'quad': [[789, 1004], [848, 1004], [848, 1052], [789, 1052]]},
             {'text': 'Salz/Sare/Αλατι', 'quad': [[251, 1053], [385, 1072], [379, 1118], [245, 1098]]},
             {'text': '<0,01g', 'quad': [[782, 1049], [849, 1046], [851, 1093], [784, 1096]]}]
    v = lp.parse_boxes(boxes, group_lines(boxes))["values"]
    assert [v.get(f) for f in lp.FIELDS] == [1447, 340, 0.5, 0.1, 85, 85, 0.5, 0.5, 0.01]


def test_gram_in_both_alphabets_and_energy_with_the_units_after_both_numbers():
    assert lp.parse(["Cinb/ Salt/ Sare 0,09 r/g"])["values"] == {"salt_g": 0.09}
    assert lp.parse(["Proteine 6,6 r/g"])["values"] == {"proteins_g": 6.6}
    # reversed order, and a reference intake with a digit lost
    for row in ("Valoarea energetica: 571/2375 kcal/kJ, Grasimi: 39g", "Energie: 2375/571 kJ/kcal, Grasimi: 39g"):
        v = lp.parse([row, "Consumul de referinta (8400 kJ/ 200 kcal)"])["values"]
        assert (v["energy_kj"], v["energy_kcal"], v["fat_g"]) == (2375, 571, 39)


def _column_boxes(names, values, dy=0):
    """Names at x 0-200 and values at x 300-360, 30 px rows; dy slides the values."""
    def box(t, x0, x1, y):
        return {"text": t, "quad": [[x0, y], [x1, y], [x1, y + 20], [x0, y + 20]]}
    return [box("2010 kJ/488 kcal", 250, 380, 0 + dy)] + [box(n, 0, 200, 30 * (i + 1)) for i, n in enumerate(names) if n] + \
        [box(v, 300, 360, 30 * (i + 1) + dy) for i, v in enumerate(values)]


def test_a_value_column_slid_by_a_constant_distance_is_read():
    # two names not read (saturates, sugars), every value a row higher than its name
    boxes = _column_boxes(["Grasimi", None, "Glucide", None, "Proteine", "Sare"], ["50 g", "3,8 g", "7,5 g", "5,3 g", "0,7 g", "1,2 g"], dy=-28)
    v = lp.parse_boxes(boxes, group_lines(boxes))["values"]
    assert [v.get(f) for f in lp.FIELDS] == [2010, 488, 50, 3.8, 7.5, 5.3, None, 0.7, 1.2]


def test_energy_without_units_or_with_the_k_lost():
    for row in ("131/31; Grasimi 0 g", "Val. Energetica (kcal/KJ) 31/ 1310"):
        v = lp.parse([row])["values"]
        assert (v["energy_kj"], v["energy_kcal"]) == (131, 31)
    v = lp.parse(["Energie: 1650J / 392 kcal Grasimi: 12 g"])["values"]
    assert (v["energy_kj"], v["energy_kcal"], v["fat_g"]) == (1650, 392, 12)
    v = lp.parse(["Energia 2425/ 522/", "(kJ/kcal) 582 125"])["values"]
    assert (v["energy_kj"], v["energy_kcal"]) == (2425, 582)


def test_surer_values_replace_the_ones_from_the_ingredients():
    # Raffaello: no units in the table, "sol ... 6/3201" in the ingredients
    assert lp.parse(["jedla sol 6/3201, Praha", "So/Sare/Sol (g) 0,267"])["values"]["salt_g"] == 0.267
    assert lp.parse(["sare, condimente (9,72)", "Sare: 3.1 g"])["values"]["salt_g"] == 3.1
    # the "100 g" of a heading is not the fat, unless the food is an oil
    assert lp.parse(["529 kcal", "unt, grasimi 100 g: valori", "Grasimi 30 g"])["values"]["fat_g"] == 30
    assert lp.parse(["3700 kJ / 900 kcal", "Grasimi 100 g"])["values"]["fat_g"] == 100


def test_the_energy_printed_on_the_label_is_kept_when_only_the_kj_disagrees():
    rows = ["Valoare energetica: 2130 kJ/ 309 kcal", "Grasimi: 27,2g", "Glucide: 55,4g", "Proteine: 10,6g"]
    assert lp.parse_boxes([], rows)["values"]["energy_kcal"] == 309
    # macros that fit the kJ are not divided to fit a misread kcal
    v = lp.parse(["1002 kJ/204 kcal, Grasimi 15 g", "Glucide 10 g", "Proteine 16 g"])["values"]
    assert (v["fat_g"], v["carbohydrates_g"], v["proteins_g"]) == (15, 10, 16)


def test_a_row_of_many_numbers_is_read_at_once():
    """A row like this took the parser minutes (a regex with many ways to fail)."""
    import time
    start = time.monotonic()
    assert lp._split_value("1 2 3 4 5 6 7 8 9 " * 10 + "x")[1] == ""
    assert time.monotonic() - start < 1
    assert lp._split_value("Proteine 0,82 g / 1,7g") == ("Proteine", "0,82 g / 1,7g")
    assert lp._split_value("Sare 1,2,3") == ("Sare 1,2,3", "")
