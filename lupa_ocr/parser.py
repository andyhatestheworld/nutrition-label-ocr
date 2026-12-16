"""Lentila 8: nutrition label text -> values per 100 g / 100 ml.

Pure functions on text boxes, no OCR and no dependencies here. The entry point
is parse_boxes(boxes, lines): boxes is a list of {"text", "quad": [[x, y] * 4]}
and lines the same text joined into rows (lines.group_lines).

Each label is read in several ways: line by line, as a table (from the position
of the boxes), by the row order that EU 1169/2011 prescribes, and with the
values one row off. The calories decide between them: fat * 9 + carbohydrate * 4
+ protein * 4 + fibre * 2 has to come close to the printed energy.

Keywords cover Romanian, English, French, German, Italian, Spanish and the
central European languages found next to Romanian on multilingual labels.
"""
from __future__ import annotations

import math
import re
import statistics
import unicodedata

FIELDS = (
    "energy_kj", "energy_kcal", "fat_g", "saturated_fat_g", "carbohydrates_g",
    "sugars_g", "fiber_g", "proteins_g", "salt_g",
)

# Matched in this order against accent-free lowercase text; each match is blanked
# out so "acizi grasi saturati" is never also read as plain fat. The OCR model
# often drops Romanian letters with diacritics ("Grăsimi" -> "Grsimi",
# "saturați" -> "saturai"), so those keywords allow a missing letter.
KEYWORDS = (
    ("ignore", r"(?:mono|poli|poly)?[\s-]*(?:in|un|ne|no\s+)satur\w*|(?:mono|poli|poly)[\s-]*(?:in|un|ne)?satur\w*|\btrans\b"
               r"|nena[sz][yi][ct]?[e]?n\w*|nezasicen\w*|telitetlen\w*|\bpoli[o0]l\w*|\bpoly[o0]l\w*|trans\s*fat\w*"),
    ("saturated_fat_g", r"(?:(?:acizi\s*)?grasi\s*|(?:acidos\s*)?gras[ao]s\s*|acides\s*gras\s*|acidi\s*grassi\s*)?"
                        r"(?:satur(?:a\w*|ees?|es?|i)\b|gesattigte(?:\s*fettsauren)?)"
                        # Lidl, central Europe: cs/sk "nasycené/nasýtené mastné kyseliny", hu "telített
                        # zsírsavak", sl "nasičene maščobe" (its "maščobe" is not the fat row), hr "zasićene"
                        r"|nasycen\w*|nasyten\w*|nasicen\w*(?:\s*mascob\w*)?|zasicen\w*|telitett\w*"
                        # the row cut short ("din care acizi gras", "di cui acidi"): the
                        # unsaturated rows are taken by "ignore" first
                        r"|\bacizi\s*gra[sz]\w*|\bacidi\b(?:\s*grassi)?"
                        # read badly ("sourați", "soturati", "satrați"); bg "наситени" read as Latin
                        # ("hacutehu"), "засищени" ("3acuuehu"); el, pl, da/sv, baltic
                        r"|\bso(?:t?u|u)rat\w*|\bsatrat\w*|\bhacuteh\w*|\b3acu\w*|κορεσμεν\w*|\bnasycon\w*"
                        r"|\bm(?:æ|ae|a)tt(?:ede|at)\b|\bsociuju\b|piesatinat\w*|kullastunud\w*"),
    ("sugars_g", r"\b\w?aharu\w*|\b\w?haruri\b|zahar\w*|sugars?\b|sucres?\b|zucker\b|zuc+h?eri|azucares|\bcukr\w*|sladkor\w*|\bseceri\b"
                 r"|\b3axapu\b|σακχαρ\w*|sockerart\w*|sukkerart\w*|\bcukur\w*|\bsuhkr\w*"),
    ("carbohydrates_g", r"gluc[il]d\w*|carbohidra\w*|carbohydrates?|kohlenhydrate|carboidrati|hidratos\s*de\s*carbono"
                        r"|sacharid\w*|szenhidrat\w*|ogljikov\w*(?:\s*hidrati)?|ugljikohidrat\w*|ugljeni\s*hidrati"
                        # read badly ("Carbodrati", "Carbidrati", "Glacide", "Kohienhydrate"), never
                        # "carbonat"/"carbonara"; bg "въглехидрати" read as Latin ("Bbrnexudpatu")
                        r"|\bcarb[oi](?!na)\w*|gl\wcid\w*|\bnucide\b|koh[il]enhydrat\w*|\bb?brnex\w*"
                        r"|υδατανθρακ\w*|w[eę]glowodan\w*|\bk[ou]lhydrat\w*|angliavandeni\w*|oglhidrat\w*|susivesik\w*"),
    ("fiber_g", r"fibr[ea]\w*|fib(?:er|re)s?\b|ballaststoffe|\bvlakn\w*|vlaknin\w*|blonnik|\brost\b|\b[vw]akn[ai]\b|skaidulin\w*|kiudaine\w*|εδωδιμ\w*"),
    ("proteins_g", r"prot[ei]{1,2}n\w*|eiwei(?:ss|b)\w*|proteine\w*|bilkovin\w*|bielkovin\w*|\bfeherje\b|beljakovin\w*"
                   r"|bjelancevin\w*|\bprotei\b"
                   # bg "белтъчини" read as Latin ("Bentbuu", "Bebu"), el, pl, baltic
                   r"|\bben?t?b[uy]\w*|\bbebu\b|πρωτειν\w*|\bbia[lł]k\w*|\bbaltym\w*|olbaltum\w*|\bvalgud\b"),
    ("salt_g", r"clorur\w*\s*de\s*sodiu|\bsare\b|\bsalt\b|\bsel\b|\bsalz\b|\bsale\b|\bsal\b|\bsul\b|\bsol\b|(?<=/)so\b|\bso(?=/)"
               # hu "Só 0,57 g"; bg "сол" read as Latin ("Con", only between slashes: it-es "con"),
               # el, baltic
               r"|(?:^|(?<=\s))so(?=\s+<?\s*\d)|(?<=/)con\b|\bcon(?=/)|αλατι|\bdruska\b|\bsals\b|\bsool\b"),
    ("fat_g", r"\bgr[a-z]{0,2}s[a-z]{0,2}m[a-z]{0,2}\b|lipide|\bfat\b|matieres?\s*grasses|\bfett\b|\bgrassi\b|\bgrasas\b"
              r"|\btuky\b|\bzsir\b|\bmascobe\b|\bmasti\b"
              # bg "мазнини" read as Latin ("Ma3huhu"), cs "Tuk", el, pl, da, baltic; "Grasini"
              r"|\bma3hu\w*|\btuk\b|λιπαρ\w*|t[lł]uszcz\w*|\bfedt\b|\briebalai\b|\brasvad\b|\btauki\b|\bgrasin[i1]\b"),
)

# Not digits inside a word ("Ma3huhu", "3axapu": Cyrillic read as Latin): an integer may
# be followed by a unit letter only (g, k, m); a decimal may be followed by anything
# ("0.70a", "0,53al": the "g" misread). Never part of a longer number.
NUMBER = re.compile(r"(?<![\w.,])(<\s*)?(\d+[.,]\d+|\d+(?![a-fh-jl-z]))(?![.,]?\d)\s*(mg\b|g|kj|kcal|%)?")

