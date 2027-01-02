"""Local image batches, shared layout bounds, file safety and label handling."""

import fcntl
import json
import os
from pathlib import Path
import pty
import struct
import tempfile
import termios
import unittest
from urllib.parse import quote

from test_image import GREY, IMAGES, ImageCommands, RIDGE, WHITE, rgba
from test_render import NAMES, run


class ImageBatchCLI(ImageCommands, unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.grey = self.make("grey levels.ppm", GREY)
        self.white = self.make("white", WHITE)
        self.clear = self.make("clear", rgba(1, 1, b"\xff\0\xff\0"))

    def test_viewport_places_whole_sheets_and_individual_slides(self):
        pair = (self.white, self.white, "--no-colour", "--viewport", "10x5", "--canvas-anchor", "se")
        self.assertEqual(self.render(*pair), b"\n".join([b"@@@@@@@@@@\n" * 5] * 2))
        single = b"      @@@@\n" * 2
        self.assertEqual(self.render(*pair, "--grid", "1"), single + b"\n" + single)
        cell = ("--width", "2", "--height", "1", "--stretch")
        sheet = (*pair, "--width", "5", "--height", "1", "--stretch", "--grid", "2")
        expected = b"\n" * 4 + b"     @@ @@\n"
        self.assertEqual(self.render(*sheet), expected)
        self.assertEqual(self.render(*sheet, "--format", "plain"), expected)
        self.assertEqual(self.render(*pair, *cell), b"\n\n        @@\n\n        @@\n")
        slide = b"\n" * 4 + b"        @@\n"
        self.assertEqual(self.render(*pair, *cell, "--slideshow-ms", "20"), slide * 2)
        large = ("--width", "2", "--height", "128", "--stretch", "--viewport", "4096x256",
                 "--canvas-anchor", "se", "--no-colour")
        self.error("image_layout", self.white, self.root / "missing", *large)
        slides = self.render(self.white, self.white, *large, "--slideshow-ms", "20")
        self.assertEqual(slides.count(b"\n"), 512)

    def make(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_parallel_tiles_share_the_same_layout_and_slide_order(self):
        large = self.make("bars", b"P5\n512 512\n255\n" + bytes(range(256)) * 1024)
        args = (large, self.grey, large, "--width", "53", "--height", "16", "--frame", "--labels",
                "--ramp", " .:#@", "--colour", "256", "--palette", "green")
        for flags in (("--grid", "2"), ("--slideshow-ms", "10")):
            self.assertEqual(self.render(*args, *flags), self.render("--threads", "2", *args, *flags))

    def test_operands_and_lists_match_independent_renders(self):
        args = ("--width", "3", "--height", "1", "--stretch")
        paths = [self.grey, self.white, self.clear, self.grey]
        expected = b" +@\n\n@@@\n\n\n\n +@\n"
        self.assertEqual(self.render(*args, *paths), expected)
        self.assertEqual(self.render(*paths, *args), expected)
        for sep, flags in [(b"\n", ()), (b"\r\n", ()), (b"\0", ("--null",))]:
            data = sep.join(map(os.fsencode, paths))
            listing = self.make("files.txt", data + sep)
            self.assertEqual(self.render(*args, *flags, "--files-from", listing), expected)
            self.assertEqual(self.render(*args, "--files-from", "-", *flags, data=data), expected)
        for name in NAMES:
            p = run(name, "image", *args, *paths, data=None, preexec_fn=lambda: os.close(0))
            self.assertEqual((p.returncode, p.stderr, p.stdout), (0, b"", expected))

    def test_preserve_literal_paths_and_do_not_expand_list_entries(self):
        paths = [self.make("-a", WHITE), self.make("--json-errors", GREY), self.make(" spaced ", WHITE)]
        relative = [p.name for p in paths]
        args = ("--width", "3", "--height", "1", "--stretch")
        expected = self.render(*args, *paths)
        for name in NAMES:
            binary = Path(name).absolute()
            for source, data in [
                (("--", *relative), b""),
                (("--files-from", "-"), "\n".join(relative).encode()),
                (("--files-from", "-", "--null"), "\0".join(relative).encode()),
            ]:
                p = run(binary, "image", *args, *source, data=data, cwd=self.root)
                self.assertEqual((p.returncode, p.stderr, p.stdout), (0, b"", expected))

    def test_last_carriage_return_without_lf_belongs_to_the_filename(self):
        path = self.make("white\r", GREY)
        args = ("--files-from", "-", "--width", "3", "--height", "1", "--stretch")
        self.assertEqual(self.render(*args, data=os.fsencode(path)), b" +@\n")
        self.assertEqual(self.render(*args, data=os.fsencode(path) + b"\n"), b"@@@\n")

    def test_batch_preserves_colour_glyph_matching_and_orientation_options(self):
        tga = self.make("pair.TGA", bytes.fromhex("000002 0000000000 00000000 0200 0100 1820 ffffff 000000"))
        sources = [tga, RIDGE, IMAGES / "f-progressive.jpg"]
        for opts in [("--colour", "256", "--quantise", "din99d", "--symbols", "half"),
                     ("--colour", "rgb", "--fg", "red", "--repeat", "éA", "--threshold", "0"),
                     ("--colour", "16", "--cell-colour", "median", "--palette", "green"),
                     ("--classes", "letters,lines", "--fill", ".+#"),
                     ("--font", IMAGES / "shapes.ttf", "--glyphs", " .AILORT", "--ascii", "--no-orient")]:
            with self.subTest(opts=opts):
                args = ("--width", "16", *opts)
                expected = b"\n".join(self.render(path, *args) for path in sources)
                self.assertEqual(self.render(*sources, *args), expected)
                dest = self.root / "art"
                self.assertEqual(self.render(*sources, *args, "--output", dest, "--overwrite"), b"")
                self.assertEqual(dest.read_bytes(), expected)
                self.error("output_exists", *sources, *args, "--output", dest, status=1)

    def test_svg_sampling_uses_each_tile_size(self):
        icon = self.make("icon.svg", b"<svg viewBox='0 0 4 2'><path d='M0 0L4 2H0Z' fill='white'/></svg>")
        for width in (10, 25, 43):
            args = ("--ascii", "--no-colour", "--frame")
            tile = self.render(icon, "--width", str(width), *args)
            expected = b"".join(row + b" " + row + b"\n" for row in tile.splitlines())
            actual = self.render(icon, icon, "--width", str(width * 2 + 1), "--grid", "2", *args)
            self.assertEqual(actual, expected)

    def test_grid_fits_narrow_exact_and_wide_boxes_with_unfilled_last_row(self):
        opts = ("--grid", "2", "--frame", "--labels", "--ascii", "--height", "9", "--stretch")
        files = [self.white, self.clear, self.grey]
        self.assertEqual(self.render(*files, *opts, "--width", "7"),
                         b"+-+ +-+\n|@| | |\n+-+ +-+\nwh~ cl~\n\n+-+\n|+|\n+-+\ngr~\n")
        for width in (8, 40, 80, 160):
            text = self.render(*files, *opts, "--width", str(width))
            rows = text.splitlines()
            self.assertEqual(len(rows), 9)
            self.assertEqual(max(map(len, rows)), width - 1)
            self.assertNotRegex(text, rb"[^\n\x20-\x7e]| \n")
        self.error("image_layout", *files, *opts, "--width", "6")
        self.error("image_layout", *files, "--grid", "2", "--frame", "--labels", "--height", "8")

    def test_margins_and_centres_are_independent_inside_the_bounds(self):
        box = ("--width", "11", "--height", "5", "--margin", "2:1", "--frame", "--ascii")
        self.assertEqual(self.render(self.white, *box), b"\n  +--+\n  |@@|\n  +--+\n\n")
        self.assertEqual(self.render(self.white, *box, "--centre-x"), b"\n   +--+\n   |@@|\n   +--+\n\n")
        self.assertEqual(self.render(self.white, "--width", "4", "--height", "7", "--margin", "1",
                                     "--centre-y"), b"\n\n\n @@\n\n\n\n")
        self.assertEqual(self.render(self.white, self.white, "--width", "4", "--height", "3",
                                     "--margin", "1"), b"\n @@\n\n\n\n @@\n\n")
        self.assertEqual(self.render("--labels", "--links", "--width", "7", "--height", "2",
                                     "--centre-x", data=WHITE), b"  @@\n stdin\n")
        self.assertEqual(self.render(self.white, "--width", "6", "--height", "10", "--centre-y",
                                     "--labels"), b"\n\n\n@@@@@@\n@@@@@@\n@@@@@@\nwhite\n\n\n\n")

    def test_transparent_rows_keep_the_next_tile_at_the_right_column(self):
        holes = self.make("holes", rgba(4, 1, b"\0" * 4 + b"\xff" * 8 + b"\0" * 4))
        args = ("--width", "14", "--height", "1", "--stretch", "--grid", "3", "--repeat", "é")
        self.assertEqual(self.render(holes, self.clear, holes, *args), " éé        éé\n".encode())
        coloured = self.render(holes, self.clear, holes, *args, "--colour", "16", "--fg", "blue")
        mark = "\x1b[34méé\x1b[0m".encode()
        self.assertEqual(coloured, b" " + mark + b" " * 8 + mark + b"\n")

    def test_width_aware_labels_and_literal_newline_paths(self):
        wide = self.make("界é.png", WHITE)
        other = self.make("x\ny", WHITE)
        data = os.fsencode(wide) + b"\0" + os.fsencode(other) + b"\0"
        args = ("--files-from", "-", "--null", "--labels", "--width", "11",
                "--height", "2", "--stretch", "--grid", "2")
        self.assertEqual(self.render(*args, data=data), "@@@@@ @@@@@\n界é.… x\\ny\n".encode())
        self.assertEqual(self.render(*args, "--ascii", data=data), b"@@@@@ @@@@@\n??.p~ x\\ny\n")
        label = self.make("é界", WHITE)
        self.assertEqual(self.render(label, other, "--grid", "2", "--width", "11", "--height", "2",
                                     "--labels", "--centre-x"), " @@    @@\n é界  x\\ny\n".encode())

    def test_grid_matches_independent_font_samples_and_is_repeatable(self):
        args = ("--font", IMAGES / "shapes.ttf", "--glyphs", " .AILORT", "--no-colour")
        single = self.render(RIDGE, "--width", "64", *args)
        expected = b"".join(row.ljust(64) + b" " + row + b"\n" if row else b"\n" for row in single.splitlines())
        grid = (RIDGE, RIDGE, "--grid", "2", "--width", "129", *args)
        self.assertEqual(self.render(*grid), expected)
        self.assertEqual(self.render(*grid), expected)

    def terminal(self, name, *args, data=b"", rows=12, columns=80, **env):
        master, slave = pty.openpty()
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
            settings = dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor", NO_COLOR="")
            settings.update(env)
            p = run(name, "image", *args, data=data, stdout=slave, env=settings)
            self.assertEqual((p.returncode, p.stderr), (0, b""), args)
            os.set_blocking(master, False)
            # The fixtures fit in one terminal buffer.
            output = bytearray()
            while True:
                try:
                    output.extend(os.read(master, 4096))
                except BlockingIOError:
                    return bytes(output).replace(b"\r\n", b"\n")
        finally:
            os.close(master)
            os.close(slave)

    def test_filename_hazards_and_local_osc_links_require_opt_in_and_a_colour_terminal(self):
        path = self.make("x %2F;#?\x1b]8;;bad\x1b\\\t\n\u009c\u202e界", WHITE)
        label = "x %2F;#?\\x1b]8;;bad\\x1b\\\\t\\n\\u{009c}\\u{202e}界".encode()
        link = b"\x1b]8;;file://" + quote(str(path.resolve())).encode() + b"\x1b\\"
        close = b"\x1b]8;;\x1b\\"
        data = os.fsencode(path) + b"\0"
        opts = ("--files-from", "-", "--null", "--width", "72", "--height", "2", "--labels")
        plain = b"@@\n" + label + b"\n"
        self.assertEqual(self.render(*opts, "--links", data=data), plain)
        ansi = self.render(*opts, "--links", "--colour", "rgb", data=data)
        self.assertNotIn(b"\x1b]", ansi)
        self.assertTrue(ansi.endswith(b"\n" + label + b"\n"))
        dest = self.root / "art.ansi"
        self.assertEqual(self.render(*opts, "--links", "--colour", "rgb", "--output", dest,
                                     "--overwrite", data=data), b"")
        self.assertEqual(dest.read_bytes(), ansi)
        alias = self.root / "alias"
        alias.symlink_to(path)
        for name in NAMES:
            self.assertEqual(self.terminal(name, *opts, data=data), ansi)
            active = self.terminal(name, *opts, "--links", data=data)
            self.assertEqual(active, ansi.replace(label, link + label + close))
            self.assertEqual(self.terminal(name, *opts, "--links", "--no-colour", data=data), plain)
            self.assertEqual(self.terminal(name, *opts, "--links", data=data, NO_COLOR="1"), plain)
            self.assertEqual(self.terminal(name, *opts, "--links", data=data, TERM="dumb"), plain)
            linked = self.terminal(name, alias, "--width", "8", "--labels", "--links")
            self.assertTrue(linked.endswith(link + b"alias" + close + b"\n"))
            piped = self.terminal(name, "--width", "8", "--labels", "--links", data=WHITE)
            self.assertTrue(piped.endswith(b"stdin\n"))
            self.assertNotIn(b"\x1b]", piped)

    def test_multiple_grid_rows_scroll_but_a_single_row_stays_on_screen(self):
        args = ("--frame", "--labels", "--ascii", "--no-colour", "--grid", "2")
        files = (self.grey,) * 9
        auto = self.terminal("./gbolt", *args, *files, rows=24, columns=80)
        self.assertEqual(auto, self.render(*args, *files, "--width", "80"))
        self.assertGreater(len(auto.splitlines()), 24)
        self.assertEqual(auto.count(b"grey levels.ppm"), 9)
        self.error("image_layout", *args, *files, "--width", "80", "--height", "23")
        self.assertEqual(self.terminal("./glyphbolt", *args, *files[:2], rows=8, columns=80),
                         self.render(*args, *files[:2], "--width", "80", "--height", "7"))

    def test_svg_work_is_limited_across_the_batch(self):
        # A small shape on a large canvas has a high conservative cost.
        svg = b"<svg width='1024' height='1024'>" + b"<rect width='2' height='1'/>" * 512 + b"</svg>"
        path = self.make("capped.svg", svg)
        result = run("./gbolt", "image", "--width", "8", "--json-errors", *([path] * 5))
        self.assertEqual((result.returncode, result.stdout), (2, b""))
        error = json.loads(result.stderr)
        self.assertEqual((error["code"], error["image"]), ("image_limit", 5))

    def test_invalid_batch_ramp_does_not_blame_the_first_file(self):
        missing = self.root / "missing"
        result = run("./glyphbolt", "image", "--ramp", "x", "--json-errors", missing, RIDGE)
        self.assertEqual((result.returncode, result.stdout), (2, b""))
        error = json.loads(result.stderr)
        self.assertEqual(error["code"], "image_layout")
        self.assertNotIn("image", error)

    def test_tiny_svgs_charge_expanded_elements_and_bytes(self):
        for tags, copies in [(b"<rect/>" * 3900, 7), (b"<rect data-note='" + b"x" * 15000 + b"'/>", 250)]:
            svg = (b"<svg width='1' height='1'><g id='r'>" + tags + b"</g>" +
                   b"<use href='#r'/>" * copies + b"</svg>")
            path = self.make("tiny.svg", svg)
            result = run("./glyphbolt", "image", "--width", "1", "--json-errors", *([path] * 5))
            self.assertEqual((result.returncode, result.stdout), (2, b""))
            error = json.loads(result.stderr)
            self.assertEqual((error["code"], error["image"]), ("image_limit", 5))

    def test_terminal_sizing_and_closed_streams(self):
        args = ("--grid", "2", "--labels", "--frame", "--centre-x", "--centre-y", "--margin", "1",
                "--files-from", "-", "--ascii", "--no-colour")
        data = b"\n".join(map(os.fsencode, [self.grey, self.white, self.clear])) + b"\n"
        explicit = self.render(*args, "--width", "23", "--height", "13", data=data)
        self.assertEqual(len(explicit.splitlines()), 13)
        self.assertLessEqual(max(map(len, explicit.splitlines())), 23)
        for name in NAMES:
            automatic = self.render(*args, "--width", "23", data=data)
            self.assertEqual(self.terminal(name, *args, data=data, columns=23, rows=14), automatic)
            self.assertEqual(self.terminal(name, *args, "--height", "13", "--width", "23",
                                           data=data, columns=23, rows=14), explicit)
            self.assertEqual(self.terminal(name, *args, "--ignore-terminal", data=data, columns=23, rows=14),
                             self.render(*args, data=data))
            reader, writer = os.pipe()
            os.close(reader)
            with os.fdopen(writer, "wb") as pipe:
                p = run(name, "image", *args, data=data, stdout=pipe)
            self.assertEqual((p.returncode, p.stderr), (0, b""))
            p = run(name, "image", "--json-errors", "--files-from", "-", data=None,
                    start_new_session=True, preexec_fn=lambda: os.close(0))
            self.assertIn(p.returncode, (1, 2))
            self.assertEqual(p.stdout, b"")
            self.assertIn(json.loads(p.stderr)["code"], ("invalid_input", "input_error"))
            master, slave = pty.openpty()
            try:
                p = run(name, "image", "--files-from", "-", "--json-errors", data=None, stdin=slave)
                self.assertEqual((p.returncode, p.stdout), (2, b""))
                self.assertEqual(json.loads(p.stderr)["code"], "invalid_arguments")
            finally:
                os.close(master)
                os.close(slave)

    def test_protect_every_image_list_font_and_redirected_list_alias(self):
        alias = self.root / "second-hard-link"
        os.link(self.white, alias)
        symbolic = self.root / "second-symlink"
        symbolic.symlink_to(self.white)
        listed = b"\n".join(map(os.fsencode, [self.grey, symbolic]))
        paths = self.make("list", listed)
        duplicate = self.root / "list-hard-link"
        os.link(paths, duplicate)
        for inputs in [(self.grey, symbolic), ("--files-from", paths), ("--files-from", "-")]:
            dests = [self.grey, self.white, alias, symbolic]
            if paths in inputs:
                dests.extend([paths, duplicate])
            for dest in dests:
                self.error("output_error", *inputs, "--output", dest, "--overwrite", "--grid", "2",
                           status=1, data=listed)
        for name in NAMES:
            with paths.open("rb") as source:
                p = run(name, "image", "--files-from", "-", "--output", duplicate, "--overwrite",
                        "--json-errors", data=None, stdin=source)
                self.assertEqual((p.returncode, p.stdout), (1, b""))
                self.assertEqual(json.loads(p.stderr)["code"], "output_error")
        font = self.make("shapes.ttf", (IMAGES / "shapes.ttf").read_bytes())
        self.error("output_error", "--files-from", paths, "--font", font, "--glyphs", " .AILORT",
                   "--output", font, "--overwrite", status=1)
        self.assertEqual(font.read_bytes(), (IMAGES / "shapes.ttf").read_bytes())
        self.assertTrue(symbolic.is_symlink())
        self.assertEqual(paths.read_bytes(), listed)
        self.assertEqual(duplicate.read_bytes(), listed)
        self.assertEqual(self.white.read_bytes(), WHITE)
        self.assertEqual(alias.read_bytes(), WHITE)
        self.assertEqual(self.grey.read_bytes(), GREY)

    def test_late_errors_never_publish_partial_art_or_leak_a_path(self):
        dest = self.make("previous output", b"unchanged")
        bad = self.make("bad\x1b[2J", b"\x89PNG")
        missing = self.root / "missing\x1b[2J"
        empty = self.make("empty", b"")
        for item, code, status in [(bad, "invalid_image", 2), (missing, "input_error", 1),
                                   (empty, "invalid_input", 2)]:
            for name in NAMES:
                for save in [(), ("--output", dest, "--overwrite")]:
                    p = run(name, "image", self.grey, item, "--json-errors", *save)
                    self.assertEqual((p.returncode, p.stdout), (status, b""))
                    error = json.loads(p.stderr)
                    self.assertEqual(error["code"], code)
                    self.assertEqual(error["image"], 2)
                    self.assertNotIn("\x1b", error["message"])
                    self.assertEqual(dest.read_bytes(), b"unchanged")
                p = run(name, "image", self.grey, item)
                self.assertIn(b"Image 2", p.stderr)
                self.assertNotIn(b"\x1b", p.stderr)
        new = self.root / "new"
        self.error("unsupported_image", "--files-from", "-", "--output", new,
                   data=b"\n".join(map(os.fsencode, [self.grey, dest])))
        self.assertFalse(new.exists())

    def test_argument_and_list_errors_are_bounded_and_noninteractive(self):
        for args in [
            ("--null",), ("--files-from",), ("--files-from", "-", "--input", self.white),
            ("--files-from", "-", self.white), ("--files-from", "-", "-"),
            ("--files-from", "-", "--files-from", "-"), ("--formats", self.white, self.grey),
            ("--formats", "--labels"), ("--links",), ("--grid", "0"), ("--grid", "65"),
            ("--grid", "1", "--grid", "2"), ("--margin", "-1"), ("--margin", "1:2:3"),
            ("--margin", "1:"), ("--margin", "4097"), ("--margin", "0:16385"),
            ("--margin", "18446744073709551616"), ("--labels", "--labels"), ("-", self.white),
            (self.white, "-"), ("-", "-"), ("",), ("x" * 4097,), (self.white,) * 65,
        ]:
            self.error("invalid_arguments", *args)
        self.error("input_error", "--files-from", self.root / "missing", status=1)
        for data in [b"", b"\n", b"-", b"\xff", b"x\0y\n", b"x\n\ny", b"x" * 4097, b"x\n" * 65,
                     b"x" * (256 * 1024 + 1)]:
            self.error("invalid_input", "--files-from", "-", data=data)
        for data in [b"", b"\0", b"-\0", b"\xff\0", b"x\0\0y", b"x\0" * 65]:
            self.error("invalid_input", "--files-from", "-", "--null", data=data)
        fifo = self.root / "fifo"
        os.mkfifo(fifo)
        self.error("invalid_input", "--files-from", fifo)
        self.error("invalid_input", self.white, fifo)
        self.error("image_layout", self.white, "--width", "4", "--margin", "2")
        self.error("image_layout", self.white, "--height", "2", "--margin", "0:1")
        self.error("image_layout", self.white, "--width", "2", "--frame")
        self.error("image_layout", self.white, "--height", "1", "--labels")
        self.error("image_layout", self.white, self.grey, "--width", "4096",
                   "--height", "128", "--stretch")
        self.error("image_layout", self.white, self.grey, "--height", "8192", "--width", "1", "--stretch")
        paths = [self.white] * 64
        self.assertEqual(self.render(*paths, "--width", "1"), b"@\n\n" * 63 + b"@\n")
        self.assertEqual(self.render("--files-from", "-", "--width", "127", "--grid", "64",
                                     data=b"\n".join(map(os.fsencode, paths))), b"@ " * 63 + b"@\n")
