# SPDX-License-Identifier: CC-BY-SA-3.0
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from core import Profile, load_profile, plate, set_lamp, PERCEPTUAL, RELATIVE
from point_editor import edit
from profiles import Record, save_records


def fixture():
    t = np.linspace(0, 1, 101)
    y = .03 + .81*t**2
    colors = np.column_stack([15+207*t, 48+182*t, 83+155*t])
    return Profile(y, colors, np.zeros(101))


class CalibrationTests(unittest.TestCase):
    def test_monotonic(self):
        p = fixture()
        image = Image.fromarray(np.arange(256, dtype=np.uint8)[None, :]).convert("RGB")
        for mode in (RELATIVE, PERCEPTUAL):
            row = np.array(plate(image, p, False, mode))[0].astype(int)
            self.assertTrue(np.all(np.diff(row) >= 0))
            self.assertEqual((row[0], row[-1]), (0, 255))

    def test_restore(self):
        p = fixture()
        edited = edit(p, "main", [49, 50, 51], "exclude")
        self.assertEqual(edited.kept.sum(), 98)
        self.assertTrue(p.kept.all())
        restored = edit(edited, "main", [49, 50, 51], "restore")
        np.testing.assert_array_equal(p.lut, restored.lut)

    def test_configurations(self):
        a = fixture()
        b = edit(a, "main", [60], "set", .35)
        set_lamp(b, 35, -1, True)
        with tempfile.TemporaryDirectory() as tmp:
            paths = save_records([Record("sample.png", a), Record("sample.png", b)], Path(tmp))
            self.assertNotEqual(*paths)
            self.assertEqual(load_profile(paths[0]).strength, 0)
            q = load_profile(paths[1])
            self.assertEqual(q.strength, 35)
            self.assertEqual(q.edits, b.edits)

    def test_ink_channels(self):
        p = fixture()
        p.set_mix([20, 25, 50, 100])
        out = p.color(Image.new("L", (2, 2), 255))
        self.assertEqual(out.mode, "CMYK")
        self.assertEqual(out.getpixel((0, 0)), (51, 64, 128, 255))


if __name__ == "__main__":
    unittest.main()
