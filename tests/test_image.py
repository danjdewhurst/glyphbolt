"""Headless and terminal contracts for still image conversion."""

import fcntl
import json
import os
from pathlib import Path
import pty
import re
import struct
import tempfile
import termios
import unittest
import zipfile
import zlib

from test_render import NAMES, run

RIDGE = Path("examples/ridge.png")
IMAGES = Path("tests/images")
GREY = b"P6\n3 1\n255\n" + b"\0" * 3 + b"\x80" * 3 + b"\xff" * 3
CHECKS = b"P6\n2 2\n255\n" + b"\xff" * 3 + b"\0" * 6 + b"\xff" * 3
WHITE = b"P3\n1 1\n1\n1 1 1\n"


def rgba(width, height, pixels):
    """An independent PNG encoder for small unfiltered RGBA test patterns."""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    row = 4 * width
    assert len(pixels) == row * height
    scan = b"".join(b"\0" + pixels[i:i + row] for i in range(0, len(pixels), row))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(scan)) + chunk(b"IEND", b"")


class ImageCommands:
    def render(self, *args, data=b""):
        output = []
        for name in NAMES:
            p = run(name, "image", *args, data=data, start_new_session=True)
            self.assertEqual((p.returncode, p.stderr), (0, b""), args)
            output.append(p.stdout)
        self.assertEqual(*output)
        return output[0]

    def error(self, code, *args, data=b"", status=2):
        for name in NAMES:
            p = run(name, "image", "--json-errors", *args, data=data, start_new_session=True)
            self.assertEqual((p.returncode, p.stdout), (status, b""), (args, p.stderr))
            err = json.loads(p.stderr)
            self.assertEqual(err["code"], code, args)
            self.assertNotIn("\x1b", err["message"])


