"""Still files from both CLI names. All writes stay in temporary directories."""

from html.parser import HTMLParser
import json
import os
from pathlib import Path
import pty
import struct
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

from test_render import NAMES, run


FORMATS = "ansi bbcode html irc plain png ps svg tga troff".split()
MOVIE_FORMATS = sorted(FORMATS + ["gif", "webp"])
RIDGE = Path("examples/ridge.png")
FONT = Path("tests/images/shapes.ttf")


class Artwork(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.text = ""
        self.pre = False

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        self.pre |= tag == "pre"

    def handle_endtag(self, tag):
        if tag == "pre":
            self.pre = False

    def handle_data(self, data):
        if self.pre:
            self.text += data


class ExportTests(unittest.TestCase):
    def both(self, *args, data=b""):
        outputs = []
        for name in NAMES:
            result = run(name, *args, data=data)
            self.assertEqual((result.returncode, result.stderr), (0, b""), args)
            outputs.append(result.stdout)
        self.assertEqual(*outputs)
        return outputs[0]

    def error(self, status, code, *args, data=b""):
        for name in NAMES:
            p = run(name, *args, "--json-errors", data=data)
            self.assertEqual((p.returncode, p.stdout), (status, b""), args)
            self.assertEqual(json.loads(p.stderr)["code"], code)
            self.assertNotIn(b"\x1b", p.stderr)

    def test_discovery_and_completions(self):
        self.assertEqual(self.both("--export-formats").decode().splitlines(), MOVIE_FORMATS)
        self.assertNotIn(b"html", self.both("image", "--formats"))
        self.assertIn(b"--export-formats", self.both("--help"))
        for command in ("banner", "text", "draw", "image", "diagram", "animate", "simulate", "--export-formats"):
            help_text = self.both(command, "--help").decode()
            self.assertIn("--format NAME", help_text)
            self.assertIn("--raster-font FILE", help_text)
            self.assertIn("--raster-bg VALUE", help_text)
            movies = command in ("animate", "simulate", "draw", "image", "--export-formats")
            for fmt in MOVIE_FORMATS if movies else FORMATS:
                self.assertIn(fmt, help_text)
        for shell in ("bash", "zsh"):
            completion = self.both("completions", shell).decode()
            self.assertIn("--export-formats", completion)
            self.assertIn("--raster-font", completion)
            self.assertIn("--raster-bg", completion)
            self.assertIn(" ".join(FORMATS), completion)
        script = """
            eval "$(./gbolt completions bash)"
            for cmd in banner text draw image diagram animate simulate; do
                COMP_WORDS=(glyphbolt "$cmd" --format "")
                COMP_CWORD=3
                _glyphbolt
                echo "${COMPREPLY[*]}"
            done
        """
        result = subprocess.run(["bash", "--noprofile", "--norc", "-c", script],
                                capture_output=True, check=True, text=True, timeout=5)
        still, movie = " ".join(FORMATS), " ".join(MOVIE_FORMATS)
        self.assertEqual(result.stdout.splitlines(), [still, still, movie, movie, still, movie, movie])

    def test_explicit_terminal_formats_preserve_existing_bytes(self):
        for args in (("image", RIDGE, "--width", "40"),
                     ("banner", "Hello", "--filter", "rainbow"),
                     ("text", "x", "--bg", "blue"),
                     ("draw", "--input", "examples/bolt.draw"),
                     ("diagram", "graph LR; A-->B"),
                     ("image", RIDGE, "examples/beacon.svg", "--grid", "2", "--frame", "--labels",
                      "--centre-x", "--centre-y", "--margin", "1:2", "--width", "60", "--height", "22"),
                     ("image", "examples/flight.png", "--width", "16", "--snapshot", "4"),
                     ("animate", "A界é", "--width", "9", "--height", "6", "--text-anchor", "s",
                      "--effect", "rain,pour", "--frames", "20", "--snapshot", "34", "--seed", "8")):
            self.assertEqual(self.both(*args, "--format", "plain"), self.both(*args, "--no-colour"))
            self.assertEqual(self.both(*args, "--format", "ansi"), self.both(*args, "--colour", "rgb"))
            self.assertEqual(self.both(*args, "--format", "ansi", "--colour", "16"),
                             self.both(*args, "--colour", "16"))

    def test_sheets_diagrams_and_animation_snapshots(self):
        sheet = ("image", RIDGE, "examples/beacon.svg", RIDGE, "--width", "41", "--height", "23",
                 "--frame", "--labels", "--centre-x", "--centre-y", "--grid", "2", "--margin", "1")
        svg = ET.fromstring(self.both(*sheet, "--format", "svg"))
        self.assertEqual(svg.attrib["viewBox"], "0 0 328 368")
        self.assertIn("beacon.svg", "".join(svg.itertext()))
        self.assertIn("ridge.png", "".join(svg.itertext()))
        offset = (*sheet, "--viewport", "56x30", "--canvas-anchor", "c")
        moved = ET.fromstring(self.both(*offset, "--format", "svg"))
        self.assertEqual(moved.attrib["viewBox"], "0 0 384 416")
        labels = svg.findall(".//{*}text")
        shifted = moved.findall(".//{*}text")
        self.assertEqual([el.text for el in shifted], [el.text for el in labels])
        for before, after in zip(labels, shifted):
            self.assertEqual(int(after.attrib["x"]), int(before.attrib["x"]) + 7 * 8)
            self.assertEqual(int(after.attrib["y"]), int(before.attrib["y"]) + 3 * 16)
        self.assertEqual(self.both(*offset, "--format", "plain"), self.both(*offset, "--no-colour"))
        for diagram in ("publish", "catalogue", "build"):
            args = ("diagram", "--input", f"examples/{diagram}.mmd", "--width", "80", "--format", "svg")
            ET.fromstring(self.both(*args))
        for args in (("animate", "LAND", "--width", "16", "--height", "6", "--effect", "rain",
                      "--seed", "7", "--frames", "30", "--text-anchor", "s"),
                     ("image", "examples/flight.png", "--width", "16")):
            first, last = (self.both(*args, "--snapshot", str(i), "--format", "png") for i in (0, 7))
            self.assertEqual(first[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(first[16:24], last[16:24])
            self.assertEqual(struct.unpack(">I", first[16:20])[0], 128)
            self.assertNotEqual(first, last)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "copy.png")
            shutil.copyfile(RIDGE, src)
            listing = Path(tmp, "input.list")
            listing.write_text(f"{RIDGE}\n{src}\n")
            for path in (src, listing):
                previous = path.read_bytes()
                self.error(1, "output_error", "image", "--files-from", listing, "--format", "html",
                           "--output", path, "--overwrite")
                self.assertEqual(path.read_bytes(), previous)

    def test_rejects_incompatible_playback_and_sheet_options(self):
        for args in (("image", "--play"), ("image", "--slideshow-ms", "100"),
                     ("image", "--links", "--labels"), ("animate", "Hello"),
                     ("animate", "--snapshot", "0", "--no-newline"),
                     ("image", "--snapshot", "0", "--no-newline")):
            self.error(2, "invalid_arguments", *args, "--format", "svg")

    def test_deterministic_files_pipes_and_existing_destinations(self):
        with tempfile.TemporaryDirectory() as tmp:
            for fmt in FORMATS:
                args = ("banner", "Bolt", "--format", fmt, "--filter", "crop", "--filter", "rainbow")
                expected = self.both(*args)
                self.assertTrue(expected)
                for name in NAMES:
                    dest = Path(tmp, "output")
                    p = run(name, *args, "--output", dest)
                    self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b"", b""))
                    self.assertEqual(dest.read_bytes(), expected)
                    p = run(name, "text", "other", "--format", fmt, "--output", dest, "--json-errors")
                    self.assertEqual((p.returncode, p.stdout), (1, b""))
                    self.assertEqual(json.loads(p.stderr)["code"], "output_exists")
                    self.assertEqual(dest.read_bytes(), expected)
                    p = run(name, "text", "other", "--format", fmt, "--output", dest, "--overwrite")
                    self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b"", b""))
                    self.assertEqual(dest.read_bytes(), run(name, "text", "other", "--format", fmt).stdout)
                    dest.unlink()
                self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_html_svg_entities_and_anchored_unicode(self):
        raw = """</pre><script>boom()</script><a href="x">&' 界é🧑‍💻"""
        args = ("text", "--width", "60", "--height", "3", "--text-anchor", "sw",
                "--fg", "#02fa11", "--bg", "blue", "--preserve-colour")
        data = (raw + "\x1b]8;;control-payload\x07\x1b[2J").encode()
        html = self.both(*args, "--format", "html", data=data)
        self.assertTrue(html.startswith(b"<!doctype html>") and html.endswith(b"</html>\n"))
        doc = Artwork()
        doc.feed(html.decode())
        self.assertEqual(doc.text, "\n\n" + raw + "\n")
        self.assertFalse({"a", "script", "link", "img"}.intersection(tag for tag, _ in doc.tags))
        self.assertIn(b"color:#02fa11;background-color:#000080", html)
        self.assertNotIn(b"control-payload", html)
        svg = self.both(*args, "--format", "svg", data=data)
        root = ET.fromstring(svg)
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
        self.assertEqual(root.attrib["viewBox"], "0 0 480 48")
        text = root.findall("{*}text")
        self.assertEqual("".join(t.text for t in text), raw)
        self.assertEqual([t.get("textLength") for t in text[-3:]], ["16", "8", "16"])
        self.assertEqual(text[0].get("y"), "44")
        self.assertTrue(all(t.get("fill") == "#02fa11" for t in text))
        self.assertTrue(all(key not in el.attrib for key in ["href", "onload", "src"] for el in root.iter()))
        self.assertNotIn(b"<script>", svg)
        self.assertIn(b"white-space:pre", svg)

    def test_svg_crop_paint_and_sampled_halves(self):
        args = ("text", "--format", "svg", "--width", "30", "--height", "20", "--filter", "crop")
        xml = self.both(*args, "--preserve-colour", data=b"   A\x1b[44m  \x1b[0m  ")
        self.assertEqual(ET.fromstring(xml).get("viewBox"), "0 0 24 16")
        self.assertIn(b'x="8" y="0" width="16" height="16" fill="#000080"', xml)
        self.assertIn(b'viewBox="0 0 312 80"', self.both("banner", "Glyphbolt", "--format", "svg"))
        painted = self.both("draw", "--format", "svg", data=b'bg bright-blue\ntext 0 0 e "  "')
        self.assertIn(b'width="16" height="16" fill="#0000ff"', painted)
        src = b"P6\n1 2\n255\n\xff\0\0\0\0\xff"
        svg = self.both("image", "-", "--format", "svg", "--width", "1", data=src)
        self.assertIn(b'viewBox="0 0 8 16"', svg)
        self.assertIn(b'fill="#0000ff"', svg)
        self.assertIn(b'fill="#ff0000" d="M0 0h8v8h-8Z"', svg)
        self.assertEqual(self.both("image", RIDGE, "--width", "40", "--format", "svg"),
                         self.both("image", "--width", "40", "--format", "svg", data=RIDGE.read_bytes()))

    def test_colour_codes_and_untrusted_text(self):
        irc = self.both("text", "--format", "irc", "--fg", "bright-red", data=b"\x03,123\x0f")
        self.assertEqual(irc, b"\x0304,99,123\x0f\n")
        self.assertEqual(self.both("text", "--no-colour", "--format", "irc", "Hi"), b"Hi\n")
        raw = "[/color][url=x]&<script>[/font]"
        bb = self.both("text", "--format", "bbcode", raw, "--fg", "red")
        self.assertNotIn(b"[url", bb)
        self.assertIn(b"&#91;url=x&#93;&amp;&lt;script&gt;", bb)
        self.assertEqual(bb.count(b"[/font]"), 1)
        ps = self.both("text", "--format", "ps", r") showpage (\ %%EOF")
        self.assertEqual(ps.count(b"showpage"), 1)
        self.assertEqual(ps.count(b"%%EOF"), 1)
        self.assertIn(b"<" + b") showpage (\x5c %%EOF".hex().encode() + b"> show", ps)
        raw = b".so text\n'br\n\\fB\\!example\\\n.sy inert"
        roff = self.both("text", "--format", "troff", data=raw)
        self.assertIn(b"\\&.so text\n\\&\\N'39'br\n\\&\\efB\\e!example\\e\n\\&.sy inert\n", roff)
        if shutil.which("groff"):
            result = subprocess.run(["groff", "-S", "-Tutf8"], input=roff, capture_output=True,
                                    check=True, timeout=4)
            self.assertEqual(result.stderr, b"")
            self.assertEqual(result.stdout.rstrip(), raw)

    def test_bad_arguments_empty_result_and_export_bounds(self):
        for args in (("--export-formats", "text"), ("image", "--formats", "--format", "svg"),
                     ("text", "--format", "unknown"), ("text", "--format", "svg", "--format", "html"),
                     ("banner", "--format", "ansi", "--no-colour"),
                     ("image", "--format", "plain", "--colour", "rgb"),
                     ("draw", "--repl", "--format", "html"), ("fonts", "list", "--format", "html"),
                     ("text", "--format", "html")):
            self.error(2, "invalid_arguments", *args)
        self.error(2, "export_empty", "text", "  ", "--format", "svg", "--filter", "crop")
        for fmt in ("html", "svg", "ps", "png", "tga"):
            self.error(2, "export_limit", "text", "x", "--width", "2049", "--format", fmt)
            self.error(2, "export_limit", "text", "x", "--width", "1024", "--height", "129", "--format", fmt)
        self.error(2, "export_limit", "text", "x", "--viewport", "80x16384",
                   "--canvas-anchor", "s", "--format", "irc")

    def test_encoded_size_limit_leaves_existing_file_intact(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp, "existing")
            dest.write_bytes(b"keep")
            self.error(2, "export_limit", "text", "--width", "1024", "--wrap", "char", "--format", "svg",
                       "--overwrite", "--output", dest, data=("▓" * 131072).encode())
            self.assertEqual(dest.read_bytes(), b"keep")

    def test_raster_font_centres_narrow_ink_and_samples_each_wide_pixel(self):
        # Map a heart to the dot in our test face. A variation selector
        # changes only the cell width. Both forms need their own mask.
        # Give the dot a half advance with the ink still centred. It covers
        # two pixels, straddling the centre of either an 8- or 16-pixel cell.
        face = bytearray(FONT.read_bytes())
        last = face.index(struct.pack(">III", 0x154, 0x154, 13))
        struct.pack_into(">III", face, last, 0x2764, 0x2764, 2)
        hmtx, = struct.unpack_from(">I", face, face.index(b"hmtx") + 8)
        struct.pack_into(">Hh", face, hmtx + 2 * 4, 256, 64)
        # Double the advance of L so its left rail must fit in one pixel.
        struct.pack_into(">H", face, hmtx + 6 * 4, 1024)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dots.ttf"
            path.write_bytes(face)
            for fmt in ("png", "tga"):
                dots = self.both("text", "❤❤\ufe0f❤", "--format", fmt, "--raster-font", path)
                pixels = self.both("image", "--width", "32", "--height", "16", "--stretch",
                                   "--ascii", "--ramp", ".#", "--no-colour", data=dots)
                row = b"...##..." + b".......##......." + b"...##..."
                self.assertEqual(pixels.splitlines(), [b"." * 32] * 14 + [row] * 2)
                mixed = self.both("text", "❤\ufe0fL", "--format", fmt, "--raster-font", path)
                pixels = self.both("image", "--width", "24", "--height", "16", "--stretch",
                                   "--ascii", "--ramp", ".#", "--no-colour", data=mixed)
                self.assertEqual(pixels.splitlines(), [b"................#......."] * 14 +
                                 [b".......##.......####...."] * 2)

    def test_font_takes_priority_over_fallback_dots(self):
        # Map each dot to L, whose shape differs from the built-in mark.
        face = bytearray(FONT.read_bytes())
        last = face.index(struct.pack(">III", 0x154, 0x154, 13))
        accent = face.index(struct.pack(">III", 0xe9, 0xe9, 12))
        struct.pack_into(">III", face, accent, 0xb7, 0xb7, 6)
        struct.pack_into(">III", face, last, 0x2022, 0x2022, 6)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dots.ttf"
            path.write_bytes(face)
            for fmt in ("png", "tga"):
                flags = ("--format", fmt, "--raster-font", path)
                dots = self.both("text", "·•", *flags)
                self.assertEqual(dots, self.both("text", "LL", *flags))
                fallback = self.both("text", "·•", "--format", fmt)
                self.assertNotEqual(dots, fallback)
                self.assertEqual(fallback, self.both("text", "·•", "--format", fmt, "--raster-font", FONT))

    def test_raster_dimensions_alpha_and_round_trip(self):
        source = b"P6\n1 2\n255\n\xff\0\0\0\0\xff"
        expected = b"\x1b[38;2;255;0;0;48;2;0;0;255m\xe2\x96\x80\x1b[0m\n"
        for fmt in ("png", "tga"):
            def size(*args, data=b""):
                image = self.both(*args, "--format", fmt, data=data)
                if fmt == "png":
                    self.assertTrue(image.startswith(b"\x89PNG\r\n\x1a\n"))
                    return struct.unpack_from(">II", image, 16)
                self.assertEqual(image[2], 10)  # RLE truecolour
                self.assertEqual(image[16:18], b"\x20\x28")  # RGBA, top left
                self.assertTrue(image.endswith(b"TRUEVISION-XFILE.\0"))
                return struct.unpack_from("<HH", image, 12)

            self.assertEqual(size("banner", "Glyphbolt"), (312, 80))
            self.assertEqual(size("text", "界é", "--raster-bg", "#12345678"), (24, 16))
            self.assertEqual(size("text", "  界é  ", "--width", "40", "--filter", "crop"), (24, 16))
            self.assertEqual(size("image", RIDGE, "--width", "34", "--height", "7", "--stretch"), (272, 112))
            self.assertEqual(size("draw", "--raster-bg", "transparent",
                                  data=b'bg bright-blue\ntext 0 0 e "  "'), (16, 16))
            encoded = self.both("image", "-", "--format", fmt, "--width", "1", data=source)
            self.assertEqual(self.both("image", "-", "--width", "1", "--colour", "rgb", data=encoded), expected)
            args = ("text", "ILOR", "--format", fmt, "--raster-bg", "transparent")
            self.assertNotEqual(self.both(*args), self.both(*args, "--raster-font", FONT))
            font_args = ("text", "--format", fmt, "--raster-font", FONT)
            self.assertEqual(self.both(*font_args, "éŔ"), self.both(*font_args, "e\u0301R\u0301"))
            self.assertEqual(self.both("text", "x", "--format", fmt, "--raster-bg", "#abcdeF"),
                             self.both("text", "x", "--format", fmt, "--raster-bg", "#ABCDEFFF"))

    def test_raster_failures_and_protected_font_paths(self):
        for args in (("--raster-font", FONT), ("--format", "svg", "--raster-font", FONT),
                     ("--format", "html", "--raster-bg", "transparent"),
                     ("--format", "png", "--raster-bg", "#00ggff"),
                     ("--format", "png", "--raster-bg", "#1234567")):
            self.error(2, "invalid_arguments", "text", "x", *args)
        self.error(2, "export_limit", "text", "x", "--format", "png", "--width", "512", "--height", "65")
        self.error(2, "export_empty", "text", " ", "--format", "tga", "--filter", "crop")
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "face")
            args = ("text", "I", "--format", "png", "--raster-font", src)
            self.error(1, "font_error", *args)
            for bad in (b"", b"invalid", FONT.read_bytes()[:64]):
                src.write_bytes(bad)
                self.error(2, "invalid_font", *args)
            with src.open("wb") as file:
                file.truncate((16 << 20) + 1)
            self.error(2, "invalid_font", *args)
            src.write_bytes(FONT.read_bytes())
            hard, link = Path(tmp, "hard"), Path(tmp, "link")
            os.link(src, hard)
            link.symlink_to(src)
            for dest in (src, hard, link):
                self.error(1, "output_error", "text", "T", "--format", "tga", "--raster-font", link,
                           "--output", dest, "--overwrite")
            self.assertEqual(src.read_bytes(), FONT.read_bytes())
            self.assertTrue(link.is_symlink())
            self.assertTrue(os.path.samefile(src, hard))

    def test_invalid_raster_font_fails_before_reading_stdin(self):
        for name in NAMES:
            for command in ("text", "banner", "image", "draw"):
                args = (name, command, "--format", "png", "--raster-font", RIDGE, "--json-errors")
                with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE) as p:
                    try:
                        self.assertEqual(p.wait(timeout=3), 2)  # Keep stdin open and empty.
                        self.assertEqual(p.stdout.read(), b"")
                        self.assertEqual(json.loads(p.stderr.read())["code"], "invalid_font")
                    finally:
                        if p.poll() is None:
                            p.kill()

    def test_binary_terminal_guard(self):
        master, slave = pty.openpty()
        try:
            os.set_blocking(master, False)
            for name in NAMES:
                for fmt in ("png", "tga"):
                    p = run(name, "text", "A", "--json-errors", "--format", fmt, stdout=slave)
                    self.assertEqual(p.returncode, 2)
                    self.assertEqual(json.loads(p.stderr)["code"], "invalid_arguments")
                    with self.assertRaises(BlockingIOError):
                        os.read(master, 1)
                args = ("text", "A", "--format", "svg", "--fg", "red")
                p = run(name, *args, stdout=slave)
                self.assertEqual((p.returncode, p.stderr), (0, b""))
                self.assertEqual(os.read(master, 2048).replace(b"\r\n", b"\n"), run(name, *args).stdout)
        finally:
            os.close(master)
            os.close(slave)

    def test_sources_and_symbolic_destinations_stay_intact(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "src")
            src.write_bytes(RIDGE.read_bytes())
            hard = Path(tmp, "hard")
            os.link(src, hard)
            link = Path(tmp, "link")
            link.symlink_to(src)
            for dest in (src, hard, link):
                self.error(1, "output_error", "image", link, "--format", "svg",
                           "--overwrite", "--output", dest)
            self.error(1, "output_error", "text", "data", "--format", "html",
                       "--overwrite", "--output", link)
            self.assertEqual(hard.read_bytes(), RIDGE.read_bytes())
            self.assertTrue(link.is_symlink())
            self.assertEqual(src.read_bytes(), RIDGE.read_bytes())

    def test_closed_pipe(self):
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer, "wb") as pipe:
            for name in NAMES:
                for fmt in ("svg", "png", "tga"):
                    p = run(name, "image", RIDGE, "--format", fmt, stdout=pipe)
                    self.assertEqual((p.returncode, p.stderr), (0, b""))
