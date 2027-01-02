"""Bounded live image refresh, replacement and terminal cleanup."""

import json
import os
from pathlib import Path
import pty
import select
import signal
import subprocess
import tempfile
import time
import unittest

from test_animate import CLEAR, HIDE, RESTORE, PlaybackTerminal
from test_image import ImageCommands, RIDGE, WHITE
from test_render import NAMES, run


DARK = WHITE.replace(b"1 1 1", b"0 0 0")
FIXED = ("--width", "2", "--height", "1", "--stretch", "--ramp", ".#", "--no-colour")


class WatchImages(ImageCommands, unittest.TestCase):
    def test_still_and_initial_frame_match(self):
        for path in (RIDGE, "examples/beacon.svg", "examples/flight.png"):
            for flags in (("--width", "7"), ("--width", "9", "--colour", "16", "--frame")):
                self.assertEqual(self.render("--watch", "--frames", "1", *flags, "--input", path),
                                 self.render(path, *flags))

    def test_large_first_frame_with_two_workers(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bands.pgm"
            path.write_bytes(b"P5\n512 512\n255\n" + bytes(range(256)) * 1024)
            args = (path, "--width", "63", "--ascii", "--no-colour")
            self.assertEqual(self.render(*args, "--watch", "--frames", "1", "--threads", "2"), self.render(*args))

    def test_bounded_even_when_unchanged(self):
        start = time.monotonic()
        p = run("./gbolt", "image", RIDGE, "--watch", "--duration-ms", "315", "--frames", "3", *FIXED)
        self.assertGreaterEqual(time.monotonic() - start, .30)
        self.assertEqual((p.returncode, p.stderr, p.stdout), (0, b"", self.render(RIDGE, *FIXED)))

    def test_replacement_same_size_and_time_and_in_place_update(self):
        for name in NAMES:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp, "sample.ppm")
                path.write_bytes(WHITE)
                other = path.with_name("other")
                stamp = path.stat().st_mtime_ns
                with subprocess.Popen([name, "image", path, "--watch", "--frames", "3", "--duration-ms", "5500",
                                       *FIXED], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      stdin=subprocess.DEVNULL, bufsize=0) as p:
                    try:
                        self.assertTrue(select.select([p.stdout], [], [], 3)[0])
                        self.assertEqual(p.stdout.readline(), b"##\n")
                        # Metadata-only changes and identical rewrites must not emit another frame.
                        other.write_bytes(WHITE)
                        os.replace(other, path)
                        self.assertFalse(select.select([p.stdout], [], [], .38)[0])
                        other.write_bytes(DARK)
                        os.utime(other, ns=(stamp, stamp))
                        os.replace(other, path)
                        self.assertTrue(select.select([p.stdout], [], [], 3)[0])
                        self.assertEqual(p.stdout.readline(), b"..\n")
                        with path.open("r+b") as f:
                            f.write(WHITE)
                        out, err = p.communicate(timeout=3)
                        self.assertEqual((p.returncode, out, err), (0, b"##\n", b""))
                    finally:
                        if p.poll() is None:
                            p.kill()

    def test_close_idle_pipe_before_the_next_edit(self):
        with subprocess.Popen(["./gbolt", "image", RIDGE, "--watch", *FIXED],
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
            try:
                self.assertTrue(select.select([p.stdout], [], [], 3)[0])
                self.assertTrue(p.stdout.readline())
                p.stdout.close()
                self.assertEqual(p.wait(timeout=2), 0)
                self.assertEqual(p.stderr.read(), b"")
            finally:
                if p.poll() is None:
                    p.kill()

    def test_missing_or_partial_file_during_a_save_keeps_the_last_good_frame(self):
        for action in ("remove", "truncate"):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp, "image.ppm")
                path.write_bytes(WHITE)
                with subprocess.Popen(["./gbolt", "image", path, "--watch", "--frames", "2", *FIXED],
                                      stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
                    try:
                        self.assertTrue(select.select([p.stdout], [], [], 3)[0])
                        self.assertEqual(p.stdout.readline(), b"##\n")
                        if action == "remove":
                            path.unlink()
                        else:
                            path.write_bytes(b"P3\n1 1\n")
                        time.sleep(.34)
                        path.write_bytes(DARK)
                        out, err = p.communicate(timeout=3)
                        self.assertEqual((p.returncode, out, err), (0, b"..\n", b""))
                    finally:
                        if p.poll() is None:
                            p.kill()

    def test_disconnected_terminal_stops_a_continuous_watch_without_sighup(self):
        master, slave = pty.openpty()
        try:
            with subprocess.Popen(["./gbolt", "image", RIDGE, "--watch", "--continuous", "--json-errors", *FIXED],
                                  stdout=slave, stdin=slave, stderr=subprocess.PIPE, start_new_session=True,
                                  env={**os.environ, "TERM": "xterm-256color"}) as p:
                try:
                    data = bytearray()
                    while CLEAR not in data:
                        self.assertTrue(select.select([master], [], [], 3)[0])
                        data.extend(os.read(master, 1024))
                    os.close(master)
                    master = None
                    self.assertIn(p.wait(timeout=3), (0, 1))
                    err = p.stderr.read()
                    if p.returncode == 1:
                        self.assertEqual(json.loads(err)["code"], "output_error")
                    else:
                        self.assertEqual(err, b"")
                finally:
                    if p.poll() is None:
                        p.kill()
        finally:
            os.close(slave)
            if master is not None:
                os.close(master)

    def test_invalid_or_missing_replacement_fails_cleanly(self):
        for action, status, code in (("remove", 1, "input_error"), ("truncate", 2, "invalid_image")):
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp, "frame.ppm")
                path.write_bytes(WHITE)
                with subprocess.Popen(["./glyphbolt", "image", path, "--watch", "--json-errors", *FIXED],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      stdin=subprocess.DEVNULL) as p:
                    try:
                        self.assertTrue(select.select([p.stdout], [], [], 3)[0])
                        self.assertEqual(p.stdout.readline(), b"##\n")
                        if action == "remove":
                            path.unlink()
                        else:
                            path.write_bytes(b"\x89PNG\r\n\x1a\n")
                        out, err = p.communicate(timeout=3)
                        self.assertEqual((p.returncode, out, json.loads(err)["code"]), (status, b"", code))
                    finally:
                        if p.poll() is None:
                            p.kill()

    def test_watch_requires_a_single_path_and_rejects_continuous_output_to_a_pipe(self):
        for args in [(), ("-",), (RIDGE, RIDGE), ("--files-from", "-"), (RIDGE, "--snapshot", "0"),
                     (RIDGE, "--play"), (RIDGE, "--slideshow-ms", "100"), (RIDGE, "--continuous"),
                     (RIDGE, "--duration-ms", "0"), (RIDGE, "--duration-ms", "3600001"), (RIDGE, "--fps", "15"),
                     (RIDGE, "--colour", "16", "--escape-compression", "on"),
                     (RIDGE, "--format", "plain"), (RIDGE, "--hold-ms", "45"), (RIDGE, "--links", "--labels")]:
            self.error("invalid_arguments", "--watch", *args)
        self.error("invalid_arguments", RIDGE, "--duration-ms", "10")
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp, "out")
            self.error("invalid_arguments", "--watch", RIDGE, "--output", dest)
            self.assertFalse(dest.exists())
            os.mkfifo(dest)
            self.error("invalid_input", "--watch", dest)


