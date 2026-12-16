"""Photo of a nutrition label -> text, boxes and values per 100 g / 100 ml.

1. The photo is straightened (any rotation, also upside down) and read once.
2. The nutrition table is found in that reading, cut out, enlarged and read again.
3. Only when neither reading is complete and in agreement with the calories
   (about 1 photo in 5), the table is read a third time with its local contrast raised.

The reading with the most values and the fewest contradictions wins.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageOps

from . import align, reading, table

MAX_SIDE = 1600           # photos are shrunk to this; the published numbers were measured this way


@dataclass
class Label:
    """What was read on one photo."""
    values: dict[str, float]            # energy_kj, energy_kcal, fat_g, ...: only the rows that were found
    unit: str | None                    # "g" or "ml" when "100 g" / "100 ml" was read on the label
    warnings: list[str]                 # e.g. "energy_kj_kcal_mismatch"
    text: str                           # the plain text, one line per printed row
    boxes: list[dict]                   # {"text", "quad", "score"}, in pixels of `image`
    image: Image.Image = field(repr=False)      # the straightened photo
    angle: float = 0.0                  # how many degrees it was turned
    readings: int = 1                   # how many times the table was read


def load(photo: str | Path | Image.Image, max_side: int = MAX_SIDE) -> Image.Image:
    im = photo if isinstance(photo, Image.Image) else Image.open(photo)
    im = ImageOps.exif_transpose(im).convert("RGB")
    if max_side and max(im.size) > max_side:
        im.thumbnail((max_side, max_side), Image.LANCZOS)
    return im


def _raise_contrast(image: Image.Image) -> Image.Image:
    import cv2
    import numpy as np
    lab = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2LAB)
    lab[:, :, 0] = cv2.createCLAHE(3.0, (8, 8)).apply(lab[:, :, 0])
    return Image.fromarray(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB))


class LabelReader:
    """reader = LabelReader(); label = reader.read("photo.jpg"); label.values"""

    def __init__(self, model: str = reading.LATEST):
        if model not in reading.MODELS:
            raise ValueError(f"unknown model {model!r}, choose from {', '.join(reading.MODELS)}")
        self.model = model

    def read(self, photo: str | Path | Image.Image, max_side: int = MAX_SIDE) -> Label:
        image, info = align.straighten(load(photo, max_side), reading.engine(self.model, role="align"))
        first = reading.read(image, self.model)
        boxes, origin, scale, n = first, (0, 0), (1.0, 1.0), 1
        if first:
            boxes, origin, scale, n = self._read_table(image, first)
        # back to pixels of the straightened photo
        placed = [{**b, "quad": [[origin[0] + x / scale[0], origin[1] + y / scale[1]] for x, y in b["quad"]]} for b in boxes]
        return Label(**table.finish(boxes, first), boxes=placed, image=image, angle=info["angle"], readings=n)

    def _read_table(self, image: Image.Image, first: list[dict]):
        whole = (first, (0, 0), (1.0, 1.0))
        found = table.table_region(first, image.size)
        a, best, b, n = table.values(first), whole, None, 1
        source, origin, scale = image, (0, 0), (1.0, 1.0)
        if found is not None:
            (l, t, r, btm), h = found
            w, hh = r - l, btm - t
            s = min(table.ZOOM_TARGET / h, table.ZOOM_MAX_SIDE / max(w, hh))
            source = image.crop((l, t, r, btm))
            if abs(s - 1) > 0.05:
                source = source.resize((max(1, round(w * s)), max(1, round(hh * s))), Image.LANCZOS)
            origin, scale = (l, t), (source.width / w, source.height / hh)
            zoomed, n = reading.read(source, self.model), 2
            b = table.values(zoomed)
            if table.score(b) >= table.score(a):                      # the enlarged reading wins ties
                best = (zoomed, origin, scale)
        if not (table.complete(a) or (b is not None and table.complete(b))):
            k = 1.0 if found is not None else min(1.6, table.ZOOM_MAX_SIDE / max(source.size))
            if abs(k - 1) > 0.05:
                big = source.resize((round(source.width * k), round(source.height * k)), Image.LANCZOS)
                scale = (scale[0] * big.width / source.width, scale[1] * big.height / source.height)
                source = big
            third, n = reading.read(_raise_contrast(source), self.model), n + 1
            if table.score(table.values(third)) > table.score(table.values(best[0])):
                best = (third, origin, scale)
        return *best, n
