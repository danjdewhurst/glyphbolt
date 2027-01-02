"""Release checks for deterministic frame streams and terminal playback."""

import fcntl
import json
import os
from pathlib import Path
import pty
import re
import select
import signal
import struct
import subprocess
import tempfile
import termios
import time
import unittest


NAMES = ("./glyphbolt", "./gbolt")
HIDE = b"\x1b[?25l"
RESTORE = b"\x1b[0m\x1b[?25h"
ENTER = b"\x1b[?1049h"
LEAVE = b"\x1b[?1049l"
CLEAR = b"\x1b[2K"


def invoke(name, *args, data=b"", **kwargs):
    return subprocess.run(
        [name, "animate", *args], input=data, timeout=4,
        stdout=kwargs.pop("stdout", subprocess.PIPE), stderr=subprocess.PIPE,
        **kwargs,
    )


class AnimationTests(unittest.TestCase):
    def both(self, *args, **kwargs):
        procs = [invoke(name, *args, **kwargs) for name in NAMES]
        for proc in procs:
            self.assertEqual((proc.returncode, proc.stderr), (0, b""), args)
        self.assertEqual(procs[0].stdout, procs[1].stdout)
        return procs[0].stdout

    def error(self, code, *args, status=2, **kwargs):
        for name in NAMES:
            proc = invoke(name, "--json-errors", *args, **kwargs)
            self.assertEqual((proc.returncode, proc.stdout), (status, b""), args)
            error = json.loads(proc.stderr)
            self.assertEqual(error["code"], code, (args, error))
            self.assertTrue(error["message"])
            self.assertNotIn(b"\x1b", proc.stderr)

    def test_help_and_completions(self):
        help_text = self.both("--help")
        self.assertIn(b"wipe", help_text)
        self.assertIn(b"slide", help_text)
        self.assertIn(b"--snapshot", help_text)
        self.assertNotIn(b"\x1b", help_text)
        self.assertIn(b"animate", subprocess.check_output(["./gbolt", "--help"], timeout=3))
        for shell in ("bash", "zsh"):
            script = subprocess.check_output(["./gbolt", "completions", shell], timeout=3)
            self.assertLessEqual(set(re.findall(rb"--[a-z-]+", help_text)),
                                 set(re.findall(rb"--[a-z-]+", script)))
            self.assertIn(b"animate)", script)
            self.assertIn(b"wipe slide", script)
        bash = b'eval "$(./gbolt completions bash)"\n' \
               b'COMP_WORDS=(glyphbolt animate --effect s); COMP_CWORD=3\n' \
               b'_glyphbolt; printf "%s\\n" "$COMPREPLY"\n'
        self.assertEqual(subprocess.check_output(["bash"], input=bash, timeout=3), b"slide\n")

    def test_pipes_are_finite_unpaced_and_plain(self):
        default = self.both(data=b"Hello\n", start_new_session=True)
        self.assertEqual(len(default.splitlines()), 30)
        self.assertTrue(default.endswith(b"Hello\n"))
        self.assertNotRegex(default, rb"[^\x20-\x7e\n]| \n")
        for effect, expected in (
            ("wipe", b"\nG\nGl\nGlyp\nGlyph\nGlyphb\nGlyphbol\nGlyphbolt\nGlyphbolt\n"),
            ("slide", b"\nlt\nbolt\nhbolt\nyphbolt\nlyphbolt\nlyphbolt\nGlyphbolt\nGlyphbolt\n"),
        ):
            opts = ("--effect", effect, "--frames", "9", "--width", "9", "--seed", "7")
            # At 1 fps the process would time out if it slept in a pipe.
            self.assertEqual(self.both(*opts, "--fps", "1", data=b"Glyphbolt"), expected)
            self.assertEqual(self.both(*opts, "--no-newline", "Glyphbolt"), expected[:-1])
            for frame in (0, 4, 8):
                out = self.both(*opts, "--snapshot", str(frame), "Glyphbolt")
                self.assertEqual(out, expected.splitlines(keepends=True)[frame])
        self.assertEqual(self.both("--frames", "1", "--", "--seed"), b"--seed\n")

    def test_seed_and_clock_snapshots_at_display_widths(self):
        # At 29 fps, 500000 us is in frame 14. Indentation is in columns.
        text = "A界é!\nB\tC"
        for seed, expected in (
            ("0", ((7, 7), (17, 17), (38, 38))),
            ("7", ((7, 27), (17, 56), (38, 114))),
            ("42", ((7, 28), (18, 57), (41, 116))),
        ):
            for width, (first, second) in zip((40, 80, 160), expected):
                opts = ("--effect", "slide", "--fps", "29", "--frames", "37", "--seed", seed,
                        "--width", str(width), "--text-anchor", "c")
                frame = self.both(*opts, "--snapshot", "14", text)
                self.assertEqual(frame, (" " * first + "A界é!\n" + " " * second + "B   C\n").encode())
                stream = self.both(*opts, data=text.encode()).splitlines(keepends=True)
                self.assertEqual(len(stream), 74)
                self.assertEqual(frame, b"".join(stream[28:30]))
        self.assertEqual(self.both("--width", "5", "--frames", "1", "--ascii", text), b"A??!\nB   C\n")

    def test_gradient_steps_directions_and_fade_background(self):
        black = b"\x1b[38;2;0;0;0m"
        white = b"\x1b[38;2;255;255;255m"
        grey = b"\x1b[38;2;128;128;128m"
        reset = b"\x1b[0m\n"
        for direction, expected in (
            ("horizontal", black + b"a" + white + b"b" + reset + black + b"c" + white + b"d" + reset),
            ("vertical", black + b"ab" + reset + white + b"cd" + reset),
            ("diagonal", black + b"a" + grey + b"b" + reset + grey + b"c" + white + b"d" + reset),
            ("reverse-diagonal", grey + b"a" + white + b"b" + reset + black + b"c" + grey + b"d" + reset),
        ):
            args = ("--frames", "1", "--width", "2", "--gradient-direction", direction,
                    "--gradient-steps", "3", "--gradient", "#000000,#ffffff", "ab\ncd")
            self.assertEqual(self.both(*args, "--colour", "rgb"), expected)
            self.assertEqual(self.both(*args), b"ab\ncd\n")
        mid = self.both("A", "--frames", "3", "--snapshot", "1", "--colour", "rgb",
                        "--fade-background", "#102030")
        self.assertEqual(mid, b"\x1b[38;2;136;144;152mA\x1b[0m\n")

    def test_16_colour_gradient_snapshots_match_the_stream(self):
        args = ("xy", "--width", "2", "--frames", "5", "--colour", "16",
                "--gradient", "#ff0000,#00ff00")
        for effect in ("wipe", "slide"):
            opts = (*args, "--effect", effect)
            frames = self.both(*opts).splitlines(keepends=True)
            self.assertEqual(frames[-1], b"\x1b[91mx\x1b[92my\x1b[0m\n")
            self.assertEqual(frames[2], self.both(*opts, "--snapshot", "2"))
            self.assertNotIn(b"38;", b"".join(frames))

    def test_input_safety_and_colour_restoration(self):
        text = b"\x1b[2J\x1b[31mA\x1b]52;c;hidden\x07B\x1b[0m\x08C\r\n"
        for effect in ("wipe", "slide"):
            args = ("--effect", effect, "--frames", "7", "--width", "3", "--preserve-colour")
            plain = self.both(*args, data=text)
            self.assertNotRegex(plain, rb"[^ABC\n]")
            self.assertTrue(plain.endswith(b"ABC\n"))
            colour = self.both(*args, "--colour", "256", data=text)
            self.assertEqual(re.sub(rb"\x1b\[[0-9;]+m", b"", colour), plain)
            self.assertTrue(colour.endswith(b"\x1b[38;5;1mAB\x1b[0mC\n"))

    def test_file_input_snapshot_and_overwrite_protection(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "text"
            source.write_text("Hello\n")
            for name in NAMES:
                target = source.with_name(Path(name).name + ".txt")
                opts = ("--input", source, "--frames", "2", "--snapshot", "1", "--no-newline")
                proc = invoke(name, *opts, "--output", target)
                self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
                self.assertEqual(target.read_bytes(), b"Hello")
                self.error("output_exists", *opts, "--output", target, status=1)
                self.error("output_error", *opts, "--overwrite", "--output", source, status=1)
                self.assertEqual(source.read_bytes(), b"Hello\n")
            self.error("invalid_arguments", "--input", source, "--output", target)
            self.error("input_error", "--input", source.with_name("missing\x1b[2J"), status=1)

    def test_early_pipe_close_and_write_error(self):
        for name in NAMES:
            with subprocess.Popen(
                [name, "animate", "--frames", "1000000", "--width", "9", "Glyphbolt"],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            ) as proc:
                try:
                    self.assertTrue(proc.stdout.read(8))
                    proc.stdout.close()
                    self.assertEqual(proc.wait(timeout=4), 0)
                    self.assertEqual(proc.stderr.read(), b"")
                finally:
                    if proc.poll() is None:
                        proc.kill()
            if Path("/dev/full").exists():
                with open("/dev/full", "wb") as full:
                    proc = invoke(name, "--json-errors", "X", stdout=full)
                    self.assertEqual(proc.returncode, 1)
                    self.assertEqual(json.loads(proc.stderr)["code"], "output_error")

    def test_no_terminal_and_missing_input(self):
        self.error("invalid_arguments", start_new_session=True)
        self.error("invalid_input", data=b"\xff")
        self.error("invalid_input", data=b"x" * 1048577)
        self.error("animation_error", data=b" \n\t")
        self.error("layout_error", "界", "--width", "1")
        for name in NAMES:
            proc = invoke(name, "X", "--width", "4096", "--height", "257", "--json-errors")
            self.assertEqual((proc.returncode, proc.stdout), (2, b""))
            error = json.loads(proc.stderr)
            self.assertEqual(error["code"], "layout_error")
            self.assertIn("animate --help", error["message"])
        closed = dict(data=None, start_new_session=True, preexec_fn=lambda: os.close(0))
        for name in NAMES:
            proc = invoke(name, "--json-errors", **closed)
            self.assertIn(proc.returncode, (1, 2))
            self.assertEqual(proc.stdout, b"")
            self.assertIn(json.loads(proc.stderr)["code"], ("invalid_arguments", "input_error"))
        self.assertEqual(self.both("--frames", "1", "OK", **closed), b"OK\n")

    def test_invalid_playback_fails_before_waiting_for_input(self):
        for name in NAMES:
            with subprocess.Popen(
                [name, "animate", "--continuous", "--json-errors"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            ) as proc:
                try:
                    self.assertEqual(proc.wait(timeout=2), 2)
                    self.assertEqual(proc.stdout.read(), b"")
                    self.assertEqual(json.loads(proc.stderr.read())["code"], "invalid_arguments")
                finally:
                    if proc.poll() is None:
                        proc.kill()

    def test_work_budget_counts_both_canvas_and_input_before_writing(self):
        # At 128 frames a 1 Mi-cell canvas is exactly on the limit.
        canvas = ("--width", "4096", "--height", "256", "X")
        output = self.both("--frames", "128", *canvas)
        self.assertEqual(output.count(b"\n"), 128 * 256)
        self.error("animation_error", "--frames", "129", *canvas)
        self.error("animation_error", "--frames", "128", "--width", "1", "--viewport", "4096x257",
                   "--canvas-anchor", "se", "X")
        # Ignored controls still count towards the input limit.
        data = b"\0" * 1048575 + b"X"
        self.assertTrue(self.both("--frames", "128", "--width", "1", data=data).endswith(b"X\n"))
        self.error("animation_error", "--frames", "129", "--width", "1", data=data)

    def test_invalid_arguments_and_limits(self):
        bad = (
            ("--effect", "unknown"), ("--fps", "0"), ("--fps", "1001"), ("--frames", "0"),
            ("--frames", "1000001"), ("--snapshot", "30"), ("--frames", "1", "--snapshot", "1"),
            ("--snapshot", "-1"), ("--seed", "18446744073709551616"), ("--hold-ms", "60001"),
            ("--continuous",), ("--alternate-screen",), ("--hold-ms", "0"), ("--hold-ms", "1"),
            ("--continuous", "--frames", "1"), ("--continuous", "--snapshot", "0"),
            ("--alternate-screen", "--snapshot", "1"), ("--hold-ms", "1", "--snapshot", "1"),
            ("--gradient", "#ffffff"), ("--gradient", "#ffffff,#zzzzzz"), ("--fade-background", "blue"),
            ("--gradient", ",".join(["#000000"] * 65)), ("--gradient-steps", "3"),
            ("--gradient-direction", "vertical"), ("--gradient-direction", "unknown"),
            ("--gradient-steps", "1"), ("--gradient-steps", "65537"), ("--fps", "5", "--fps", "5"),
            ("--no-colour", "--colour", "rgb"), ("--repl",), ("--formats",), ("--font", "foo"),
        )
        for flags in bad:
            with self.subTest(args=flags):
                self.error("invalid_arguments", *flags, "X")
        self.error("animation_error", "--width", "4096", "--frames", "1000000", "X")
        # A slide needs one waypoint and two scene keys per sprite.
        maximum = self.both("--width", "4096", "--effect", "slide", "--frames", "1000000",
                            "--snapshot", "999999", data=b"x" * 65536)
        self.assertEqual(maximum, (b"x" * 4096 + b"\n") * 16)
        self.error("animation_error", "--width", "4096", data=b"x" * 65537)
        self.error("animation_error", "e" + "\u0301" * 128)
        last = self.both("--fps", "1000", "--frames", "1000000", "--snapshot", "999999",
                         "--seed", "18446744073709551615", "--width", "4096", "X")
        self.assertEqual(last, b"X\n")


def resize(fd, rows, columns):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))


