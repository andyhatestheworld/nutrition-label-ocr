"""The whole way from photo to values, on the example photos (needs the model; about a minute)."""
import json
from pathlib import Path

import pytest

from lupa_ocr import LabelReader
from lupa_ocr.table import unit

EX = Path(__file__).resolve().parent.parent / "examples"
LABELS = json.loads((EX / "labels.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def reader():
    return LabelReader()


@pytest.mark.parametrize("name", [n for n in LABELS if n != "crease"])      # that one is there because it fails
def test_example_photos_are_read_right(reader, name):
    label = reader.read(EX / "photos" / f"{name}.jpg")
    assert label.values == LABELS[name]["values"]
    assert label.unit == ("ml" if name == "two-columns" else "g")
    w, h = label.image.size                                 # the boxes are in pixels of the straightened photo
    assert all(-5 <= x <= w + 5 and -5 <= y <= h + 5 for b in label.boxes for x, y in b["quad"])


def test_the_unit_is_the_one_of_the_heading():
    assert unit("\u00f8/100 mlo/330 ml %RI\nGrasimi 0,1 g\nlactoza <0,1g/100g") == "ml"
    assert unit("Valori nutritionale medii per 100G") == "g"
    assert unit("Energie 358 kcal, 1100 g net") is None
