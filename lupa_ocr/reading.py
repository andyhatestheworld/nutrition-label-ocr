"""Text boxes from a photo: RapidOCR with a Lupa recogniser."""
from __future__ import annotations

import os
import threading
from pathlib import Path

# onnxruntime may send usage telemetry unless this is set before it loads.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
_DETECTOR = {"Det.model_path": str(MODEL_DIR / "ppocrv6_small_det.onnx")}


def _recogniser(file: str) -> dict:
    return {**_DETECTOR, "Rec.model_path": str(MODEL_DIR / file), "Rec.rec_keys_path": str(MODEL_DIR / "charset.txt")}


# name -> RapidOCR settings. "ppocrv6" is the model Lupa started from, as rapidocr ships it, for comparisons.
MODELS = {
    "lupa4": _recogniser("lupa4_rec.onnx"),
    "ppocrv6": _DETECTOR,
}
LATEST = "lupa4"
SETTINGS = {"Det.unclip_ratio": 1.4, "Global.use_cls": False}   # tuned on photos outside the test set

# Romanian uses the comma below (U+0219, U+021B); OCR models often return the cedilla forms.
_RO_FIX = str.maketrans("\u015f\u015e\u0163\u0162", "\u0219\u0218\u021b\u021a")

_engines: dict[tuple[str, str], object] = {}
_lock = threading.Lock()


def engine(model: str, role: str = "read"):
    """One RapidOCR engine per model and role. RapidOCR remembers use_det / use_rec
    from the last call, so the aligner must not share the reader's engine."""
    with _lock:
        if (model, role) not in _engines:
            from rapidocr import RapidOCR
            _engines[model, role] = RapidOCR(params={"Global.log_level": "error", **SETTINGS, **MODELS[model]})
        return _engines[model, role]


def read(image: Image.Image, model: str) -> list[dict]:
    """-> [{"text", "quad": [[x, y] * 4], "score"}]"""
    arr = np.asarray(image.convert("RGB"))[:, :, ::-1]      # RapidOCR expects BGR
    out = engine(model)(arr)
    if out.boxes is None:
        return []
    return [{"text": text.translate(_RO_FIX), "quad": [[float(x), float(y)] for x, y in quad], "score": float(score)}
            for quad, text, score in zip(out.boxes, out.txts, out.scores)]