KCAL_MAX = 900          # pure fat; anything above is a misread
SALT_MAX = 99           # salt "100 g" per 100 g is a heading's "100 g" (stock cubes and soy sauce do have 60+)
KJ_PER_KCAL = 4.184


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.replace("ß", "ss"))
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    # uk "з яких" (of which) read as Latin: "3 8kux", "3 akux"; its "3" is not a value
    text = re.sub(r"(?<![\w.,])3\s*[a8]ku[xh]\b", " ", text)
    # the gram printed in both alphabets, "0,09 г/g", reads "0,09 r/g"
    return re.sub(r"(?<=\d)\s*r\s*/\s*g\b", " g", text)


def _to_grams(match: re.Match) -> float | None:
    raw, unit = match.group(2), match.group(3)
    if unit in ("%", "kj", "kcal"):
        return None
    # OCR often reads the "g" unit as a "9": "3,29" means 3,2 g.
    # ("0,09" stays: cut, it would claim "0,0 g".)
    if unit is None and re.fullmatch(r"\d+[.,]\d9", raw) and not re.fullmatch(r"0+[.,]09", raw):
        raw = raw[:-1]
    # A lost decimal comma after a leading zero: "09" is 0,9 and "015" is 0,15.
    if re.fullmatch(r"0\d+", raw):
        raw = "0." + raw[1:]
    value = float(raw.replace(",", "."))
    if unit == "mg":
        value /= 1000
    return value if value <= 100 else None


KJ = r"k[jl3](?![a-z])"                  # also glued to the next column ("508 kcal170 kcal")
KCAL = r"k(?:cal|ca|eal|al)(?![a-z])"
REFERENCE_INTAKE = re.compile(r"8[ .]?400\s*k[jl3]?\s*/?\s*2[ .]?0{2,3}\s*k?c?al")


def _energy(rows: list[str]) -> dict:
    text = REFERENCE_INTAKE.sub(" ", " ".join(rows))
    found = {}
    # The first kJ value (reading order), if a matching kcal is anywhere: the
    # per-100 g column comes first, a matching per-portion pair later must not win.
    kjs = [float(m.group(1).replace(",", ".")) for m in re.finditer(r"(\d{2,4}(?:[.,]\d+)?)\s*" + KJ, text)]
    kcals = [float(m.group(1).replace(",", ".")) for m in re.finditer(r"(\d{1,3}(?:[.,]\d+)?)\s*" + KCAL, text)]
    for kj in kjs[:1]:                  # without a match for the first kJ, the passes below decide
        match = [c for c in kcals if abs(kj - KJ_PER_KCAL * c) <= 0.08 * kj]
        if match:
            return {"energy_kj": kj, "energy_kcal": match[0]}
    # The kJ / kcal pair first: the two numbers must agree (kJ = 4.184 kcal).
    for m in re.finditer(r"(\d{2,4}(?:[.,]\d+)?)\s*" + KJ + r"\s*/?\s*/?\s*(\d{1,3}(?:[.,]\d+)?)\s*" + KCAL, text):
        kj, kcal = (float(g.replace(",", ".")) for g in m.groups())
        if abs(kj - KJ_PER_KCAL * kcal) <= 0.08 * kj:
            return {"energy_kj": kj, "energy_kcal": kcal}
    # A unit column before the values ("UM"): "kJ 1083,8 kcal 255,4".
    for m in re.finditer(KJ + r"\s*(\d{2,4}(?:[.,]\d+)?)\s*[-/]?\s*" + KCAL + r"\s*(\d{1,3}(?:[.,]\d+)?)", text):
        kj, kcal = (float(g.replace(",", ".")) for g in m.groups())
        if abs(kj - KJ_PER_KCAL * kcal) <= 0.08 * kj:
            return {"energy_kj": kj, "energy_kcal": kcal}
    # Both numbers, then both units, in either order: "571/2375 kcal/kJ".
    for m in re.finditer(r"(\d{1,4}(?:[.,]\d+)?)\s*/\s*(\d{1,4}(?:[.,]\d+)?)\s*\(?\s*(" + KCAL + r"\s*/\s*k[jl]|k[jl]\s*/\s*" + KCAL + ")", text):
        a, b = (float(g.replace(",", ".")) for g in m.groups()[:2])
        kj, kcal = max(a, b), min(a, b)
        if abs(kj - KJ_PER_KCAL * kcal) <= 0.08 * kj:
            return {"energy_kj": kj, "energy_kcal": kcal}
    for field, unit in (("energy_kj", KJ), ("energy_kcal", KCAL)):
        m = re.search(r"(\d{1,4}(?:[.,]\d)?)\s*" + unit, text)
        if m:
            found[field] = float(m.group(1).replace(",", "."))
    if len(found) < 2:  # "Energie (kJ/kcal) 1550/370", "(kcal/kJ) 45,5/189,5"
        for first, pattern in (("kj", r"k[jl]\s*/\s*kcal"), ("kcal", r"kcal\s*/\s*k[jl]")):
            m = re.search(pattern + r"\D{0,20}?(\d{1,4}(?:[.,]\d+)?)\s*/\s*(\d{1,4}(?:[.,]\d+)?)", text)
            if m:
                a, b = (float(g.replace(",", ".")) for g in m.groups())
                kj, kcal = (a, b) if first == "kj" else (b, a)
                if first == "kj" or abs(kj - KJ_PER_KCAL * kcal) <= 0.08 * kj:
                    found = {"energy_kj": kj, "energy_kcal": kcal}
                    break
    if "energy_kcal" in found and "energy_kj" not in found:     # "1650J / 392 kcal"
        for m in re.finditer(r"(?<![\d.,])(\d{2,4})\s*j\b", text):
            if abs(float(m.group(1)) - KJ_PER_KCAL * found["energy_kcal"]) <= 0.03 * float(m.group(1)):
                found["energy_kj"] = float(m.group(1))
                break
    if not found:
        for i, row in enumerate(rows[1:], 1):
            if re.search(r"k[jl]\s*/\s*kcal", row):
                num = [[float(x.replace(",", ".")) for x in re.findall(r"(?<![\d.,])\d{2,4}(?:[.,]\d)?(?![\d.,])", r)] for r in rows[i - 1:i + 1]]
                for x in num[0]:
                    for y in num[1]:
                        if y >= 10 and abs(x - KJ_PER_KCAL * y) <= 0.025 * x:
                            return {"energy_kj": x, "energy_kcal": y}
        # no unit next to the numbers: "131/31; Grăsimi", "(kcal/KJ) 45,5/ 1895" (a
        # lost comma): the first pair that is the same energy in both units
        for m in re.finditer(r"(?<![\d.,/])(\d{2,4}(?:[.,]\d)?)\s*/\s*(\d{2,4}(?:[.,]\d)?)(?![\d/]|[.,]\d)", text):
            a, b = (float(g.replace(",", ".")) for g in m.groups())
            for x, y in ((a, b), (b, a), (a / 10, b), (b / 10, a)):
                if 10 <= y <= KCAL_MAX and abs(x - KJ_PER_KCAL * y) <= 0.025 * x:
                    return {"energy_kj": x, "energy_kcal": y}
    return found


def _all_of_it(field: str, kcal: float | None) -> bool:
    """100 g of one nutrient per 100 g (oil, sugar) shows in the kcal; otherwise
    the "100 g" next to a name is the heading of a column."""
    if kcal is None:
        return False
    return kcal >= 800 if field == "fat_g" else 380 <= kcal <= 420 if field in ("carbohydrates_g", "sugars_g") else False