class ImageCLI(ImageCommands, unittest.TestCase):
    def test_screen_options_are_explicit_and_safe_in_pipes(self):
        basic = ("--width", "4", "--height", "2", "--stretch")
        plain = self.render(*basic, data=WHITE)
        self.assertEqual(self.render(*basic, "--relative", "off", "--polite", "off", data=WHITE), plain)
        self.assertEqual(self.render(*basic, "--graphics", "probe", "--polite", "on", data=WHITE), plain)
        for args in [("--clear",), ("--relative", "on"), ("--relative", "left"), ("--polite", "yes"),
                     ("--polite", "on", "--links", "--labels"), ("--polite", "on", "--graphics", "kitty"),
                     ("--polite", "on", "--play", "--continuous"), ("--clear", "--format", "plain"),
                     ("--relative", "on", "--format", "gif", "--play")]:
            self.error("invalid_arguments", *args, data=WHITE)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "output"
            for args in [("--clear",), ("--relative", "on")]:
                self.error("invalid_arguments", *args, "--output", path, data=WHITE)
                self.assertFalse(path.exists())

    def test_viewport_positions_the_canvas_without_clipping_or_resampling(self):
        art = ("--width", "2", "--height", "1", "--stretch", "--no-colour")
        for row, vertical in enumerate(("n", "", "s")):
            for col, horizontal in enumerate(("w", "", "e")):
                anchor = vertical + horizontal or "c"
                got = self.render(*art, "--viewport", "7x4", "--canvas-anchor", anchor, data=WHITE)
                self.assertEqual(got, b"\n" * (0, 1, 3)[row] + b" " * (0, 2, 5)[col] + b"@@\n", anchor)
        self.assertEqual(self.render(*art, "--viewport", "1x1", "--canvas-anchor", "se", data=WHITE), b"@@\n")
        self.assertEqual(self.render("--viewport", "7x4", data=WHITE), b"@@@@@@@\n" * 4)
        self.assertEqual(self.render(*art, "--viewport", "4096x16384", data=WHITE), b"@@\n")
        oversized = (*art, "--viewport", "4096x16384", "--canvas-anchor", "se")
        self.error("image_layout", *oversized, data=WHITE)
        # Reject an impossible display before reading or decoding the file.
        p = run("./gbolt", "image", *oversized, "--json-errors", data=b"not an image")
        self.assertEqual((p.returncode, p.stdout), (2, b""))
        self.assertEqual(json.loads(p.stderr)["code"], "image_layout")
        self.assertIn("viewport", json.loads(p.stderr)["message"])
        for flag, value in [("--viewport", "0x3"), ("--viewport", "5"), ("--canvas-anchor", "south")]:
            self.error("invalid_arguments", flag, value, data=WHITE)

    def test_formats_and_help(self):
        self.assertEqual(self.render("--formats").decode().splitlines(),
                         "bmp dds exr farbfeld gif hdr ico jpeg pgm png ppm qoi svg tga tiff webp xwd".split())
        help_text = self.render("--help")
        for flag in (b"--width", b"--height", b"--symbols", b"--colour", b"--ramp", b"--formats"):
            self.assertIn(flag, help_text)
        for shell in ("bash", "zsh"):
            flags = set(re.findall(rb"--[a-z-]+", help_text))
            self.assertLessEqual(flags, set(re.findall(rb"--[a-z-]+", run("./gbolt", "completions", shell).stdout)))

    def test_independent_encoders_and_first_frame_or_page(self):
        # Original MIT fixtures encoded outside the Blood library. The
        # lossy WebP and LZW TIFF each show white first, then black.
        letter = b"######\n#.....\n####..\n#.....\n"
        for name, expected in (
            ("f-progressive.jpg", letter), ("f.bmp", letter), ("f.qoi", letter),
            ("f-bc1.dds", letter), ("f-zip.exr", letter), ("f.ff", letter),
            ("f.hdr", letter), ("f.ico", letter), ("f.xwd", letter),
            ("two.webp", b"######\n" * 6), ("double.tif", b"######\n" * 3),
        ):
            with self.subTest(name=name):
                data = (IMAGES / name).read_bytes()
                self.assertEqual(self.render("--width", "6", "--cell-aspect", "1:1",
                                             "--ramp", ".#", data=data), expected)
                self.error("invalid_image", data=data[:20])

    def test_footerless_tga_requires_a_filename_hint(self):
        # Top-left, uncompressed BGR, one white and one black pixel.
        tga = bytes.fromhex("000002 0000000000 00000000 0200 0100 1820 ffffff 000000")
        self.error("unsupported_image", data=tga)
        with tempfile.TemporaryDirectory() as tmp:
            for suffix in (".tga", ".TGA"):
                path = Path(tmp) / ("pair" + suffix)
                path.write_bytes(tga)
                self.assertEqual(self.render(path, "--width", "2", "--ramp", ".#"), b"#.\n")
                path.write_bytes(tga[:-1])
                self.error("invalid_image", path)
                # 60 is both the image ID length and an XML opening angle bracket.
                path.write_bytes(b"<" + tga[1:18] + b"A" * 60 + tga[18:])
                self.assertEqual(self.render(path, "--width", "2", "--ramp", ".#"), b"#.\n")

    def test_svg_signatures_transparency_and_limits(self):
        icon = (b"\xef\xbb\xbf  <!-- original -->\n<svg viewBox='0 0 4 2'>"
                b"<path d='M1 0H3V2H1Z' fill='white'/></svg>")
        self.assertEqual(self.render("--width", "4", "--ascii", data=icon), b" @@\n")
        source = Path("examples/beacon.svg")
        for width in (40, 80, 160):
            args = ("--width", str(width), "--symbols", "half", "--colour", "rgb")
            result = self.render(source, *args)
            self.assertEqual(len(result.splitlines()), width // 4)
            self.assertEqual(result, self.render(*args, data=source.read_bytes()))
        self.error("invalid_image", data=icon[:-1])
        self.error("invalid_image", data=icon + b"<svg/>")
        for tag in (b"<image href='file:example'/>", b"<script/>", b"<text>Hello</text>",
                    b"<use href='https://example.invalid/path'/>"):
            self.error("unsupported_image", data=b"<svg>" + tag + b"</svg>")
        self.error("image_limit", data=b"<svg width='4096' height='513'/>")
        self.error("image_limit", data=b"<svg/>" + b" " * (2 << 20))

    def test_svg_reuses_small_shapes_and_samples_small_icons(self):
        large = (b"<svg width='1920' height='1080' id='root'><defs>"
                 b"<rect id='star' width='24' height='48' fill='white'/></defs>"
                 + b"<g/>" * 300 + b"<use href='#star'/>" * 20 + b"</svg>")
        out = self.render("--width", "80", "--ascii", data=large)
        self.assertTrue(out.startswith(b"@"))
        # Editor exports often repeat default paint properties on every path.
        shapes = b"<path style='opacity: 1; fill-opacity:0.5;stroke-opacity:1' d='M0 0h2v2z'/>" * 70
        stops = b"<stop style='stop-opacity:1'/>" * 70
        picture = large.replace(b"<g/>" * 300, b"<defs><linearGradient>" + stops +
                                b"</linearGradient></defs>" + shapes + b"<g opacity='100%'/>" * 70)
        self.assertEqual(self.render("--width", "80", "--ascii", data=picture), out)
        self.error("image_limit", data=picture.replace(b"opacity: 1;", b"Opacity: .5;"))
        small = b"<svg viewBox='0 0 12 12'><path d='M0 0L12 12H0Z' fill='white'/></svg>"
        flags = ("--width", "48", "--symbols", "half", "--colour", "rgb")
        explicit = small.replace(b"<svg ", b"<svg width='96' height='96' ")
        self.assertEqual(self.render(*flags, data=small), self.render(*flags, data=explicit))

    def test_jpeg_orientation_before_sizing_and_override(self):
        # APP1 with a little-endian IFD0. Rotate the F 90 degrees clockwise.
        src = (IMAGES / "f-progressive.jpg").read_bytes()
        tag = bytes.fromhex("ffe10022 457869660000 49492a00 08000000 0100 12010300 01000000 06000000 00000000")
        tagged = src[:2] + tag + src[2:]
        opts = ("--cell-aspect", "1:1", "--ramp", ".#")
        expected = b"####\n.#.#\n.#.#\n.#.#\n...#\n...#\n"
        with tempfile.TemporaryDirectory() as tmp:
            camera = Path(tmp) / "photo.jpg"
            camera.write_bytes(tagged)
            self.assertEqual(self.render(camera, "--width", "4", *opts), expected)
            self.assertEqual(self.render("--height", "6", *opts, data=tagged), expected)
            self.assertEqual(self.render(camera, "--no-orient", "--width", "6", *opts),
                             self.render("--width", "6", *opts, data=src))
        self.error("invalid_arguments", "--formats", "--no-orient")

    def test_binary_greyscale_and_unsupported_image_profiles(self):
        data = b"P5\n3 1\n65535\n\x00\x00\x80\x00\xff\xff"
        self.assertEqual(self.render("--width", "3", data=data), b" +@\n")
        self.error("invalid_image", data=data[:-1])
        self.error("image_limit", data=b"P2\n16385 1\n255\n")
        self.error("unsupported_image", data=b"#?RADIANCE\nFORMAT=32-bit_rle_xyze\n\n-Y 1 +X 1\n")
        self.error("unsupported_image", data=bytes.fromhex("762f3101 02020000"))

    def test_dithering_and_noise_seed(self):
        flat = b"P5\n4 4\n255\n" + bytes([128]) * 16
        args = ("--width", "4", "--cell-aspect", "1:1", "--ramp", " #")
        self.assertEqual(self.render(*args, "--dither", "ordered", data=flat),
                         b"# #\n # #\n# #\n # #\n")
        self.assertEqual(self.render(*args, "--dither", "ordered", "--grain", "2", data=flat),
                         b"##\n##\n  ##\n  ##\n")
        self.assertEqual(self.render(*args, "--dither", "diffusion", "--intensity", "0", data=flat),
                         self.render(*args, data=flat))
        self.assertEqual(self.render(*args, "--dither", "diffusion", data=flat).count(b"#"), 8)
        seed = "18446744073709551615"
        noise = self.render(*args, "--seed", seed, "--dither", "noise", data=flat)
        self.assertEqual(noise, self.render(*args, "--dither", "noise", "--seed", seed, data=flat))
        self.assertNotEqual(noise, self.render(*args, "--dither", "noise", data=flat))
        for mode in ("ordered", "diffusion", "noise"):
            forced = ("--colour", "rgb", "--width", "40", "--dither", mode)
            result = self.render(RIDGE, *forced)
            self.assertEqual(result, self.render(*forced, "--symbols", "ascii", data=RIDGE.read_bytes()))
            self.assertIn(b"\x1b[", result)
            self.assertNotRegex(result, rb"[\x80-\xff]")

    def test_automatic_contrast_and_hysteresis(self):
        grey = b"P5\n5 1\n255\n" + bytes([100, 125, 150, 175, 200])
        levels = ("--width", "5", "--ramp", "01234")
        self.assertEqual(self.render(*levels, "--auto-contrast", data=grey), b"01234\n")
        bars = b"P5\n15 13\n255\n" + bytes(
            224 - 14*y if 2 <= x <= 5 else 64 if 10 <= x <= 12 else 0
            for y in range(13) for x in range(15)
        )
        args = ("--width", "15", "--cell-aspect", "1:1", "--outline")
        self.assertEqual(self.render(*args, "32", data=bars), b"  @  @    @ @\n" * 13)
        self.assertEqual(self.render(*args, "32:160", data=bars), b"  @  @\n" * 13)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "outline.ansi"
            opts = ("--outline", "12:32", "--symbols", "braille", "--auto-contrast", "--colour", "256")
            self.assertEqual(self.render(RIDGE, *opts, "--output", path, "--overwrite"), b"")
            self.assertEqual(path.read_bytes(), self.render(*opts, data=RIDGE.read_bytes()))

    def test_invalid_image_effects(self):
        for args in (("--dither", "other"), ("--seed", "1"), ("--grain", "1"),
                     ("--intensity", "100", "--dither", "none"), ("--grain", "0", "--dither", "ordered"),
                     ("--dither", "diffusion", "--grain", "17"), ("--dither", "noise", "--intensity", "101"),
                     ("--dither", "ordered", "--seed", "5"), ("--dither", "noise", "--seed", "18446744073709551616"),
                     ("--dither", "ordered", "--symbols", "half", "--colour", "256"),
                     ("--dither", "noise", "--symbols", "blocks", "--colour", "rgb"),
                     ("--auto-contrast", "--auto-contrast"), ("--formats", "--outline", "1")):
            self.error("invalid_arguments", *args, data=WHITE)
        for threshold in ("0", "256", "4:3", "0:4", "17:256", "bad", "1:2:3", ":1", "2:", ":"):
            self.error("invalid_arguments", "--outline", threshold, data=WHITE)

    def test_scriptable_fixtures_and_output_sizes(self):
        image = RIDGE.read_bytes()
        for width in (40, 80, 160):
            args = ("--width", str(width))
            art = self.render(*args, RIDGE)
            self.assertEqual(art, self.render(*args, "--ascii", "--input", RIDGE))
            self.assertEqual(art, self.render(*args, "-", data=image))
            self.assertEqual(art, self.render(*args, data=image))
            self.assertNotRegex(art, rb"[^\n\x20-\x7e]| \n")
            self.assertEqual(len(art.splitlines()), width // 4)
            self.assertEqual(max(map(len, art.splitlines())), width)
        self.assertEqual(self.render(data=image), Path("benchmarks/image.txt").read_bytes())
        for args, w, h in [(("--height", "5"), 10, 5), (("--width", "18", "--height", "7"), 14, 7),
                           (("--height", "2", "--cell-aspect", "3:2"), 1, 2),
                           (("--width", "18", "--height", "7", "--stretch"), 18, 7)]:
            self.assertEqual(self.render(*args, data=WHITE), (b"@" * w + b"\n") * h)

    def test_ramps_adjustments_braille_and_half_blocks(self):
        for args, expected in [((), " +@"), (("--invert",), "@="), (("--flip-x",), "@+"),
                               (("--contrast", "0"), "+++"), (("--brightness", "-255"), ""),
                               (("--symbols", "blocks"), " ▒█"), (("--ramp", "-+#"), "-+#"),
                               (("--ramp", ".é▓"), ".é▓")]:
            self.assertEqual(self.render("--width", "3", *args, data=GREY), (expected + "\n").encode())
        half = ("--symbols", "half", "--width", "2")
        self.assertEqual(self.render(*half, data=CHECKS), "▀▄\n".encode())
        self.assertEqual(self.render(*half, "--flip-y", data=CHECKS), "▄▀\n".encode())
        dots = ("--symbols", "braille", "--width", "1")
        self.assertEqual(self.render(*dots, data=CHECKS), "⢣\n".encode())
        self.assertEqual(self.render(*dots, "--threshold", "0", data=CHECKS), "⣿\n".encode())
        self.assertEqual(self.render(*dots, "--threshold", "129", data=b"P3\n1 1\n255\n128 128 128"), b"\n")

    def test_alpha_matte_palette_and_hidden_colours(self):
        red = b"\xff\0\0\xff"
        blue = b"\0\0\xff\xff"
        pair = rgba(1, 2, red + blue)
        rgb = ("--width", "1", "--colour", "rgb")
        self.assertEqual(self.render(*rgb, data=pair), "\x1b[38;2;255;0;0;48;2;0;0;255m▀\x1b[0m\n".encode())
        self.assertEqual(self.render("--width", "1", "--colour", "256", data=pair),
                         "\x1b[38;5;196;48;5;21m▀\x1b[0m\n".encode())
        self.assertEqual(self.render(*rgb, "--palette", "greyscale", data=pair),
                         "\x1b[38;2;54;54;54;48;2;19;19;19m▀\x1b[0m\n".encode())
        for hidden in (b"\0\xff\0\0", b"\xff\0\xff\0"):
            sample = rgba(2, 1, red + hidden)
            self.assertEqual(self.render(*rgb, "--matte", "#0000ff", data=sample),
                             "\x1b[38;2;128;0;128m█\x1b[0m\n".encode())
            self.assertEqual(self.render(*rgb, "--alpha-threshold", "129", data=sample), b"\n")
            self.assertEqual(self.render(*rgb, "--alpha-threshold", "0", data=rgba(1, 1, hidden)), b"\n")
        self.assertNotRegex(self.render(*rgb, "--ascii", data=pair), rb"[\x80-\xff]")

    def test_tinted_halves_and_fixed_ink(self):
        pair = b"P5\n1 2\n255\n\xff\x80"
        for name, channels in (("green", "0;255;0;48;2;0;128;0"),
                               ("amber", "255;191;0;48;2;128;96;0"),
                               ("sepia", "255;242;207;48;2;176;132;82")):
            args = ("--width", "1", "--palette", name)
            self.assertEqual(self.render("--colour", "rgb", *args, data=pair),
                             f"\x1b[38;2;{channels}m▀\x1b[0m\n".encode())
            self.assertEqual(self.render(*args, data=pair), self.render("--width", "1", data=pair))
        fixed = ("--width", "1", "--fg", "bright-cyan")
        self.assertEqual(self.render(*fixed, "--colour", "16", data=WHITE), b"\x1b[96m@\x1b[0m\n")
        self.assertEqual(self.render(*fixed, data=WHITE), b"@\n")
        half = ("--symbols", "half", "--threshold", "129")
        self.assertEqual(self.render(*fixed, *half, "--colour", "rgb", data=pair),
                         "\x1b[96m▀\x1b[0m\n".encode())
        holes = rgba(3, 1, b"\xff" * 4 + b"\0" * 4 + b"\xff" * 4)
        self.assertEqual(self.render("--width", "3", "--repeat", "ABC", "--fg", "#123456",
                                     "--colour", "rgb", data=holes),
                         b"\x1b[38;2;18;52;86mA\x1b[0m \x1b[38;2;18;52;86mC\x1b[0m\n")

    def test_median_preserves_glyph_brightness_and_dither(self):
        stripe = b"P5\n3 1\n255\n\x40\x40\xff"
        args = ("--width", "1", "--colour", "rgb", "--ramp", "01234")
        mean = self.render(*args, data=stripe)
        self.assertEqual(mean, b"\x1b[38;2;128;128;128m2\x1b[0m\n")
        self.assertEqual(mean, self.render(*args, "--cell-colour", "average", data=stripe))
        self.assertEqual(self.render(*args, "--cell-colour", "median", data=stripe),
                         b"\x1b[38;2;64;64;64m2\x1b[0m\n")
        # A single bright outlier raises the mean to 128. Contrast stretches
        # the glyph to maximum brightness but only maps the median 64 to 128.
        pair = b"P5\n6 1\n255\n\0\0\0\x40\x40\xff"
        self.assertEqual(self.render("--width", "2", "--colour", "rgb", "--ramp", "01234",
                                     "--auto-contrast", "--cell-colour", "median", data=pair),
                         b"\x1b[38;2;0;0;0m0\x1b[38;2;128;128;128m4\x1b[0m\n")
        for mode in ("braille", "octants", "sextants", "ascii", "match"):
            opts = (RIDGE, "--width", "40", "--colour", "rgb", "--symbols", mode, "--auto-contrast")
            if mode != "match":
                opts += ("--dither", "diffusion")
            mean = self.render(*opts)
            median = self.render(*opts, "--cell-colour", "median")
            sgr = rb"\x1b\[[0-9;]*m"
            self.assertEqual(re.sub(sgr, b"", median), re.sub(sgr, b"", mean), mode)

    def test_ansi_and_perceptual_quantisation(self):
        # Two colours whose nearest neighbours change with the metric.
        pair = b"P6\n1 2\n255\n" + bytes.fromhex("fe9807 123456")
        for mode, default, din in (("16", "93;44", "91;44"),
                                   ("256", "38;5;208;48;5;23", "38;5;208;48;5;24")):
            args = ("--width", "1", "--colour", mode)
            self.assertEqual(self.render(*args, data=pair), self.render(*args, "--quantise", "rgb", data=pair))
            for metric, code in (("rgb", default), ("din99d", din)):
                self.assertEqual(self.render("--quantise", metric, *args, data=pair),
                                 f"\x1b[{code}m▀\x1b[0m\n".encode())

    def test_thread_limits_and_parallel_sampling(self):
        data = b"P6\n769 512\n255\n" + bytes(range(256)) * (769 * 6)
        opts = ("--width", "63", "--height", "21", "--stretch", "--colour", "rgb")
        for flags in (("--symbols", "half", "--cell-colour", "median", "--preprocess", "on"),
                      ("--symbols", "braille", "--dither", "noise", "--seed", "11"),
                      ("--ramp", ".#", "--dither", "diffusion"),
                      ("--symbols", "match", "--flip-x", "--flip-y"),
                      ("--palette", "amber", "--symbols", "octants", "--auto-contrast")):
            expected = self.render(*opts, *flags, data=data)
            self.assertEqual(self.render("--threads", "8", *opts, *flags, data=data), expected)
        for args in (("--threads", "0"), ("--threads", "9"), ("--threads", "auto"),
                     ("--threads", "2", "--threads", "1"), ("--threads", "2", "--graphics", "kitty")):
            self.error("invalid_arguments", *args, "missing.png")
        self.assertEqual(self.render("--threads", "1", "--graphics", "kitty", data=WHITE),
                         self.render("--graphics", "kitty", data=WHITE))

    def test_worker_bands_with_preview_points_and_cached_source_rows(self):
        data = b"P6\n769 512\n255\n" + bytes(range(256)) * (769 * 6)
        # Enough work for two bands. Half blocks enlarge the vertical
        # axis, so the serial renderer caches rows across the boundary.
        for w, h, mode, effort in ((161, 103, "ascii", "balanced"), (257, 129, "braille", "fast"),
                                   (51, 283, "half", "exact")):
            args = ("--width", str(w), "--height", str(h), "--stretch", "--effort", effort,
                    "--symbols", mode, "--cell-colour", "median", "--colour", "rgb", "--flip-y")
            expected = self.render(*args, data=data)
            self.assertEqual(self.render("--threads", "2", *args, data=data), expected)

    def test_effort_and_preprocessing(self):
        stripe = b"P5\n9 1\n255\n" + bytes([0, 40, 0, 40, 255, 40, 0, 200, 0])
        args = ("--width", "1", "--colour", "rgb", "--ramp", "0123456789")
        original = self.render(*args, data=stripe)
        self.assertEqual(original, self.render(*args, "--preprocess", "off", "--effort", "exact", data=stripe))
        self.assertEqual(original, b"\x1b[38;2;64;64;64m2\x1b[0m\n")
        fast = self.render(*args, "--effort", "fast", data=stripe)
        self.assertEqual(fast, b"\x1b[38;2;255;255;255m9\x1b[0m\n")
        for ink, level in (("average", b"80"), ("median", b"40")):
            out = self.render(*args, "--effort", "balanced", "--cell-colour", ink, data=stripe)
            self.assertEqual(out, b"\x1b[38;2;" + b";".join([level] * 3) + b"m3\x1b[0m\n")
        low = b"P5\n3 1\n255\ndnx"
        plain = ("--width", "3", "--no-colour", "--ascii")
        self.assertEqual(self.render(*plain, "--preprocess", "on", data=low), b" +@\n")
        self.assertEqual(self.render(*plain, "--preprocess", "on", "--auto-contrast", data=low), b" +@\n")
        self.assertNotEqual(self.render(*plain, data=low), b" +@\n")
        self.assertEqual(self.render(*args, "--preprocess", "on", data=b"P6\n1 1\n255\n\x96\x64\x32"),
                         b"\x1b[38;2;160;99;36m4\x1b[0m\n")

    def test_balanced_preview_matches_the_same_samples_as_an_exact_image(self):
        # Reduce 128 x 64 to two cells. Build a second image containing only
        # the 4 x 4 centre samples per subcell in the expected order.
        def pixel(x, y):
            return bytes((2 * x, 4 * y, (x + y) % 5 * 60, (x * y) % 251))

        src = rgba(128, 64, b"".join(pixel(x, y) for y in range(64) for x in range(128)))
        for across, down, flags in (
            (1, 1, ("--symbols", "ascii", "--dither", "ordered")),
            (1, 2, ("--symbols", "half")),
            (2, 4, ("--symbols", "braille", "--outline", "12:32")),
            (4, 8, ("--symbols", "match")),
        ):
            w, h = 8 * across, 4 * down
            subset = rgba(w, h, b"".join(pixel((2 * x + 1) * 64 // w, (2 * y + 1) * 32 // h)
                                         for y in range(h) for x in range(w)))
            args = ("--stretch", "--width", "2", "--height", "1", "--preprocess", "on",
                    "--colour", "rgb", "--cell-colour", "median", *flags)
            expected = self.render(*args, data=subset)
            self.assertEqual(self.render(*args, "--effort", "balanced", data=src), expected)

    def test_effort_failures_before_input(self):
        for args in (("--effort", "high"), ("--preprocess", "auto"), ("--effort", "fast", "--effort", "exact"),
                     ("--preprocess", "on", "--graphics", "kitty"), ("--effort", "fast", "--formats")):
            self.error("invalid_arguments", *args, "missing.png")

    def test_invalid_image_colours(self):
        for args in (("--colour", "8"), ("--cell-colour", "mean"), ("--palette", "red"),
                     ("--fg", "pink"), ("--fg", "red", "--palette", "rgb"),
                     ("--cell-colour", "median", "--fg", "red"), ("--formats", "--fg", "blue"),
                     ("--quantise", "din99d"), ("--colour", "rgb", "--quantise", "rgb"),
                     ("--quantise", "din99", "--colour", "16"), ("--no-colour", "--quantise", "rgb")):
            self.error("invalid_arguments", *args, "missing.png")

    def test_protected_plain_and_ansi_saves(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "image with spaces"
            src.write_bytes(RIDGE.read_bytes())
            alias = src.with_name("link")
            os.link(src, alias)
            for opts in ((), ("--colour", "256"), ("--colour", "rgb"),
                         ("--cell-colour", "median", "--quantise", "din99d", "--colour", "16")):
                dest = Path(tmp) / (opts[-1] if opts else "plain")
                expected = self.render(src, *opts)
                self.assertEqual(self.render(*opts, src, "--output", dest, "--overwrite"), b"")
                self.assertEqual(dest.read_bytes(), expected)
                self.error("output_exists", src, "--output", dest, status=1)
                self.error("invalid_image", "--output", dest, "--overwrite", data=b"\x89PNG")
                self.assertEqual(dest.read_bytes(), expected)
            for target in (src, alias):
                self.error("output_error", src, "--output", target, "--overwrite", status=1)
            with src.open("rb") as stream:
                p = run("./gbolt", "image", "--output", alias, "--overwrite", data=None, stdin=stream)
                self.assertEqual((p.returncode, p.stdout), (1, b""))
            self.assertEqual(src.read_bytes(), RIDGE.read_bytes())

    def test_errors_and_limits(self):
        self.error("invalid_arguments")
        self.error("input_error", "missing\x1b[2J", status=1)
        self.error("unsupported_image", data=b"<html></html>")
        self.error("invalid_image", data=RIDGE.read_bytes()[:-1])
        self.error("invalid_input", data=b"x" * (16 * 1024 * 1024 + 1))
        for dims in (b"16385 1", b"4097 4096"):
            self.error("image_limit", data=b"P6\n" + dims + b"\n255\n")
        self.error("image_layout", "--width", "4096", "--height", "257", "--stretch", data=WHITE)
        for ramp in ("a界", "a\x1b[31m", "x", "\u0301x", "a" * 65):
            self.error("image_layout", "--ramp", ramp, data=WHITE)
        for args in (("--formats", RIDGE), ("--input", RIDGE, RIDGE), ("--width", "0"),
                     ("--symbols", "braille", "--ascii"), ("--ramp", " a", "--symbols", "dense"),
                     ("--ramp", ".▓", "--ascii"), ("--alpha-threshold", "256"), ("--matte", "red"),
                     ("--stretch", "--width", "5"), ("--filter", "crop"), ("--threshold", "8"),
                     ("--cell-aspect", "1:0"), ("--brightness", "-256"), ("--contrast", "401")):
            self.error("invalid_arguments", *args, data=WHITE)

    def test_sextants_and_octants_render_exact_subcell_positions(self):
        # Top left, the entire left side, the right side and a full cell.
        for mode, rows, first in [("sextants", 3, "\U0001fb00"), ("octants", 4, "\U0001cea8")]:
            pixels = [int(y == 0 and x == 0 or x in (2, 5, 6, 7))
                      for y in range(rows) for x in range(8)]
            image = f"P5\n8 {rows}\n255\n".encode() + bytes(p * 255 for p in pixels)
            args = ("--width", "4", "--height", "1", "--stretch", "--symbols", mode)
            self.assertEqual(self.render(*args, data=image).decode(), first + "▌▐█\n")
            self.assertEqual(self.render(*args, "--threshold", "0", data=image).decode(), "████\n")
            self.assertEqual(self.render(*args, "--flip-x", data=image).decode()[:3], "█▌▐")
            self.assertIn(b"\x1b[38;2;", self.render(*args, "--colour", "rgb", data=image))
            self.error("invalid_arguments", *args, "--ascii", data=image)

    def test_repeat_keeps_positions_across_rows_transparency_and_threshold(self):
        data = rgba(4, 2, b"".join(bytes([v, v, v, a]) for v, a in
                    [(255, 255), (0, 255), (255, 255), (255, 255), (255, 0)] + [(255, 255)] * 3))
        args = ("--width", "4", "--height", "2", "--stretch")
        self.assertEqual(self.render(*args, "--repeat", "éB*", data=data).decode(), "é *é\n *éB\n")
        self.assertEqual(self.render(*args, "--repeat", "-#", "--threshold", "0", "--ascii",
                                     data=data), b"-#-#\n #-#\n")
        self.assertIn(b"\x1b[", self.render(*args, "--repeat", "A", "--colour", "256", data=data))
        for text in ["👋", "a\nb", "X" * 65, "\x1b[31m", "界"]:
            self.error("image_layout", "--repeat", text, data=data)

    def test_shape_classes_fill_and_ascii_output(self):
        image = b"P5\n10 2\n255\n" + bytes([255, 255, 0, 0, 255, 0, 0, 255, 120, 136,
                                            0, 0, 255, 255, 255, 0, 0, 255, 120, 136])
        args = ("--width", "5", "--height", "1", "--stretch", "--fill", "-.#")
        expected = "▀▄▌▐.\n".encode()
        self.assertEqual(self.render(*args, "--classes", "blocks", data=image), expected)
        self.assertEqual(self.render(*args, "--symbols", "match", "--exclude", "ascii,lines",
                                     data=image), expected)
        opts = (RIDGE, "--symbols", "match", "--ascii", "--fill", " .#")
        actual = self.render(*opts)
        self.assertTrue(actual.isascii())
        self.assertEqual(actual, self.render(*opts, "--classes", "letters,digits,punctuation"))
        self.assertEqual(self.render(*opts, "--exclude", "letters,punctuation"),
                         self.render(*opts, "--classes", "digits"))
        highlight = b"P5\n4 8\n255\n" + bytes([255] + [200] * 31)
        self.assertEqual(self.render("--symbols", "match", "--width", "1", "--fill", " .X",
                                     data=highlight), b"X\n")
        self.error("image_layout", "--fill", "\x1b[31m", data=image)

    def test_matching_packed_fonts_and_source_protection(self):
        # Three equal-density glyphs. Only their silhouettes differ.
        glyphs = {0: ("!!", "!!"), 33: ("##", "!!"), 34: ("!!", "##"), 35: ("#!", "#!")}
        source = "flf2a! 2 2 4 -1 0\n" + "".join(
            f"{a}@\n{b}@@\n" for a, b in (glyphs.get(i, ("", "")) for i in range(102)))
        image = b"P5\n6 2\n1\n" + bytes([1, 1, 0, 0, 1, 0, 0, 0, 1, 1, 1, 0])
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            font = root / "shapes.flf"
            font.write_text(source)
            pack = root / "fonts.zip"
            with zipfile.ZipFile(pack, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.write(font, font.name)
                archive.write("examples/keycaps.tlf", "keycaps.tlf")
            args = ("--width", "3", "--glyphs", "CBBA", "--ascii")
            self.assertEqual(self.render(*args, "--font", font, data=image), b"ABC\n")
            self.assertEqual(self.render(*args, "--symbols", "match", "--font", pack,
                                         "--font-entry", font.name, data=image), b"ABC\n")
            self.error("font_selection", *args, "--font", pack, data=image)
            self.error("font_selection", *args, "--font-entry", "other", "--font", font, data=image)
            self.error("invalid_arguments", "--font", font, "--glyphs", "D", data=image)
            alias = root / "alias"
            os.link(font, alias)
            self.error("output_error", *args, "--font", font, "--output", alias, "--overwrite",
                       data=image, status=1)
            self.assertEqual(alias.read_text(), source)
            for name in NAMES:
                target = root / (Path(name).name + ".txt")
                p = run(name, "image", *args, "--font", font, "--output", target, data=image, start_new_session=True)
                self.assertEqual((p.returncode, p.stderr, p.stdout), (0, b"", b""))
                self.assertEqual(target.read_bytes(), b"ABC\n")

    def test_incompatible_image_symbol_options(self):
        for args in [("--repeat", "X", "--ramp", ".#"), ("--symbols", "octants", "--repeat", "A"),
                     ("--repeat", "é", "--ascii"), ("--symbols", "match", "--threshold", "5"),
                     ("--symbols", "dense", "--fill", " @"), ("--classes", "digits", "--exclude", "ascii"),
                     ("--classes", "lines", "--ascii"), ("--classes", ",digits"), ("--classes", "nope"),
                     ("--classes", "ascii", "--dither", "noise"), ("--symbols", "match", "--outline", "1"),
                     ("--fill", " ▓", "--ascii"), ("--font", "examples/keycaps.tlf"),
                     ("--font-entry", "keycaps.tlf"), ("--glyphs", "AB"), ("--font", "unused",
                      "--glyphs", "AB", "--classes", "digits")]:
            self.error("invalid_arguments", *args, data=WHITE)

    def test_terminal_sizing_colour_and_closed_streams(self):
        for name in NAMES:
            master, slave = pty.openpty()
            try:
                fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 3, 10, 0, 0))
                for term, no_color, expected in [
                    ("xterm-256color", "1", b"@@@@\r\n"),
                    ("dumb", "", b"@@@@\r\n"),
                    ("xterm-256color", "", "\x1b[38;2;255;255;255m████\x1b[0m\r\n".encode()),
                ]:
                    env = dict(os.environ, TERM=term, NO_COLOR=no_color, COLORTERM="truecolor")
                    p = run(name, "image", data=WHITE, stdout=slave, env=env)
                    self.assertEqual((p.returncode, p.stderr), (0, b""))
                    os.set_blocking(master, False)
                    self.assertEqual(os.read(master, 1024), expected * 2)
                for extra, expected in [
                    ((), b"      @@@@\r\n" * 2),
                    (("--width", "2"), b"\r\n        @@\r\n"),
                    (("--viewport", "10x3", "--width", "2"), b"\r\n\r\n        @@\r\n"),
                    (("--ignore-terminal", "--width", "2"), b"@@\r\n"),
                ]:
                    p = run(name, "image", "--canvas-anchor", "se", "--no-colour", *extra,
                            data=WHITE, stdout=slave, env=env)
                    self.assertEqual((p.returncode, p.stderr), (0, b""))
                    self.assertEqual(os.read(master, 1024), expected)
                # Active diffusion or ordered dithering needs a brightness
                # ramp. Explicit half blocks use a monochrome threshold.
                env = dict(os.environ, TERM="xterm-256color", NO_COLOR="", COLORTERM="truecolor")
                for extra, row in [
                    ((), "\x1b[38;2;255;255;255m@@@@\x1b[0m"),
                    (("--symbols", "half"), "████"),
                    (("--symbols", "half", "--fg", "red"), "\x1b[31m████\x1b[0m"),
                    (("--fg", "blue", "--colour", "16"), "\x1b[34m@@@@\x1b[0m"),
                    (("--intensity", "0"), "\x1b[38;2;255;255;255m████\x1b[0m"),
                ]:
                    p = run(name, "image", "--dither", "ordered", *extra, data=WHITE, stdout=slave, env=env)
                    self.assertEqual((p.returncode, p.stderr), (0, b""))
                    self.assertEqual(os.read(master, 1024), (row + "\r\n").encode() * 2)
                p = run(name, "image", data=None, stdin=slave)
                self.assertEqual((p.returncode, p.stdout), (2, b""))
            finally:
                os.close(master)
                os.close(slave)
            reader, writer = os.pipe()
            os.close(reader)
            with os.fdopen(writer, "wb") as pipe:
                p = run(name, "image", RIDGE, "--colour", "rgb", stdout=pipe)
                self.assertEqual((p.returncode, p.stderr), (0, b""))
            p = run(name, "image", "--json-errors", start_new_session=True,
                    data=None, preexec_fn=lambda: os.close(0))
            self.assertIn(p.returncode, (1, 2))
            self.assertEqual(p.stdout, b"")
            self.assertIn(json.loads(p.stderr)["code"], ("invalid_arguments", "input_error"))
