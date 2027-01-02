"""Independent animated image fixtures, finite frame streams and terminal redraws."""

import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import tempfile
import time
import unittest
import zlib

from test_animate import CLEAR, ENTER, HIDE, LEAVE, RESTORE, PlaybackTerminal, resize
from test_image import ImageCommands, IMAGES, RIDGE, WHITE
from test_render import NAMES, run

FLIGHT = Path("examples/flight.png")
WEBP = IMAGES / "two.webp"
PLAIN = ("--width", "3", "--height", "1", "--stretch", "--ramp", ".#", "--no-colour")


def gif(repeats=None, comment=0):
    """Two one-pixel updates. The GIF extension counts *additional* passes."""
    data = b"GIF89a" + struct.pack("<HHBBB", 3, 1, 0x80, 0, 0) + bytes(3) + b"\xff" * 3
    if repeats is not None:
        data += b"\x21\xff\x0bNETSCAPE2.0\x03\x01" + struct.pack("<H", repeats) + b"\0"
    if comment:
        data += b"\x21\xfe" + (b"\xff" + b"x" * 255) * comment + b"\0"
    for x in (0, 2):
        data += b"\x21\xf9\x04\x05\x04\x00\x00\x00\x2c"
        data += struct.pack("<HHHHB", x, 0, 1, 1, 0)
        data += b"\x02\x02\x4c\x01\x00"  # clear, white, end
    return data + b";"


def apng(plays=1, corrupt=False, scale=1):
    """A separate black poster followed by four partial frames."""
    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))

    black, white = bytes(3) + b"\xff", b"\xff" * 4
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 3 * scale, scale, 8, 6, 0, 0, 0))
    data += chunk(b"acTL", struct.pack(">II", 4, plays))
    data += chunk(b"IDAT", zlib.compress((b"\0" + black * (3 * scale)) * scale))
    for i, (x, colour, dispose) in enumerate(((0, white, 0), (1, white, 2), (2, white, 1), (1, black, 0))):
        data += chunk(b"fcTL", struct.pack(">IIIIIHHBB", i * 2, scale, scale, x * scale, 0, 5, 100, dispose, 0))
        stream = b"invalid" if corrupt and i == 2 else zlib.compress((b"\0" + colour * scale) * scale)
        data += chunk(b"fdAT", struct.pack(">I", i * 2 + 1) + stream)
    return data + chunk(b"IEND", b"")