def parse(rows: list[str]) -> dict:
    """Text rows -> {"values", "warnings"}. Takes the first value column."""
    # A space after a unit glued to the next word ("20,1gSare" -> "20,1g Sare"; only
    # before a capital, so "gr" or "grasimi" are left alone), then between a word
    # and a value glued to it ("sare25g" -> "sare 25g"). Only before a value with a
    # unit (or a decimal / 2+ digits ending the row): digits inside garbled words
    # ("Ma3Hn" for Cyrillic, "2031k3/" for kJ) must stay glued, so they are not read.
    rows = [re.sub(r"(?<![\d.,])(\d{1,2}[.,]\d{1,2}) 9(?=\s|$)", r"\1 g", r) for r in rows]     # "3,4 9" is "3,4 g"
    rows = [re.sub(r"(?<=\d)(m?g)(?=[A-ZĂÂÎȘȚ])", r"\1 ", r) for r in rows]
    rows = [re.sub(r"(?<=[a-z])(?=\d+(?:[.,]\d+)?\s*(?:mg|g|kj|kcal)\b|\d+[.,]\d+\s*$|\d{2,}\s*$)", " ",
                   normalise(r)) for r in rows]
    values = _energy(rows)
    # How sure a value is: a bare integer ("88", "6/3201" in an ingredient list before
    # the table) holds its field until a decimal comes further down, and a bare
    # decimal ("condimente (9,72)") until a value with a unit does.
    weak = {}

    for index, row in enumerate(rows):
        hits, masked = [], row
        for field, pattern in KEYWORDS:
            for m in re.finditer(pattern, masked):
                hits.append((m.start(), m.end(), field))
                masked = masked[:m.start()] + " " * len(m.group()) + masked[m.end():]
        hits.sort()
        for n, (_, end, field) in enumerate(hits):
            if field == "ignore" or (field in values and field not in weak):
                continue
            stop = hits[n + 1][0] if n + 1 < len(hits) else len(row)
            tail = row[end:stop]
            # A value wrapped to the next line ("... saturated:" / "10 g"); not for an
            # item of a list ("sare, culturi lactice, cheag": the next line is often
            # "per 100 g"), though "Grăsimi, din care:" is fine.
            if n + 1 == len(hits) and not re.search(r"\d", tail) and index + 1 < len(rows) \
                    and len(re.findall(r"(?<!\d),(?!\d)", tail)) < 2:
                following = rows[index + 1].lstrip(" :.-")
                ends = re.match(r"\d+\s*g\s*[a-z]{2,}.*?\s(<?\s*\d+(?:[.,]\d+)?\s*g)\b", following)
                if ends and not any(re.search(p, following) for _, p in KEYWORDS):
                    tail = ends.group(1)                # "1g ti cilat te ngopura/ot koi ... 1,7g"
                elif re.match(r"<?\s*\d", following):
                    tail = following
                elif not any(re.search(p, following) for _, p in KEYWORDS):
                    # the value after other-language words: "om koumo 3axapu/... 43,9g"
                    unit = re.search(r"(?<![\w.,])<?\s*\d+(?:[.,]\d+)?\s*m?g\b", following)
                    if unit:
                        tail = unit.group()
            tail = re.sub(r"(?<=\d)\s*([.,])\s+(?=\d)", r"\1", tail)
            tail = re.sub(r"\bo(?=[.,]\d)", "0", tail)
            tail = re.sub(r"(?<![a-z0-9])o(?=\s*g\b)", "0", tail)          # "og" -> "0g"
            for m in NUMBER.finditer(tail):
                value = _to_grams(m)
                # salt of 100 g per 100 g is the "100 g" of a heading next to an
                # ingredient list's "sare", never a food's salt: look further down
                if value is not None and not (field == "salt_g" and value > SALT_MAX) \
                        and not (value == 100 and not _all_of_it(field, values.get("energy_kcal"))):
                    bare = m.group(3) is None and m.group(1) is None
                    level = 2 if not bare else 0 if m.group(2).isdigit() else 1
                    if field in values and level <= weak.get(field, 2):
                        break
                    if bare and n + 1 == len(hits) and index + 1 < len(rows):
                        # "... saturates/ 25" / "telitett zsirsavak/ 16.6g": the name goes on
                        more = re.search(r"[a-z]{3,}.*?[\s/](\d+(?:[.,]\d+)?)\s*g\b", rows[index + 1])
                        others = {f for f in _fields_in(rows[index + 1]) if f != field}
                        if more and not others and m.group(2).isdigit():
                            value, level = float(more.group(1).replace(",", ".")), 2
                    values[field] = value
                    if level < 2:
                        weak[field] = level
                    else:
                        weak.pop(field, None)
                    break

    values = repair(values)
    return {"values": {f: values[f] for f in FIELDS if f in values},
            "warnings": check(values, rows)}


def repair(values: dict) -> dict:
    """Undoes decimal commas the OCR dropped ("9,0" read as "90"), using what
    every label must satisfy: kcal close to 9 fat + 4 carbs + 4 protein (+2 fibre),
    saturated fat not above fat, sugars not above carbs."""
    v = dict(values)
    kj, kc = v.get("energy_kj"), v.get("energy_kcal")
    if kj and kc and abs(kj - KJ_PER_KCAL * kc) > 0.08 * KJ_PER_KCAL * kc \
            and abs(kj + 1000 - KJ_PER_KCAL * kc) <= 0.05 * KJ_PER_KCAL * kc:
        v["energy_kj"] = kj + 1000                       # "1504 kJ" read as "504" (lost leading 1)
    kj, kc = v.get("energy_kj"), v.get("energy_kcal")
    if kj and kc is not None and kc == int(kc) and abs(kj - KJ_PER_KCAL * kc) > 0.08 * kj:
        # "1438 kJ / 34 kcal": one digit of the kcal lost; put back the digit that
        # brings it closest to the kJ (within 2%)
        d = str(int(kc))
        fits = {int(d[:i] + x + d[i:]) for i in range(len(d) + 1) for x in "0123456789"}
        fits = [k for k in fits if k > 0 and abs(kj - KJ_PER_KCAL * k) <= 0.02 * kj]
        if fits:
            v["energy_kcal"] = float(min(fits, key=lambda k: abs(kj - KJ_PER_KCAL * k)))
    # "364 kcal" read as "64" (lost leading digit), without a kJ to say otherwise:
    # only when exactly one leading digit makes the macros add up
    kc = v.get("energy_kcal")
    kj_bad = kc and v.get("energy_kj", 0) < 100 and abs(v.get("energy_kj", 0) - KJ_PER_KCAL * kc) > 0.1 * KJ_PER_KCAL * kc
    if kc and kc < 100 and kj_bad and all(m in v for m in ("fat_g", "carbohydrates_g", "proteins_g")):
        est = 9 * v["fat_g"] + 4 * v["carbohydrates_g"] + 4 * v["proteins_g"] + 2 * v.get("fiber_g", 0)
        if abs(est - kc) > 0.3 * est:
            step = 10 if kc < 10 else 100                # "79" read as "9", "364" as "64"
            fits = [kc + step * d for d in range(1, 10) if kc + step * d <= KCAL_MAX
                    and abs(est - (kc + step * d)) <= 0.05 * (kc + step * d)]
            if len(fits) == 1:
                v["energy_kcal"] = fits[0]
                v.pop("energy_kj", None)
    for part, whole in (("saturated_fat_g", "fat_g"), ("sugars_g", "carbohydrates_g")):
        if part in v and whole in v and v[part] > v[whole] + 0.01 and v[part] / 10 <= v[whole] + 0.01:
            v[part] = round(v[part] / 10, 3)
    kcal = v.get("energy_kcal")
    macros = ("fat_g", "carbohydrates_g", "proteins_g")
    if kcal and all(m in v for m in macros):
        def err(f, c, p):
            return abs(kcal - (9 * f + 4 * c + 4 * p + 2 * v.get("fiber_g", 0)))
        tol = max(12.0, 0.12 * kcal)
        current = err(*(v[m] for m in macros))
        kj = v.get("energy_kj")
        est = 9 * v["fat_g"] + 4 * v["carbohydrates_g"] + 4 * v["proteins_g"] + 2 * v.get("fiber_g", 0)
        # macros that fit the kJ are right: it is the kcal that was misread
        if current > tol and not (kj and abs(KJ_PER_KCAL * est - kj) <= 0.05 * kj):
            options = [[v[m]] + ([v[m] / 10] if v[m] >= 10 and float(v[m]).is_integer() else []) for m in macros]
            best = min(((err(f, c, p), (f, c, p)) for f in options[0] for c in options[1] for p in options[2]))
            if best[0] <= tol:
                v.update(dict(zip(macros, best[1])))
    return v


