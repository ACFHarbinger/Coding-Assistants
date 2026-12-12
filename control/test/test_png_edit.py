"""PNG crop and rotate."""

from __future__ import annotations

import unittest

from src.artlab.png_edit import crop, decode_png, encode_png, rotate


def _rgb(rows: list[list[tuple[int, int, int]]]) -> tuple[int, int, int, list[bytearray]]:
    encoded_rows = [bytearray(channel for pixel in row for channel in pixel) for row in rows]
    return len(rows[0]), len(rows), 3, encoded_rows


class PngEditTests(unittest.TestCase):
    def test_roundtrip_and_reject_non_png(self) -> None:
        width, height, bpp, rows = _rgb([[(1, 2, 3), (4, 5, 6)], [(7, 8, 9), (10, 11, 12)]])
        data = encode_png(width, height, bpp, rows)
        self.assertEqual(decode_png(data), (width, height, bpp, rows))
        with self.assertRaises(ValueError):
            decode_png(b"not a png")

    def test_crop_and_rotations(self) -> None:
        width, height, bpp, rows = _rgb([[(1, 0, 0), (0, 1, 0)], [(0, 0, 1), (2, 2, 2)]])
        cropped_w, cropped_h, cropped = crop(width, height, bpp, rows, 1, 0, 1, 2)
        self.assertEqual((cropped_w, cropped_h), (1, 2))
        self.assertEqual(cropped[0], bytearray((0, 1, 0)))
        self.assertEqual(cropped[1], bytearray((2, 2, 2)))

        turn_w, turn_h, turned = rotate(width, height, bpp, rows, 180)
        self.assertEqual((turn_w, turn_h), (2, 2))
        self.assertEqual(turned[0], bytearray((2, 2, 2, 0, 0, 1)))
        self.assertEqual(turned[1], bytearray((0, 1, 0, 1, 0, 0)))

        turn_w, turn_h, turned = rotate(width, height, bpp, rows, 90)
        self.assertEqual((turn_w, turn_h), (2, 2))
        self.assertEqual(turned[0], bytearray((0, 0, 1, 1, 0, 0)))
        self.assertEqual(turned[1], bytearray((2, 2, 2, 0, 1, 0)))

        turn_w, turn_h, turned = rotate(width, height, bpp, rows, 270)
        self.assertEqual(turned[0], bytearray((0, 1, 0, 2, 2, 2)))
        self.assertEqual(turned[1], bytearray((1, 0, 0, 0, 0, 1)))
        self.assertEqual((turn_w, turn_h), (2, 2))

        with self.assertRaises(ValueError):
            rotate(width, height, bpp, rows, 45)
        with self.assertRaises(ValueError):
            crop(width, height, bpp, rows, 0, 0, 3, 1)


if __name__ == "__main__":
    unittest.main()
