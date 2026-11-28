"""Tests for gif.py. Run with: python3 -m unittest discover -s tools"""
import os
import random
import tempfile
import unittest

import gif


def lzw_decode(data, min_size):
    """A plain GIF LZW decoder, to check the encoder round-trips."""
    clear, end = 1 << min_size, (1 << min_size) + 1
    pos, out = 0, []

    def read(size):
        nonlocal pos
        value = 0
        for bit in range(size):
            byte = data[(pos + bit) // 8]
            value |= ((byte >> ((pos + bit) % 8)) & 1) << bit
        pos += size
        return value

    size, table, previous = min_size + 1, None, None
    while True:
        code = read(size)
        if code == clear:
            table = [(i,) for i in range(clear)] + [None, None]
            size, previous = min_size + 1, None
            continue
        if code == end:
            return out
        if previous is None:
            entry = table[code]
        else:
            entry = table[code] if code < len(table) else previous + previous[:1]
            table.append(previous + entry[:1])
            if len(table) == (1 << size) and size < 12:
                size += 1
        out.extend(entry)
        previous = entry


class GifTest(unittest.TestCase):
    def test_lzw_round_trips(self):
        rng = random.Random(1)
        cases = {
            "repetitive": [0, 1, 1, 2, 2, 2, 3] * 500,
            "noisy, fills the table": [rng.randrange(256) for _ in range(20000)],
            "single colour": [5] * 3000,
        }
        for name, pixels in cases.items():
            with self.subTest(name):
                bits = max(2, max(pixels).bit_length())
                self.assertEqual(lzw_decode(gif.lzw(pixels, bits), bits), pixels)

    def test_palette_reduces_to_256_colours(self):
        rows = [[(r, g, 0) for r in range(64)] for g in range(64)]  # 4096 colours
        colours, quantise = gif.palette(rows)
        self.assertLessEqual(len(colours), 256)
        self.assertIn(quantise((63, 63, 0)), colours)

    def test_palette_keeps_the_background_exact(self):
        background = (0x2a, 0x25, 0x21)  # would round to another colour
        rows = [[background] * 100] + [[(r, g, 7) for r in range(64)] for g in range(64)]
        colours, quantise = gif.palette(rows)
        self.assertLessEqual(len(colours), 256)
        self.assertEqual(quantise(background), background)

    def test_write_gif(self):
        red, blue = [[(255, 0, 0)] * 4] * 3, [[(0, 0, 255)] * 4] * 3
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.gif")
            gif.write_gif(path, [(red, 10), (blue, 10)])
            with open(path, "rb") as f:
                data = f.read()
        self.assertTrue(data.startswith(b"GIF89a\x04\x00\x03\x00"))  # 4 x 3
        self.assertEqual(data.count(b"\x21\xf9\x04"), 2)  # two frames
        self.assertTrue(data.endswith(b"\x3b"))


if __name__ == "__main__":
    unittest.main()
