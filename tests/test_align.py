"""Straightening: the angle found and the boxes turned with the photo."""
import math

import numpy as np
import pytest
from PIL import Image, ImageDraw

from lupa_ocr import align


@pytest.mark.parametrize("degrees", [7.5, -23.0, 90.0, 180.0])
def test_rotate_points_follows_the_image(degrees):
    img = Image.new("RGB", (300, 200), "white")
    ImageDraw.Draw(img).rectangle((60, 40, 63, 43), fill="black")       # a dot at (61.5, 41.5)
    out = align._rotate(img, degrees)
    ys, xs = np.nonzero(np.asarray(out.convert("L")) < 128)
    p = align.rotate_points(np.array([[62.0, 42.0]]), img.size, degrees, out.size)[0]
    assert math.hypot(xs.mean() + 0.5 - p[0], ys.mean() + 0.5 - p[1]) < 1.5


def test_text_angle_ignores_square_boxes():
    def quad(angle, length=200, height=20):
        t = math.radians(angle)
        d, n = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
        p0 = np.array([100.0, 100.0])
        return np.array([p0, p0 + length * d, p0 + length * d + height * n, p0 + height * n])
    lines = [quad(12), quad(11.5), quad(12.5)]
    squares = [quad(70, 20, 20)] * 5                    # digits / logos: no direction
    assert align.text_angle(lines + squares) == pytest.approx(12, abs=0.6)
    assert align.text_angle([quad(-170)]) == pytest.approx(10, abs=0.6)   # direction mod 180
    assert align.text_angle(squares) is None