def check(values: dict, rows: list[str]) -> list[str]:
    warnings = []
    if not values:
        warnings.append("no_values_found")
    elif not re.search(r"100\s*(?:g|ml)", " ".join(rows)):
        warnings.append("per_100g_not_confirmed")
    for part, whole in (("saturated_fat_g", "fat_g"), ("sugars_g", "carbohydrates_g")):
        if part in values and whole in values and values[part] > values[whole]:
            warnings.append(f"{part}_exceeds_{whole}")
    kj, kcal = values.get("energy_kj"), values.get("energy_kcal")
    if kj and kcal and abs(kj - KJ_PER_KCAL * kcal) > 0.1 * kj:
        warnings.append("energy_kj_kcal_mismatch")
    total = sum(values.get(f, 0) for f in ("fat_g", "carbohydrates_g", "proteins_g", "salt_g"))
    if total > 105:
        warnings.append("sum_over_100g")
    return warnings


# ── Table parser from box geometry ─────────────────────────────────────────
# EU 1169/2011 prints the rows in a fixed order in every language: energy, fat,
# saturates, carbohydrate, sugars, (fibre), protein, salt. On multilingual
# labels a cell spans several lines ("Tuky / Masti / Tluszcz / Grasimi") and the
# value sits on its last line, sometimes half a row off. So instead of reading
# each line, take the first value column top to bottom and pair it, in order,
# with the fields whose keywords appear (top to bottom) next to it.

_VALUE = re.compile(r"^(?:<|max)?\s*(\d{1,3}(?:[.,]\d{1,4})?)\s*(m?g)?\s*[.*]?$")
_ORDER = ("fat_g", "saturated_fat_g", "carbohydrates_g", "sugars_g", "fiber_g", "proteins_g", "salt_g")


def _box(b: dict) -> dict:
    xs = [p[0] for p in b["quad"]]
    ys = [p[1] for p in b["quad"]]
    return {"text": b["text"], "x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys),
            "cy": (min(ys) + max(ys)) / 2, "h": max(ys) - min(ys)}


def _fields_in(text: str) -> list[str]:
    t = re.sub(r"(?<=[a-z])(?=\d)", " ", normalise(text))
    hits, masked = [], t
    for field, pattern in KEYWORDS:
        for m in re.finditer(pattern, masked):
            hits.append((m.start(), field))
            masked = masked[:m.start()] + " " * (m.end() - m.start()) + masked[m.end():]
    return [f for _, f in sorted(hits) if f != "ignore"]


def _fields_with_ignore(text: str) -> list[str]:
    """Like _fields_in but keeps "ignore" (mono/poly-unsaturated, trans): those
    rows have a value too, which must not be given to the next field."""
    t = re.sub(r"(?<=[a-z])(?=\d)", " ", normalise(text))
    hits, masked = [], t
    for field, pattern in KEYWORDS:
        for m in re.finditer(pattern, masked):
            hits.append((m.start(), field))
            masked = masked[:m.start()] + " " * (m.end() - m.start()) + masked[m.end():]
    return [f for _, f in sorted(hits)]


def _ingredients(text: str) -> bool:
    """A piece of the ingredient list ("sare, culturi lactice, cheag"): its "sare"
    is not the salt row. "ingredi...", or two or more commas between words and no
    amount with a unit (inline nutrition paragraphs have commas too, and amounts)."""
    t = normalise(text)
    if re.search(r"\d\s*(?:m?g|kj|kcal)\b", t):
        return False
    return "ingredi" in t or len(re.findall(r"(?<!\d),(?!\d)", t)) >= 2


