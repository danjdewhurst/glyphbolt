"""Exercise explicit image detection on a local pseudo-terminal."""

import fcntl
import os
import pty
import select
import signal
import struct
import subprocess
import termios
import time
import unittest

from test_graphics import ESC, ST, KITTY
from test_image import RIDGE
from test_render import run

QUERY = b"\x1b_Gi=31,s=1,v=1,a=q,t=d,f=24;AAAA\x1b\\\x1b[>q\x1b[c"
DA = b"\x1b[?63;1;2;4;6;9;15;17;22;28c"
OK = b"\x1b_Gi=31;OK" + ST


class GraphicsProbe(unittest.TestCase):
    def setUp(self):
        self.master, self.slave = pty.openpty()
        self.addCleanup(os.close, self.master)
        self.addCleanup(os.close, self.slave)
        self.resize(24, 80, 640, 384)
        self.original = termios.tcgetattr(self.slave)
        self.flags = fcntl.fcntl(self.slave, fcntl.F_GETFL)

    def resize(self, *dimensions):
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack("4H", *dimensions))

    def invoke(self, *flags, reply=None, env=None, mode="probe", input_fd=None, path=RIDGE,
               expected=0, name="./gbolt"):
        command = [name, "image", path, "--graphics", mode, *flags]
        source = self.slave if input_fd is None else input_fd
        out = bytearray()
        sent = False
        with subprocess.Popen(command, stdin=source, stdout=self.slave, stderr=subprocess.PIPE,
                              env={"TERM": "xterm-256color"} | (env or {}), preexec_fn=os.setpgrp) as proc:
            try:
                end = time.monotonic() + 3
                while time.monotonic() < end:
                    if select.select([self.master], [], [], 0.01)[0]:
                        out.extend(os.read(self.master, 65536))
                        if not sent and reply is not None and out.startswith(QUERY):
                            self.assertFalse(termios.tcgetattr(self.slave)[3] & (termios.ECHO | termios.ICANON))
                            if reply == "suspend":
                                os.write(self.master, b"\x1a")
                                while time.monotonic() < end:
                                    pid, status = os.waitpid(proc.pid, os.WNOHANG | os.WUNTRACED)
                                    if pid:
                                        self.assertTrue(os.WIFSTOPPED(status))
                                        break
                                    time.sleep(0.005)
                                else:
                                    self.fail("Probe did not suspend")
                                self.assertEqual(termios.tcgetattr(self.slave), self.original)
                                proc.send_signal(signal.SIGCONT)
                            elif isinstance(reply, int):
                                proc.send_signal(reply)
                            else:
                                for block in reply:
                                    if block:
                                        os.write(self.master, block)
                                        time.sleep(0.001)
                            sent = True
                    elif proc.poll() is not None:
                        break
                else:
                    self.fail(f"Probe stalled after {len(out)} bytes")
                self.assertEqual(sent, reply is not None, out[:64])
                if isinstance(expected, tuple):
                    self.assertIn(proc.returncode, expected)
                else:
                    self.assertEqual(proc.returncode, expected)
                self.assertEqual(proc.stderr.read(), b"")
                self.assertEqual(termios.tcgetattr(self.slave), self.original)
                self.assertEqual(fcntl.fcntl(self.slave, fcntl.F_GETFL), self.flags)
            finally:
                if proc.poll() is None:
                    proc.kill()
        if reply is None:
            self.assertNotIn(QUERY, out)
            return bytes(out)
        return bytes(out[len(QUERY):])

    def test_probe_routes_complete_replies_including_split_packets(self):
        version = b"\x1bP>|iTerm2 3.5.0" + ST
        for name, chunks in [
            ("kitty", [OK, DA]),
            ("kitty", [OK, version, DA]),
            ("iterm2", [version, b"\x1b[?63c"]),
            ("sixel", [b"\x1bP>|XTerm(407)" + ST, DA]),
            ("sixel", [b"\x1b[?61;4;6;7;14;21;22;23;24;28;32;42c"]),
        ]:
            expected = run("./glyphbolt", "image", RIDGE, "--graphics", name).stdout + b"\r\n"
            self.assertTrue(expected.startswith(ESC))
            self.assertEqual(self.invoke(reply=chunks), expected)
            self.assertEqual(self.invoke(reply=[bytes([c]) for c in b"".join(chunks)],
                                         name="./glyphbolt"), expected)

    def test_unanswered_partial_or_unsolicited_replies_fall_back(self):
        expected = self.invoke(mode="characters")
        for reply in [b"", b"\x1b[?4c", b"\x1b[?1;4c", b"\x1b[?99;4c",
                      b"\x1b[?62;14c", b"\x1b[?62;4", b"\x1b_Gi=32;OK" + ST + DA,
                      b"\x1b]52;private" + ST + DA, b"\xff" + DA, b"x" * 512]:
            self.assertEqual(self.invoke(reply=[reply], env=KITTY), expected)
        self.assertEqual(self.invoke(reply=[b"\x03"], expected=130), b"")
        for sig in (signal.SIGINT, signal.SIGTERM):
            # The runtime can close a pending hyperlink on abnormal exit.
            self.assertIn(self.invoke(reply=sig, expected=(-sig, 128 + sig)), (b"", ESC + b"]8;;" + ST))
        self.assertTrue(self.invoke(reply="suspend").endswith(expected))

    def test_probe_bounds_the_complete_reply(self):
        prefix = b"\x1bP>|"
        suffix = ST + DA
        room = 512 - len(prefix) - len(suffix)
        sixel = self.invoke(mode="sixel")
        characters = self.invoke(mode="characters")
        self.assertEqual(self.invoke(reply=[prefix + b"x" * room + suffix]), sixel)
        self.assertEqual(self.invoke(reply=[prefix + b"x" * (room + 1) + suffix]), characters)

    def test_pending_keyboard_input_stays_queued(self):
        expected = self.invoke(mode="characters")
        os.write(self.master, b"queued")
        self.assertTrue(select.select([self.master], [], [], 1)[0])
        self.assertEqual(os.read(self.master, 6), b"queued")
        self.assertEqual(self.invoke(), expected)
        os.write(self.master, b"\n")
        self.assertTrue(select.select([self.slave], [], [], 1)[0])
        self.assertEqual(os.read(self.slave, 6), b"queued")

    def test_probe_skips_pipes_different_terminals_and_ineligible_modes(self):
        expected = self.invoke(mode="characters")
        self.assertEqual(self.invoke(mode="auto"), expected)
        self.assertEqual(self.invoke(input_fd=subprocess.DEVNULL), expected)
        reader, writer = os.pipe()
        try:
            os.write(writer, b"P5\n1 1\n255\n\xff")
        finally:
            os.close(writer)
        try:
            result = self.invoke(input_fd=reader, path="-")
            self.assertTrue(result)
        finally:
            os.close(reader)
        other_master, other_slave = pty.openpty()
        try:
            self.assertEqual(self.invoke(input_fd=other_slave), expected)
        finally:
            os.close(other_master)
            os.close(other_slave)
        for env in [{"NO_COLOR": "1"}, {"TERM": "dumb"}, {"TERM": ""}, {"STY": "s"},
                    {"TMUX": "t"}, {"ZELLIJ": "1"}, {"TERM": "screen-256color"},
                    {"TERM": "tmux"}, {"TERM": "linux"}]:
            self.assertEqual(self.invoke(env=env), self.invoke(mode="characters", env=env))
        for flags in [("--width", "40"), ("--colour", "256"), ("--ascii",), ("--no-colour",)]:
            self.assertEqual(self.invoke(*flags), self.invoke(*flags, mode="characters"))
        self.resize(24, 80, 80, 120)
        self.assertEqual(self.invoke(), self.invoke(mode="characters"))
        for data, extra in [(RIDGE.read_bytes(), ()), (b"", (RIDGE,))]:
            proc = run("./gbolt", "image", *extra, "--graphics", "probe", data=data, env=KITTY)
            self.assertEqual((proc.returncode, proc.stderr, proc.stdout),
                             (0, b"", run("./glyphbolt", "image", RIDGE).stdout))
