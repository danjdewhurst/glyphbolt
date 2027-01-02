"""Deterministic simulation streams, opt-in controls and terminal recovery."""

import fcntl
import json
import os
from pathlib import Path
import re
import select
import shutil
import signal
import subprocess
import tempfile
import termios
import time
import unittest

from test_animate import CLEAR, ENTER, HIDE, LEAVE, RESTORE, PlaybackTerminal, resize
from test_render import NAMES, run


MODES = ("fire", "drip")
SGR = re.compile(rb"\x1b\[[0-9;]+m")


class SimulationTests(unittest.TestCase):
    def both(self, *args, **kwargs):
        procs = [run(name, "simulate", *args, **kwargs) for name in NAMES]
        for proc in procs:
            self.assertEqual((proc.returncode, proc.stderr), (0, b""), args)
        self.assertEqual(procs[0].stdout, procs[1].stdout)
        return procs[0].stdout

    def error(self, *args, code="invalid_arguments", status=2):
        for name in NAMES:
            proc = run(name, "--json-errors", "simulate", *args)
            self.assertEqual((proc.returncode, proc.stdout), (status, b""), args)
            self.assertEqual(json.loads(proc.stderr)["code"], code, (args, proc.stderr))
            self.assertNotIn(b"\x1b", proc.stderr)

    def test_help_and_completions(self):
        help_text = self.both("--help")
        self.assertIn(b"simulate fire|drip", run("./gbolt", "--help").stdout)
        for option in (b"--interactive", b"--intensity", b"--snapshot", b"--seed", b"--frames"):
            self.assertIn(option, help_text)
        for shell in ("bash", "zsh"):
            script = run("./gbolt", "completions", shell).stdout
            self.assertIn(b"simulate)", script)
            self.assertIn(b"fire drip", script)
            self.assertLessEqual(set(re.findall(rb"--[a-z-]+", help_text)),
                                 set(re.findall(rb"--[a-z-]+", script)))
        program = b"""eval "$(./gbolt completions bash)"
COMP_WORDS=(glyphbolt simulate d); COMP_CWORD=2; _glyphbolt
echo "${COMPREPLY[*]}"
COMP_WORDS=(gbolt simulate fire --int); COMP_CWORD=3; _glyphbolt
echo "${COMPREPLY[*]}"
COMP_WORDS=(gbolt simulate drip --int); COMP_CWORD=3; _glyphbolt
echo "${COMPREPLY[*]}"
COMP_WORDS=(gbolt simulate --json-errors --seed 7 fire --int); COMP_CWORD=6; _glyphbolt
echo "${COMPREPLY[*]}"
COMP_WORDS=(gbolt simulate fire); COMP_CWORD=2; _glyphbolt
echo "${COMPREPLY[*]}"
"""
        self.assertEqual(subprocess.check_output(["bash"], input=program, timeout=3),
                         b"drip\n--intensity --interactive\n\n--intensity --interactive\nfire\n")
        if shutil.which("zsh"):
            program = r"""
                compdef() { : }
                compadd() { shift; print -r -- " $* " }
                source <(./gbolt completions zsh)
                suggestions() { words=(gbolt "$@" ""); CURRENT=$#words; _glyphbolt }
                [[ $(suggestions simulate) == *" fire drip "* ]] || exit 1
                [[ $(suggestions simulate --seed 7 fire) == *" --interactive "* ]] || exit 2
                [[ $(suggestions simulate drip) != *" --intensity "* ]] || exit 3
            """
            subprocess.run(["zsh", "-f", "-c", program], check=True, timeout=3)

    def test_default_dimensions_closed_stdin_and_no_pacing(self):
        for mode in MODES:
            # The one-fps command would time out if it waited in a pipe.
            default = self.both(mode, "--fps", "1", data=None, start_new_session=True,
                                preexec_fn=lambda: os.close(0))
            self.assertEqual(default.count(b"\n"), 30 * 24)
            self.assertNotRegex(default, rb"\x1b| \n")
            explicit = self.both(mode, "--width", "80", "--height", "24", "--seed", "0",
                                 "--frames", "30", "--no-colour", data=b"\x1b[2Jignored")
            self.assertEqual(default, explicit)
            self.assertNotIn(b"ignored", explicit)
            self.assertTrue(all(len(row) <= 80 for row in default.decode().splitlines()))

    def test_no_unrequested_stdin_read(self):
        for mode in MODES:
            with subprocess.Popen(["./gbolt", "simulate", mode, "--snapshot", "7"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
                try:
                    self.assertEqual(proc.wait(timeout=2), 0)
                    self.assertEqual(proc.stderr.read(), b"")
                    self.assertEqual(proc.stdout.read().count(b"\n"), 24)
                finally:
                    if proc.poll() is None:
                        proc.kill()

    def test_frame_selection_at_fixed_sizes_seeds_and_colours(self):
        for mode in MODES:
            for width, height in ((5, 4), (40, 12), (80, 24), (160, 40)):
                flags = (mode, "--width", str(width), "--height", str(height), "--frames", "11",
                         "--ascii", "--seed", "18446744073709551615")
                stream = self.both(*flags)
                self.assertNotRegex(stream, rb"[^\x20-\x7e\n]| \n")
                self.assertEqual(self.both(*flags, "--no-newline"), stream[:-1])
                lines = stream.splitlines(keepends=True)
                self.assertEqual(len(lines), height * 11)
                self.assertTrue(all(len(line) <= width + 1 for line in lines))
                for i in (0, 5, 10):
                    self.assertEqual(self.both(*flags, "--snapshot", str(i)),
                                     b"".join(lines[i * height:(i + 1) * height]))
            flags = (mode, "--width", "40", "--height", "12", "--frames", "31", "--seed", "7")
            plain = self.both(*flags)
            self.assertNotEqual(plain, self.both(*flags[:-1], "8"))
            for colour in ("16", "256", "rgb"):
                encoded = self.both(*flags, "--colour", colour)
                self.assertEqual(SGR.sub(b"", encoded), plain)
                self.assertEqual(self.both(*flags, "--colour", colour, "--snapshot", "15"),
                                 b"".join(encoded.splitlines(keepends=True)[180:192]))
                if colour == "16":
                    self.assertNotRegex(encoded, rb"(38|48);[25];")
                else:
                    self.assertIn(b"38;2;" if colour == "rgb" else b"38;5;", encoded)
                    self.assertIn(b"48;2;" if colour == "rgb" else b"48;5;", encoded)

    def test_seeded_benchmark_snapshots_are_the_last_frame_of_the_stream(self):
        for mode in MODES:
            flags = (mode, "--width", "40", "--height", "12", "--seed", "7", "--ascii", "--no-colour")
            golden = Path(f"benchmarks/{mode}.txt").read_bytes()
            self.assertEqual(self.both(*flags, "--snapshot", "15"), golden)
            stream = self.both(*flags, "--frames", "16")
            self.assertEqual(b"".join(stream.splitlines(keepends=True)[-12:]), golden)

    def test_formatted_snapshots_use_the_same_frame_and_fixed_canvas(self):
        for mode in MODES:
            cmd = (mode, "--width", "40", "--height", "12", "--seed", "7", "--snapshot", "15")
            self.assertEqual(self.both(*cmd, "--format", "plain"), self.both(*cmd, "--no-colour"))
            self.assertEqual(self.both(*cmd, "--format", "ansi"), self.both(*cmd, "--colour", "rgb"))
            svg = self.both(*cmd, "--format", "svg")
            self.assertIn(b'width="320" height="192"', svg)
            png = self.both(*cmd, "--format", "png", "--raster-bg", "transparent")
            self.assertEqual(png[16:24], bytes.fromhex("00000140 000000c0"))
            self.error(mode, "--format", "png")
            self.error(*cmd, "--format", "svg", "--no-newline")
            self.error(*cmd, "--format", "png", "--interactive")

    def test_fixed_intensity_and_saved_snapshot(self):
        flags = ("fire", "--width", "40", "--height", "12", "--snapshot", "8")
        self.assertEqual(self.both(*flags, "--intensity", "0"), b"\n" * 12)
        self.assertEqual(self.both(*flags), self.both(*flags, "--intensity", "70"))
        high = self.both(*flags, "--intensity", "100")
        self.assertGreater(len(high), len(self.both(*flags, "--intensity", "20")))
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "snapshot.ansi"
            for mode in MODES:
                self.error(mode, "--output", dest)
                self.assertFalse(dest.exists())
                args = (mode, "--snapshot", "10", "--colour", "rgb", "--no-newline")
                wanted = self.both(*args)
                self.assertFalse(wanted.endswith(b"\n"))
                saved = run("./gbolt", "simulate", *args, "--output", dest)
                self.assertEqual((saved.returncode, saved.stdout, saved.stderr), (0, b"", b""))
                self.assertEqual(dest.read_bytes(), wanted)
                self.error(*args, "--output", dest, status=1, code="output_exists")
                self.assertEqual(dest.read_bytes(), wanted)
                dest.unlink()

    def test_invalid_arguments_and_work_limits(self):
        for args in ((), ("\x1b[2J",), ("drip", "Hello"), ("fire", "--input", "bad"),
                     ("fire", "--effect", "wipe"), ("fire", "--loops", "2"), ("fire", "--seed", "-1"),
                     ("fire", "--frames", "0"), ("fire", "--frames", "1000001"), ("fire", "--fps", "0"),
                     ("fire", "--snapshot", "30"), ("drip", "--frames", "3", "--snapshot", "3"),
                     ("fire", "--overwrite"), ("drip", "--interactive"),
                     ("drip", "--intensity", "0"), ("fire", "--intensity", "101"), ("fire", "--interactive"),
                     ("fire", "--interactive", "--snapshot", "1"), ("fire", "--continuous"),
                     ("drip", "--alternate-screen"), ("fire", "--hold-ms", "1"), ("drip", "--continuous", "--frames", "3"),
                     ("fire", "--continuous", "--snapshot", "1"), ("fire", "--colour", "rgb", "--no-colour")):
            with self.subTest(args=args):
                self.error(*args)
        for args in (("drip", "--width", "4"), ("drip", "--height", "3"),
                     ("fire", "--width", "4096", "--height", "33"),
                     ("fire", "--frames", "1000000", "--snapshot", "999999"),
                     ("drip", "--frames", "1000000")):
            self.error(*args, code="animation_error")
        self.assertEqual(self.both("fire", "--snapshot", "2", "--frames", "1000000"),
                         self.both("fire", "--snapshot", "2"))

    def test_broken_pipe_and_output_error(self):
        for mode in MODES:
            fd, writer = os.pipe()
            os.close(fd)
            with os.fdopen(writer, "wb") as out:
                self.both(mode, "--frames", "50000", stdout=out)
            if Path("/dev/full").exists():
                with open("/dev/full", "wb") as full:
                    proc = run("./gbolt", "simulate", mode, "--json-errors", stdout=full)
                    self.assertEqual(proc.returncode, 1)
                    self.assertEqual(json.loads(proc.stderr)["code"], "output_error")


class TerminalSimulations(PlaybackTerminal, unittest.TestCase):
    def test_stdout_sizing_snapshot_and_no_controls_on_dumb_terminal(self):
        for mode in MODES:
            flags = (mode, "--frames", "2", "--ascii", "--no-colour")
            plain = run("./gbolt", "simulate", *flags, "--width", "9", "--height", "6").stdout
            status, out, err = self.terminal("./gbolt", *flags, term="dumb", data=b"", command="simulate")
            self.assertEqual((status, out, err), (0, plain.replace(b"\n", b"\r\n"), b""))
            status, out, err = self.terminal("./gbolt", *flags, "--snapshot", "1", command="simulate")
            self.assertEqual((status, out, err), (0, b"\r\n".join(plain.split(b"\n")[6:]), b""))
            expected = run("./gbolt", "simulate", *flags, "--snapshot", "1", "--width", "80", "--height", "24")
            status, out, err = self.terminal("./gbolt", *flags, "--snapshot", "1", "--ignore-terminal",
                                             command="simulate")
            self.assertEqual((status, out, err), (0, expected.stdout.replace(b"\n", b"\r\n"), b""))
        status, out, err = self.terminal("./gbolt", "fire", "--interactive", data=b"", command="simulate")
        self.assertEqual((status, out, json.loads(err)["code"]), (2, b"", "invalid_arguments"))

    def test_interactive_inline_exit_honours_newline_and_restores_keyboard(self):
        for flags in ((), ("--no-newline",)):
            status, out, err = self.terminal("./gbolt", "fire", "--frames", "2", "--fps", "60",
                                             "--interactive", "--ascii", "--no-colour", *flags, command="simulate")
            self.assertEqual((status, err), (0, b""))
            self.assertEqual(out.count(HIDE), 1)
            self.assertEqual(out.count(CLEAR), 12)
            self.assertNotIn(ENTER, out)
            self.assertTrue(out.endswith(b"\x1b[?25h" + (b"" if flags else b"\r\n")))
            self.assert_restored()

    def test_resize_reflows_only_automatic_dimensions(self):
        for alternate in ((), ("--alternate-screen",)):
            status, out, err = self.terminal("./gbolt", "fire", "--frames", "5", "--fps", "15", *alternate,
                                             action="shrink", after=6, command="simulate")
            self.assertEqual((status, err), (0, b""))
            self.assertGreaterEqual(out.count(CLEAR), 6 + 4)
            self.assertLess(out.count(CLEAR), 6 * 5)
            self.assertEqual(out.count(b"\x1b[2J"), int(bool(alternate)))
            self.assertTrue(out.endswith(RESTORE + (LEAVE if alternate else b"\r\n")))
            resize(self.slave, 6, 9)
        for flags in (("fire", "--width", "9"), ("drip",), ("fire", "--interactive", "--height", "6")):
            status, out, err = self.terminal("./gbolt", *flags, "--continuous", "--alternate-screen",
                                             action="shrink", after=6, command="simulate")
            self.assertEqual((status, json.loads(err)["code"]), (2, "layout_error"))
            self.assertTrue(out.endswith(RESTORE + LEAVE))
            resize(self.slave, 6, 9)

    def test_interrupt_and_job_control_restore_cursor_screen_and_input(self):
        for flags in (("fire", "--interactive"), ("drip",)):
            for sig in (signal.SIGINT, signal.SIGTERM):
                status, out, err = self.terminal("./glyphbolt", *flags, "--continuous", "--alternate-screen",
                                                action=sig, command="simulate")
                self.assertIn(status, (-sig, 128 + sig))
                self.assertEqual(err, b"")
                self.assertTrue(out.endswith(RESTORE + LEAVE))
            status, out, err = self.terminal("./gbolt", *flags, "--frames", "5", "--alternate-screen",
                                             action="suspend", after=6, command="simulate")
            self.assertEqual((status, err), (0, b""))
            self.assertIn(RESTORE + LEAVE + b"$ fg\r\n" + ENTER, out)
            self.assertTrue(out.endswith(RESTORE + LEAVE))

    def playback(self, mode, *flags):
        proc = subprocess.Popen(["./gbolt", "simulate", mode, "--alternate-screen", "--ascii", *flags],
                                stdin=self.slave, stdout=self.slave,
                                stderr=subprocess.PIPE, preexec_fn=os.setpgrp,
                                env=dict(os.environ, TERM="xterm-256color", COLORTERM="", NO_COLOR=""))
        self.addCleanup(proc.stderr.close)
        self.addCleanup(proc.wait, timeout=3)
        self.addCleanup(proc.kill)
        return proc

    def interactive(self, *flags):
        return self.playback("fire", "--interactive", "--intensity", "0", *flags)

    def read_until(self, condition):
        output = bytearray()
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if select.select([self.master], [], [], 0.05)[0]:
                output.extend(os.read(self.master, 65536))
                if condition(output):
                    return bytes(output)
        self.fail(f"terminal stalled after {len(output)} bytes, tail {output[-100:]!r}")

    def assert_restored(self):
        self.assertEqual(termios.tcgetattr(self.slave), self.original)
        self.assertEqual(fcntl.fcntl(self.slave, fcntl.F_GETFL), self.flags)

    def test_growing_terminal_keeps_fixed_axis_and_current_drip_tick(self):
        for fixed, width, height in ((("--width", "32"), 32, 16), (("--height", "10"), 56, 10)):
            resize(self.slave, 12, 40)
            proc = self.playback("drip", "--seed", "7", "--frames", "4", "--fps", "10", "--no-colour", *fixed)
            first = self.read_until(lambda out: out.count(CLEAR) >= 10)
            resize(self.slave, 16, 56)
            tail = self.read_until(lambda out: out.endswith(LEAVE))
            self.assertEqual((proc.wait(timeout=2), proc.stderr.read()), (0, b""))
            self.assertEqual((first + tail).count(b"\x1b[2J"), 1)
            expected = run("./gbolt", "simulate", "drip", "--seed", "7", "--width", str(width),
                           "--height", str(height), "--ascii", "--snapshot", "3")
            self.assertEqual((expected.returncode, expected.stderr), (0, b""))
            body = b"\r\n\r".join(CLEAR + line for line in expected.stdout.splitlines())
            self.assertTrue(tail.endswith(body + b"\x1b[?25h" + LEAVE), tail[-100:])
            self.assert_restored()

    def test_expanding_a_finite_run_past_the_budget_restores_the_screen(self):
        proc = self.interactive("--frames", "100000", "--json-errors")
        self.read_until(lambda out: out.count(CLEAR) >= 6)
        resize(self.slave, 32, 80)
        self.read_until(lambda out: out.endswith(RESTORE + LEAVE))
        self.assertEqual(proc.wait(timeout=2), 2)
        self.assertEqual(json.loads(proc.stderr.read())["code"], "animation_error")
        self.assert_restored()

    def test_keys_change_fuel_in_real_terminal_and_stop_during_hold(self):
        proc = self.interactive("--continuous", "--fps", "20")
        first = self.read_until(lambda out: out.count(CLEAR) >= 6)
        self.assertIn(HIDE, first)
        self.assertNotIn(b"38;5;", first)
        self.assertFalse(termios.tcgetattr(self.slave)[3] & (termios.ECHO | termios.ICANON))
        os.write(self.master, b"\x1b[A")
        self.read_until(lambda out: b"48;5;" in out)
        os.write(self.master, b"\x1bOB")
        cold = self.read_until(lambda out: out.count(CLEAR) >= 15 * 6)
        # A spark can outlive the fire. Check that the background heat is gone.
        self.assertNotIn(b"48;5;", b"".join(cold.split(CLEAR)[-11:]))
        os.write(self.master, b"\x03")
        self.assertIn(proc.wait(timeout=1), (-signal.SIGINT, 130))
        self.read_until(lambda out: out.endswith(RESTORE + LEAVE))
        self.assertEqual(proc.stderr.read(), b"")
        self.assert_restored()

        proc = self.interactive("--frames", "1", "--fps", "1000", "--hold-ms", "60000")
        self.read_until(lambda out: out.count(CLEAR) >= 6)
        os.write(self.master, b"\x03")
        self.assertIn(proc.wait(timeout=1), (-signal.SIGINT, 130))
        self.read_until(lambda out: out.endswith(RESTORE + LEAVE))
        self.assert_restored()

    def test_ctrl_c_restores_input_even_if_terminal_output_is_paused(self):
        for flags in (("--continuous", "--fps", "100"), ("--frames", "1", "--fps", "10")):
            proc = self.interactive(*flags)
            self.read_until(lambda out: out.count(CLEAR) >= 6)
            termios.tcflow(self.slave, termios.TCOOFF)
            try:
                # Block the next frame or the final cursor restoration.
                time.sleep(0.2)
                self.assertFalse(termios.tcgetattr(self.slave)[3] & termios.ICANON)
                os.write(self.master, b"\x03")
                deadline = time.monotonic() + 0.75
                while time.monotonic() < deadline and termios.tcgetattr(self.slave) != self.original:
                    time.sleep(0.005)
                self.assertEqual(termios.tcgetattr(self.slave), self.original)
            finally:
                termios.tcflow(self.slave, termios.TCOON)
            self.assertIn(proc.wait(timeout=2), (-signal.SIGINT, 130))
            self.read_until(lambda out: out.endswith(RESTORE + LEAVE))
            self.assertEqual(proc.stderr.read(), b"")
            self.assert_restored()

    def wait_stopped(self, proc):
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            pid, status = os.waitpid(proc.pid, os.WUNTRACED | os.WNOHANG)
            if pid:
                self.assertTrue(os.WIFSTOPPED(status))
                break
            time.sleep(0.01)
        else:
            self.fail("simulation did not suspend")
        self.assert_restored()

    def test_suspend_during_a_partial_write_repaints_the_whole_frame(self):
        # Leave a large frame in the PTY buffer so the player is still
        # writing when it suspends. The shell invalidates any partial row.
        resize(self.slave, 80, 320)
        for flags in ((), ("--interactive",)):
            proc = self.playback("fire", "--seed", "7", "--frames", "2", "--fps", "10", "--colour", "rgb", *flags)
            self.assertTrue(select.select([self.master], [], [], 3)[0])
            prefix = os.read(self.master, 32)
            time.sleep(0.04)
            if flags:
                os.write(self.master, b"\x1a")
            else:
                proc.send_signal(signal.SIGTSTP)
            before = prefix + self.read_until(lambda out: out.endswith(RESTORE + LEAVE))
            self.assertLess(before.count(CLEAR), 80)
            self.wait_stopped(proc)
            proc.send_signal(signal.SIGCONT)
            after = self.read_until(lambda out: out.endswith(RESTORE + LEAVE))
            self.assertEqual((proc.wait(timeout=2), proc.stderr.read()), (0, b""))
            self.assertEqual(after.count(CLEAR), 160)
            self.assert_restored()

    def test_typed_suspend_restores_cooked_mode_until_resume(self):
        proc = self.interactive("--continuous", "--fps", "1")
        self.read_until(lambda out: out.count(CLEAR) >= 6)
        os.write(self.master, b"\x1a")
        self.read_until(lambda out: out.endswith(RESTORE + LEAVE))
        self.wait_stopped(proc)
        resize(self.slave, 4, 7)
        proc.send_signal(signal.SIGCONT)
        resumed = self.read_until(lambda out: ENTER in out and out.count(CLEAR) >= 4)
        self.assertIn(b"\x1b[2J", resumed)
        self.assertFalse(termios.tcgetattr(self.slave)[3] & termios.ICANON)
        os.write(self.master, b"\x03")
        self.assertIn(proc.wait(timeout=1), (-signal.SIGINT, 130))
        self.read_until(lambda out: out.endswith(RESTORE + LEAVE))
        self.assert_restored()
