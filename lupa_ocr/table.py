"""Which reading of the table to keep. Standard library only: the web demo runs
this file, lines.py and parser.py too, unchanged."""
from __future__ import annotations

import math
import re

from . import parser
from .lines import group_lines

ZOOM_TARGET = 20          # wanted median text height in the second reading, px
ZOOM_MAX_SIDE = 2000      # a bigger crop would be shrunk again before it is read
_TABLE_WORD = re.compile(
    r"energ|kcal|\bkj\b|gr[a\u0103]s|\bfat|lipid|glucid|carbo|hidrat|zah[a\u0103]r|sugar|fibr|prote|\bsare\b|\bsalt\b|"
    r"\bsel\b|\bsal\b|eiwei|fett|zucker|salz|tuk|cukr|sacharid|bielk|zs[i\u00ed]r|feh[e\u00e9]rje|sz[e\u00e9]nhidr|"
    r"saturat|satur|nutri|100\s*g", re.I)
_VALUE_BOX = re.compile(r"\d\s*(?:[.,]\d+)?\s*(?:g|mg|kcal|kj)\b", re.I)
_LABEL_FIELDS = ("energy_kcal", "fat_g", "saturated_fat_g", "carbohydrates_g", "sugars_g", "proteins_g", "salt_g")


def _height(q) -> float:
    return (math.dist(q[0], q[3]) + math.dist(q[1], q[2])) / 2


def table_region(boxes: list[dict], size: tuple[int, int]):
    """((left, top, right, bottom), median text height) of the nutrition table in
    the first reading, or None when there is too little of a table."""
    keep = [b for b in boxes if _TABLE_WORD.search(b["text"]) or _VALUE_BOX.search(b["text"])]
    if len(keep) < 3:
        return None
    xs = [x for b in keep for x, _ in b["quad"]]
    ys = [y for b in keep for _, y in b["quad"]]
    h = sorted(_height(b["quad"]) for b in keep)[len(keep) // 2]
    pad = 2.5 * h
    w, hh = size
    box = (int(max(0, min(xs) - pad)), int(max(0, min(ys) - pad)), int(min(w, max(xs) + pad)), int(min(hh, max(ys) + pad)))
    if box[2] - box[0] < 20 or box[3] - box[1] < 20:
        return None
    return box, max(h, 1.0)


def values(boxes: list[dict]) -> dict:
    return parser.parse_boxes(boxes, group_lines(boxes))["values"]


def score(v: dict) -> float:
    """Number of values, less what the calories say: one value more is worth a
    disagreement of 4% (steps of 2%, about what label rounding makes)."""
    bad = parser.inconsistency(v)
    return len(v) - 25 * round((0.5 if bad is None else bad) / 0.02) * 0.02


def complete(v: dict) -> bool:
    bad = parser.inconsistency(v)
    return all(f in v for f in _LABEL_FIELDS) and bad is not None and bad < 0.05


def unit(text: str) -> str | None:
    """The first "100 g" / "100 ml" from the top: the heading of the table. What
    follows may be glued to it ("100 mlo/330 ml"), and a "0,1 g/100 g" in the
    fine print further down does not count."""
    m = re.search(r"(?<!\d)100\s*(ml|g)", parser.normalise(text))
    return m.group(1) if m else None


def finish(boxes: list[dict], first: list[dict]) -> dict:
    """The chosen reading -> {"values", "unit", "warnings", "text"}. `first` is the
    reading of the whole photo: the table's crop may leave out the heading with "per 100 g"."""
    lines = group_lines(boxes)
    found = parser.parse_boxes(boxes, lines)["values"]
    per = unit("\n".join(lines)) or unit("\n".join(b["text"] for b in first))
    warnings = [w for w in parser.check(found, lines) if not (w == "per_100g_not_confirmed" and per)]
    return {"values": found, "unit": per, "warnings": warnings, "text": "\n".join(lines)}
