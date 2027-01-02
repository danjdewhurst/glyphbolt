"""Animation files through both CLIs. Read timing independently of the Blood reader."""

import json
import os
from pathlib import Path
import pty
import struct
import subprocess
import tempfile
import unittest

from test_image_playback import apng, gif
from test_render import NAMES, run


def gif_info(data):
    """Skip complete image sub-blocks, never search inside compressed pixels."""
    assert data.startswith(b"GIF89a") and data[-1:] == b";"
    width, height, flags = struct.unpack_from("<HHB", data, 6)
    pos = 13 + (6 << (flags & 7))
    plays = 1
    delays = []
    while pos < len(data) - 1:
        if data[pos:pos + 2] == b"!\xff":
            assert data[pos + 3:pos + 14] == b"NETSCAPE2.0"
            repeat, = struct.unpack_from("<H", data, pos + 16)
            plays = repeat + 1 if repeat else 0
            pos += 19
            continue
        assert data[pos:pos + 3] == b"!\xf9\x04"
        delays.append(struct.unpack_from("<H", data, pos + 4)[0] * 10)
        pos += 8
        assert data[pos] == 0x2c
        flags = data[pos + 9]
        pos += 11 + ((6 << (flags & 7)) if flags & 128 else 0)
        while data[pos]:
            pos += 1 + data[pos]
        pos += 1
    assert pos == len(data) - 1
    return width, height, plays, delays


def webp_info(data):
    assert data[:4] == b"RIFF" and data[8:16] == b"WEBPVP8X"
    assert int.from_bytes(data[4:8], "little") + 8 == len(data)
    width = 1 + int.from_bytes(data[24:27], "little")
    height = 1 + int.from_bytes(data[27:30], "little")
    assert data[30:34] == b"ANIM"
    plays = int.from_bytes(data[42:44], "little")
    pos = 44
    delays = []
    while pos < len(data):
        assert data[pos:pos + 4] == b"ANMF"
        size, = struct.unpack_from("<I", data, pos + 4)
        delays.append(int.from_bytes(data[pos + 20:pos + 23], "little"))
        pos += 8 + size + (size & 1)
    assert pos == len(data)
    return width, height, plays, delays


FORMATS = {"gif": gif_info, "webp": webp_info}