def _table_layout(boxes: list[dict]):
    """-> (slots [(field, y)] top to bottom, first value column [(box, match)] top to
    bottom, line height), or None when there is no table to read."""
    bs = [_box(b) for b in boxes]
    nums = []
    for b in bs:
        t = normalise(b["text"]).replace(" ", "")
        t = re.sub(r"(?<=\d)(g|gr|g/r|g/g)$", "g", t)                 # "33 g/r" (Cyrillic г), "12gr"
        if "%" in t or re.fullmatch(r"100(g|ml)", t):
            continue
        t = re.sub(r"\(.*\)\**$", "", t)                       # "0,06g (0,03g)*": sodium in brackets
        m = _VALUE.match(t.replace("o", "0") if re.fullmatch(r"[o0-9.,<]+m?g?", t) else t)
        if m:
            nums.append((b, m))
    if len(nums) < 3:
        return None
    h = sorted(b["h"] for b, _ in nums)[len(nums) // 2] or 10
    cols: list[list] = []
    for item in sorted(nums, key=lambda it: it[0]["x1"]):
        if cols and abs(item[0]["x1"] - cols[-1][-1][0]["x1"]) < 1.2 * h:
            cols[-1].append(item)
        else:
            cols.append([item])
    cols = [c for c in cols if len(c) >= 3]
    if not cols:
        return None
    col = min(cols, key=lambda c: sum(b["x1"] for b, _ in c) / len(c))      # first column = per 100 g
    col.sort(key=lambda it: it[0]["cy"])
    top, bottom = col[0][0]["y0"] - 4 * h, col[-1][0]["y1"] + 1.5 * h
    left_of = min(b["x0"] for b, _ in col)
    slots, seen = [], set()                     # (field, y) top to bottom; "ignore" may repeat
    for b in sorted(bs, key=lambda b: b["cy"]):
        if b["x1"] > left_of + h or not (top <= b["cy"] <= bottom) or _ingredients(b["text"]):
            continue
        for f in _fields_with_ignore(b["text"]):
            if f == "ignore" or (f in _ORDER and f not in seen):
                seen.add(f)
                slots.append((f, b["y0"]))
    if sum(f != "ignore" for f, _ in slots) < 3:
        return None
    return slots, col, h


def _table_value(m: re.Match) -> float | None:
    raw, unit = m.group(1), m.group(2)
    if re.fullmatch(r"0\d+", raw):
        raw = "0." + raw[1:]
    v = float(raw.replace(",", "."))
    if unit == "mg":
        v /= 1000
    return v if v <= 100 else None


def _table_result(pairs) -> dict:
    out = {}
    for f, m in pairs:
        v = _table_value(m)
        if f != "ignore" and v is not None:
            out[f] = v
    return out if len(out) >= 3 else {}


def parse_table(boxes: list[dict]) -> dict:
    """Values from the first value column, aligned with the fields; {} when the
    table cannot be read that way (then parse() on the lines is used).

    Alignment: every field owns the vertical band from its keyword down to the
    next field's keyword (multilingual cells span several lines, values may sit
    half a row off). Values are matched to fields in order by dynamic
    programming: a value inside its field's band costs 0, outside it costs the
    distance in line heights, skipping a field or a value costs 1."""
    layout = _table_layout(boxes)
    if layout is None:
        return {}
    slots, col, h = layout
    bands = []
    for i, (f, y) in enumerate(slots):
        nxt = slots[i + 1][1] if i + 1 < len(slots) else y + 3 * h
        bands.append((y - 0.8 * h, max(nxt - 0.2 * h, y + 0.6 * h)))
    vals = [(b["cy"], m) for b, m in col if b["cy"] >= slots[0][1] - 0.8 * h]
    n, m_ = len(slots), len(vals)
    INF = float("inf")
    cost = [[INF] * (m_ + 1) for _ in range(n + 1)]
    back = [[None] * (m_ + 1) for _ in range(n + 1)]
    cost[0][0] = 0.0
    for i in range(n + 1):
        for j in range(m_ + 1):
            c = cost[i][j]
            if c == INF:
                continue
            if i < n and j < m_:
                lo, hi = bands[i]
                y = vals[j][0]
                d = 0.0 if lo <= y <= hi else min(abs(y - lo), abs(y - hi)) / h
                if c + d < cost[i + 1][j + 1]:
                    cost[i + 1][j + 1], back[i + 1][j + 1] = c + d, (i, j, "match")
            if i < n and c + 1 < cost[i + 1][j]:
                cost[i + 1][j], back[i + 1][j] = c + 1, (i, j, "skip_field")
            if j < m_ and c + 1 < cost[i][j + 1]:
                cost[i][j + 1], back[i][j + 1] = c + 1, (i, j, "skip_value")
    pairs, i, j = [], n, m_
    while back[i][j]:
        pi, pj, how = back[i][j]
        if how == "match":
            pairs.append((slots[pi][0], vals[pj][1]))
        i, j = pi, pj
    return _table_result(pairs)


def parse_table_ordered(boxes: list[dict]) -> dict:
    """The value column matched to the fields purely by order, when it has exactly
    one value per field row: right where every value sits half a row or more off
    its name (the bands then give each value to the neighbouring field). Only a
    candidate: parse_boxes takes it when the kcal check says it adds up."""
    layout = _table_layout(boxes)
    if layout is None:
        return {}
    slots, col, h = layout
    vals = [m for b, m in col if b["cy"] >= slots[0][1] - 1.5 * h]
    if len(vals) != len(slots):
        return {}
    return _table_result(zip((f for f, _ in slots), vals))


SLID = 0.25        # lines this inconsistent are suspected of sliding by a row
AGREES = 0.12      # ... and the table is taken if it is at most this inconsistent


def _impossible(v: dict) -> int:
    """Pairs that cannot be: saturates above fat, sugars above carbohydrates."""
    return int(v.get("saturated_fat_g", 0) > v.get("fat_g", 1e9) + 0.05) + \
        int(v.get("sugars_g", 0) > v.get("carbohydrates_g", 1e9) + 0.05)


def _kcal_miss(v: dict) -> float | None:
    """Share by which the kcal computed from the macros (9 fat + 4 carbs +
    4 protein + 2 fibre) misses the kcal on the label; None if it cannot be computed."""
    if not all(k in v for k in ("energy_kcal", "fat_g", "carbohydrates_g", "proteins_g")):
        return None
    est = 9 * v["fat_g"] + 4 * v["carbohydrates_g"] + 4 * v["proteins_g"] + 2 * v.get("fiber_g", 0)
    return abs(est - v["energy_kcal"]) / max(v["energy_kcal"], 20)


def inconsistency(v: dict) -> float | None:
    """How badly the values contradict themselves: the kcal miss plus 1 for each
    impossible pair. None when there is too little to check."""
    bad, miss = _impossible(v), _kcal_miss(v)
    if miss is None:
        return float(bad) if bad else None
    return bad + miss


def _same(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.011, 0.01 * abs(b))


def _shifted(lines: dict, table: dict) -> int:
    """How many line values are the table's value for the next field down (in the
    table's own order) and not its value for their own field: the sign of values
    printed half a row higher than their names."""
    order = [f for f in _ORDER if f in table]
    n = 0
    for f, nxt in zip(order, order[1:]):
        if f in lines and not _same(lines[f], table[f]) and _same(lines[f], table[nxt]):
            n += 1
    return n


def _fill(lines: dict, table: dict) -> dict | None:
    """Lines first, the table fills the rest; None when the table mostly disagrees
    with the lines where both found a value (its alignment is shifted: a row
    without a value, "-"). A line value that the table gives to another field,
    while the table has its own value for this one, may have been taken from the
    neighbouring row ("Sare ... 54" next to "Glucide 54 g"). The table's is kept
    when the value is 10 or more, or when it halves the kcal miss and adds up;
    small values (0, 0,1, 2,9) repeat on real labels, so otherwise the lines win."""
    common = [f for f in table if f in lines]
    wrong = [f for f in common if not _same(table[f], lines[f])]
    if len(wrong) > len(common) - len(wrong):
        return None
    v = dict(table)
    v.update(lines)
    for f in wrong:
        if not any(g != f and _same(lines[f], x) and _same(v.get(g, -1), x) for g, x in table.items()):
            continue
        swapped = dict(v, **{f: table[f]})
        before, after = _kcal_miss(repair(v)), _kcal_miss(repair(swapped))
        if lines[f] >= 10 or (before is not None and after is not None and after < 0.5 * before and after < AGREES):
            v = swapped
    return repair(v)


# Values printed half a row or more above their names: a line holds only a value
# ("6,3g 1,7g") and the named line under it carries the value of the row below
# ("Proteine 0,82g", then "Sare" with nothing). From such a value-only line down,
# every value belongs to the next named line.
# One way only to read any text: the first version could split digits and spaces
# between repeats in many ways and took over 10 s on a row with many numbers
# (2026-12-16). Same texts accepted ("1,2345,6" is two numbers, "1,2,3" is none).
_NUMBERS = r"\d+(?:[.,]\d{2,})*(?:[.,]\d+)?(?!\d)(?:\s*(?:mg|g|kj|kcal|%))?(?:\s*[/|])?"
_TRAIL = re.compile(rf"(?:(?<=\s)|^)(<?\s*{_NUMBERS}(?:\s*(?:<\s*)?{_NUMBERS})*\s*)$", re.I)
_UNIT_VALUE = re.compile(r"\d+[.,]\d+|\d\s*m?g\b", re.I)


def _split_value(row: str) -> tuple[str, str]:
    """(name part, trailing value part) of a row."""
    m = _TRAIL.search(row.rstrip())
    if not m:
        return row, ""
    return row[:m.start()].rstrip(" :/-"), m.group(1).strip()


def _slid_rows(rows: list[str]) -> list[list[str]]:
    """Candidate rows with the values moved one named line down, one candidate
    per value-only line (each until the next value-only line), and one with
    all of them at once."""
    parts = [_split_value(r) for r in rows]
    named = [bool(_fields_with_ignore(n)) for n, _ in parts]
    orphan = [not re.search(r"[a-z]{2}", normalise(n)) and bool(_UNIT_VALUE.search(v)) for n, v in parts]
    starts = [i for i in range(len(rows) - 1) if orphan[i] and named[i + 1] and any(named[:i])]
    if not starts:
        return []

    def shifted(chosen):
        out, carry, active = [], "", False
        for i, (n, v) in enumerate(parts):
            if i in chosen:
                if active and carry:
                    out.append(carry)
                carry, active = v, True
                continue
            if active and orphan[i]:
                if carry:
                    out.append(carry)
                carry, active = "", False
            if active and named[i]:
                out.append((n + " " + carry).strip())
                carry = v
                continue
            out.append(rows[i])
        if active and carry:
            # a value left over at the bottom: the salt row comes last in every
            # EU table, and its name is often cut or misread ("are")
            out.append(carry if any("salt_g" in _fields_in(r) for r in out) else "sare " + carry)
        return out
    cands = [shifted({i}) for i in starts]
    if len(starts) > 1:
        cands.append(shifted(set(starts)))
    return cands


_FILL_ORDER = ("fat_g", "saturated_fat_g", "carbohydrates_g", "sugars_g", "fiber_g", "proteins_g", "salt_g")
_FILL_NAME = {"fat_g": "grasimi", "saturated_fat_g": "acizi grasi saturati", "carbohydrates_g": "glucide",
              "sugars_g": "zaharuri", "fiber_g": "fibre", "proteins_g": "proteine", "salt_g": "sare"}


def _named_by_order(rows: list[str]) -> list[list[str]]:
    """Value-only lines under the energy row whose names were not read (cut off,
    or in a column the detector missed): each takes the next field, in the order
    every EU table uses, that no line names. Two candidates: with and without a
    fibre row (it is optional). Only fills fields the base reading lacks."""
    parts = [_split_value(r) for r in rows]
    energy = next((i for i, r in enumerate(rows) if re.search(KCAL, normalise(r))), None)
    if energy is None:
        return []
    named = set()
    for n, _ in parts[energy:]:             # the title or ingredients above ("1,5% grăsime") do not count
        named.update(f for f in _fields_in(n) if f in _FILL_ORDER)
    out = []
    for order in (_FILL_ORDER, tuple(f for f in _FILL_ORDER if f != "fiber_g")):
        free = [f for f in order if f not in named]
        pos, alt, used = -1, list(rows), 0
        for i in range(energy + 1, len(rows)):
            n, v = parts[i]
            fields = [f for f in _fields_in(n) if f in order]
            if fields:
                pos = max(order.index(f) for f in fields)
                continue
            if re.search(r"[a-z]{2}", normalise(n)) or not _UNIT_VALUE.search(v):
                continue
            nxt = next((f for f in order[pos + 1:] if f in free), None)
            if nxt is None:
                break
            alt[i] = _FILL_NAME[nxt] + " " + v
            pos, used = order.index(nxt), used + 1
            free.remove(nxt)
        if used:
            out.append(alt)
    return out

# ── Horizontal tables ──────────────────────────────────────────────────────
# Some labels print the names side by side ("ENERGETICĂ GRĂSIMI GLUCIDE ...")
# with each value under its name, sometimes in two bands, with the "of which"
# rows as columns of their own. Read by box geometry: every name takes the
# nearest value box below it in its own column.

_HVALUE = re.compile(r"^\s*(?:<\s*)?(\d{1,4}(?:[.,]\d{1,3})?)\s*(g|k[jl]|kcal|kca)?\s*/?\s*$", re.I)


def _horizontal(boxes: list[dict] | None) -> dict | None:
    if not boxes:
        return None
    bs = [_box(b) for b in boxes if b.get("text", "").strip()]
    values = [b for b in bs if _HVALUE.match(b["text"])]
    names = [b for b in bs if b not in values and re.search(r"[a-zA-Z]", b["text"])]

    def overlap(a, b):
        return min(a["x1"], b["x1"]) - max(a["x0"], b["x0"]) > 0.3 * min(a["x1"] - a["x0"], b["x1"] - b["x0"])

    # a name may be split over two boxes ("acizi grași" / "saturați"): join a box
    # with the name box right under it in the same column
    names.sort(key=lambda b: b["cy"])
    chains = []
    for b in names:
        for c in chains:
            last = c[-1]
            wa, wb = last["x1"] - last["x0"], b["x1"] - b["x0"]
            if overlap(last, b) and -0.3 * last["h"] < b["y0"] - last["y1"] < 0.8 * last["h"] + 2 and b["cy"] > last["cy"] \
                    and len(last["text"]) <= 25 and len(b["text"]) <= 25 and max(wa, wb) < 2.5 * min(wa, wb):
                c.append(b)
                break
        else:
            chains.append([b])
    cols = []
    for c in chains:
        text = " ".join(b["text"] for b in c)
        t = normalise(text)
        fields = _fields_in(text)
        if re.search(r"energ|valoare|energy", t) and not fields:
            fields = ["energy"]
        if len(fields) != 1 or len(text) > 40:
            continue
        bottom = c[-1]
        cols.append({"field": fields[0], "x0": min(b["x0"] for b in c), "x1": max(b["x1"] for b in c),
                     "cy": bottom["cy"], "y1": bottom["y1"], "h": bottom["h"]})
    # it is a horizontal table only when at least three names sit side by side
    def side_by_side(group):
        g = sorted(group, key=lambda c: c["x0"])
        return all(a["x1"] <= b["x0"] + 2 for a, b in zip(g, g[1:]))
    band = None
    for c in cols:
        row = [d for d in cols if abs(d["cy"] - c["cy"]) < 0.8 * max(c["h"], d["h"])]
        if len({d["field"] for d in row}) >= 3 and side_by_side(row):
            band = row
            break
    if band is None:
        return None
    out, used = {}, set()
    for c in sorted(cols, key=lambda c: c["cy"]):
        below = [v for v in values if v["cy"] > c["cy"] and id(v) not in used and overlap(c, v)
                 and v["y0"] - c["y1"] < 4 * c["h"]]
        below.sort(key=lambda v: v["cy"])
        if c["field"] == "energy":
            for v in below[:3]:
                m = _HVALUE.match(v["text"])
                unit = (m.group(2) or "").lower()
                num = float(m.group(1).replace(",", "."))
                if unit.startswith("kc") and "energy_kcal" not in out:
                    out["energy_kcal"] = num; used.add(id(v))
                elif unit.startswith("k") and not unit.startswith("kc") and "energy_kj" not in out:
                    out["energy_kj"] = num; used.add(id(v))
            continue
        if c["field"] in out or not below:
            continue
        v = below[0]
        m = _HVALUE.match(v["text"])
        if (m.group(2) or "").lower().startswith("k"):
            continue
        out[c["field"]] = float(m.group(1).replace(",", "."))
        used.add(id(v))
    return out if len(out) >= 4 else None


def _energy_by_macros(rows: list[str], v: dict) -> dict | None:
    """The kcal (and kJ) of another column (per portion) taken for the 100 g one:
    when the kcal misses the macros clearly, look for a kcal printed elsewhere on
    the label that does agree, and the kJ that goes with it."""
    miss = _kcal_miss(v)
    if miss is None or miss < 0.3 or _impossible(v):
        return None
    text = normalise(" ".join(rows))
    if REFERENCE_INTAKE.search(text):
        text = REFERENCE_INTAKE.sub(" ", text)
    kcals = {float(n.replace(",", ".")) for n in re.findall(r"(?<![\d.,])(\d{2,3}(?:[.,]\d)?)\s*" + KCAL, text)}
    kjs = {float(n.replace(",", ".")) for n in re.findall(r"(?<![\d.,])(\d{2,4}(?:[.,]\d)?)\s*" + KJ, text)}
    kcals |= {float(n.replace(",", ".")) for n in re.findall(KCAL + r"\s*(\d{2,3}(?:[.,]\d)?)(?![\d.,]|\s*%)", text)}
    best = None
    for kc in kcals:
        w = {**v, "energy_kcal": kc}
        m = _kcal_miss(w)
        if m is not None and m < AGREES and (best is None or m < best[0]):
            best = (m, kc)
    if best is None:
        # the 100 g kcal was not read, but its kJ was
        est = 9 * v["fat_g"] + 4 * v["carbohydrates_g"] + 4 * v["proteins_g"] + 2 * v.get("fiber_g", 0)
        fit = [k for k in kjs if k >= 100 and k != v.get("energy_kj") and abs(k - KJ_PER_KCAL * est) <= 0.06 * k]
        if not fit:
            return None
        kj = min(fit, key=lambda k: abs(k - KJ_PER_KCAL * est))
        return {**v, "energy_kj": kj, "energy_kcal": float(round(kj / KJ_PER_KCAL))}
    out = {**v, "energy_kcal": best[1]}
    kjs |= {float(n) for n in re.findall(KJ.replace("(?![a-z])", "") + r"\s*(\d{3,4})", text)}    # "kj 2511627,8", two columns glued
    kj = [k for k in kjs if abs(k - best[1] * KJ_PER_KCAL) <= 0.03 * best[1] * KJ_PER_KCAL]
    if kj:
        out["energy_kj"] = kj[0]
    else:
        out.pop("energy_kj", None)
    return out

# ── Value column in EU order ───────────────────────────────────────────────
# Multilingual (Lidl) cells span several lines and print the value on the cell's
# first line, while the name we read is on its last; some names (sugars, fibre)
# are not read at all, so the values slide by a field. Take the value column
# under the kcal and pair it, in order, with the EU fields: every field whose
# name was read, plus as many unnamed ones as there are values left over.

def _column_value(text: str) -> float:
    raw, unit = _HVALUE.match(text).groups()
    if unit is None and re.fullmatch(r"\d+[.,]\d9", raw) and not re.fullmatch(r"0+[.,]09", raw):
        raw = raw[:-1]                                  # "2,79" is "2,7g"
    return float(raw.replace(",", "."))


def _column_names(boxes: list[dict]) -> set[str]:
    return {f for b in boxes for f in _fields_in(b["text"])}


def _ordered_column(boxes: list[dict] | None) -> list[dict]:
    if not boxes:
        return []
    bs = [_box(b) for b in boxes if b.get("text", "").strip()]
    kcal = [b for b in bs if re.search(r"\d\s*" + KCAL, normalise(b["text"]))]
    if not kcal:
        return []
    k = min(kcal, key=lambda b: b["cy"])
    # the 100 g column is the first one: not the portion's kcal, a hair higher in a tilted photo
    k = min((b for b in kcal if b["cy"] - k["cy"] < 0.6 * k["h"]), key=lambda b: b["x0"])
    w = k["x1"] - k["x0"]
    col = [b for b in bs if b["cy"] > k["cy"] + 0.3 * min(k["h"], b["h"]) and _HVALUE.match(b["text"])
           and not (_HVALUE.match(b["text"]).group(2) or "").lower().startswith("k")
           and min(b["x1"], k["x1"]) - max(b["x0"], k["x0"]) > 0]
    col.sort(key=lambda b: b["cy"])
    vals = []
    for b in col:
        if vals and b["cy"] - vals[-1]["cy"] > 3 * max(b["h"], vals[-1]["h"]):
            break
        vals.append(b)
    if len(vals) < 4:
        return []
    # names: boxes left of the column, under the kcal
    named = {}
    for b in bs:
        if b in col or b["x1"] > min(v["x0"] for v in vals) + 0.2 * w or b["cy"] < k["cy"] - k["h"]:
            continue
        for f in set(_fields_in(b["text"])):
            named.setdefault(f, []).append(b["cy"])
    if not named:
        return []
    # the table ends at the last name read (a "Calcium 120 mg" row may follow)
    end = max(y for ys in named.values() for y in ys)
    vals = [v for v in vals if v["cy"] < end + 0.8 * v["h"]]
    have = [f for f in _ORDER if f in named]
    free = [f for f in _ORDER if f not in named]
    extra = len(vals) - len(have)
    if extra < 0 or len(have) < 3 or len(vals) > len(_ORDER):
        return []
    out = []
    from itertools import combinations
    for add in combinations(free, extra):
        fields = [f for f in _ORDER if f in have or f in add]
        # every value must sit near (about a row from) a line naming its field, or
        # the whole column slid by the same distance from the names
        pairs = [(v, named[f]) for f, v in zip(fields, vals) if f in named]
        gaps = [min((y - v["cy"] for y in ys), key=abs) / v["h"] for v, ys in pairs]
        mid = sorted(gaps)[len(gaps) // 2]
        slid = abs(mid) < 3 and all(abs(g - mid) < 0.5 for g in gaps) and len(gaps) >= 4
        if not (all(abs(g) < 1.2 for g in gaps) or slid or (len(vals) == len(_ORDER) and all(abs(g) < 2.5 for g in gaps))):
            continue
        out.append({f: _column_value(v["text"]) for f, v in zip(fields, vals)})
    return out


def parse_boxes(boxes: list[dict], lines: list[str]) -> dict:
    """_parse_boxes, then the reading with the values one line down
    (_slid_rows), taken only when it adds up clearly better and loses no field."""
    best = _parse_boxes(boxes, lines)
    base = best["values"]
    bad = inconsistency(base)
    # the last named row has no value of its own and none under it: a sign that
    # every value sits a row higher than its name
    parts = [_split_value(r) for r in lines]
    last = max((i for i, (n, _) in enumerate(parts) if _fields_in(n)), default=None)
    empty_tail = last is not None and not parts[last][1] and \
        not any(_UNIT_VALUE.search(v) for _, v in parts[last + 1:])

    def doubled(v):     # one value given to two of the bottom rows (protein = salt = 1,18)
        order = [f for f in ("sugars_g", "fiber_g", "proteins_g", "salt_g") if f in v]
        return any(v[f] > 0 and _same(v[f], v[g]) for f, g in zip(order, order[1:]))
    # ... and the base reading shows it: a value given twice, or no salt at all
    empty_tail = empty_tail and (doubled(base) or "salt_g" not in base)
    for rows in _slid_rows(lines):
        v = repair({**base, **parse(rows)["values"]})
        b = inconsistency(v)
        if b is None or b >= AGREES or len(v) < len(base):
            continue
        # the kcal check alone decides only when the base reading misses by more
        # than label rounding does (3%): below that, sliding sugars into
        # saturates can match the kcal by chance
        if bad is None or (bad > AGREES / 4 and b < 0.5 * bad) or (empty_tail and not doubled(v) and "salt_g" in v):
            best, bad, empty_tail = {"values": {f: v[f] for f in FIELDS if f in v}, "warnings": best["warnings"]}, b, False
    for rows in _named_by_order(lines):
        cur = best["values"]
        v = repair({**parse(rows)["values"], **cur})
        b = inconsistency(v)
        if len(v) > len(cur) and b is not None and b < AGREES and (bad is None or b <= bad):
            best, bad = {"values": {f: v[f] for f in FIELDS if f in v}, "warnings": best["warnings"]}, b
    cands = []
    for col in _ordered_column(boxes):
        cur = best["values"]
        v = repair({**{f: cur[f] for f in ("energy_kj", "energy_kcal") if f in cur}, **col})
        b = inconsistency(v)
        if b is not None and b < AGREES:
            # the kcal hardly tells sugars from fibre: a label without sugars or
            # saturates is the less likely reading
            cands.append((b + 0.05 * sum(f not in v for f in ("sugars_g", "saturated_fat_g")), b, v))
    if cands:
        _, b, v = min(cands, key=lambda c: c[0])
        cur = best["values"]
        # every value of the column had its own name: surer than the lines, even
        # when the lines also happen to fit the kcal
        # (or it has one value for each of the seven)
        sure = b < AGREES / 2 and (all(f in v for f in _ORDER) or
                                   not set(v) - _column_names(boxes) - {"energy_kj", "energy_kcal"})
        # ... or it fits the kcal exactly where the lines only come near
        exact = bad is not None and b < 0.01 and bad > 0.04 and len(v) >= len(cur) - 1
        if exact or len(v) >= len(cur) and (bad is None or bad >= AGREES or len(v) > len(cur) or sure):
            best, bad = {"values": {f: v[f] for f in FIELDS if f in v}, "warnings": best["warnings"]}, b
    hv = _horizontal(boxes)
    if hv:
        cur = best["values"]
        v = repair(hv)
        b = inconsistency(v)
        if b is not None and b < AGREES and len(v) >= len(cur) and (bad is None or bad >= AGREES or len(v) > len(cur)):
            best, bad = {"values": {f: v[f] for f in FIELDS if f in v}, "warnings": best["warnings"]}, b
    fixed = _misnamed_fat(lines, best["values"])
    if fixed is not None:
        best = {"values": fixed, "warnings": best["warnings"]}
    moved = _energy_by_macros(lines, best["values"])
    if moved is not None:
        best = {"values": {f: moved[f] for f in FIELDS if f in moved}, "warnings": best["warnings"]}
    return best


_KW = dict(KEYWORDS)


def _misnamed_fat(rows: list[str], base: dict) -> dict | None:
    """A label that names its fat row "Glucide" too (seen in print: "Glucide 21 g,
    din care zaharuri 12 g, Carbohidrați 57 g, din care zaharuri 33 g"): with no
    fat row and two carbohydrate rows, the first pair is read as fat and
    saturates, kept only when the kcal then adds up."""
    if "fat_g" in base:
        return None
    norm = [normalise(r) for r in rows]
    carbs = [i for i, r in enumerate(norm) if re.search(_KW["carbohydrates_g"], r)]
    if len(carbs) != 2:
        return None
    first, second = carbs
    alt = list(norm)
    alt[first] = re.sub(_KW["carbohydrates_g"], "grasimi", alt[first], count=1)
    for i in range(first + 1, second):
        if re.search(_KW["sugars_g"], alt[i]):
            alt[i] = re.sub(_KW["sugars_g"], "acizi grasi saturati", alt[i], count=1)
            break
    v = repair({**base, **parse(alt)["values"]})
    if "fat_g" not in v or v.get("carbohydrates_g") == base.get("carbohydrates_g"):
        return None
    b = inconsistency(v)
    if b is None or b >= AGREES:
        return None
    return {f: v[f] for f in FIELDS if f in v}


def _parse_boxes(boxes: list[dict], lines: list[str]) -> dict:
    """Line parser first; the table parser only fills the fields the lines did
    not give (measured: overriding the lines lost more than it won), except when
    the lines contradict themselves and the table does not: then the lines slid
    by a row (values printed a little higher or lower than their names, curved
    jars) and the table, which matches values to rows by bands, is taken.

    The table is read two ways: by bands (parse_table) and, when the value column
    has exactly one value per field, by order (parse_table_ordered); the kcal
    check picks between them."""
    by_lines = parse(lines)
    tables = [t for t in (parse_table(boxes), parse_table_ordered(boxes)) if t]
    if not tables:
        return _settle(by_lines["values"], by_lines["warnings"])
    warnings = by_lines["warnings"]
    lines_bad = inconsistency(by_lines["values"])
    # lines that cannot be checked (a macro missing) are treated as slid too, but
    # then only a table that adds up on its own is taken
    unchecked = lines_bad is None
    if unchecked or lines_bad > SLID:
        taken = []
        for table in tables:
            if unchecked:
                own = dict(table)
                if "energy_kcal" in by_lines["values"]:
                    own["energy_kcal"] = by_lines["values"]["energy_kcal"]
                if _kcal_miss(own) is None or inconsistency(own) >= AGREES:
                    continue
            v = dict(by_lines["values"])
            v.update(table)
            v = repair(v)
            table_bad = inconsistency(v)
            miss = _kcal_miss(v)
            # the table adds up, or it only removes an impossible pair without missing
            # the kcal by much (some labels' own numbers do not add up exactly)
            if (table_bad is not None and table_bad < AGREES) or \
                    (_impossible(by_lines["values"]) and not _impossible(v) and miss is not None and miss < 0.6):
                taken.append((table_bad if table_bad is not None else 1.0, v))
        if taken:
            v = min(taken, key=lambda t: t[0])[1]
            return {"values": {f: v[f] for f in FIELDS if f in v}, "warnings": warnings}
    # values a row off, though the lines add up about as well: each line value is the
    # table's value for the next field down
    for table in reversed(tables):
        v = dict(by_lines["values"])
        v.update(table)
        # a table that is itself a row off (a row without a value: "Fibre -") makes
        # an impossible pair, or adds up no better than the lines
        if _shifted(by_lines["values"], table) >= 2 and not _impossible(v):
            v = repair(v)
            bad = inconsistency(v)
            if bad is not None and bad < AGREES and (lines_bad is None or bad < 0.75 * lines_bad):
                return _settle(v, warnings)
    filled = [v for v in (_fill(by_lines["values"], t) for t in tables) if v is not None]
    if not filled:
        return _settle(by_lines["values"], warnings)
    # the band reading unless only the order reading adds up
    v = filled[0]
    if len(filled) > 1 and not (inconsistency(v) is not None and inconsistency(v) < AGREES) \
            and inconsistency(filled[1]) is not None and inconsistency(filled[1]) < AGREES:
        v = filled[1]
    return _settle(v, warnings)


def _settle(v: dict, warnings: list[str]) -> dict:
    return {"values": {f: v[f] for f in FIELDS if f in v}, "warnings": warnings}
