"""Public CLI contracts for explicit, declarative animation plugins."""

import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import unittest

from test_animate import CLEAR, EFFECTS, ENTER, HIDE, LEAVE, NAMES, RESTORE, PlaybackTerminal, invoke


ARC = ("--plugin", "examples/arc.effect")
SIZE = ("--width", "18", "--height", "7", "--text-anchor", "s", "--seed", "7")


class PluginTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / "custom effect"
        self.plugin = ("--plugin", self.path)

    def both(self, *args, **kwargs):
        outputs = []
        for name in NAMES:
            proc = invoke(name, *args, **kwargs)
            self.assertEqual((proc.returncode, proc.stderr), (0, b""), args)
            outputs.append(proc.stdout)
        self.assertEqual(*outputs)
        return outputs[0]

    def error(self, code, *args, status=2, line=None):
        proc = invoke("./gbolt", "--json-errors", *args)
        self.assertEqual((proc.returncode, proc.stdout), (status, b""), args)
        self.assertNotIn(b"\x1b", proc.stderr)
        error = json.loads(proc.stderr)
        self.assertEqual(error["code"], code, (args, error))
        self.assertTrue(error["message"])
        if line is not None:
            self.assertEqual(error["line"], line)

    def test_help_uses_validated_declarations_without_reading_stdin_or_scanning(self):
        closed = dict(data=None, start_new_session=True, preexec_fn=lambda: os.close(0))
        self.assertIn(b"--plugin FILE", self.both("--help", **closed))
        help_text = self.both(*ARC, "--help", **closed)
        self.assertIn(b"Custom effect arc\n", help_text)
        self.assertIn(b"--fx-rise N  0..24 (default 9)", help_text)
        self.assertIn(b"--fx-glow HEX  #RRGGBB (default #ffac42)", help_text)
        self.assertIn(b"invalid_plugin includes line", help_text)
        self.path.write_text("effect new\nnumber frames 2 0 4\noffset $frames 0")
        custom = self.both(*self.plugin, "--help", **closed)
        self.assertIn(b"--fx-frames N  0..4 (default 2)", custom)
        self.assertNotIn(b"--fx-rise", custom)
        # The generated flag has its own namespace and can precede the file.
        self.assertEqual(self.both("--fx-frames", "4", *self.plugin, "--frames", "3", "X", **closed),
                         b"\n  X\nX\n")
        self.assertEqual(self.both("--frames", "1", "--", "--plugin"), b"--plugin\n")
        self.assertEqual(self.both("--list-effects").decode().splitlines(), list(EFFECTS))
        self.path.write_text("effect plain\ntint #4040ff\n")
        self.assertIn(b"No settings.", self.both(*self.plugin, "--help", **closed))
        self.error("invalid_plugin", *self.plugin, "--fx-frames", "1", "--help", line=0)
        self.path.write_bytes(b"invalid")
        self.assertEqual(self.both("X", "--frames", "1", env=dict(os.environ, GLYPHBOLT_PLUGIN=str(self.path))), b"X\n")
        self.error("invalid_arguments", "--effect", "arc", "X")

    def test_settings_change_motion_and_tint_with_reproducible_frames_and_loops(self):
        text = "A界é!\nGlyphbolt"
        args = (*SIZE, "--frames", "31", "--colour", "rgb", "--gradient", "#ef7935,#168cd5")
        stream = self.both(*ARC, *args, data=text.encode())
        self.assertEqual(stream, self.both(*args, *ARC, "--fx-rise", "9", "--fx-glow", "#ffac42", text))
        self.assertEqual(self.both(*ARC, *args, "--loops", "2", text), stream * 2)
        rows = stream.splitlines(keepends=True)
        self.assertEqual(len(rows), 31 * 7)
        self.assertEqual(rows[:7], [b"\n"] * 7)
        self.assertEqual(b"".join(rows[-7:]), self.both(*args, text, "--snapshot", "30"))
        middle = ("--snapshot", "15", text)
        expected = b"".join(rows[105:112])
        self.assertEqual(self.both(*ARC, *args, *middle), expected)
        self.assertEqual(self.both(*ARC, *args, "--loops", "2", "--snapshot", "46", text), expected)
        for key, value in (("rise", "3"), ("drift", "2"), ("spread", "0"), ("glow", "#0055ff")):
            actual = self.both(*ARC, *args, "--fx-" + key, value, *middle)
            self.assertNotEqual(actual, expected, key)
        self.assertEqual(self.both(*ARC, *args, "--no-newline", *middle), expected[:-1])

    def test_seeded_scatter_crop_painted_spaces_and_direct_seeks(self):
        self.path.write_text("effect fan\nscatter 2 2\nease out-quad\nstagger random 30\n")
        text = "   A界é!\n   B\x1b[45m\u3000\x1b[0mZ"
        args = (*self.plugin, "--width", "80", "--height", "6", "--filter", "crop", "--colour", "rgb",
                "--preserve-colour", text)
        seed = ("--seed", "18446744073709551615")
        final = self.both(*args, "--frames", "1")
        self.assertIn("\x1b[45m\u3000\x1b[0m".encode(), final)
        long = (*args, *seed, "--frames", "1000000")
        self.assertEqual(self.both(*long, "--snapshot", "999999"), final)
        mid = self.both(*long, "--snapshot", "333333")
        self.assertEqual(mid, self.both(*args, *seed, "--frames", "31", "--snapshot", "10"))
        self.assertNotEqual(mid, self.both(*args, "--seed", "0", "--frames", "31", "--snapshot", "10"))
        # A different file supplies its own flags and can animate one row.
        single = ("--plugin", "examples/skitter.effect", "--fx-reach", "5", "--width", "19", "--height", "1",
                  "--text-anchor", "n", "--frames", "31", "--snapshot", "12", "Glyphbolt")
        self.assertNotEqual(self.both(*single, "--seed", "7"), self.both(*single, "--seed", "8"))
        self.error("invalid_plugin", *single, "--fx-rise", "1", line=0)
        self.error("animation_error", *self.plugin, " ")
        self.error("animation_error", *ARC, "--frames", "1000000", "--width", "4096", "x")

    def test_snapshot_exports_and_protected_plugin_source(self):
        source = Path(ARC[1]).read_bytes()
        self.path.write_bytes(source)
        output = self.folder / "snapshot.png"
        args = (*self.plugin, *SIZE, "Glyphbolt", "--snapshot", "15", "--format", "png")
        png = self.both(*args)
        self.assertTrue(png.startswith(b"\x89PNG"))
        result = invoke("./gbolt", *args, "--output", output)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))
        self.assertEqual(output.read_bytes(), png)
        self.error("output_exists", *args, "--output", output, status=1)
        alias = self.folder / "hard-link"
        os.link(self.path, alias)
        for path in (self.path, alias):
            self.error("output_error", *args, "--output", path, "--overwrite", status=1)
            self.assertEqual(path.read_bytes(), source)

    def test_animated_exports_protect_plugin_and_hard_links(self):
        source = Path(ARC[1]).read_bytes()
        self.path.write_bytes(source)
        alias = self.folder / "alias.effect"
        os.link(self.path, alias)
        for fmt, magic in (("gif", b"GIF89a"), ("webp", b"RIFF")):
            args = (*self.plugin, *SIZE, "Glyphbolt", "--frames", "3", "--format", fmt)
            self.assertTrue(self.both(*args).startswith(magic))
            for target in (self.path, alias):
                self.error("output_error", *args, "--output", target, "--overwrite", status=1)
                self.assertEqual(target.read_bytes(), source)

    def test_file_validation_and_errors_precede_input_and_output(self):
        self.error("plugin_error", *self.plugin, "--help", status=1)
        self.path.symlink_to(Path(ARC[1]).resolve())
        self.error("plugin_error", *self.plugin, "--help", status=1)
        self.path.unlink()
        os.mkfifo(self.path)
        self.error("invalid_plugin", *self.plugin, "--help", line=0)
        self.path.unlink()
        for src in (b"\xff", b"#" * 8193):
            self.path.write_bytes(src)
            self.error("invalid_plugin", *self.plugin, "--help", line=0)
        for data in ("effect random", "effect wipe", "effect nope\nnumber n 0 1 4", "effect nope\n# \x1b[31m",
                     "effect wrong\nexec echo X", "effect wrong\ntint $(echo bad)", "effect x\ntint #ffffff\ntint #eeeeee"):
            self.path.write_text(data)
            self.error("invalid_plugin", *self.plugin, "--help", line=data.count("\n") + 1)
        target = self.folder / "new"
        with subprocess.Popen(["./glyphbolt", "animate", *self.plugin, "--json-errors", "--snapshot", "0",
                               "--output", target], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE) as proc:
            try:
                self.assertEqual(proc.wait(timeout=2), 2)
                self.assertEqual(proc.stdout.read(), b"")
                self.assertEqual(json.loads(proc.stderr.read())["code"], "invalid_plugin")
                self.assertFalse(target.exists())
            finally:
                if proc.poll() is None:
                    proc.kill()

    def test_reject_mixed_modes_and_bad_settings(self):
        for flags in (("--fx-rise", "1"), ("--plugin", "-"), ("--plugin", "a\x1b[31m"),
                      (*ARC, *ARC), (*ARC, "--fx-rise", "2", "--fx-rise", "3"),
                      (*ARC, "--picker"), (*ARC, "--effect", "wipe"), (*ARC, "--list-effects"),
                      (*ARC, "--effect", "random"), (*ARC, "--include", "pour"),
                      (*ARC, "--loops", "3", "--frames", "500000"), (*ARC, "--snapshot", "30")):
            self.error("invalid_arguments", *flags)
        for key, value, line in (("rise", "25", 4), ("glow", "red", 6), ("rise", "1.2", 4),
                                 ("rise", "\x1b", 4), ("unknown", "5", 0), ("help", "1", 0)):
            self.error("invalid_plugin", *ARC, "--fx-" + key, value, "--help", line=line)


