"""Save and replay complete terminal grids without trusting the recording."""

import json
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import tempfile
import unittest

from test_animate import CLEAR, ENTER, HIDE, LEAVE, RESTORE, PlaybackTerminal
from test_image_playback import FLIGHT, WEBP, apng, gif
from test_render import NAMES, run


def recording(*frames, width=9, height=1, delay=1000):
    """An independent GBR1 producer with one default-colour run per frame."""
    data = bytearray(struct.pack("<4sIII", b"GBR1", width, height, len(frames)))
    for text in frames:
        data.extend(struct.pack("<8I", delay, 1, 0, 0, 1, 0xffffffff, 0xffffffff, len(text)))
        data.extend(text)
    return data


def durations(data):
    signature, _, _, count = struct.unpack_from("<4sIII", data)
    assert signature == b"GBR1"
    pos = 16
    times = []
    for _ in range(count):
        delay, rows = struct.unpack_from("<II", data, pos)
        times.append(delay)
        pos += 8
        for _ in range(rows):
            runs, = struct.unpack_from("<I", data, pos + 8)
            pos += 12
            for _ in range(runs):
                n, = struct.unpack_from("<I", data, pos + 8)
                pos += 12 + n
    assert pos == len(data)
    return times


class RecordingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder / "saved frames.gbr"

    def ok(self, *args, name="./gbolt", **kwargs):
        proc = run(name, *args, **kwargs)
        self.assertEqual((proc.returncode, proc.stderr), (0, b""), args)
        return proc.stdout

    def error(self, code, *args, status=2, **kwargs):
        proc = run("./glyphbolt", "--json-errors", *args, **kwargs)
        self.assertEqual((proc.returncode, proc.stdout), (status, b""), args)
        self.assertNotIn(b"\x1b", proc.stderr)
        error = json.loads(proc.stderr)
        self.assertEqual(error["code"], code, (args, error))
        self.assertTrue(error["message"])

    def test_documented_example_reproduces_the_saved_grid_and_benchmark(self):
        args = ("animate", "Glyphbolt", "--effect", "waves,beams", "--width", "9", "--height", "3",
                "--text-anchor", "s", "--frames", "9", "--fps", "12", "--seed", "7", "--colour", "rgb")
        self.assertEqual(self.ok(*args, "--record", self.path), b"")
        self.assertEqual(self.path.read_bytes(), Path("examples/bolt.gbr").read_bytes())
        self.assertEqual(self.ok("replay", self.path, "--colour", "rgb"), self.ok(*args))
        self.assertEqual(self.ok("replay", self.path, "--no-colour"), Path("benchmarks/replay.txt").read_bytes())

    def test_save_once_and_replay_without_the_original_text_or_plugin(self):
        plugin = self.folder / "local.effect"
        plugin.write_bytes(Path("examples/arc.effect").read_bytes())
        source = self.folder / "source"
        source.write_text("\x1b[38;2;100;20;240;44mA界e\u0301 \x1b[0m!\nB")
        args = ("animate", "--input", source, "--plugin", plugin, "--fx-rise", "3", "--seed", "7",
                "--preserve-colour", "--width", "9", "--height", "4", "--text-anchor", "s",
                "--viewport", "12x6", "--canvas-anchor", "se", "--frames", "9", "--loops", "2", "--fps", "59")
        rgb = self.ok(*args, "--colour", "rgb")
        still = self.ok(*args, "--snapshot", "7", "--format", "svg")
        for name in NAMES:
            path = self.folder / (Path(name).name + ".gbr")
            self.assertEqual(self.ok(*args, "--record", path, name=name), b"")
        blob = (self.folder / "gbolt.gbr").read_bytes()
        self.assertEqual(blob, (self.folder / "glyphbolt.gbr").read_bytes())
        self.assertNotIn(b"local.effect", blob)
        self.assertEqual(durations(blob), [(i + 1) * 10**6 // 59 - i * 10**6 // 59 for i in range(18)])
        source.unlink()
        plugin.unlink()
        self.path.write_bytes(blob)
        for name in NAMES:
            self.assertEqual(self.ok("replay", self.path, "--colour", "rgb", name=name), rgb)
            self.assertEqual(self.ok("replay", self.path, "--snapshot", "7", "--format", "svg", name=name), still)
            plain = self.ok("replay", self.path, data=None, preexec_fn=lambda: os.close(0), name=name)
            self.assertNotIn(b"\x1b", plain)
            self.assertEqual(plain.count(b"\n"), 6 * 18)
            self.assertIn("界e\u0301".encode(), plain)
            self.assertEqual(self.ok("replay", self.path, "--frames", "3", "--fps", "1", "--no-newline",
                                     name=name), b"\n".join(plain.split(b"\n")[:18]))

    def test_separate_regional_indicators_keep_their_cell_boundaries(self):
        for text in ("🇺\u200b🇸", "\x1b[31m🇺\u200b\x1b[32m🇸"):
            args = ("animate", text, "--preserve-colour", "--frames", "2", "--colour", "rgb")
            live = self.ok(*args)
            self.assertIn("\u200b".encode(), live)
            self.assertEqual(self.ok(*args, "--record", self.path, "--overwrite"), b"")
            self.assertEqual(self.ok("replay", self.path, "--colour", "rgb"), live)
            self.assertEqual(self.ok("replay", self.path, "--snapshot", "1"), "🇺\u200b🇸\n".encode())

    def test_record_timed_drawing_and_seeded_simulations(self):
        script = self.folder / "art.draw"
        script.write_text("text 0 0 e A\nrefresh 33\ntext 1 0 e B\nrefresh 47\n")
        for args, times in (
            (("draw", "--input", script, "--play", "--loops", "2"), [33000, 47000] * 2),
            (("draw", "--input", script, "--step-ms", "11"), [11000] * 2),
            (("simulate", "fire", "--seed", "9", "--width", "31", "--height", "8",
              "--frames", "3", "--fps", "30"), [33333, 33333, 33334]),
            (("simulate", "drip", "--seed", "5", "--width", "41", "--height", "12",
              "--frames", "4", "--fps", "24"), [41666, 41667, 41667, 41666]),
        ):
            with self.subTest(args=args):
                self.assertEqual(self.ok(*args, "--record", self.path, "--overwrite"), b"")
                self.assertEqual(durations(self.path.read_bytes()), times)
                for colour in ("none", "rgb"):
                    self.assertEqual(self.ok("replay", self.path, "--colour", colour),
                                     self.ok(*args, "--colour", colour))
        self.error("output_error", "draw", "--play", "--input", script, "--record", script, "--overwrite", status=1)
        self.assertIn("refresh 33", script.read_text())

    def test_image_playback_records_composited_frames_and_scaled_delays(self):
        for files, data, flags, times in (
            ((), gif(), ("--speed", "200"), [20000, 20000]),
            ((), apng(), ("--speed", "300"), [16666, 16667, 16666, 16667]),
            ((FLIGHT,), b"", ("--frames", "4", "--fps", "24"), [41666, 41667, 41667, 41666]),
            ((WEBP,), b"", ("--loops", "1", "--fps", "1000"), [1000, 1000]),
        ):
            args = ("image", *files, "--play", "--width", "24", "--colour", "256", "--quantise", "din99d", *flags)
            expected = self.ok(*args, data=data)
            self.assertEqual(self.ok(*args, "--record", self.path, "--overwrite", data=data), b"")
            self.assertEqual(durations(self.path.read_bytes()), times)
            self.assertEqual(self.ok("replay", self.path, "--colour", "256"), expected)
        before = self.path.read_bytes()
        self.error("invalid_image", "image", "--play", "--record", self.path, "--overwrite", data=apng(corrupt=True))
        self.assertEqual(self.path.read_bytes(), before)

    def test_slideshow_uses_painted_frames_labels_and_protects_the_full_input_list(self):
        paths = [self.folder / n for n in ("first.png", "界.svg")]
        paths[0].write_bytes(Path("examples/ridge.png").read_bytes())
        paths[1].write_bytes(Path("examples/beacon.svg").read_bytes())
        listing = self.folder / "list"
        listing.write_text("".join(str(path) + "\n" for path in paths))
        args = ("image", "--files-from", listing, "--slideshow-ms", "123", "--loops", "2", "--frames", "3",
                "--width", "36", "--frame", "--centre-x", "--centre-y", "--labels", "--margin", "1",
                "--colour", "rgb")
        expected = self.ok(*args)
        self.assertEqual(self.ok(*args, "--record", self.path), b"")
        self.assertEqual(durations(self.path.read_bytes()), [123000] * 3)
        self.assertEqual(self.ok("replay", self.path, "--colour", "rgb"), expected)
        for path in [listing, *paths]:
            before = path.read_bytes()
            self.error("output_error", *args, "--record", path, "--overwrite", status=1)
            self.assertEqual(path.read_bytes(), before)

    def test_palette_and_plain_capture_are_explicit(self):
        args = ("animate", "Glyphbolt", "--effect", "waves,beams", "--frames", "12", "--seed", "7")
        for mode in ("16", "256", "rgb", "none"):
            direct = self.ok(*args, "--colour", mode)
            self.assertEqual(self.ok(*args, "--colour", mode, "--record", self.path, "--overwrite"), b"")
            self.assertEqual(self.ok("replay", self.path, "--colour", mode), direct)
            if mode == "none":
                self.assertEqual(self.ok("replay", self.path, "--colour", "rgb"), direct)
        target = self.folder / "first.txt"
        self.assertEqual(self.ok("replay", self.path, "--snapshot", "11", "--output", target, "--no-newline"), b"")
        self.assertEqual(target.read_bytes(), b"Glyphbolt")

    def test_seeded_shuffle_sorts_names_and_keeps_each_clip_in_order(self):
        paths = ("a.gbr", "b space.gbr", "c.gbr", "界.gbr")
        for i in (3, 1, 0, 2):
            letter = bytes([97 + i])
            (self.folder / paths[i]).write_bytes(recording(letter, letter.upper()))
        (self.folder / "other.txt").write_bytes(b"ignored")
        (self.folder / "sub").mkdir()
        (self.folder / "sub/other.gbr").write_bytes(b"ignored")
        args = ("replay", "--shuffle", self.folder)
        self.assertEqual(self.ok(*args), b"c\nC\nb\nB\na\nA\nd\nD\n")
        order = b"b\nB\nc\nC\na\nA\nd\nD\n"
        for name in NAMES:
            self.assertEqual(self.ok(*args, "--seed", "7", name=name), order)
            self.assertEqual(self.ok(*args, "--seed", "7", "--frames", "3", name=name), order[:6])
            self.assertEqual(self.ok(*args, "--seed", "7", "--snapshot", "5", name=name), b"A\n")
        self.error("invalid_arguments", *args, "--snapshot", "8")
        # No prefix can escape when a different file in the list is corrupt.
        self.path.write_bytes(recording(b"first", b"\x1b]52;X\a"))
        self.error("invalid_recording", *args, "--frames", "1")
        self.error("invalid_recording", *args, "--snapshot", "0")

    def test_malformed_recordings_never_emit_a_frame_or_partial_file(self):
        output = self.folder / "out"
        for text in [b"\x1b[2J", b"\xc2\x9b", b"\t", b"a\rb", b"\0", b"\xf0\xff",
                     "\u202e".encode(), "界".encode()]:
            self.path.write_bytes(recording(b"A", text, width=1))
            self.error("invalid_recording", "replay", self.path, "--frames", "1", "--colour", "rgb")
            self.error("invalid_recording", "replay", self.path, "--snapshot", "0", "--output", output)
            self.assertFalse(output.exists())
        good = recording(b"AB")
        for data in (b"", b"\x1b[31mHello", good[:-1], good + b"x", b"GBR2" + good[4:]):
            self.path.write_bytes(data)
            self.error("invalid_recording", "replay", self.path)

    def test_symlinks_special_files_unsafe_names_and_overwrite_aliases(self):
        clips = self.folder / "clips"
        clips.mkdir()
        self.error("invalid_input", "replay", "--shuffle", clips)
        path = clips / "item.gbr"
        self.path.write_bytes(recording(b"OK"))
        path.symlink_to(self.path)
        self.error("invalid_input", "replay", path)
        self.error("invalid_input", "replay", "--shuffle", clips)
        self.error("output_error", "animate", "X", "--record", path, "--overwrite", status=1)
        path.unlink()
        os.mkfifo(path)
        self.error("invalid_input", "replay", path)
        self.error("invalid_input", "replay", "--shuffle", clips)
        path.unlink()
        path.hardlink_to(self.path)
        link = self.folder / "link"
        link.symlink_to(clips)
        for suffix in ("", "/", "/."):
            self.error("invalid_input", "replay", "--shuffle", str(link) + suffix)
        for arg in [(self.path,), ("--shuffle", clips)]:
            self.error("output_error", "replay", *arg, "--snapshot", "0", "--output", self.path, "--overwrite", status=1)
        self.error("output_exists", "animate", "X", "--record", path, status=1)
        self.assertEqual(self.path.read_bytes(), recording(b"OK"))
        source = self.folder / "text"
        source.write_text("keep")
        alias = self.folder / "alias"
        alias.hardlink_to(source)
        self.error("output_error", "animate", "--input", source, "--record", alias, "--overwrite", status=1)
        self.assertEqual(alias.read_bytes(), b"keep")
        plugin = self.folder / "source.effect"
        data = Path("examples/arc.effect").read_bytes()
        plugin.write_bytes(data)
        alias.unlink()
        alias.hardlink_to(plugin)
        for output in (plugin, alias):
            self.error("output_error", "animate", "X", "--plugin", plugin, "--record", output, "--overwrite", status=1)
            self.assertEqual(output.read_bytes(), data)
        for name in (b"\x1b]52;X.gbr", b"\xff.gbr", b"..\\name.gbr"):
            raw = os.path.join(os.fsencode(clips), name)
            with open(raw, "wb") as member:
                member.write(recording(b"X"))
            self.error("invalid_input", "replay", "--shuffle", clips)
            os.unlink(raw)

    def test_total_byte_cell_frame_and_directory_limits_hold_even_for_snapshots(self):
        args = ("replay", "--shuffle", self.folder, "--snapshot", "0")
        with self.path.open("wb") as stream:
            stream.truncate(16 * 1024**2 + 1)
        self.error("recording_limit", "replay", self.path)
        self.path.write_bytes(struct.pack("<4sIII", b"GBR1", 4096, 256, 129))
        self.error("recording_limit", *args)
        self.path.write_bytes(struct.pack("<4sIII", b"GBR1", 1, 1, 65536) + struct.pack("<II", 1000, 0) * 65536)
        self.assertEqual(self.ok("replay", self.path, "--snapshot", "65535"), b"\n")
        (self.folder / "more.gbr").write_bytes(recording(b"x"))
        self.error("recording_limit", *args)
        self.path.unlink()
        for i in range(63):
            (self.folder / f"{i}.gbr").write_bytes(recording(b"x"))
        self.assertEqual(self.ok(*args), b"x\n")
        self.path.write_bytes(recording(b"y"))
        self.error("recording_limit", *args)
        self.path.unlink()
        for i in range(192):
            (self.folder / str(i)).touch()
        self.assertEqual(self.ok(*args), b"x\n")
        (self.folder / "extra").touch()
        self.error("recording_limit", *args)

    def test_invalid_modes_fail_before_reading_stdin_or_opening_outputs(self):
        save = ("--record", self.path)
        for args in (("replay",), ("replay", "-"), ("replay", "--shuffle"), ("replay", "x", "y"),
                     ("replay", "x", "--seed", "0"), ("replay", "x", "--effect", "waves"),
                     ("replay", "x", "--continuous"), ("replay", "x", "--width", "80"),
                     ("replay", "x", "--frames", "65537"), ("replay", "x", "--frames", "1", "--snapshot", "0"),
                     ("replay", "x", "--format", "png"), ("replay", "x", "--output", self.path),
                     ("replay", "x", "--alternate-screen"), ("replay", "x", "--hold-ms", "10"),
                     ("animate", *save, "--output", "x"), ("animate", "--output", "x", *save),
                     ("animate", *save, "--frames", "65537"), ("animate", *save, "--picker"),
                     ("animate", *save, "--no-newline"), ("animate", *save, "--snapshot", "0"),
                     ("draw", *save), ("draw", "--repl", *save), ("simulate", "fire", *save, "--interactive"),
                     ("draw", "--play", *save, "--output", "x"), ("draw", "--step-ms", "22", *save, "--snapshot", "0"),
                     ("simulate", "fire", *save, "--continuous"), ("simulate", "drip", *save, "--frames", "65537"),
                     ("animate", *save, "--format", "gif"), ("animate", *save, "--plays", "2"),
                     ("replay", "x", "--format", "webp"), ("replay", "x", "--format", "gif", "--snapshot", "0"),
                     ("image", "--play", *save, "--format", "webp"), ("image", "--play", *save, "--clear"),
                     ("image", "--play", *save, "--polite", "on"), ("image", "--play", *save, "--relative", "on"),
                     ("image", "--play", *save, "--watch"), ("image", "--slideshow-ms", "100", *save, "--links"),
                     ("animate", *save, "--continuous"), ("image", *save), ("image", "--play", *save, "--format", "svg")):
            self.error("invalid_arguments", *args, data=None, preexec_fn=lambda: os.close(0))
        self.assertFalse(self.path.exists())
        self.error("input_error", "replay", self.folder / "absent\x1b[2J", status=1)

    def test_early_pipe_closure_and_write_error(self):
        self.path.write_bytes(recording(*([b"Glyphbolt"] * 16000)))
        self.assertEqual(self.ok("replay", self.path, preexec_fn=lambda: os.close(1)), b"")
        with subprocess.Popen(["./gbolt", "replay", self.path], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            try:
                self.assertEqual(proc.stdout.read(9), b"Glyphbolt")
                proc.stdout.close()
                self.assertEqual(proc.wait(timeout=4), 0)
                self.assertEqual(proc.stderr.read(), b"")
            finally:
                if proc.poll() is None:
                    proc.kill()
        if Path("/dev/full").exists():
            with open("/dev/full", "wb") as full:
                result = run("./glyphbolt", "replay", self.path, "--json-errors", stdout=full)
            self.assertEqual((result.returncode, json.loads(result.stderr)["code"]), (1, "output_error"))

    def test_help_and_both_completion_scripts(self):
        self.assertIn(b"replay FILE", self.ok("--help"))
        for command in ("image", "animate"):
            self.assertIn(b"--record FILE", self.ok(command, "--help"))
        help_text = self.ok("replay", "--help")
        self.assertIn(b"--shuffle", help_text)
        for shell in ("bash", "zsh"):
            script = self.ok("completions", shell)
            self.assertIn(b"replay)", script)
            for flag in set(re.findall(rb"--[a-z-]+", help_text)):
                self.assertIn(flag, script)


class RecordingTerminal(PlaybackTerminal, unittest.TestCase):
    def setUp(self):
        super().setUp()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder / "a.gbr"

    def test_recording_is_silent_even_on_a_small_tty_then_replay_checks_fit(self):
        result = self.terminal("./gbolt", "Glyphbolt!", "--frames", "1", "--record", self.path)
        self.assertEqual(result, (0, b"", b""))
        status, out, err = self.terminal("./gbolt", self.path, command="replay")
        self.assertEqual((status, out, json.loads(err)["code"]), (2, b"", "layout_error"))
        self.assertEqual(self.terminal("./gbolt", self.path, term="dumb", command="replay"), (0, b"Glyphbolt!\r\n", b""))
        status, out, err = self.terminal("./gbolt", self.path, "--snapshot", "0", "--format", "png", command="replay")
        self.assertEqual((status, out, json.loads(err)["code"]), (2, b"", "invalid_arguments"))

    def test_replay_interrupt_resize_and_preflight_restore_the_screen(self):
        self.path.write_bytes(recording(b"first", b"second", delay=100000))
        damaged = self.folder / "bad.gbr"
        damaged.write_bytes(b"\x1b[?25l")
        status, out, err = self.terminal("./gbolt", "--shuffle", self.folder, command="replay")
        self.assertEqual((status, out, json.loads(err)["code"]), (2, b"", "invalid_recording"))
        damaged.unlink()
        for action in (signal.SIGINT, "shrink"):
            status, out, err = self.terminal("./gbolt", self.path, "--alternate-screen", command="replay", action=action)
            self.assertTrue(out.startswith(ENTER + b"\x1b[H" + HIDE))
            self.assertTrue(out.endswith(RESTORE + LEAVE))
            if action == "shrink":
                self.assertEqual((status, json.loads(err)["code"]), (2, "layout_error"))
            else:
                self.assertIn(status, (-action, 128 + action))
                self.assertEqual(err, b"")

    def test_replay_resumes_after_the_shell_and_restores_the_screen(self):
        self.path.write_bytes(recording(b"first", b"last", delay=120000))
        status, out, err = self.terminal("./gbolt", self.path, "--alternate-screen",
                                         command="replay", action="suspend")
        self.assertEqual((status, err), (0, b""))
        self.assertIn(RESTORE + LEAVE + b"$ fg\r\n" + ENTER, out)
        self.assertIn(b"last", out.split(b"$ fg")[-1])
        self.assertTrue(out.endswith(RESTORE + LEAVE))

    def test_resize_must_still_fit_the_previous_clip_before_a_narrower_redraw(self):
        self.path.write_bytes(recording(b"Glyphbolt", width=9, delay=100000))
        (self.folder / "b.gbr").write_bytes(recording(b"X", width=1))
        status, out, err = self.terminal("./gbolt", "--shuffle", self.folder, "--seed", "0",
                                         "--alternate-screen", command="replay", action="shrink")
        self.assertEqual((status, json.loads(err)["code"]), (2, "layout_error"))
        self.assertTrue(out.endswith(b"Glyphbolt" + RESTORE + LEAVE))

    def test_mixed_height_shuffle_clears_stale_rows_in_one_terminal_session(self):
        self.path.write_bytes(recording(b"TALL", height=3))
        (self.folder / "b.gbr").write_bytes(recording(b"short", height=1))
        args = ("--shuffle", self.folder, "--alternate-screen")
        for seed, shrinking in ((0, True), (2, False)):
            status, out, err = self.terminal("./glyphbolt", *args, "--seed", str(seed), command="replay")
            self.assertEqual((status, err), (0, b""))
            for control in (HIDE, ENTER, RESTORE, LEAVE):
                self.assertEqual(out.count(control), 1)
            self.assertEqual(out.index(b"TALL") < out.index(b"short"), shrinking)
            self.assertEqual(out.count(CLEAR), 6 if shrinking else 4)
            if shrinking:
                self.assertTrue(out.endswith(b"short" + RESTORE + LEAVE))
            self.assertTrue(out.endswith(RESTORE + LEAVE))
