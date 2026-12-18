import numpy as np
from PIL import Image

from app.ml.colour import match_colour, wants_new_colours


def test_colour_anchoring_pulls_a_washed_out_edit_back():
    source = Image.new("RGB", (64, 64), (200, 60, 60))
    washed = Image.new("RGB", (64, 64), (225, 130, 130))
    fixed = np.asarray(match_colour(washed, source, 1.0)).astype(int)
    assert abs(fixed[..., 0].mean() - 200) < 12 and abs(fixed[..., 1].mean() - 60) < 12


def test_looks_that_change_colour_are_left_alone():
    assert wants_new_colours("make it sunset")
    assert not wants_new_colours("add a hat to the man")