class PlaybackTerminal:
    def setUp(self):
        self.master, self.slave = pty.openpty()
        self.addCleanup(os.close, self.master)
        self.addCleanup(os.close, self.slave)
        os.set_blocking(self.master, False)
        resize(self.slave, 6, 9)
        self.original = termios.tcgetattr(self.slave)
        self.flags = fcntl.fcntl(self.slave, fcntl.F_GETFL)

    def terminal(self, name, *args, data=None, term="xterm-256color", action=None, after=1, stall=0,
                 command="animate"):
        env = dict(os.environ, TERM=term, NO_COLOR="", COLORTERM="truecolor")
        output = bytearray()
        started = time.monotonic()
        with subprocess.Popen(
            [name, command, "--json-errors", *args], env=env, stdout=self.slave,
            stdin=self.slave if data is None else subprocess.PIPE, stderr=subprocess.PIPE,
            preexec_fn=os.setpgrp if action == "suspend" else None,
        ) as proc:
            try:
                if data is not None:
                    proc.stdin.write(data)
                    proc.stdin.close()
                while time.monotonic() - started < 5:
                    if select.select([self.master], [], [], 0.01)[0]:
                        output.extend(os.read(self.master, 65536))
                        if stall and output.count(CLEAR) >= after:
                            # Pause transmission like Ctrl+S, including on
                            # systems with a large pseudo-terminal buffer.
                            termios.tcflow(self.slave, termios.TCOOFF)
                            try:
                                time.sleep(stall)
                                if action:
                                    proc.send_signal(action)
                                    action = None
                            finally:
                                termios.tcflow(self.slave, termios.TCOON)
                            self.unblocked = time.monotonic()
                            stall = 0
                        if action and output.count(CLEAR) >= after:
                            if action == "shrink":
                                resize(self.slave, 1, 2)
                            elif action == "suspend":
                                proc.send_signal(signal.SIGTSTP)
                                while time.monotonic() - started < 3:
                                    pid, status = os.waitpid(proc.pid, os.WUNTRACED | os.WNOHANG)
                                    if pid:
                                        self.assertTrue(os.WIFSTOPPED(status))
                                        break
                                    time.sleep(0.005)
                                else:
                                    self.fail("player did not suspend")
                                os.write(self.slave, b"$ fg\n")
                                proc.send_signal(signal.SIGCONT)
                            else:
                                if action == signal.SIGHUP:
                                    # Let the one-millisecond frame finish before interrupting the hold.
                                    time.sleep(0.03)
                                proc.send_signal(action)
                            action = None
                    elif proc.poll() is not None:
                        break
                else:
                    self.fail(f"playback timed out after {len(output)} bytes")
                self.assertIsNone(action, "the expected frame never reached the terminal")
                self.assertEqual(termios.tcgetattr(self.slave), self.original)
                self.assertEqual(fcntl.fcntl(self.slave, fcntl.F_GETFL), self.flags)
                return proc.returncode, bytes(output), proc.stderr.read()
            finally:
                if proc.poll() is None:
                    proc.kill()


