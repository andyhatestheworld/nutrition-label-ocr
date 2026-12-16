"""Read a nutrition label from the command line.

    python read_label.py photo.jpg                  the values, as a table
    python read_label.py photo.jpg --json           the values, as JSON
    python read_label.py photo.jpg --text           the plain text too
    python read_label.py photo.jpg --out result     also writes boxes.jpg, text.txt and values.json there
"""
import argparse
import json
import sys
from pathlib import Path

from lupa_ocr import LabelReader
from lupa_ocr.output import draw_boxes, table, to_dict
from lupa_ocr.reading import LATEST, MODELS


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photos", nargs="+", type=Path)
    ap.add_argument("--json", action="store_true", help="print JSON instead of a table")
    ap.add_argument("--text", action="store_true", help="print the plain text too")
    ap.add_argument("--out", type=Path, help="folder for boxes.jpg, text.txt and values.json")
    ap.add_argument("--model", default=LATEST, choices=list(MODELS), help=f"default: {LATEST}, the latest")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    reader = LabelReader(a.model)
    for photo in a.photos:
        label = reader.read(photo)
        if a.json:
            print(json.dumps({"photo": photo.name, **to_dict(label)}, ensure_ascii=False))
        else:
            print(f"== {photo.name}")
            if a.text:
                print(label.text, end="\n\n")
            print(table(label))
            for w in label.warnings:
                print(f"! {w}")
        if a.out:
            folder = a.out / photo.stem if len(a.photos) > 1 else a.out
            folder.mkdir(parents=True, exist_ok=True)
            draw_boxes(label).save(folder / "boxes.jpg", quality=88)
            (folder / "text.txt").write_text(label.text + "\n", encoding="utf-8")
            (folder / "values.json").write_text(json.dumps(to_dict(label), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