class ImagePlayback(ImageCommands, unittest.TestCase):
    def test_viewport_applies_to_every_composited_frame_and_snapshot(self):
        args = (*PLAIN, "--viewport", "8x3", "--canvas-anchor", "se")
        first = b"\n\n     #\n"
        last = b"\n\n     # #\n"
        self.assertEqual(self.render(*args, "--play", data=gif()), first + last)
        self.assertEqual(self.render(*args, "--snapshot", "1", data=gif()), last)
        self.assertEqual(self.render(*args, "--snapshot", "1", "--format", "plain", data=gif()), last)

        p = run("./glyphbolt", "image", *PLAIN, "--play", "--frames", "129", "--viewport", "4096x256",
                "--canvas-anchor", "se", "--json-errors", data=gif(0))
        self.assertEqual((p.returncode, p.stdout, json.loads(p.stderr)["code"]), (2, b"", "image_limit"))
        self.assertIn("viewport", json.loads(p.stderr)["message"])
        # Check the canvas before decoding a damaged frame.
        self.error("image_layout", *PLAIN, "--snapshot", "3", "--viewport", "4096x16384",
                   "--canvas-anchor", "se", data=apng(corrupt=True))

    def test_file_limits_apply_before_frame_selection(self):
        header = gif()[:19]
        pair = gif()[19:-1]
        too_many = header + pair * 1025 + b";"
        for flags in (("--snapshot", "0"), ("--play", "--frames", "1")):
            proc = run("./gbolt", "image", "--json-errors", *flags, data=too_many)
            self.assertEqual((proc.returncode, proc.stdout), (2, b""))
            error = json.loads(proc.stderr)
            self.assertEqual(error["code"], "image_limit")
            self.assertIn("file", error["message"])
            self.assertNotIn("--loops", error["message"])

    def test_gif_repeat_extension_and_absolute_loop_override(self):
        expected = b"#\n# #\n"
        for repeats, count in ((None, 1), (0, 1), (1, 2), (2, 3)):
            with self.subTest(repeats=repeats):
                data = gif(repeats)
                self.assertEqual(self.render(*PLAIN, data=data), b"#\n")
                self.assertEqual(self.render("--play", *PLAIN, data=data), expected * count)
                self.assertEqual(self.render("--play", "--loops", "3", *PLAIN, data=data), expected * 3)
                self.assertEqual(self.render("--snapshot", "1", *PLAIN, data=data), b"# #\n")
        self.assertEqual(self.render("--play", "--frames", "5", *PLAIN, data=gif(0)), expected * 2 + b"#\n")
        self.assertEqual(self.render("--play", "--frames", "5", *PLAIN, data=gif()), expected)
        self.assertEqual(self.render("--play", "--loops", "2", "--frames", "3", "--no-newline",
                                     *PLAIN, data=gif(0)), expected + b"#")

    def test_apng_poster_disposal_and_metadata(self):
        data = apng(2)
        self.assertEqual(self.render(*PLAIN, data=data), b"...\n")
        frames = (b"#\n", b"##\n", b"# #\n", b"#.\n")
        # The process would time out in a pipe if it honoured the one fps delay.
        self.assertEqual(self.render("--play", "--fps", "1", *PLAIN, "-", data=data), b"".join(frames) * 2)
        for index, frame in enumerate(frames):
            self.assertEqual(self.render("--snapshot", str(index), *PLAIN, data=data), frame)
        self.assertEqual(self.render("--play", "--speed", "1", "--frames", "6", *PLAIN, data=apng(0)),
                         b"".join(frames + frames[:2]))
        self.error("invalid_arguments", "--snapshot", "4", data=data)

    def test_webp_still_and_frames(self):
        self.assertEqual(self.render(WEBP, *PLAIN), b"###\n")
        self.assertEqual(self.render("--input", WEBP, "--play", "--loops", "2", *PLAIN), b"###\n...\n" * 2)
        self.assertEqual(self.render("--snapshot", "1", "--no-newline", *PLAIN, data=WEBP.read_bytes()), b"...")
        self.error("invalid_image", "--play", data=WEBP.read_bytes()[:-8])

    def test_thread_cap_applies_to_playback_and_snapshot(self):
        data = apng(scale=320)  # 960 × 320 pixels per frame
        args = ("--colour", "256", "--symbols", "sextants", "--width", "63")
        for flags in (("--play", "--frames", "2"), ("--snapshot", "2")):
            expected = self.render(*args, *flags, data=data)
            self.assertEqual(self.render(*args, *flags, "--threads", "4", data=data), expected)

    def test_sampled_frames_match_full_stream(self):
        for options in (("--symbols", "half", "--colour", "rgb"), ("--ramp", ".@",
                         "--dither", "noise", "--seed", "9", "--colour", "16", "--quantise", "din99d"),
                        ("--symbols", "braille", "--outline", "12:32", "--no-colour"),
                        ("--symbols", "ascii", "--effort", "fast", "--preprocess", "on", "--colour", "rgb")):
            args = (FLIGHT, "--width", "32", *options)
            out = self.render("--play", *args)
            self.assertNotIn(b"\x1b[?", out)
            lines = out.splitlines(keepends=True)
            self.assertEqual(len(lines), 7 * 32)
            self.assertEqual(self.render(*args), b"".join(lines[:7]))
            for index in (0, 7, 18, 31):
                self.assertEqual(self.render("--snapshot", str(index), *args),
                                 b"".join(lines[index * 7:index * 7 + 7]))

    def test_save_snapshot_and_protect_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp, "clip"), Path(tmp, "frame")
            src.write_bytes(apng())
            flags = ("--snapshot", "2", "--output", dst, *PLAIN, src)
            p = run("./glyphbolt", "image", *flags)
            self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b"", b""))
            self.assertEqual(dst.read_bytes(), b"# #\n")
            self.error("output_exists", *flags, status=1)
            dst.unlink()
            os.link(src, dst)
            self.error("output_error", *flags, "--overwrite", status=1)
            self.assertEqual(src.read_bytes(), apng())
            self.error("invalid_arguments", "--play", src, "--output", dst, "--overwrite")
            self.assertEqual(src.read_bytes(), apng())

    def test_late_decode_failure_and_early_stop(self):
        data = apng(corrupt=True)
        self.assertEqual(self.render("--play", "--frames", "2", *PLAIN, data=data), b"#\n##\n")
        self.error("invalid_image", "--snapshot", "3", *PLAIN, data=data)
        self.error("invalid_image", "--play", *PLAIN, data=data[:-1])
        for name in NAMES:
            p = run(name, "image", "--play", *PLAIN, "--json-errors", data=data)
            self.assertEqual((p.returncode, p.stdout), (2, b"#\n##\n"))
            self.assertEqual(json.loads(p.stderr)["code"], "invalid_image")
            with subprocess.Popen([name, "image", "--play", "--loops", "4000", "--width", "32", FLIGHT],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
                proc.stdout.close()
                self.assertEqual(proc.wait(timeout=3), 0)
                self.assertEqual(proc.stderr.read(), b"")

    def test_slideshow_with_labels_list_and_frame_cap(self):
        args = ("--width", "26", "--height", "12", "--frame", "--labels", "--centre-x",
                "--centre-y", "--margin", "1", "--ascii", "--no-colour")
        files = (RIDGE, Path("examples/beacon.svg"))
        a, b = (self.render(*args, f) for f in files)
        self.assertIn(b"ridge.png", a)
        self.assertIn(b"beacon.svg", b)
        self.assertEqual(self.render("--slideshow-ms", "60000", "--loops", "2", *args, *files), (a + b) * 2)
        self.assertEqual(self.render("--slideshow-ms", "1", "--loops", "5", "--frames", "3",
                                     "--files-from", "-", "--null", *args, data=b"\0".join(map(os.fsencode, files))),
                         a + b + a)
        self.error("input_error", "--slideshow-ms", "1", RIDGE, "not-a-real-slide", status=1)

    def test_invalid_playback_fails_before_reading_and_paths_work_with_closed_stdin(self):
        for name in NAMES:
            for args in (("--play", "--continuous"), ("--slideshow-ms", "1", "--fps", "5"),
                         ("--play", "--snapshot", "1")):
                with subprocess.Popen([name, "image", "--json-errors", *args],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
                    try:
                        self.assertEqual(proc.wait(timeout=2), 2)
                        self.assertEqual(proc.stdout.read(), b"")
                        self.assertEqual(json.loads(proc.stderr.read())["code"], "invalid_arguments")
                    finally:
                        if proc.poll() is None:
                            proc.kill()
            proc = run(name, "image", "--play", *PLAIN, "--loops", "1", WEBP, data=None,
                       preexec_fn=lambda: os.close(0))
            self.assertEqual((proc.returncode, proc.stderr, proc.stdout), (0, b"", b"###\n...\n"))

    def test_bad_modes_and_playback_limits(self):
        for args in (("--play", "--snapshot", "0"), ("--play", "--slideshow-ms", "5"),
                     ("--play", "--fps", "30", "--speed", "40"), ("--play", "--grid", "1"),
                     ("--play", "--labels"), ("--play", "--frame"), ("--play", "--speed", "0"),
                     ("--play", "--speed", "10001"), ("--play", "--loops", "0"), ("--loops", "2"),
                     ("--play", "--continuous"), ("--play", "--hold-ms", "2"), ("--no-newline",),
                     ("--play", "--alternate-screen"), ("--play", RIDGE, WEBP),
                     ("--play", "--files-from", "-"), ("--snapshot", "0", "--margin", "1"),
                     ("--slideshow-ms", "0"), ("--slideshow-ms", "60001"),
                     ("--slideshow-ms", "10", "--speed", "10"), ("--slideshow-ms", "1", "--grid", "1"),
                     ("--slideshow-ms", "1", "--labels", "--links"), ("--fps", "3"), ("--frames", "3")):
            with self.subTest(args=args):
                self.error("invalid_arguments", *args)
        self.error("unsupported_image", "--play", RIDGE)
        self.error("unsupported_image", "--snapshot", "0", data=b"P3\n1 1\n1\n0 0 0\n")
        self.error("input_error", "--play", "missing.gif", status=1)
        self.error("image_limit", "--play", "--loops", "1000000", WEBP)
        self.error("image_limit", "--play", "--width", "1", "--loops", "10000", FLIGHT)
        self.error("image_limit", "--play", "--width", "4096", "--height", "256", "--stretch",
                   "--loops", "100", WEBP)
        self.error("image_limit", "--slideshow-ms", "1", "--width", "80", "--loops", "1000000", RIDGE)
        # Check the cost of a large, clipped GIF update before decoding
        # its short pixel payload or sending the first frame.
        clipped = bytearray(gif())
        clipped[-11:-7] = struct.pack("<HH", 4096, 4096)
        self.error("image_limit", "--play", "--loops", "17", *PLAIN, data=clipped)
        self.error("invalid_image", "--play", *PLAIN, data=gif(comment=4097))
        large = gif(1023, comment=2048)
        self.error("image_limit", "--play", *PLAIN, data=large)
        self.assertEqual(self.render("--play", "--frames", "1", *PLAIN, data=large), b"#\n")
        excessive = run("./gbolt", "image", "--play", "--json-errors", "--width", "1", data=apng(0xffffffff))
        self.assertEqual((excessive.returncode, excessive.stdout), (2, b""))
        self.assertEqual(json.loads(excessive.stderr)["code"], "image_limit")
        self.assertIn("--loops 1", json.loads(excessive.stderr)["message"])
        self.assertEqual(self.render("--play", "--loops", "1", *PLAIN, data=apng(0xffffffff)),
                         self.render("--play", *PLAIN, data=apng(1)))
        self.assertEqual(self.render("--play", "--frames", "1", *PLAIN, data=apng(0xffffffff)), b"#\n")


class TerminalImages(PlaybackTerminal, unittest.TestCase):
    def test_clear_before_each_file_or_slide_and_once_for_a_grid_or_movie(self):
        clear = b"\x1b[2J\x1b[H"
        for name in NAMES:
            for args, count in [((RIDGE,), 1), ((RIDGE, RIDGE), 2), ((RIDGE, RIDGE, "--grid", "2"), 1),
                                ((RIDGE, RIDGE, "--slideshow-ms", "10", "--loops", "2"), 4),
                                ((FLIGHT, "--play", "--frames", "3", "--fps", "1000"), 1),
                                ((FLIGHT, "--snapshot", "1"), 1)]:
                status, out, err = self.terminal(name, *args, "--width", "7", "--no-colour",
                                                 "--clear", command="image")
                self.assertEqual((status, err, out.count(clear)), (0, b"", count), args)
                self.assertTrue(out.startswith((clear, HIDE + clear)))
            status, out, err = self.terminal(name, RIDGE, RIDGE.with_name("missing"), "--clear", command="image")
            self.assertEqual((status, out, json.loads(err)["code"]), (1, b"", "input_error"))

    def test_relative_position_preserves_the_column_and_unrelated_cells(self):
        for name in NAMES:
            status, out, err = self.terminal(name, "--width", "2", "--height", "2", "--stretch", "--relative",
                                             "on", "--no-colour", data=WHITE, command="image")
            row = b"\x1b7@@\x1b8"
            self.assertEqual((status, out, err), (0, row + b"\x1bD" + row + b"\r\n", b""))
            status, out, err = self.terminal(name, "--play", *PLAIN, "--viewport", "3x2", "--canvas-anchor", "s",
                                             "--relative", "on", "--fps", "500", command="image", data=gif())
            empty = b"\x1b7\x1b[3X\x1b8\x1bD"
            first = empty + b"\x1b7\x1b[3X#\x1b8"
            last = empty + b"\x1b7\x1b[3X# #\x1b8"
            self.assertEqual((status, err), (0, b""))
            self.assertEqual(out, HIDE + first + b"\x1b[1A" + last + b"\x1b[?25h\r\n")

    def test_relative_no_newline_leaves_the_cursor_after_the_last_glyph(self):
        flags = (*PLAIN, "--no-newline", "--relative", "on")
        for args, expected in [
            (("--snapshot", "1"), b"# #"),
            (("--snapshot", "1", "--viewport", "3x2", "--canvas-anchor", "s"), b"\x1b7\x1b8\x1bD# #"),
            (("--play", "--fps", "500"), HIDE + b"\x1b7\x1b[3X#\x1b8\x1b[3X# #\x1b[?25h"),
        ]:
            result = self.terminal("./gbolt", *args, *flags, command="image", data=gif())
            self.assertEqual(result, (0, expected, b""), args)

    def test_resume_repaints_below_the_shell_without_clearing_again(self):
        clear = b"\x1b[2J\x1b[H"
        for flags in (("--clear",), ("--relative", "on")):
            # The cursor can hide before the first frame arrives. Wait
            # for the erase-line marker only in the mode that emits it.
            clears = int("--clear" in flags)
            status, out, err = self.terminal("./gbolt", "--play", *PLAIN, "--fps", "6", *flags,
                                             command="image", data=gif(), action="suspend", after=clears)
            self.assertEqual((status, err), (0, b""))
            self.assertEqual(out.count(clear), clears)
            self.assertEqual(out.count(HIDE), 2)
            self.assertIn(b"$ fg\r\n" + HIDE, out)
            self.assertIn(b"# #", out.split(b"$ fg")[-1])
            self.assertTrue(out.endswith(b"\x1b[?25h\r\n"))

    def test_polite_outputs_finite_frames_without_touching_the_screen(self):
        for name in NAMES:
            args = ("--play", "--polite", "on", "--graphics", "probe", *PLAIN[:-1])
            status, out, err = self.terminal(name, *args, data=gif(), command="image")
            self.assertEqual((status, out, err), (0, b"#\r\n# #\r\n", b""))
            status, out, err = self.terminal(name, *args, "--colour", "rgb", data=gif(), command="image")
            self.assertEqual((status, err), (0, b""))
            self.assertIn(b"\x1b[38;2;", out)
            self.assertNotIn(HIDE, out)
            self.assertNotIn(CLEAR, out)
            self.assertNotIn(b"\x1b_G", out)
            self.assertNotIn(b"\x1b[6n", out)

    def test_screen_modes_reject_conflicting_settings_before_playback(self):
        for term, args in [("dumb", ("--relative", "on")), ("dumb", ("--clear",)),
                           ("xterm", ("--relative", "on", "--alternate-screen")),
                           ("xterm", ("--relative", "on", "--clear")),
                           ("xterm", ("--polite", "on", "--clear")),
                           ("xterm", ("--polite", "on", "--alternate-screen")),
                           ("xterm", ("--polite", "on", "--hold-ms", "200"))]:
            status, out, err = self.terminal("./gbolt", FLIGHT, "--play", *args, term=term, command="image")
            self.assertEqual((status, out, json.loads(err)["code"]), (2, b"", "invalid_arguments"), args)

    def test_relative_and_clear_restore_after_interrupt_or_shrink(self):
        for args in (("--relative", "on"), ("--clear",)):
            for action in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, "shrink"):
                # A relative redraw does not clear a whole line. Act as soon
                # as the terminal begins playback and hides the cursor.
                status, out, err = self.terminal("./gbolt", FLIGHT, "--play", "--continuous", "--fps", "50",
                                                 "--width", "6", *args, action=action, after=0, command="image")
                self.assertTrue(out.startswith(HIDE))
                self.assertTrue(out.endswith(RESTORE + b"\r\n"))
                if action == "shrink":
                    self.assertEqual((status, json.loads(err)["code"]), (2, "layout_error"))
                    # Restore the dimensions before the next case.
                    resize(self.slave, 6, 9)
                else:
                    self.assertIn(status, (-action, 128 + action))
                    self.assertEqual(err, b"")

    def test_relative_rejects_overwide_rows_before_writing(self):
        for extra in ((), ("--snapshot", "1"), ("--play",)):
            status, out, err = self.terminal("./glyphbolt", FLIGHT, "--width", "10", "--height", "2",
                                             "--stretch", "--relative", "on", *extra, command="image")
            self.assertEqual((status, out), (2, b""), extra)
            self.assertIn(json.loads(err)["code"], ("invalid_arguments", "layout_error"))

    def test_terminal_checks_and_redraws_include_viewport_offsets(self):
        for viewport in ("10x4", "9x7"):
            status, out, err = self.terminal("./gbolt", "--play", *PLAIN, "--viewport", viewport,
                                             "--canvas-anchor", "se", command="image", data=gif())
            self.assertEqual((status, out, json.loads(err)["code"]), (2, b"", "layout_error"))
        status, out, err = self.terminal("./gbolt", "--play", *PLAIN, "--viewport", "8x3",
                                         "--canvas-anchor", "se", "--fps", "500", command="image", data=gif())
        self.assertEqual((status, err), (0, b""))
        self.assertIn(b"     #\r\x1b[2A", out)
        self.assertTrue(out.endswith(b"     # #\x1b[?25h\r\n"))

        status, out, err = self.terminal("./gbolt", "--play", *PLAIN, "--viewport", "8x3",
                                         "--canvas-anchor", "se", "--continuous", "--alternate-screen",
                                         action="shrink", command="image", data=gif())
        self.assertEqual((status, json.loads(err)["code"]), (2, "layout_error"))
        self.assertTrue(out.endswith(LEAVE))

    def test_continuous_pass_budget_fails_before_entering_the_screen(self):
        data = gif()[:19] + gif()[19:-1] * 65 + b";"
        status, out, err = self.terminal("./gbolt", "--continuous", "--play", "--width", "4096",
                                         "--height", "256", "--stretch", command="image", data=data)
        self.assertEqual((status, out), (2, b""))
        self.assertEqual(json.loads(err)["code"], "image_limit")
        self.assertIn("omit --continuous", json.loads(err)["message"])

    def test_source_delays_rescale_and_restore_screen(self):
        for flags, seconds in (((), 0.20), (("--speed", "50"), 0.40), (("--fps", "20"), 0.20)):
            started = time.monotonic()
            status, out, err = self.terminal("./glyphbolt", "--play", "--width", "3", "--height", "1",
                                             "--alternate-screen", "--hold-ms", "30", *flags,
                                             command="image", data=apng())
            self.assertGreaterEqual(time.monotonic() - started, seconds + 0.01)
            self.assertEqual((status, err), (0, b""))
            self.assertTrue(out.startswith(ENTER))
            self.assertTrue(out.endswith(RESTORE + LEAVE))
            self.assertEqual(out.count(CLEAR), 4)

    def test_restore_on_bad_frame_resize_and_interrupt(self):
        status, out, err = self.terminal("./gbolt", "--play", "--alternate-screen", "--fps", "100",
                                         command="image", data=apng(corrupt=True))
        self.assertEqual((status, json.loads(err)["code"]), (2, "invalid_image"))
        self.assertTrue(out.endswith(RESTORE + LEAVE))
        status, out, err = self.terminal("./gbolt", "--play", "--continuous", "--fps", "50", FLIGHT,
                                         action="shrink", command="image")
        self.assertEqual((status, json.loads(err)["code"]), (2, "layout_error"))
        self.assertTrue(out.endswith(RESTORE + b"\r\n"))
        status, out, err = self.terminal("./glyphbolt", "--slideshow-ms", "15", "--continuous",
                                         "--alternate-screen", RIDGE, WEBP, action=signal.SIGINT,
                                         after=12, command="image")
        self.assertIn(status, (-signal.SIGINT, 128 + signal.SIGINT))
        self.assertEqual(err, b"")
        self.assertEqual(out.count(HIDE), 1)
        self.assertTrue(out.endswith(RESTORE + LEAVE))

    def test_resume_and_stalled_output(self):
        status, out, err = self.terminal("./gbolt", "--play", "--alternate-screen", WEBP, "--fps", "10",
                                         "--loops", "2", action="suspend", command="image")
        self.assertEqual((status, err), (0, b""))
        self.assertIn(RESTORE + LEAVE + b"$ fg\r\n" + ENTER, out)
        self.assertTrue(out.endswith(RESTORE + LEAVE))
        status, out, err = self.terminal("./gbolt", "--slideshow-ms", "50", "--loops", "2",
                                         "--height", "1", RIDGE, WEBP, stall=0.45, command="image")
        self.assertEqual((status, err), (0, b""))
        self.assertEqual(out.count(CLEAR), 4)
        self.assertTrue(out.endswith(RESTORE + b"\r\n"))
        self.assertGreaterEqual(time.monotonic() - self.unblocked, 0.1)

    def test_still_and_dumb_terminal_never_enter_playback(self):
        for flags, term, expected in ((("--snapshot", "1"), "xterm", b"##\r\n"),
                                      (("--play", "--frames", "2"), "dumb", b"#\r\n##\r\n")):
            status, out, err = self.terminal("./gbolt", *PLAIN, *flags, data=apng(), term=term, command="image")
            self.assertEqual((status, out, err), (0, expected, b""))
        status, out, err = self.terminal("./glyphbolt", "--play", "--continuous", term="dumb", command="image")
        self.assertEqual((status, out, json.loads(err)["code"]), (2, b"", "invalid_arguments"))