class TerminalWatch(PlaybackTerminal, unittest.TestCase):
    def test_resume_repaint_does_not_count_as_an_edit(self):
        start = time.monotonic()
        status, out, err = self.terminal("./gbolt", RIDGE, "--watch", "--frames", "2", "--duration-ms", "1200",
                                         *FIXED, command="image", action="suspend")
        self.assertEqual((status, err), (0, b""))
        self.assertGreaterEqual(out.count(CLEAR), 2)
        self.assertGreaterEqual(time.monotonic() - start, 1.15)

    def test_shorter_replacement_erases_old_rows(self):
        tall = b"P3\n1 2\n1\n1 1 1 1 1 1\n"
        short = b"P3\n4 1\n1\n" + b"0 0 0 " * 4 + b"\n"
        for flags in ((), ("--relative", "on"), ("--clear",)):
            with self.subTest(flags=flags), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp, "image.ppm")
                path.write_bytes(tall)
                args = ["./gbolt", "image", path, "--watch", "--frames", "2", "--width", "4",
                        "--ramp", ".#", "--no-colour", *flags]
                with subprocess.Popen(args, stdout=self.slave, stdin=self.slave, stderr=subprocess.PIPE,
                                      env={**os.environ, "TERM": "xterm-256color"}) as p:
                    data = bytearray()
                    replaced = False
                    try:
                        limit = time.monotonic() + 4
                        while time.monotonic() < limit:
                            if select.select([self.master], [], [], .02)[0]:
                                data.extend(os.read(self.master, 8192))
                                if not replaced and data.count(b"####") == 4:
                                    new = path.with_suffix(".tmp")
                                    new.write_bytes(short)
                                    os.replace(new, path)
                                    replaced = True
                            elif p.poll() is not None:
                                break
                        else:
                            self.fail("did not refresh after replacement")
                        self.assertEqual((p.returncode, p.stderr.read()), (0, b""))
                    finally:
                        if p.poll() is None:
                            p.kill()
                self.assertEqual((data.count(b"####"), data.count(b"....")), (4, 1))
                if flags == ("--clear",):
                    self.assertEqual(data.count(b"\x1b[2J\x1b[H"), 2)
                    self.assertNotIn(b"\x1b[3A", data)
                elif flags:
                    self.assertEqual(data.count(b"\x1b[4X"), 8)
                    self.assertIn(b"\x1b[3A", data)
                else:
                    self.assertEqual(data.count(CLEAR), 8)
                    self.assertIn(b"\x1b[3A", data)
                self.assertTrue(data.endswith(b"\x1b[?25h\r\n"))

    def test_restore_on_interrupt_and_resize(self):
        status, out, err = self.terminal("./gbolt", RIDGE, "--watch", "--continuous", "--width", "7",
                                         command="image", action=signal.SIGINT)
        self.assertIn(status, (-signal.SIGINT, 128 + signal.SIGINT))
        self.assertEqual(err, b"")
        self.assertTrue(out.startswith(HIDE) and out.endswith(RESTORE + b"\r\n"))
        status, out, err = self.terminal("./glyphbolt", RIDGE, "--watch", "--width", "7", action="shrink",
                                         command="image")
        self.assertEqual((status, json.loads(err)["code"]), (2, "layout_error"))
        self.assertTrue(out.endswith(RESTORE + b"\r\n"))
