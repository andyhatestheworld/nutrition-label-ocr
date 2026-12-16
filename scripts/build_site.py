"""Puts the demo page together in build/site (GitHub Pages publishes that folder).

    python scripts/build_site.py
    python -m http.server 8000 --directory build/site

Standard library only: the OCR results of the examples are already in examples/results.
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT, EX = ROOT / "build" / "site", ROOT / "examples"


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    data = []
    for stem, info in json.loads((EX / "labels.json").read_text(encoding="utf-8")).items():
        src, dst = EX / "results" / stem, OUT / "img" / stem
        dst.mkdir(parents=True)
        shutil.copy(EX / "photos" / f"{stem}.jpg", dst / "photo.jpg")
        shutil.copy(src / "straightened.jpg", dst / "straightened.jpg")
        data.append({"id": stem, "title": info["title"], "note": info["note"], "printed": info["values"],
                     "text": (src / "text.txt").read_text(encoding="utf-8").rstrip("\n"),
                     **json.loads((src / "values.json").read_text(encoding="utf-8")),
                     **json.loads((src / "boxes.json").read_text(encoding="utf-8"))})
    synthetic = json.loads((EX / "synthetic" / "captions.json").read_text(encoding="utf-8"))
    (OUT / "img" / "synthetic").mkdir()
    for s in synthetic:
        shutil.copy(EX / "synthetic" / s["file"], OUT / "img" / "synthetic" / s["file"])
    (OUT / "examples.json").write_text(json.dumps({"examples": data, "synthetic": synthetic}, ensure_ascii=False), encoding="utf-8")
    for f in ("index.html", "style.css", "app.js", "worker.js", "ocr.js", "sw.js"):
        shutil.copy(ROOT / "site" / f, OUT / f)
    # what the visitor's own photo is read with
    for folder, files in (("models", ("ppocrv6_small_det.onnx", "lupa4_rec.onnx", "charset.txt")), ("py", ("lines.py", "parser.py", "table.py"))):
        (OUT / folder).mkdir()
        for f in files:
            shutil.copy(ROOT / {"py": "lupa_ocr"}.get(folder, folder) / f, OUT / folder / f)
    for f in ("social-preview.png",):
        if (ROOT / "docs" / f).exists():
            shutil.copy(ROOT / "docs" / f, OUT / f)
    (OUT / ".nojekyll").touch()
    print(f"{len(data)} examples, {sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file()) / 1e6:.1f} MB in {OUT}")


if __name__ == "__main__":
    main()
