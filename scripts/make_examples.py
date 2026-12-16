"""Reads every photo in examples/photos and writes examples/results and examples/README.md.

    python scripts/make_examples.py

examples/labels.json holds, for each photo, a title, what makes it hard and the values
printed on the label (checked by eye), so every result can be marked right or wrong.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lupa_ocr import FIELDS, LabelReader  # noqa: E402
from lupa_ocr.output import NAMES, draw_boxes, to_dict  # noqa: E402

EX = ROOT / "examples"
SIDE = 1000             # long side of the pictures written


def same(got, want) -> bool:
    return got is not None and want is not None and abs(got - want) <= max(0.011, 0.01 * abs(want))


def value_rows(got: dict, want: dict) -> list[dict]:
    """One row per nutrient found or printed: name, unit, read, printed, ok."""
    return [{"name": NAMES[f][0], "unit": NAMES[f][1], "read": got.get(f), "printed": want.get(f),
             "ok": same(got.get(f), want.get(f))} for f in FIELDS if f in got or f in want]


def markdown(rows: list[dict]) -> str:
    def show(v, unit):
        return "not read" if v is None else f"{v:g} {unit}"
    out = ["| | Read | On the label | |", "| --- | ---: | ---: | --- |"]
    for r in rows:
        name = r["name"].strip()
        out.append(f"| {name} | {show(r['read'], r['unit'])} | {'-' if r['printed'] is None else show(r['printed'], r['unit'])} | "
                   f"{'ok' if r['ok'] else '**wrong**'} |")
    return "\n".join(out)


def main() -> None:
    labels = json.loads((EX / "labels.json").read_text(encoding="utf-8"))
    reader, page = LabelReader(), []
    for stem, info in labels.items():
        label = reader.read(EX / "photos" / f"{stem}.jpg")
        out = EX / "results" / stem
        out.mkdir(parents=True, exist_ok=True)
        k = min(1.0, SIDE / max(label.image.size))
        # only the part that was read, with a margin, so the text can be seen on the page
        drawn, pad = draw_boxes(label), 0.04 * max(label.image.size)
        xs, ys = zip(*(point for b in label.boxes for point in b["quad"]))
        drawn = drawn.crop((max(0, int(min(xs) - pad)), max(0, int(min(ys) - pad)),
                            min(drawn.width, int(max(xs) + pad)), min(drawn.height, int(max(ys) + pad))))
        drawn.thumbnail((SIDE, SIDE))
        drawn.save(out / "boxes.jpg", quality=84)
        small = label.image.resize((round(label.image.width * k), round(label.image.height * k)))
        small.save(out / "straightened.jpg", quality=84)
        (out / "text.txt").write_text(label.text + "\n", encoding="utf-8", newline="\n")
        (out / "values.json").write_text(json.dumps(to_dict(label), indent=2) + "\n", encoding="utf-8", newline="\n")
        boxes = [{"text": b["text"], "score": round(b["score"], 3),
                  "quad": [[round(x * k, 1), round(y * k, 1)] for x, y in b["quad"]]} for b in label.boxes]
        (out / "boxes.json").write_text(json.dumps({"size": small.size, "angle": label.angle, "readings": label.readings,
                                                    "boxes": boxes}, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        rows = value_rows(label.values, info["values"])
        good = sum(r["ok"] for r in rows)
        print(f"{stem}: {good}/{len(rows)} right, turned {label.angle} degrees, {label.readings} readings, {label.warnings}")
        page.append(f"## {info['title']}\n\n{info['note']}\n\n"
                    f"| Photo | What was read |\n| --- | --- |\n"
                    f"| <img src=\"photos/{stem}.jpg\" alt=\"The photo\" width=\"360\"> | "
                    f"<img src=\"results/{stem}/boxes.jpg\" alt=\"The straightened photo with a rectangle around each piece of text\" width=\"360\"> |\n\n"
                    f"{markdown(rows)}\n\n<details><summary>Plain text</summary>\n\n```text\n{label.text}\n```\n\n</details>\n")
    head = ("# Examples\n\nPhotos taken with a phone in a shop. They come from the tuning set, not from the test set, so they "
            "show *how* the reader works, not how often it is right: for that see [Results](../README.md#results). "
            "Green rectangles hold a number, blue ones only words.\n\n"
            "Written by `python scripts/make_examples.py`; do not edit by hand.\n")
    (EX / "README.md").write_text(head + "\n" + "\n".join(page), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