class PluginPlaybackTests(PlaybackTerminal, unittest.TestCase):
    def test_reuse_player_on_success_and_interrupt(self):
        args = (*ARC, "Glyphbolt", "--height", "5", "--text-anchor", "s", "--alternate-screen")
        status, out, err = self.terminal("./gbolt", *args, "--frames", "4", "--loops", "2", "--fps", "500")
        self.assertEqual((status, err), (0, b""))
        self.assertEqual(out.count(CLEAR), 40)
        self.assertIn(b"Glyphbolt", out)
        for control in (ENTER, HIDE, RESTORE, LEAVE):
            self.assertEqual(out.count(control), 1)
        status, out, err = self.terminal("./glyphbolt", *args, "--continuous", action=signal.SIGINT, after=7)
        self.assertIn(status, (-signal.SIGINT, 128 + signal.SIGINT))
        self.assertTrue(out.endswith(RESTORE + LEAVE))
        self.assertEqual(err, b"")

    def test_shrink_and_invalid_settings_restore_the_terminal(self):
        status, out, err = self.terminal("./gbolt", *ARC, "--fx-rise", "100")
        self.assertEqual((status, out, json.loads(err)["code"]), (2, b"", "invalid_plugin"))
        status, out, err = self.terminal("./gbolt", *ARC, "Glyph", "--continuous", action="shrink")
        self.assertEqual((status, json.loads(err)["code"]), (2, "layout_error"))
        self.assertIn(RESTORE, out)
