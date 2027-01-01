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
