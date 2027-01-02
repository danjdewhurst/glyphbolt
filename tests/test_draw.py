"""The drawing CLI, fresh scripts, streaming REPL and terminal behaviour."""

import json
import os
from pathlib import Path
import pty
import select
import signal
import subprocess
import tempfile
import termios
import time
import unittest

from test_animate import CLEAR, ENTER, HIDE, LEAVE, RESTORE, PlaybackTerminal, resize
from test_render import NAMES, run

EXAMPLE = Path("examples/bolt.draw")


def receive_until(fd, marker):
    deadline = time.monotonic() + 4
    result = bytearray()
    while marker not in result:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
            raise AssertionError(f"missing {marker!r} after {result!r}")
        data = os.read(fd, 8192)
        if not data:
            raise AssertionError(f"unexpected EOF after {result!r}")
        result.extend(data)
    return bytes(result)


class DrawingCLI(unittest.TestCase):
    def render(self, *args, data=b""):
        result = [run(name, "draw", *args, data=data, start_new_session=True) for name in NAMES]
        for p in result:
            self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(result[0].stdout, result[1].stdout)
        self.assertEqual(result[0].stderr, result[1].stderr)
        return result[0].stdout, [json.loads(line) for line in result[0].stderr.splitlines()]

    def error(self, code, *args, data=b"", status=2, line=None):
        for name in NAMES:
            p = run(name, "draw", "--json-errors", *args, data=data, start_new_session=True)
            self.assertEqual((p.returncode, p.stdout), (status, b""))
            e = json.loads(p.stderr)
            self.assertEqual(e["code"], code)
            self.assertEqual(e.get("line"), line)
            self.assertNotIn("\x1b", e["message"])

    def test_script_repl_file_and_output_equivalence(self):
        for args in [(), ("--ascii",), ("--colour", "16"), ("--colour", "256"), ("--colour", "rgb")]:
            art, reports = self.render(*args, "--input", EXAMPLE)
            self.assertFalse(reports)
            self.assertEqual(len(art.splitlines()), 11)
            self.assertIn(b"G L Y P H B O L T", art)
            if args == ("--ascii",):
                self.assertTrue(all(len(line) == 38 for line in art.splitlines()))
                self.assertNotRegex(art, rb"[^\x20-\x7e\n]")
            if "--colour" in args:
                self.assertIn(b"\x1b[", art)
            else:
                self.assertNotIn(b"\x1b", art)
            script = EXAMPLE.read_bytes()
            self.assertEqual(self.render(*args, data=script), (art, []))
            self.assertEqual(self.render(*args, "--repl", data=script), (art, []))
            self.assertEqual(self.render(*args, "--repl", data=script + b"show\nquit\nbad\n"), (art, []))
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "badge.txt"
                p = run("./gbolt", "draw", "--output", path, *args, data=script)
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b"", b""))
                self.assertEqual(path.read_bytes(), art)
                self.error("output_exists", "--output", path, data=script, status=1)
                path.write_bytes(script)
                self.error("output_error", "--input", path, "--output", path, "--overwrite", status=1)
                self.assertEqual(path.read_bytes(), script)

    def test_signed_coordinates_wide_cells_and_inspection(self):
        script = "text -1 -1 se A界\ncell 1 0\nbounds\ntext -1 0 e !\ncell 30 40"
        expected = ("A\n!界\n".encode(), [
            {"type": "cell", "x": 1, "y": 0, "text": "界", "width": 2},
            {"type": "bounds", "x": -1, "y": -1, "width": 3, "height": 2},
            {"type": "cell", "x": 30, "y": 40, "text": None, "width": 0},
        ])
        self.assertEqual(self.render(script), expected)
        for data in (script.encode(), (script.replace("\n", "\r\n") + "\r").encode()):
            self.assertEqual(self.render(data=data), expected)
            self.assertEqual(self.render("--repl", data=data), expected)
        self.assertEqual(self.render("--colour", "rgb", data=b'bg red\ntext 0 0 e "  "\n'),
                         (b"\x1b[41m  \x1b[0m\n", []))

    def test_diagonals_copies_and_fills(self):
        self.assertEqual(self.render("rect 0 0 5 5\nline 1 1 3 3\nline 3 1 1 3", "--ascii"),
                         (b"+---+\n|\\ /|\n| X |\n|/ \\|\n+---+\n", []))
        self.assertEqual(self.render("rect 0 0 4 3\ncopy 0 0 4 3 2 0 mirror\nfill 1 1 #"),
                         ("┌─┌──┐\n│#││ │\n└─└──┘\n".encode(), []))
        self.assertEqual(self.render('grow 0 0 4 3\nbackground "ab\\ncd"\ntext 1 1 e x'),
                         (b"abab\ncxcd\nabab\n", []))

    def test_errors_are_bounded_and_do_not_publish_partial_art(self):
        self.error("invalid_arguments")
        self.assertEqual(run("./gbolt", "draw").stderr.count(b"--help"), 1)
        self.assertEqual(self.render("--repl"), (b"", []))
        self.error("invalid_arguments", "--repl", "--output", "unused")
        self.error("invalid_arguments", "--width", "40", "clear")
        self.error("invalid_input", "--repl", data=b"\xff\n")
        self.error("invalid_input", data=b"#" * 1048577)
        self.error("invalid_drawing", "--repl", data=b"#" * 1048577, line=1)
        self.error("invalid_drawing", "--repl", data=b"#\n" * 65537, line=65537)
        self.error("invalid_drawing", "--repl", data=b"\rshow\n", line=1)
        self.error("invalid_drawing", "--repl", data=b"quit\r\r\n", line=1)
        for args in ((), ("--repl",)):
            for bad in (b"\x1b]52;c;hidden\x07", b'text 0 0 e "\\u001b[2J"', b"rect 1 2 0 3",
                        b"grow 0 0 4096 257", b"fill 100 0 x", b"copy 0 0 1 1 0 0 spin"):
                self.error("invalid_drawing", *args, data=b"text 0 0 e ok\n# note\n" + bad, line=3)
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "protected.txt"
            dest.write_bytes(b"keep me")
            self.error("invalid_drawing", "--output", dest, "--overwrite", data=b"clear\nbad", line=2)
            self.assertEqual(dest.read_bytes(), b"keep me")

    def test_refresh_plays_one_validated_pass_and_reuses_it_for_loops_and_snapshots(self):
        example = Path("examples/radio.draw")
        expected = Path("benchmarks/radio.txt").read_bytes()
        flags = ("--input", example, "--ascii", "--no-colour")
        self.assertEqual(self.render(*flags, "--play"), (expected, []))
        frames = [expected[n:n + 26 * 9] for n in range(0, len(expected), 26 * 9)]
        self.assertEqual(len(set(frames)), 4)
        self.assertEqual(self.render(*flags), (frames[-1], []))
        play = (*flags, "--play", "--loops", "3", "--frames", "10")
        self.assertEqual(self.render(*play), (expected * 2 + frames[0] + frames[1], []))
        for i in (0, 2, 3, 4, 9):
            self.assertEqual(self.render(*play, "--snapshot", str(i)), (frames[i % 4], []))
        self.error("invalid_arguments", *play, "--snapshot", "10")
        self.error("invalid_arguments", *flags, "--play", "--snapshot", "4")
        self.assertEqual(self.render("--play", "--frames", "9", "text 0 0 e hi"), (b"hi\n", []))

    def test_exported_snapshots_keep_the_shared_origin_and_source_styles(self):
        script = "fg red\ntext 0 0 e A\nrefresh\nbounds\ntext -2 -1 e 界\nrefresh\nclear\ntext 1 1 e X"
        for mode, second_pass in ((("--play",), "3"), (("--step-ms", "50"), "4")):
            args = (*mode, "--loops", "2", "--snapshot", second_pass, script)
            plain, reports = self.render(*args, "--format", "plain")
            self.assertEqual((plain, len(reports)), (b"\n  A\n\n", 1))
            svg, reports = self.render(*args, "--format", "svg")
            self.assertIn(b'width="32" height="48"', svg)
            self.assertEqual(len(reports), 1)
            self.assertIn(b">A</text>", svg)
            png, reports = self.render(*args, "--format", "png", "--raster-bg", "transparent")
            self.assertEqual(png[16:24], b"\0\0\0 \0\0\0\x30")
            self.assertEqual(len(reports), 1)
            self.error("invalid_arguments", *mode, "--format", "svg", script)
            for name in NAMES:
                p = run(name, "draw", *mode, "--snapshot", "25", "--format", "png", "--json-errors", script)
                self.assertEqual((p.returncode, p.stdout), (2, b""))
                inspection, error = map(json.loads, p.stderr.splitlines())
                self.assertEqual((inspection["type"], error["code"]), ("bounds", "invalid_arguments"))

    def test_playback_help_and_completion_options(self):
        help_text, reports = self.render("--help")
        self.assertFalse(reports)
        self.assertIn(b"refresh [MS]", help_text)
        self.assertIn(b"examples/radio.draw", help_text)
        flags = (b"--play", b"--step-ms", b"--loops", b"--frames", b"--snapshot",
                 b"--no-newline", b"--hold-ms", b"--alternate-screen")
        for shell in ("bash", "zsh"):
            script = subprocess.check_output(["./gbolt", "completions", shell], timeout=3)
            options = next(line for line in script.splitlines() if line.strip().startswith(b"draw)"))
            self.assertNotIn(b"--continuous", options)
            for flag in flags:
                self.assertIn(flag, options)
                self.assertIn(flag, help_text)
            self.assertIn(b"|--step-ms|", script)

    def test_steps_match_independent_drawings_without_sleeping_or_repeating_reports(self):
        script = EXAMPLE.read_bytes()
        expected = []
        prefix = bytearray()
        for line in script.splitlines(keepends=True):
            prefix.extend(line)
            if line.strip() and not line.startswith((b"#", b"fg ", b"bg ", b"refresh")):
                expected.append(self.render(data=prefix)[0])
        # The first rectangle establishes the final dimensions.
        stream, reports = self.render("--step-ms", "60000", "--loops", "2", data=script + b"bounds\n")
        self.assertEqual(stream, b"".join(expected) * 2)
        self.assertEqual(reports, [{"type": "bounds", "x": 0, "y": 0, "width": 38, "height": 11}])
        self.assertNotIn(b"\x1b", stream)
        self.assertEqual(self.render("--step-ms", "1", "--snapshot", "2", data=script), (expected[2], []))
        self.assertEqual(self.render("--step-ms", "1", "--no-newline", data=script),
                         (b"".join(expected)[:-1], []))

    def test_fixed_extent_signed_coordinates_and_clear(self):
        script = "fg red\ntext 0 0 e A\nrefresh 60000\ntext -2 -1 e 界\nrefresh\nclear\ntext 1 1 e X\nbg red"
        first = b"\n  A\n\n"
        second = "界\n  A\n\n".encode()
        final = b"\n\n   X\n"
        self.assertEqual(self.render("--play", script), (first + second + final, []))
        self.assertEqual(self.render("--play", "--frames", "1", script), (first, []))
        self.assertEqual(self.render("--step-ms", "80", script),
                         (first + second + b"\n\n\n" + final, []))
        self.assertEqual(self.render("--play", "--ascii", "--snapshot", "1", script), (b"??\n  A\n\n", []))
        self.assertEqual(self.render("--play", "--colour", "rgb", "--snapshot", "0", script),
                         (b"\n  \x1b[31mA\x1b[0m\n\n", []))
        self.assertEqual(self.render(script), (b"\n X\n", []))
        marked = b"text 0 0 e A\r\nrefresh 1\r\nrefresh 2\r\nfg red\r\n"
        self.assertEqual(self.render("--play", data=marked), (b"A\nA\n", []))
        self.assertEqual(self.render("--repl", data=marked + b"show\nrefresh 1\nquit\n"), (b"A\n", []))

    def test_playback_options_fail_before_reading_stdin(self):
        for args in (("--step-ms", "0"), ("--step-ms", "60001"), ("--step-ms", "100", "--play"),
                     ("--play", "--loops", "0"), ("--play", "--loops", "1000001"),
                     ("--play", "--frames", "0"), ("--step-ms", "1", "--frames", "1000001"),
                     ("--play", "--repl"), ("--step-ms", "1", "--repl"), ("--loops", "1"),
                     ("--snapshot", "0"), ("--frames", "1"), ("--no-newline",),
                     ("--play", "--continuous"), ("--play", "--fps", "30"),
                     ("--play", "--output", "unused"), ("--play", "--alternate-screen"),
                     ("--play", "--snapshot", "0", "--hold-ms", "0"), ("--step-ms", "1", "--hold-ms", "1")):
            with self.subTest(args=args):
                self.error("invalid_arguments", *args, data=b"text 0 0 e ok")
        for args in (("--step-ms", "1"), ("--frames", "1", "--snapshot", "1")):
            with subprocess.Popen(["./gbolt", "draw", "--play", *args, "--json-errors"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
                try:
                    self.assertEqual(p.wait(timeout=2), 2)
                    self.assertEqual(p.stdout.read(), b"")
                    self.assertEqual(json.loads(p.stderr.read())["code"], "invalid_arguments")
                finally:
                    if p.poll() is None:
                        p.kill()

    def test_timed_errors_preserve_line_numbers_and_publish_no_artwork(self):
        for mode in (("--play",), ("--step-ms", "2")):
            for tail in (b"bad", b"refresh 60001", b"refresh 0", b"refresh 1 2", b"refresh\x1b",
                         b"fill -1 0 X", b"text 4095 0 e AB"):
                self.error("invalid_drawing", *mode, "--frames", "1", line=4,
                           data=b"text 0 0 e A\nrefresh 10\n# note\n" + tail + b"\nrefresh -5\n")
            with tempfile.TemporaryDirectory() as folder:
                dest = Path(folder) / "protected.txt"
                dest.write_bytes(b"keep me")
                self.error("invalid_drawing", *mode, "--snapshot", "0", "--output", dest, "--overwrite",
                           data=b"text 0 0 e A\nrefresh 10\nunknown", line=3)
                self.assertEqual(dest.read_bytes(), b"keep me")
                output = run("./gbolt", "draw", *mode, "--snapshot", "0", "--output", dest,
                             "--overwrite", "--no-newline", data=b"text 0 0 e A\nrefresh\ntext 1 0 e B")
                self.assertEqual((output.returncode, output.stdout, output.stderr), (0, b"", b""))
                self.assertEqual(dest.read_bytes(), b"A")
        self.error("invalid_drawing", "--play", "--loops", "500001", "refresh\nrefresh", line=2)
        self.error("invalid_drawing", "--step-ms", "1", "--loops", "9", "grow 0 0 4096 256", line=1)
        self.error("invalid_drawing", "--play", "text -4095 0 e A\nrefresh\nclear\ntext 1 0 e B", line=4)
        self.assertEqual(self.render("--play", "--loops", "1000000", "--snapshot", "999999",
                                     "text 0 0 e ok\nrefresh 60000"), (b"ok\n", []))

    def test_reports_continue_after_the_cap_and_stop_at_the_first_failure(self):
        script = b"text 0 0 e A\nrefresh\ntext -1 0 e B\nbounds\nbad\ncell 0 0"
        for name in NAMES:
            p = run(name, "draw", "--play", "--loops", "5", "--frames", "1", "--json-errors", data=script)
            self.assertEqual((p.returncode, p.stdout), (2, b""))
            bounds, failure = map(json.loads, p.stderr.splitlines())
            self.assertEqual(bounds, {"type": "bounds", "x": -1, "y": 0, "width": 2, "height": 1})
            self.assertEqual((failure["code"], failure["line"]), ("invalid_drawing", 5))

    def test_playback_limits_apply_before_output_including_late_refreshes(self):
        script = b"grow 0 0 4096 256\n" + b"refresh 1\n" * 9
        self.error("invalid_drawing", "--play", line=10, data=script)
        self.assertEqual(self.render("--play", "--frames", "8", data=script), (b"\n" * 2048, []))
        self.error("invalid_drawing", "--play", "--frames", "1", line=65537, data=b"refresh\n" * 65537)
        mark = "A" + "\u0301" * 127
        self.error("invalid_drawing", "--play", "--loops", "262145", "text 0 0 e " + mark, line=1)

    def test_playback_closed_stdin_early_pipe_close_and_write_failure(self):
        closed = dict(data=None, preexec_fn=lambda: os.close(0), start_new_session=True)
        for name in NAMES:
            p = run(name, "draw", "--play", "--json-errors", **closed)
            self.assertEqual(p.stdout, b"")
            self.assertIn(p.returncode, (1, 2))
            self.assertIn(json.loads(p.stderr)["code"], ("invalid_arguments", "input_error"))
            p = run(name, "draw", "--step-ms", "60000", "text 0 0 e A", **closed)
            self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b"A\n", b""))
            with subprocess.Popen([name, "draw", "--play", "--loops", "1000000", "text 0 0 e ok"],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
                try:
                    self.assertEqual(p.stdout.read(6), b"ok\nok\n")
                    p.stdout.close()
                    self.assertEqual((p.wait(timeout=3), p.stderr.read()), (0, b""))
                finally:
                    if p.poll() is None:
                        p.kill()
            if Path("/dev/full").exists():
                with open("/dev/full", "wb") as full:
                    p = run(name, "draw", "--play", "--json-errors", "refresh", stdout=full)
                    self.assertEqual((p.returncode, json.loads(p.stderr)["code"]), (1, "output_error"))

    def test_repl_responds_before_eof_and_handles_a_split_character(self):
        with subprocess.Popen(["./gbolt", "draw", "--repl"], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            try:
                proc.stdin.write(b"text 0 0 e ready\nshow\nclear\ntext 0 0 e \xe7")
                proc.stdin.flush()
                self.assertEqual(receive_until(proc.stdout.fileno(), b"\n"), b"ready\n")
                proc.stdin.write(b"\x95\x8c\r\n\tshow \t\n")
                proc.stdin.flush()
                self.assertEqual(receive_until(proc.stdout.fileno(), b"\n"), "界\n".encode())
                proc.stdin.write(b"clear\ntext 0 0 e done\nquit\n")
                proc.stdin.flush()
                self.assertEqual(proc.wait(timeout=3), 0)
                self.assertEqual((proc.stdout.read(), proc.stderr.read()), (b"done\n", b""))
            finally:
                if proc.poll() is None:
                    proc.kill()

    def test_pen_changes_do_not_repeat_a_snapshot(self):
        self.assertEqual(self.render("--repl", data=b"fg red\nquit\n"), (b"\n", []))
        for end in (b"quit\n", b""):
            script = b"text 0 0 e A\nshow\nfg red\nbg\tblue\n"
            self.assertEqual(self.render("--repl", data=script + end), (b"A\n", []))
            self.assertEqual(self.render("--repl", data=script + b"text 1 0 e B\n" + end),
                             (b"A\nAB\n", []))

    def test_repl_display_budget_and_closed_pipe(self):
        p = run("./glyphbolt", "draw", "--repl", "--json-errors",
                data=b"grow 0 0 4096 256\n" + b"show\n" * 9)
        self.assertEqual((p.returncode, p.stdout), (2, b"\n" * 2048))
        self.assertEqual(json.loads(p.stderr)["line"], 10)
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer, "wb") as pipe:
            p = run("./gbolt", "draw", "--repl", stdout=pipe, data=b"text 0 0 e ok\nshow\nbad\n")
            self.assertEqual((p.returncode, p.stderr), (0, b""))

    def test_terminal_recovery_prompt_and_interrupt(self):
        master, slave = pty.openpty()
        try:
            before = termios.tcgetattr(slave)
            with subprocess.Popen(["./glyphbolt", "draw", "--repl"], stdin=slave, stderr=slave,
                                  stdout=subprocess.PIPE, start_new_session=True) as p:
                try:
                    self.assertEqual(receive_until(master, b"draw> "), b"draw> ")
                    os.write(master, b"oops\n")
                    self.assertIn(b"Line 1.", receive_until(master, b"draw> "))
                    os.write(master, b"text 0 0 e OK\n")
                    receive_until(master, b"draw> ")
                    for bad in (b"text 5000 0 e x\n", b"grow 0 0 4096 257\n"):
                        os.write(master, bad)
                        self.assertIn(b"Fit the canvas", receive_until(master, b"draw> "))
                    os.write(master, b"show\n")
                    self.assertEqual(receive_until(p.stdout.fileno(), b"\n"), b"OK\n")
                    p.send_signal(signal.SIGINT)
                    self.assertIn(p.wait(timeout=3), (-signal.SIGINT, 130))
                finally:
                    if p.poll() is None:
                        p.kill()
            self.assertEqual(termios.tcgetattr(slave), before)
            p = run("./gbolt", "draw", data=None, stdin=slave)
            self.assertEqual((p.returncode, p.stdout), (2, b""))
            self.assertIn(b"--repl", p.stderr)
        finally:
            os.close(master)
            os.close(slave)


class TimedDrawingTerminal(PlaybackTerminal, unittest.TestCase):
    def test_resume_during_a_large_write_repaints_the_whole_drawing(self):
        resize(self.slave, 128, 512)
        script = b"grow 0 0 512 128\nbackground .\nrefresh 100\nrefresh 100"
        status, output, err = self.terminal("./gbolt", "--play", "--alternate-screen", command="draw",
                                            action="suspend", data=script)
        self.assertEqual((status, err), (0, b""))
        before, marker, after = output.partition(RESTORE + LEAVE + b"$ fg\r\n" + ENTER)
        self.assertTrue(marker)
        self.assertIn(CLEAR, before)
        self.assertEqual(after.count(CLEAR), 256)
        self.assertTrue(after.endswith(RESTORE + LEAVE))

    def test_refresh_delays_and_signed_growth_redraw_one_fixed_rectangle(self):
        script = "text 0 0 e A\nrefresh 30\ntext -2 -1 e 界\nrefresh 40\nclear\ntext 1 1 e X\nrefresh 20"
        started = time.monotonic()
        status, output, err = self.terminal("./gbolt", "--play", "--loops", "2", "--frames", "5",
                                            "--alternate-screen", "--hold-ms", "35", command="draw",
                                            data=script.encode())
        # 30 + 40 + 20 + 30 + 40 ms, plus the hold.
        self.assertGreaterEqual(time.monotonic() - started, 0.175)
        self.assertEqual((status, err), (0, b""))
        self.assertTrue(output.startswith(ENTER))
        self.assertTrue(output.endswith(RESTORE + LEAVE))
        self.assertEqual(output.count(HIDE), 1)
        self.assertEqual(output.count(CLEAR), 15)
        self.assertEqual(output.count(b"\x1b[2A"), 4)
        row = b"\r\n\r" + CLEAR
        self.assertIn(CLEAR + row + b"  A" + row, output)
        self.assertIn(CLEAR + "界".encode() + row + b"  A" + row, output)
        self.assertIn(CLEAR + row + row + b"   X", output)

    def test_step_and_clear_at_the_right_margin(self):
        started = time.monotonic()
        status, output, err = self.terminal("./glyphbolt", "--step-ms", "35", "--no-colour",
                                            command="draw", data=b"grow 0 0 9 2\ntext 0 1 e 123456789\nclear")
        self.assertGreaterEqual(time.monotonic() - started, 0.09)
        self.assertEqual((status, err), (0, b""))
        self.assertTrue(output.startswith(HIDE))
        self.assertTrue(output.endswith(CLEAR + b"\x1b[?25h\r\n"))
        self.assertEqual(output.count(CLEAR), 6)
        self.assertIn(CLEAR + b"123456789\r\x1b[1A", output)

    def test_interrupt_and_resize_restore_terminal(self):
        for mode, ending in ((("--play",), RESTORE + b"\r\n"),
                             (("--step-ms", "60000", "--alternate-screen"), RESTORE + LEAVE)):
            status, out, err = self.terminal("./gbolt", *mode, command="draw", action=signal.SIGINT,
                                             data=b"fg red\ntext 0 0 e Hello\nrefresh 60000")
            self.assertIn(status, (-signal.SIGINT, 130))
            self.assertEqual(err, b"")
            self.assertTrue(out.endswith(ending))
        status, out, err = self.terminal("./glyphbolt", "--step-ms", "60", "--alternate-screen",
                                         command="draw", action="shrink", data=b"text 0 0 e Hello\nclear")
        self.assertEqual((status, json.loads(err)["code"]), (2, "layout_error"))
        self.assertTrue(out.endswith(RESTORE + LEAVE))

    def test_errors_do_not_enter_playback_or_emit_partial_art(self):
        for tail, code in ((b"text 9 0 e X", "layout_error"), (b"refresh 0", "invalid_drawing"),
                           (b"unknown", "invalid_drawing")):
            status, out, err = self.terminal("./gbolt", "--play", "--alternate-screen", command="draw",
                                             data=b"text 0 0 e ok\nrefresh 1\n" + tail)
            self.assertEqual((status, out, json.loads(err)["code"]), (2, b"", code))

    def test_terminal_snapshots_and_dumb_output_bypass_the_clock_and_cursor(self):
        script = b"text 0 0 e A\nrefresh 60000\ntext 1 0 e B"
        for flags, term, expected in ((("--snapshot", "1"), "xterm", b"AB\r\n"),
                                      ((), "dumb", b"A\r\nAB\r\n")):
            status, out, err = self.terminal("./gbolt", "--play", *flags, term=term, command="draw", data=script)
            self.assertEqual((status, out, err), (0, expected, b""))
