"""A Label as a picture with rectangles, a small table, or JSON."""
from __future__ import annotations

from PIL import Image, ImageDraw

from .reader import Label

NAMES = {"energy_kj": ("Energy", "kJ"), "energy_kcal": ("Energy", "kcal"), "fat_g": ("Fat", "g"),
         "saturated_fat_g": ("  of which saturates", "g"), "carbohydrates_g": ("Carbohydrate", "g"),
         "sugars_g": ("  of which sugars", "g"), "fiber_g": ("Fibre", "g"), "proteins_g": ("Protein", "g"),
         "salt_g": ("Salt", "g")}


def draw_boxes(label: Label, max_side: int | None = None) -> Image.Image:
    """The straightened photo with a rectangle around every piece of text that was read."""
    im = label.image.convert("RGB")
    k = min(1.0, max_side / max(im.size)) if max_side else 1.0
    if k < 1:
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for b in label.boxes:
        quad = [(x * k, y * k) for x, y in b["quad"]]
        number = any(c.isdigit() for c in b["text"])
        colour = (46, 160, 67) if number else (31, 111, 235)
        d.polygon(quad, fill=(*colour, 38))
        d.line([*quad, quad[0]], fill=(*colour, 255), width=2)
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def table(label: Label) -> str:
    rows = [f"per 100 {label.unit}" if label.unit else "per 100 g / ml (not confirmed on the label)"]
    rows += [f"{name:<22}{label.values[f]:>8g} {unit}" for f, (name, unit) in NAMES.items() if f in label.values]
    return "\n".join(rows) if label.values else "no nutrition values found"


def to_dict(label: Label) -> dict:
    return {"values": label.values, "unit": label.unit, "warnings": label.warnings}
