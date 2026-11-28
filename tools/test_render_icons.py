"""Tests for render_icons.py. Run with: python3 -m unittest discover -s tools"""
import json
import os
import struct
import tempfile
import unittest
import zlib

import render_icons as ri

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def opaque_pixels(rows):
    return sum(1 for row in rows for alpha in row[3::4] if alpha > 128)


class StylesTest(unittest.TestCase):
    def test_styles_match_manifest(self):
        with open(os.path.join(ROOT, "manifest.json")) as f:
            manifest_ids = [s["id"] for s in json.load(f)["styles"]]
        self.assertEqual(manifest_ids, list(ri.STYLES))

    def test_icons_change_with_level(self):
        for name in ri.STYLES:
            with self.subTest(style=name):
                self.assertNotEqual(ri.render(name, 1.0, "dark"), ri.render(name, 0.0, "dark"))

    def test_burning_shortens_the_cigarette(self):
        full = opaque_pixels(ri.render("cig", 1.0, "dark"))
        half = opaque_pixels(ri.render("cig", 0.5, "dark"))
        self.assertLess(half, full)

    def test_bottle_level_goes_down_by_volume(self):
        bottle = ri.STYLES["spirit"]
        levels = [bottle.level_y(pct / 10) for pct in range(11)]
        self.assertEqual(levels, sorted(levels, reverse=True))  # higher level, smaller y
        self.assertEqual(levels[0], bottle.y_inner_bot)
        # The narrow neck holds little, so the last 5% covers a lot of height.
        self.assertGreater(bottle.level_y(0.95) - bottle.level_y(1.0), 4)


class OutputTest(unittest.TestCase):
    def test_pad_to_aspect_centres_icon(self):
        rows = [bytes([255] * 4 * 2)] * 4  # 2 wide, 4 tall, opaque white
        padded, w, h = ri.pad_to_aspect(rows, 2, 4, 1.0)
        self.assertEqual((w, h), (4, 4))
        self.assertEqual(len(padded), 4)
        self.assertTrue(all(len(row) == 16 for row in padded))
        self.assertEqual(padded[0][:4], bytes(4))      # transparent left column
        self.assertEqual(padded[0][4:8], bytes([255] * 4))

    def test_pad_to_aspect_wide(self):
        rows = [bytes(4 * 60)] * 28
        padded, w, h = ri.pad_to_aspect(rows, 60, 28, 1.25)
        self.assertEqual((w, h), (60, 48))
        self.assertEqual(len(padded), 48)

    def test_write_png_is_valid(self):
        rows = ri.render("pint", 0.5, "light")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "icon.png")
            ri.write_png(path, rows, ri.STYLES["pint"].W, ri.STYLES["pint"].H)
            with open(path, "rb") as f:
                data = f.read()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack(">II", data[16:24])
        self.assertEqual((width, height), (24, 36))
        # IHDR's CRC must match, or some decoders reject the file.
        self.assertEqual(struct.unpack(">I", data[29:33])[0], zlib.crc32(data[12:29]))


if __name__ == "__main__":
    unittest.main()
