# SPDX-License-Identifier: CC-BY-SA-3.0
import tempfile
import unittest
from pathlib import Path

import numpy as np
import cv2 as cv
from PIL import Image

from core import first


def scaled(a):
    return np.rint(a.astype(np.float32) / 65535 * 255).astype(np.uint8)


class HighBitDepthTests(unittest.TestCase):
    def test_gray16_tiff(self):
        row = np.linspace(0, 65535, 256, dtype=np.uint16)
        image = np.repeat(row[None, :], 8, axis=0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gray16.tif"
            Image.fromarray(image).save(path)
            out = np.asarray(first(path, 1500))
        self.assertEqual((out.shape, out.dtype), ((8, 256, 3), np.uint8))
        np.testing.assert_array_equal(out[:, :, 0], np.repeat(scaled(row)[None, :], 8, axis=0))
        np.testing.assert_array_equal(out[:, :, 0], out[:, :, 1])
        np.testing.assert_array_equal(out[:, :, 1], out[:, :, 2])

    def test_rgb16_tiff(self):
        row = np.linspace(0, 65535, 64, dtype=np.uint16)
        image = np.zeros((4, 64, 3), np.uint16)
        image[..., 0] = row
        image[..., 1] = 300
        image[..., 2] = 65535 - row
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rgb16.tif"
            ok, encoded = cv.imencode(".tif", cv.cvtColor(image, cv.COLOR_RGB2BGR))
            self.assertTrue(ok)
            encoded.tofile(str(path))
            out = np.asarray(first(path, 1500))
        self.assertEqual((out.shape, out.dtype), ((4, 64, 3), np.uint8))
        # Pillow reduces 48-bit RGB TIFF samples to 8 bits within one level.
        self.assertLessEqual(np.abs(out[0].astype(int) - scaled(image[0]).astype(int)).max(), 1)

    def test_gray16_png(self):
        row = np.linspace(0, 65535, 64, dtype=np.uint16)
        image = np.repeat(row[None, :], 4, axis=0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gray16.png"
            ok, encoded = cv.imencode(".png", image)
            self.assertTrue(ok)
            encoded.tofile(str(path))
            out = np.asarray(first(path, 1500))
        np.testing.assert_array_equal(out[:, :, 0], np.repeat(scaled(row)[None, :], 4, axis=0))

    def test_english_core(self):
        from en.core import first as english_first

        row = np.linspace(0, 65535, 64, dtype=np.uint16)
        image = np.repeat(row[None, :], 4, axis=0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gray16.tif"
            Image.fromarray(image).save(path)
            out = np.asarray(english_first(path, 1500))
        np.testing.assert_array_equal(out[:, :, 0], np.repeat(scaled(row)[None, :], 4, axis=0))


if __name__ == "__main__":
    unittest.main()
