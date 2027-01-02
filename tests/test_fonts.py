"""Public font commands, bounded archives and installation under both CLI names."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

from test_render import NAMES, run

KEYCAPS = Path("examples/keycaps.tlf")
SAMPLE = KEYCAPS.read_bytes()


def identity(*, rtl=0):
    """An original one-column FIGfont with DEL hardblanks."""
    rows = [f"flf2a\x7f 1 1 4 -1 1 {rtl} 0", "Identity font"]
    for code in range(32, 127):
        rows.append(("\x7f" if code == 32 else chr(code)) + ("##" if code == 64 else "@@"))
    return ("\n".join(rows) + "\n").encode()


class FontCommands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.font = self.root / "Identity font.flf"
        self.font.write_bytes(identity())
        self.archive = self.root / "pack.zip"
        self.dest = self.root / "installed"

    def pack(self, *entries):
        with zipfile.ZipFile(self.archive, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in entries:
                z.writestr(name, data)
        return self.archive

    def both(self, *args, data=b""):
        output = []
        for command in NAMES:
            proc = run(command, *args, data=data)
            self.assertEqual((proc.returncode, proc.stderr), (0, b""), args)
            output.append(proc.stdout)
        self.assertEqual(*output)
        return output[0]

    def error(self, code, *args, status=2):
        for name in NAMES:
            proc = run(name, "--json-errors", *args)
            self.assertEqual((proc.returncode, proc.stdout), (status, b""), (args, proc))
            self.assertNotIn(b"\x1b", proc.stderr)
            self.assertEqual(json.loads(proc.stderr)["code"], code)
        return json.loads(proc.stderr)["message"]

    def test_help_and_discovery(self):
        help_text = self.both("fonts", "--help")
        self.assertIn(b"fonts install", help_text)
        self.assertEqual(help_text, self.both("fonts", "validate", "--help"))
        self.assertEqual(self.both("fonts", "list"), b"glyphbolt\n")
        self.assertIn(b"MIT", self.both("fonts", "inspect"))
        self.assertEqual(self.both("fonts", "preview"), b"glyphbolt\n" + self.both("banner", "Glyphbolt"))
        self.assertEqual(self.both("fonts", "validate", self.font), b"Identity font.flf\n")
        self.assertIn(b"Identity font\n", self.both("fonts", "inspect", self.font))
        self.assertIn(b"glyphs 104", self.both("fonts", "inspect", KEYCAPS))
        self.assertEqual(self.both("fonts", "preview", self.font, "--sample", "ABCD", "--width", "3"),
                         b"Identity font.flf\nABC\nD\n")

    def test_render_and_compare_dimensions(self):
        args = ("banner", "--font", KEYCAPS)
        two = "╭───╮╭───╮\n│ A ││ B │\n╰───╯╰───╯\n".encode()
        self.assertEqual(self.both(*args, "AB", "--width", "10"), two)
        self.assertEqual(self.both(*args, "--width", "160", data=b"AB\n"), two)
        self.assertEqual(self.both(*args, "AB", "--width", "9"),
                         self.both(*args, "A") + self.both(*args, "B"))
        self.assertEqual(self.both(*args, "BA", "--direction", "rtl"), two)
        self.assertEqual(self.both(*args, "AB", "--vertical", "256", "--horizontal", "full"), two)
        self.error("layout_error", *args, "AB", "--width", "9", "--wrap", "none")
        self.assertIn("␣␣␣".encode(), self.both(*args, "--show-hardblank", "A B"))
        self.assertIn("│ 界│".encode(), self.both(*args, "界"))
        self.assertNotRegex(self.both(*args, "界★", "--ascii"), rb"[^\x20-\x7e\n]")
        self.assertEqual(self.both(*args, "👩‍💻", "--ascii"), self.both(*args, "?", "--ascii"))
        self.assertEqual(self.both("banner", "--font", self.font, "--preserve-colour", "--colour", "rgb",
                                   data=b"\x1b[2J\x1b[35ma"), b"\x1b[35ma\x1b[0m\n")

    def test_external_unicode_labels_and_real_glyphs(self):
        args = ("banner", "--font", KEYCAPS)
        labels = "界A\u0308Ω👩🏽‍💻"
        line = self.both(*args, labels, "--width", "21", "--wrap", "none")
        self.assertIn("│ 界││ Ä ││ Ω ││ 👩🏽‍💻 │".encode(), line)
        self.assertEqual(self.both(*args, "👩🏽‍💻ΩÄ界", "--direction", "rtl"), line)
        self.assertEqual(self.both("fonts", "preview", KEYCAPS, "--sample", labels),
                         b"keycaps.tlf\n" + line)
        self.error("layout_error", *args, labels, "--width", "20", "--wrap", "none")
        self.assertEqual(self.both(*args, "␣👩🏽‍💻", "--horizontal", "0", "--vertical", "0"),
                         "╭───╮╭────╮\n│ ␣ ││ 👩🏽‍💻 │\n╰───╯╰────╯\n".encode())
        self.assertEqual(self.both("banner", "--font", self.font, "éक्‍ष🇫🇷"), "éक्‍ष🇫🇷\n".encode())
        self.assertEqual(self.both("banner", "--font", self.font, "🇫\u200b🇷", "--direction", "rtl"),
                         "🇷\u200b🇫\n".encode())

    def test_archived_font_selection_and_installation(self):
        self.pack(("z/ID.flf", identity(rtl=1)), ("LICENSE", "example"), ("demo/Keys.tlf", SAMPLE))
        listing = b"ID.flf\nKeys.tlf\n"
        self.assertEqual(self.both("fonts", "list", self.archive), listing)
        self.assertEqual(self.both("fonts", "validate", self.archive), listing)
        preview = self.both("fonts", "preview", self.archive, "--sample", "AB")
        self.assertEqual(preview, b"ID.flf\nBA\nKeys.tlf\n" + self.both("banner", "--font", KEYCAPS, "AB"))
        args = ("banner", "--font", self.archive, "abc")
        self.error("font_selection", *args)
        self.error("font_selection", *args, "--font-entry", "id.flf")
        self.assertEqual(self.both(*args, "--font-entry", "ID.flf"), b"cba\n")
        for cmd in NAMES:
            dest = self.dest.with_name(Path(cmd).name)
            result = run(cmd, "fonts", "install", self.archive, "--to", dest)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, listing, b""))
            self.assertEqual(sorted(p.name for p in dest.iterdir()), ["ID.flf", "Keys.tlf"])
            self.assertEqual((dest / "ID.flf").read_bytes(), identity(rtl=1))
            self.assertEqual((dest / "Keys.tlf").read_bytes(), SAMPLE)
            self.assertEqual(self.both("fonts", "list", dest), listing)
            self.assertEqual(self.both("fonts", "preview", dest, "--sample", "AB"), preview)
            self.assertEqual(self.both("banner", "--font", dest / "ID.flf", "abc"), b"cba\n")
        self.pack(("nested/Only.flf", identity()))
        zipped = self.archive.with_suffix(".flf")
        self.archive.rename(zipped)
        self.assertEqual(self.both("banner", "--font", zipped, "ok"), b"ok\n")
        self.assertEqual(run("./gbolt", "fonts", "install", self.font, "--to", self.dest).returncode, 0)
        self.assertEqual((self.dest / self.font.name).read_bytes(), identity())

    def test_pack_preflight_blocks_partial_or_unsafe_install(self):
        args = ("fonts", "install", self.archive, "--to", self.dest)
        for name in ("../outside.flf", "/bad.flf", "a\\b.tlf", "nul.flf", "bad\x1b.flf",
                     "dir/one.FLF", "../../ignored.txt"):
            self.pack(("one.flf", identity()), (name, identity()))
            self.error("invalid_archive", *args)
            self.assertFalse(self.dest.exists())
        link = zipfile.ZipInfo("symbolic.flf")
        link.create_system = 3
        link.external_attr = 0o120777 << 16
        self.pack(("one.flf", identity()), (link, "one.flf"))
        self.error("invalid_archive", *args)
        self.pack(("one.flf", identity()), ("two.tlf", b"bad!"))
        message = self.error("invalid_font", *args)
        self.assertIn("two.tlf line 1", message)
        self.assertFalse(self.dest.exists())
        self.pack(("one.flf", identity()), ("two.tlf", SAMPLE))
        self.dest.mkdir()
        (self.dest / "two.tlf").write_text("keep")
        self.error("output_exists", *args, status=1)
        self.assertEqual((self.dest / "two.tlf").read_text(), "keep")
        self.assertFalse((self.dest / "one.flf").exists())
        (self.dest / "two.tlf").unlink()
        (self.dest / "two.tlf").symlink_to("nowhere")
        self.error("output_exists", *args, status=1)
        self.assertTrue((self.dest / "two.tlf").is_symlink())
        self.assertFalse((self.dest / "one.flf").exists())

    def test_finder_metadata_and_selected_entries(self):
        self.pack(("one.flf", identity()), ("__MACOSX/sub/._one.flf", b"\x00\xff"))
        self.assertEqual(self.both("fonts", "validate", self.archive), b"one.flf\n")
        args = ("banner", "--font", self.archive, "--font-entry", "one.flf", "ABC")
        self.pack(("one.flf", identity()), ("Other's.flf", b"bad name"), ("old.flf", b"\xff"))
        self.assertEqual(self.both("fonts", "list", self.archive), b"one.flf\nold.flf\n")
        self.assertEqual(self.both(*args), b"ABC\n")
        self.assertIn("entry 2", self.error("invalid_archive", "fonts", "validate", self.archive))
        self.pack(("one.flf", identity()), ("nested/ONE.FLF", identity()))
        self.assertIn("entry 2", self.error("invalid_archive", "fonts", "list", self.archive))
        self.pack(("one.flf", identity()), ("old.flf", b"\xff"))
        self.assertIn("old.flf", self.error("invalid_archive", "fonts", "validate", self.archive))
        self.pack(("one.flf", identity()), ("__MACOSX/../._hidden.flf", b"metadata"))
        self.error("invalid_archive", *args)
        self.error("invalid_archive", "fonts", "list", self.archive)
        self.pack(("one.flf", identity()), ("keys.tlf", SAMPLE))
        message = self.error("layout_error", "fonts", "preview", self.archive, "--width", "1")
        self.assertIn("keys.tlf", message)

    def test_directory_link_is_explicit_but_child_links_are_never_written(self):
        self.dest.mkdir()
        link = self.root / "link"
        link.symlink_to(self.dest)
        self.assertEqual(run("./gbolt", "fonts", "install", self.font, "--to", link).returncode, 0)
        self.assertEqual((self.dest / self.font.name).read_bytes(), identity())
        (self.dest / KEYCAPS.name).symlink_to(self.font)
        self.assertEqual(self.both("fonts", "list", link), b"Identity font.flf\n")
        self.error("output_exists", "fonts", "install", KEYCAPS, "--to", link, status=1)
        self.assertEqual(self.font.read_bytes(), identity())
        (self.dest / "broken.tlf").write_bytes(b"\xff")
        self.assertIn("broken.tlf", self.error("invalid_font", "fonts", "preview", link))

    def test_malformed_archives_and_limits(self):
        self.pack(("valid.flf", identity()), ("notes.txt", b"x" * 1_048_577))
        self.error("invalid_archive", "fonts", "validate", self.archive)
        self.pack(("valid.flf", identity()), *[(str(i), b"") for i in range(512)])
        self.error("invalid_archive", "fonts", "list", self.archive)
        self.pack(("valid.flf", identity()), *[(str(i), b"x" * 1_048_576) for i in range(16)])
        self.error("invalid_archive", "fonts", "validate", self.archive)
        self.pack(("broken.flf", identity()))
        self.archive.write_bytes(self.archive.read_bytes()[:-5])
        self.error("invalid_archive", "fonts", "validate", self.archive)
        self.font.write_bytes(b"x" * 1_048_577)
        self.error("invalid_font", "fonts", "validate", self.font)

    def test_diagnostics_and_source_protection(self):
        for args in [("fonts",), ("fonts", "install", self.font), ("fonts", "validate"),
                     ("fonts", "list", "--width", "10"), ("fonts", "preview", "--sample", "a"*257),
                     ("fonts", "inspect", self.font, "--to", self.dest), ("text", "--font", self.font),
                     ("banner", "X", "--font-entry", "no"), ("banner", "X", "--vertical", "1"),
                     ("banner", "--font", self.font, "X", "--horizontal", "64"),
                     ("banner", "--font", self.font, "X", "--direction", "up")]:
            self.error("invalid_arguments", *args)
        alias = self.root / "alias"
        os.link(self.font, alias)
        for path in (self.font, alias):
            self.error("output_error", "banner", "X", "--font", self.font,
                       "--output", path, "--overwrite", status=1)
        self.assertEqual(self.font.read_bytes(), identity())
        self.error("font_error", "fonts", "inspect", self.root / "missing\x1b", status=1)
        fifo = self.root / "fifo.flf"
        os.mkfifo(fifo)
        self.error("invalid_font", "banner", "--font", fifo, "text")
        self.font.write_bytes(identity().replace(b"Identity font", b"\x1b[2J"))
        self.error("invalid_font", "fonts", "inspect", self.font)
        # An open pipe with no writer response must not delay a bad-font error.
        with subprocess.Popen(["./gbolt", "banner", "--font", self.font], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            try:
                self.assertEqual(proc.wait(timeout=2), 2)
            finally:
                proc.kill()
