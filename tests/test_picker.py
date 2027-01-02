"""Keyboard, frame and terminal contracts of the opt-in text effect picker."""

from contextlib import contextmanager
import fcntl
import json
import os
import select
import signal
import subprocess
import termios
import time
import unittest

from test_animate import EFFECTS, ENTER, HIDE, LEAVE, NAMES, PlaybackTerminal, invoke, resize


OPEN = ENTER + HIDE + b"\x1b[?2004h"
CLOSE = b"\x1b[?2004l\x1b[?25h" + LEAVE
UP, DOWN, RIGHT, LEFT = (b"\x1b[" + x for x in (b"A", b"B", b"C", b"D"))
HOME, END = b"\x1b[H", b"\x1b[F"
PASTE, DONE = b"\x1b[200~", b"\x1b[201~"


class PickerTests(PlaybackTerminal, unittest.TestCase):
    def setUp(self):
        super().setUp()
        resize(self.slave, 16, 64)
        self.env = dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor", NO_COLOR="")

    def restored(self):
        self.assertEqual(termios.tcgetattr(self.slave), self.original)
        self.assertEqual(fcntl.fcntl(self.slave, fcntl.F_GETFL), self.flags)

    @contextmanager
    def picker(self, name, *args, no_color=""):
        with subprocess.Popen(
            [name, "animate", "--picker", "--json-errors", *args],
            env=dict(self.env, NO_COLOR=no_color), stdin=self.slave, stdout=self.slave,
            stderr=subprocess.PIPE, preexec_fn=os.setpgrp,
        ) as proc:
            self.proc = proc
            try:
                first = self.read(b" quit")
                self.assertTrue(first.startswith(OPEN))
                self.assertFalse(termios.tcgetattr(self.slave)[3] & (termios.ECHO | termios.ICANON))
                yield first
                self.assertIsNotNone(proc.poll(), "picker did not exit")
                self.assertEqual(proc.stderr.read(), b"")
                self.restored()
            finally:
                if proc.poll() is None:
                    proc.kill()

    def read(self, marker):
        data = bytearray()
        until = time.monotonic() + 3
        while time.monotonic() < until:
            if select.select([self.master], [], [], 0.02)[0]:
                data.extend(os.read(self.master, 65536))
                if marker and marker in data:
                    return bytes(data)
            elif self.proc.poll() is not None:
                self.assertIsNone(marker, data[-256:])
                return bytes(data)
        self.fail(f"timeout waiting for {marker!r} after {data[-256:]!r}")

    def send(self, keys, marker=b" quit"):
        os.write(self.master, keys)
        return self.read(marker)

    def finish(self, keys=b"q", expected=b""):
        data = self.send(keys, None)
        self.assertEqual(self.proc.returncode, 0)
        self.assertEqual(data.split(CLOSE)[1:], [expected.replace(b"\n", b"\r\n")])

    def test_explicit_only_and_requires_both_terminal_streams_before_reading(self):
        for name in NAMES:
            literal = invoke(name, "--frames", "1", "--", "--picker")
            self.assertEqual((literal.returncode, literal.stdout, literal.stderr), (0, b"--picker\n", b""))
            for stdin, stdout, term in (
                (subprocess.PIPE, self.slave, "xterm"), (self.slave, subprocess.PIPE, "xterm"),
                (self.slave, self.slave, "dumb"), (self.slave, self.slave, ""),
            ):
                # Leave the input pipe open without writing a byte.
                with subprocess.Popen(
                    [name, "animate", "--picker", "--input", "missing", "--json-errors"],
                    env=dict(self.env, TERM=term), stdin=stdin, stdout=stdout, stderr=subprocess.PIPE,
                ) as proc:
                    try:
                        self.assertEqual(proc.wait(timeout=2), 2)
                    finally:
                        if proc.poll() is None:
                            proc.kill()
                    if proc.stdout:
                        self.assertEqual(proc.stdout.read(), b"")
                    error = json.loads(proc.stderr.read())
                    self.assertEqual(error["code"], "invalid_arguments")
                    self.assertIn("--snapshot", error["message"])
            result = subprocess.run([name, "animate", "--json-errors"], stdin=self.slave,
                                    stdout=self.slave, stderr=subprocess.PIPE, timeout=2)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Supply text", json.loads(result.stderr)["message"])
            self.assertFalse(select.select([self.master], [], [], 0)[0])
            self.restored()

    def test_rejects_playback_flags_and_too_small_windows_before_entering(self):
        for flags in [("--picker",), ("--snapshot", "0"), ("--effect", "slide,pour"),
                      ("--effect", "random"), ("--loops", "1"), ("--continuous",),
                      ("--hold-ms", "10"), ("--alternate-screen",), ("--list-effects",),
                      ("--output", "unused"), ("--format", "svg")]:
            result = invoke("./gbolt", "--picker", "--json-errors", *flags)
            self.assertEqual((result.returncode, result.stdout), (2, b""), flags)
            error = json.loads(result.stderr)
            self.assertEqual(error["code"], "invalid_arguments")
            self.assertNotIn("terminal stdin", error["message"])
        result = subprocess.run(["./gbolt", "text", "--picker"], capture_output=True, timeout=2)
        self.assertEqual((result.returncode, result.stdout), (2, b""))
        self.assertIn(b"animate", result.stderr)
        for rows, cols, args in ((8, 39, ()), (7, 40, ()), (9, 40, ("--height", "5"))):
            resize(self.slave, rows, cols)
            result = subprocess.run(["./gbolt", "animate", "--picker", "--json-errors", *args],
                                    stdin=self.slave, stdout=self.slave, env=self.env,
                                    stderr=subprocess.PIPE, timeout=2)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stderr)["code"], "layout_error")
            self.assertFalse(select.select([self.master], [], [], 0)[0])
            self.restored()

    def test_catalogue_wrap_frame_limits_and_selected_frame_matches_cli(self):
        args = ("--input", "benchmarks/banner.txt", "--frames", "31", "--width", "40",
                "--height", "9", "--text-anchor", "s", "--seed", "7", "--colour", "rgb")
        snapshot = invoke("./glyphbolt", *args, "--effect", "thunderstorm", "--snapshot", "16")
        self.assertEqual((snapshot.returncode, snapshot.stderr), (0, b""))
        for name in NAMES:
            with self.picker(name, *args) as first:
                self.assertIn(b"wipe", first)
                self.assertIn(b"Frame 15  [0..30]", first)
                self.assertIn(EFFECTS[-1].encode(), self.send(UP))
                self.assertIn(b"wipe", self.send(DOWN))
                self.assertIn(b"Frame 0 ", self.send(HOME + LEFT))
                self.assertIn(b"Frame 30 ", self.send(END + RIGHT))
                self.assertIn(b"Frame 16 ", self.send(UP + LEFT * 14))
                self.finish(b"\r", snapshot.stdout)

    def test_every_effect_in_a_compact_preview_and_queued_selection_before_enter(self):
        resize(self.slave, 8, 40)
        args = ("A界e\u0301", "--width", "8", "--frames", "31", "--seed", "7", "--no-colour")
        with self.picker("./glyphbolt", *args) as first:
            page = first
            for i, name in enumerate(EFFECTS):
                self.assertIn(f"{i + 1}/{len(EFFECTS)}  [{name}]".encode(), page)
                self.assertIn(b"Frame 15  [0..30]", page)
                page = self.send(DOWN)
            self.assertIn(b"[wipe]", page)
            expected = invoke("./gbolt", *args, "--effect", "rain", "--snapshot", "16")
            self.assertEqual(expected.returncode, 0)
            self.finish(DOWN * 5 + RIGHT + b"\r", expected.stdout)

    def test_ascii_prompt_and_bracketed_paste_stay_text(self):
        with self.picker("./gbolt", "界", "--frames", "1", "--ascii", "--no-colour") as first:
            self.assertTrue(first.isascii())
            reply = self.send(b"e\x15" + PASTE + "q界e\u0301".encode() + DONE, b" discard")
            self.assertIn(b"Text  q??|", reply)
            self.assertTrue(reply.isascii())
            self.send(b"\r")
            self.finish(b"\r", b"q??\n")

    def test_frame_one_default_sample_and_cancelling_have_no_hidden_output(self):
        for key in (b"q", b"\x1b", b"e\x03", b"\x04"):
            with self.picker("./gbolt", "--frames", "1", no_color="1") as first:
                self.assertIn(b"Frame 0  [0..0]", first)
                self.assertIn(b"Glyphbolt", first)
                self.assertNotRegex(first, rb"\x1b\[[0-9;]*m")
                self.finish(key)
        with self.picker("./glyphbolt", "--frames", "1", "--no-newline"):
            self.finish(b"\r", b"Glyphbolt")

    def test_edit_graphemes_and_apply_the_same_filters_and_gradient(self):
        args = ("--frames", "7", "--effect", "sweep", "--width", "14", "--filter", "border",
                "--gradient", "#33aaff,#ffc466", "--colour", "rgb")
        with self.picker("./gbolt", "Before", *args):
            self.assertIn(b"Before|", self.send(b"e", b" discard"))
            self.send(b"\x15" + "a界e\u0301👩‍🚀".encode(), b" discard")
            draft = self.send(b"\x7f\x7f" + HOME + RIGHT + b"b", b" discard")
            self.assertIn("ab|界".encode(), draft)
            self.assertNotIn(b"Frame ", draft)
            self.send(b"\r")
            self.send(END)
            expected = invoke("./glyphbolt", "ab界", *args, "--snapshot", "6")
            self.assertEqual(expected.returncode, 0)
            self.finish(b"\r", expected.stdout)

    def test_bad_draft_or_paste_is_recoverable_and_never_runs_controls(self):
        text = "\x1b]0;hidden\x07Original\x1b[2J"
        with self.picker("./glyphbolt", text, "--frames", "1", "--no-colour", "--width", "9",
                         "--height", "1") as first:
            self.assertNotIn(b"hidden", first)
            self.assertEqual(first.count(b"\x1b[2J"), 1)
            self.assertIn(b"Text  |", self.send(b"e", b" discard"))
            self.assertIn(b"Enter visible text", self.send(b"\r", b" discard"))
            for invalid in (b"x" * 1025, b"q\r\x1b[2J", b"\xff", "\u202e".encode()):
                reply = self.send(PASTE + invalid + DONE, b" discard")
                self.assertIn(b"1024 bytes", reply)
                self.assertNotIn(b"\x1b[2J", reply)
                self.assertNotIn(invalid, reply)
            reply = self.send(b"\x1b]0;unsafe\x07" + PASTE + b"tenletters" + DONE, b" discard")
            self.assertNotIn(b"unsafe", reply)
            self.assertIn(b"Shorten it", self.send(b"\r", b" discard"))
            self.send(b"\x1b")
            self.finish(b"\r", b"Original\n")

    def test_play_pause_direct_seek_work_limit_and_resize_recovery(self):
        resize(self.slave, 9, 40)
        with self.picker("./gbolt", "X", "--frames", "1000000", "--height", "4", "--width", "40",
                         "--effect", "orbittingvolley", "--no-colour") as first:
            self.assertIn(b"Frame 500000  [0..999999]", first)
            self.send(b" ", b"Too large to play")
            self.assertIn(b"Frame 999999 ", self.send(END))
            resize(self.slave, 6, 28)
            self.read(b"Resize to 40x9")
            resize(self.slave, 12, 54)
            self.assertIn(b"Frame 999999 ", self.read(b" quit"))
            self.finish(b"\r", b"X\n\n\n\n")
        with self.picker("./glyphbolt", "Bolt", "--frames", "5", "--fps", "5", "--no-colour"):
            self.send(HOME + b" ", b"Space pause")
            self.send(b" ", b"Space play")
            self.send(END + b" ", b"Space pause")
            self.read(b"Frame 4 ")
            self.finish(b"\r", b"Bolt\n")

    def test_suspend_while_writing_keeps_the_draft(self):
        with self.picker("./glyphbolt", "Bolt"):
            termios.tcflow(self.slave, termios.TCOOFF)
            try:
                os.write(self.master, b"e!")
                time.sleep(0.15)
                self.proc.send_signal(signal.SIGTSTP)
                self.wait_cooked()
            finally:
                termios.tcflow(self.slave, termios.TCOON)
            self.wait_stopped()
            self.read(CLOSE)
            self.proc.send_signal(signal.SIGCONT)
            self.assertIn(b"Bolt!|", self.read(b" discard"))
            self.finish(b"\x03")

    def wait_cooked(self):
        until = time.monotonic() + 1
        while time.monotonic() < until and termios.tcgetattr(self.slave) != self.original:
            time.sleep(0.005)
        self.assertEqual(termios.tcgetattr(self.slave), self.original)

    def test_blocked_write_still_accepts_cancel_and_preserves_other_keys(self):
        for cancel in (False, True):
            with self.picker("./gbolt", "Bolt"):
                termios.tcflow(self.slave, termios.TCOOFF)
                try:
                    os.write(self.master, b"e!")
                    time.sleep(0.15)
                    os.write(self.master, b"\x03" if cancel else b"?")
                    if cancel:
                        self.wait_cooked()
                finally:
                    termios.tcflow(self.slave, termios.TCOON)
                if cancel:
                    self.assertTrue(self.read(None).endswith(CLOSE))
                    self.assertIn(self.proc.returncode, (-signal.SIGINT, 130))
                else:
                    self.read(b"Bolt!?|")
                    self.finish(b"\x03")

    def test_incomplete_alt_key_recovers_without_expiring_paste(self):
        with self.picker("./glyphbolt", "Bolt"):
            self.send(b"e", b" discard")
            os.write(self.master, b"\x1b]")
            time.sleep(0.45)
            self.assertIn(b"Bolt!|", self.send(b"!", b" discard"))
            os.write(self.master, PASTE + b"Sample")
            time.sleep(0.45)
            self.assertIn(b"Bolt!Sampleq|", self.send(b"q" + DONE, b" discard"))
            self.finish(b"\x03")

    def wait_stopped(self):
        until = time.monotonic() + 2
        while time.monotonic() < until:
            pid, status = os.waitpid(self.proc.pid, os.WUNTRACED | os.WNOHANG)
            if pid:
                self.assertTrue(os.WIFSTOPPED(status))
                return
            time.sleep(0.005)
        self.fail("picker did not suspend")

    def test_suspend_restores_cooked_mode_and_resume_repaints_the_draft(self):
        with self.picker("./glyphbolt", "Bolt"):
            self.send(b"e!", b" discard")
            self.proc.send_signal(signal.SIGTSTP)
            self.wait_stopped()
            self.assertTrue(self.read(CLOSE).endswith(CLOSE))
            self.restored()
            os.write(self.slave, b"$ fg\n")
            self.proc.send_signal(signal.SIGCONT)
            resumed = self.read(b" discard")
            self.assertIn(b"$ fg\r\n" + OPEN, resumed)
            self.assertIn(b"Bolt!|", resumed)
            self.finish(b"\x03")

    def test_terminal_io_errors_restore_input_before_diagnostics(self):
        # TTY descriptors can still have the wrong access mode.
        for mode, code in ((os.O_WRONLY, "input_error"), (os.O_RDONLY, "output_error")):
            bad = os.open(os.ttyname(self.slave), mode | os.O_NOCTTY)
            self.addCleanup(os.close, bad)
            with subprocess.Popen(
                ["./gbolt", "animate", "--picker", "--json-errors"], env=self.env,
                stdin=bad if mode == os.O_WRONLY else self.slave,
                stdout=bad if mode == os.O_RDONLY else self.slave, stderr=subprocess.PIPE,
            ) as proc:
                self.proc = proc
                try:
                    if mode == os.O_WRONLY:
                        self.read(b" quit")
                        self.assertTrue(self.send(b"q", None).endswith(CLOSE))
                    self.assertEqual(proc.wait(timeout=2), 1)
                    self.assertEqual(json.loads(proc.stderr.read())["code"], code)
                    self.restored()
                finally:
                    if proc.poll() is None:
                        proc.kill()

    def test_external_interruptions_restore_screen_cursor_paste_and_input(self):
        for sig in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM):
            with self.picker("./gbolt", "Signal"):
                self.proc.send_signal(sig)
                self.assertTrue(self.read(None).endswith(b"\x1b[0m" + CLOSE))
                self.assertIn(self.proc.returncode, (-sig, 128 + sig))

    def test_slow_terminal_restores_before_print_or_quit(self):
        for keys, expected in ((b"e!\r\r", b"Bolt!\r\n"), (b"q", b"")):
            with self.picker("./glyphbolt", "Bolt", "--frames", "1", "--no-colour"):
                termios.tcflow(self.slave, termios.TCOOFF)
                try:
                    os.write(self.master, keys)
                    time.sleep(1.5)
                finally:
                    termios.tcflow(self.slave, termios.TCOON)
                data = self.read(None)
                self.assertEqual(data.split(CLOSE)[1:], [expected])
                self.assertEqual(self.proc.returncode, 0)

    def test_ctrl_c_cancels_a_blocked_selection(self):
        with self.picker("./gbolt", "Bolt", "--frames", "1"):
            termios.tcflow(self.slave, termios.TCOOFF)
            try:
                os.write(self.master, b"\r")
                time.sleep(0.1)
                os.write(self.master, b"\x03")
                self.wait_cooked()
            finally:
                termios.tcflow(self.slave, termios.TCOON)
            self.assertTrue(self.read(None).endswith(CLOSE))
            self.assertIn(self.proc.returncode, (-signal.SIGINT, 130))

    def test_idle_cursor_prefix_recovers_but_split_paste_stays_opaque(self):
        with self.picker("./gbolt", "Bolt"):
            self.send(b"e", b" discard")
            os.write(self.master, b"\x1b[")
            time.sleep(0.45)
            self.assertIn(b"Bolt2027 |", self.send(b"2027 ", b" discard"))
            os.write(self.master, b"\x1b[20")
            time.sleep(0.45)
            self.assertIn(b"Bolt2027 q|", self.send(b"0~q" + DONE, b" discard"))
            self.finish(b"\x03")

    def test_playback_does_not_race_to_catch_up_after_a_stall(self):
        with self.picker("./gbolt", "Bolt", "--frames", "15", "--fps", "10"):
            termios.tcflow(self.slave, termios.TCOOFF)
            try:
                os.write(self.master, b" ")
                time.sleep(0.6)
            finally:
                termios.tcflow(self.slave, termios.TCOON)
            start = time.monotonic()
            self.read(b"Frame 10  ")
            self.assertGreaterEqual(time.monotonic() - start, 0.16)
            self.finish()