class TerminalAnimationTests(PlaybackTerminal, unittest.TestCase):
    def test_inline_output_uses_stdout_size_and_preserves_other_rows(self):
        for name in NAMES:
            status, out, err = self.terminal(name, "--frames", "2", "--fps", "100", data=b"abcdefghij")
            self.assertEqual((status, err), (0, b""))
            self.assertTrue(out.startswith(HIDE))
            self.assertEqual(out.count(CLEAR), 4)
            self.assertEqual(out.count(b"\x1b[1A"), 1)
            self.assertIn(b"abcdefghi\r\n\r" + CLEAR + b"j", out)
            self.assertNotIn(b"\x1b[2J", out)
            self.assertNotIn(ENTER, out)
            self.assertTrue(out.endswith(RESTORE + b"\r\n"))
            status, out, err = self.terminal(name, "--frames", "1", "--no-colour", "--no-newline", "Ready")
            self.assertEqual((status, err), (0, b""))
            self.assertTrue(out.endswith(b"Ready\x1b[?25h"))
            self.assertNotRegex(out, rb"\x1b\[[0-9;]*m")

    def test_alternate_screen_timing_and_hold(self):
        started = time.monotonic()
        status, out, err = self.terminal("./gbolt", "Bolt", "--frames", "3", "--fps", "25",
                                         "--fg", "#0099ff", "--alternate-screen", "--hold-ms", "80")
        # Three 40 ms frames and the extra hold. Allow timer quantisation.
        self.assertGreaterEqual(time.monotonic() - started, 0.18)
        self.assertEqual((status, err), (0, b""))
        self.assertTrue(out.startswith(ENTER))
        self.assertIn(HIDE, out)
        self.assertEqual(out.count(CLEAR), 3)
        self.assertIn(b"\x1b[38;2;0;153;255mBolt\x1b[0m", out)
        self.assertTrue(out.endswith(RESTORE + LEAVE))

    def test_stalled_writer_resumes_without_skipping_or_rushing_frames(self):
        status, out, err = self.terminal("./gbolt", "Bolt", "--frames", "6", "--fps", "10",
                                         "--alternate-screen", stall=2.2)
        self.assertEqual((status, err), (0, b""))
        self.assertEqual(out.count(CLEAR), 6)
        self.assertTrue(out.endswith(b"Bolt" + RESTORE + LEAVE))
        self.assertGreaterEqual(time.monotonic() - self.unblocked, 0.4)

    def test_stall_during_last_frame_still_restores_cursor(self):
        status, out, err = self.terminal("./gbolt", "Bolt", "--frames", "1", "--fps", "5",
                                         stall=1.5)
        self.assertEqual((status, err), (0, b""))
        self.assertTrue(out.endswith(b"Bolt" + RESTORE + b"\r\n"))

    def test_signal_while_unblocking_writer(self):
        for sig, flags in ((signal.SIGINT, ("--frames", "1")), (signal.SIGTERM, ("--continuous",))):
            status, out, err = self.terminal("./glyphbolt", "Bolt", *flags, "--fps", "30",
                                             "--alternate-screen", action=sig, stall=0.15)
            self.assertIn(status, (-sig, 128 + sig))
            self.assertEqual(err, b"")
            self.assertTrue(out.endswith(RESTORE + LEAVE))

    def test_loop_boundaries_and_interrupt_restore(self):
        for name, sig, flags, ending in (
            ("./glyphbolt", signal.SIGINT, (), RESTORE + b"\r\n"),
            ("./gbolt", signal.SIGTERM, ("--alternate-screen",), RESTORE + LEAVE),
        ):
            status, out, err = self.terminal(name, "--continuous", "--fps", "500",
                                             "Bolt", *flags, action=sig, after=60)
            self.assertIn(status, (-sig, 128 + sig))
            self.assertEqual(err, b"")
            self.assertTrue(out.endswith(ending))
            self.assertEqual(out.count(HIDE), 1)
            self.assertEqual(out.count(RESTORE), 1)
            frames = out.split(b"\r" + CLEAR)[1:]
            self.assertEqual(frames[:29], frames[30:59])
            self.assertEqual(frames[29], b"Bolt")
            self.assertEqual(frames[30], b"")

    def test_resume_starts_below_the_shell_prompt(self):
        status, out, err = self.terminal("./gbolt", "abc\n123", "--frames", "10", "--fps", "30",
                                         action="suspend", after=2)
        self.assertEqual((status, err), (0, b""))
        self.assertEqual(out.count(HIDE), 2)
        self.assertEqual(out.count(RESTORE), 2)
        self.assertIn(RESTORE + b"\r\n$ fg\r\n" + HIDE + b"\r" + CLEAR, out)
        self.assertTrue(out.endswith(RESTORE + b"\r\n"))

    def test_resume_restores_the_held_frame_on_the_alternate_screen(self):
        status, out, err = self.terminal("./gbolt", "Held", "--frames", "1", "--fps", "1000",
                                         "--alternate-screen", "--hold-ms", "250", action="suspend")
        self.assertEqual((status, err), (0, b""))
        self.assertIn(RESTORE + LEAVE + b"$ fg\r\n" + ENTER, out)
        self.assertEqual(out.count(b"Held"), 2)
        self.assertTrue(out.endswith(RESTORE + LEAVE))

    def test_interrupt_hold_and_shrink(self):
        status, out, err = self.terminal("./glyphbolt", "Done", "--frames", "1", "--fps", "1000",
                                         "--hold-ms", "60000", "--alternate-screen", action=signal.SIGHUP)
        self.assertIn(status, (-signal.SIGHUP, 128 + signal.SIGHUP))
        self.assertIn(b"Done", out)
        self.assertTrue(out.endswith(RESTORE + LEAVE))
        self.assertEqual(err, b"")
        status, out, err = self.terminal("./gbolt", "resize", "--continuous", "--alternate-screen",
                                         action="shrink")
        self.assertEqual(status, 2)
        self.assertTrue(out.endswith(RESTORE + LEAVE))
        self.assertEqual(json.loads(err)["code"], "layout_error")

    def test_no_playback_modes_for_snapshots_dumb_terminals_or_errors(self):
        for name in NAMES:
            status, out, err = self.terminal(name, "Done", "--snapshot", "29")
            self.assertEqual((status, out, err), (0, b"Done\r\n", b""))
            status, out, err = self.terminal(name, "AB", "--frames", "2", term="dumb")
            self.assertEqual((status, out, err), (0, b"\r\nAB\r\n", b""))
            for args, code in (((), "invalid_arguments"), (("X", "--width", "10"), "layout_error"),
                               (("X", "--height", "7"), "layout_error")):
                status, out, err = self.terminal(name, *args)
                self.assertEqual((status, out), (2, b""))
                self.assertEqual(json.loads(err)["code"], code)
