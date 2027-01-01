"""Runtime TrueType silhouettes for image matching."""

from pathlib import Path
import json
import os
import struct
import tempfile
import unittest

from test_render import NAMES, run


# Original MIT test face, 512-unit advance, ascent 768 and descent -256.
# Glyphs include an off-centre stroke with a positive side bearing (I),
# a counter (O), a quadratic arch (A) and a reflected composite (J).
# Ŕ inherits R's advance but its accent reaches further left. Its bearing
# is in the trailing array after the last full horizontal metric.
FONT = Path("tests/images/shapes.ttf")


def stencils(masks):
    return f"P5\n{4 * len(masks)} 8\n1\n".encode() + bytes(
        (bits >> (4 * y + x)) & 1
        for y in range(8) for bits in masks for x in range(4)
    )


class OutlineFontTests(unittest.TestCase):
    def test_bearing_hole_composite_and_order(self):
        image = stencils([0xf1111111, 0xf8888888, 0xf999999f, 0x22222222, 0x88888888, 0x6666666f])
        for name in NAMES:
            for glyphs in ("IROTLJ", " AJLLORIIT"):
                p = run(name, "image", "--width", "6", "--ascii", "--font", FONT,
                        "--glyphs", glyphs, data=image)
                self.assertEqual((p.returncode, p.stderr, p.stdout), (0, b"", b"LJOIRT\n"))

    def test_collection_curves_and_scaled_components(self):
        # Table offsets are absolute, including in a one-face collection.
        face = bytearray(FONT.read_bytes())
        header = struct.pack(">4sIII", b"ttcf", 65536, 1, 16)
        for i in range(struct.unpack_from(">H", face, 4)[0]):
            pos = 20 + 16 * i
            offset, = struct.unpack_from(">I", face, pos)
            struct.pack_into(">I", face, pos, offset + len(header))
        image = stencils([0xff660000, 0x3111c444, 0xf1111117, 0x8888b999])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "shapes.ttc"
            path.write_bytes(header + face)
            for font in (FONT, path):
                p = run("./gbolt", "image", "--width", "4", "--font", font,
                        "--glyphs", " .ABILJORTcéŔ", data=image)
                self.assertEqual((p.returncode, p.stderr, p.stdout), (0, b"", "AcéŔ\n".encode()))

    def test_bad_fonts_and_input_aliases(self):
        image = stencils([0xf1111111])
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "face"
            src.write_bytes(FONT.read_bytes())
            alias = src.with_name("alias.ttf")
            os.link(src, alias)
            for name in NAMES:
                args = (name, "image", "--json-errors", "--width", "1", "--font", src)
                p = run(*args, "--glyphs", "L", data=image)
                self.assertEqual((p.returncode, p.stderr, p.stdout), (0, b"", b"L\n"))
                for extra, status, code in (
                    (("--glyphs", "L", "--output", alias, "--overwrite"), 1, "output_error"),
                    (("--glyphs", "L", "--font-entry", "face"), 2, "font_selection"),
                    (("--glyphs", "Q"), 2, "invalid_arguments"),
                    (("--glyphs", " "), 2, "invalid_arguments"),
                ):
                    p = run(*args, *extra, data=image)
                    self.assertEqual((p.returncode, p.stdout), (status, b""))
                    self.assertEqual(json.loads(p.stderr)["code"], code)
                    self.assertEqual(src.read_bytes(), FONT.read_bytes())
            src.write_bytes(FONT.read_bytes()[:64])
            p = run("./gbolt", "image", "--json-errors", "--font", src, "--glyphs", "L")
            self.assertEqual((p.returncode, p.stdout), (2, b""))
            self.assertEqual(json.loads(p.stderr)["code"], "invalid_font")
            with src.open("wb") as f:
                f.truncate((16 << 20) + 1)
            p = run("./gbolt", "image", "--json-errors", "--font", src, "--glyphs", "L")
            self.assertEqual((p.returncode, p.stdout), (2, b""))
            error = json.loads(p.stderr)
            self.assertEqual(error["code"], "invalid_font")
            self.assertIn("TrueType", error["message"])