class MovieTests(unittest.TestCase):
    def movie(self, fmt, *args, data=b""):
        results = [run(exe, *args, "--format", fmt, data=data) for exe in NAMES]
        for p in results:
            self.assertEqual((p.returncode, p.stderr), (0, b""), args)
        self.assertEqual(results[0].stdout, results[1].stdout)
        return results[0].stdout

    def error(self, code, *args, data=b"", status=2):
        for exe in NAMES:
            p = run(exe, *args, "--json-errors", data=data)
            self.assertEqual((p.returncode, len(p.stdout)), (status, 0), (args, p.stderr))
            self.assertEqual(json.loads(p.stderr)["code"], code, args)
            self.assertNotIn(b"\x1b", p.stderr)

    def test_export_effect_sequences_with_independent_play_metadata(self):
        for fmt, info in FORMATS.items():
            args = ("animate", "BOLT", "--effect", "slide,rain", "--frames", "3", "--seed", "5",
                    "--width", "10", "--height", "4", "--loops", "4", "--fps", "24", "--plays", "3")
            data = self.movie(fmt, *args)
            w, h, plays, delays = info(data)
            self.assertEqual((w, h, plays, len(delays), sum(delays)), (80, 64, 3, 24, 1000))
            self.assertEqual(delays[:4], [40, 40, 50, 40] if fmt == "gif" else [42, 41, 42, 42])
            # Feed the animation through the existing playback reader.
            read = run("./gbolt", "image", "--play", "--width", "10", "--height", "4", "--stretch", data=data)
            self.assertEqual((read.returncode, read.stderr, read.stdout.count(b"\n")), (0, b"", 3 * 24 * 4))

    def test_drawing_growth_clear_partial_repeat_and_inspection(self):
        script = b"text 1 1 e B\nrefresh 15\ntext -2 -1 e A\nrefresh 15\nclear\nrefresh 40\n"
        for fmt, info in FORMATS.items():
            args = ("draw", "--play", "--loops", "2", "--frames", "5", "--plays", "0", "--format", fmt)
            p = run("./gbolt", *args, data=b"bounds\n" + script)
            self.assertEqual(p.returncode, 0)
            self.assertEqual(len(p.stderr.splitlines()), 1)
            self.assertIsInstance(json.loads(p.stderr), dict)
            delays = [20, 10, 40, 20, 10] if fmt == "gif" else [15, 15, 40, 15, 15]
            self.assertEqual(info(p.stdout), (32, 48, 0, delays))
            images = []
            for i in range(5):
                decoded = run("./glyphbolt", "image", "--snapshot", str(i), "--width", "32", "--height", "48",
                              "--stretch", "--ascii", "--no-colour", "--ramp", ".#", data=p.stdout)
                self.assertEqual((decoded.returncode, decoded.stderr), (0, b""))
                images.append(decoded.stdout)
            self.assertEqual(images[:2], images[3:])
            self.assertIn(b"#", images[0])
            self.assertNotIn(b"#", images[2])
            self.assertGreater(images[1].count(b"#"), images[0].count(b"#"))
            steps = self.movie(fmt, "draw", "--step-ms", "50", data=script)
            self.assertEqual(info(steps), (32, 48, 1, [50] * 3))

    def test_seeded_simulations_and_still_raster_settings(self):
        for fmt, info in FORMATS.items():
            for mode in ("drip", "fire"):
                args = ("simulate", mode, "--width", "20", "--height", "8", "--seed", "7", "--frames", "4",
                        "--fps", "25", "--raster-bg", "transparent")
                result = self.movie(fmt, *args)
                self.assertEqual(info(result), (160, 128, 1, [40] * 4))
                self.assertNotEqual(result, self.movie(fmt, *args, "--no-colour"))
            dot = ("animate", "I", "--width", "1", "--frames", "1", "--fps", "10")
            file = self.movie(fmt, *dot, "--raster-font", "tests/images/shapes.ttf")
            self.assertNotEqual(file, self.movie(fmt, *dot))
            self.assertEqual(info(file), (8, 16, 1, [100]))
            limit = 65536 if fmt == "gif" else 65535
            maximum = self.movie(fmt, *dot, "--plays", str(limit))
            self.assertEqual(info(maximum), (8, 16, limit, [100]))

    def test_viewport_offsets_in_frame_and_slide_exports(self):
        for fmt, info in FORMATS.items():
            for anchor, size in [("nw", (24, 16)), ("c", (40, 32)), ("se", (64, 64))]:
                args = ("--width", "3", "--height", "1", "--stretch",
                        "--viewport", "8x4", "--canvas-anchor", anchor)
                frames = self.movie(fmt, "image", "--play", *args, data=gif(0))
                self.assertEqual(info(frames), (*size, 1, [40, 40]))
                slides = self.movie(fmt, "image", "examples/ridge.png", "examples/beacon.svg",
                                    "--slideshow-ms", "170", *args)
                self.assertEqual(info(slides), (*size, 1, [170, 170]))

    def test_playback_uses_source_delays_and_selected_passes(self):
        for fmt, info in FORMATS.items():
            cmd = ("image", "--play", "--width", "3", "--height", "1", "--stretch")
            original = self.movie(fmt, *cmd, "--frames", "3", data=gif(1))
            self.assertEqual(info(original), (24, 16, 1, [40, 40, 40]))
            scaled = self.movie(fmt, *cmd, "--speed", "250", data=apng())
            self.assertEqual(info(scaled), (24, 16, 1, [20] * 4))
            fixed = self.movie(fmt, *cmd, "--fps", "50", data=gif(0))
            self.assertEqual(info(fixed), (24, 16, 1, [20, 20]))
            slides = self.movie(fmt, "image", "examples/ridge.png", "examples/beacon.svg", "--slideshow-ms", "170",
                                "--width", "40", "--height", "7", "--frame", "--labels", "--centre-x", "--centre-y")
            self.assertEqual(info(slides), (320, 112, 1, [170] * 2))

    def test_repeated_drawing_budget_and_play_metadata(self):
        # A full pass fits. Repainting these fills 1,800 times would exceed
        # the drawing work budget despite a small output canvas.
        script = b"grow 0 0 16 32\n" + (b"fill 0 0 A\nfill 0 0 B\n" * 5) + b"refresh\n"
        for fmt, info in FORMATS.items():
            result = run("./gbolt", "draw", "--play", "--loops", "1800", "--format", fmt,
                         "--json-errors", data=script)
            self.assertEqual((result.returncode, result.stdout), (2, b""))
            problem = json.loads(result.stderr)
            self.assertEqual((problem["code"], problem["line"]), ("invalid_drawing", 12))
            self.assertIn("--plays", problem["message"])
            data = self.movie(fmt, "draw", "--play", "--plays", "1800", data=script)
            self.assertEqual(info(data), (128, 512, 1800, [100]))
        long_script = b"#" + b"x" * 1_040_000 + b"\ntext 0 0 e A\n"
        self.error("invalid_drawing", "draw", "--play", "--loops", "65", "--format", "gif", data=long_script)

    def test_reject_conflicts_before_reading_and_deny_binary_terminal(self):
        master, slave = pty.openpty()
        try:
            os.set_blocking(master, False)
            for fmt in FORMATS:
                for exe in NAMES:
                    for args, target in [(("animate",), slave), (("animate", "--hold-ms", "1"), subprocess.PIPE),
                                         (("image",), subprocess.PIPE), (("draw", "--repl"), subprocess.PIPE)]:
                        with subprocess.Popen([exe, *args, "--format", fmt, "--json-errors"],
                                              stdin=subprocess.PIPE, stdout=target, stderr=subprocess.PIPE) as p:
                            try:
                                self.assertEqual(p.wait(timeout=3), 2)
                                self.assertEqual(json.loads(p.stderr.read())["code"], "invalid_arguments")
                                if p.stdout:
                                    self.assertEqual(p.stdout.read(), b"")
                            finally:
                                if p.poll() is None:
                                    p.kill()
                    with self.assertRaises(BlockingIOError):
                        os.read(master, 1)
        finally:
            os.close(master)
            os.close(slave)

    def test_bad_modes_delays_and_limits(self):
        for args in (("text", "test"), ("diagram", "flowchart LR"), ("draw", "clear"),
                     ("animate", "test", "--frames", "2047"), ("animate", "test", "--snapshot", "0"),
                     ("simulate", "fire", "--interactive"), ("simulate", "drip", "--no-newline"),
                     ("image", "--play", "--continuous"), ("draw", "--play", "--alternate-screen"),
                     ("draw", "--step-ms", "9"), ("image", "--slideshow-ms", "9"),
                     ("animate", "test", "--fps", "101"), ("animate", "test", "--plays", "65537")):
            self.error("invalid_arguments", *args, "--format", "gif")
        self.error("invalid_arguments", "animate", "A", "--plays", "2")
        self.error("invalid_arguments", "simulate", "fire", "--format", "webp", "--plays", "65536")
        self.error("animation_error", "image", "--play", "--speed", "1000", "--format", "gif", data=gif())
        self.error("export_limit", "animate", "A", "--width", "2049", "--format", "gif")
        self.error("export_limit", "animate", "A", "--width", "128", "--height", "256",
                   "--format", "webp", "--frames", "129")
        self.error("invalid_image", "image", "--play", "--format", "gif", data=apng(corrupt=True))
        self.error("invalid_drawing", "draw", "--play", "--format", "webp", "--frames", "1",
                   data=b"clear\nrefresh\nunknown\n")

    def test_protect_all_inputs_and_preserve_destination_on_late_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b, listing, dest = [Path(tmp) / x for x in ("one", "two", "paths", "movie")]
            a.write_bytes(b"P3\n1 1\n1\n1 1 1\n")
            b.write_bytes(b"P3\n1 1\n1\n0 0 0\n")
            listing.write_text(f"{a}\n{b}\n")
            cmd = ("image", "--files-from", listing, "--slideshow-ms", "40", "--width", "8", "--format", "gif")
            original = [p.read_bytes() for p in (a, b, listing)]
            for p in (a, b, listing):
                self.error("output_error", *cmd, "--output", p, "--overwrite", status=1)
            self.assertEqual([p.read_bytes() for p in (a, b, listing)], original)
            saved = run("./gbolt", *cmd, "--output", dest)
            self.assertEqual((saved.returncode, saved.stdout, saved.stderr), (0, b"", b""))
            movie = dest.read_bytes()
            self.assertEqual(movie, run("./glyphbolt", *cmd).stdout)
            self.error("output_exists", *cmd, "--output", dest, status=1)
            for output in ([], ["--output", dest, "--overwrite"]):
                self.error("animation_error", "draw", "--play", "--format", "gif", *output,
                           data=b"text 0 0 e A\nrefresh 50\nclear\nrefresh 1\n")
                self.error("invalid_image", "image", "--format", "webp", "--play", *output, data=apng(corrupt=True))
            self.assertEqual(dest.read_bytes(), movie)
