"""Decode the public terminal streams independently using the Python standard library."""

import base64
import fcntl
import json
import os
from pathlib import Path
import pty
import random
import re
import select
import signal
import struct
import subprocess
import tempfile
import termios
import time
import unittest
import zlib

from test_image import IMAGES, RIDGE, WHITE, rgba
from test_render import NAMES, run

ESC, ST = b"\x1b", b"\x1b\\"
KITTY = {"TERM": "xterm-kitty", "KITTY_WINDOW_ID": "1"}
ITERM = {"TERM": "xterm-256color", "TERM_PROGRAM": "iTerm.app",
         "ITERM_SESSION_ID": "test", "TERM_PROGRAM_VERSION": "3.5.0"}


def commands(wire):
    assert wire.endswith(ST)
    return wire[:-2].split(ST)


def kitty(wire):
    packets = commands(wire)
    payload = bytearray()
    for i, packet in enumerate(packets):
        assert packet.startswith(ESC + b"_G")
        control, data = packet[3:].split(b";")
        pairs = [pair.split(b"=") for pair in control.split(b",")]
        keys = dict(pairs)
        assert len(keys) == len(pairs)
        assert keys.pop(b"q") == b"2"
        assert keys.pop(b"m") == (b"1" if i + 1 < len(packets) else b"0")
        if i == 0:
            size = int(keys.pop(b"s")), int(keys.pop(b"v"))
            compression = keys.pop(b"o", None)
            assert compression in (None, b"z")
            assert keys == {b"t": b"d", b"a": b"T", b"f": b"32"}
        else:
            assert not keys
        assert 0 < len(data) <= 4096 and len(data) % 4 == 0
        if i + 1 < len(packets):
            assert b"=" not in data
        payload.extend(base64.b64decode(data, validate=True))
    if compression:
        stream = zlib.decompressobj()
        payload = stream.decompress(payload)
        assert stream.eof and not stream.unused_data
    assert len(payload) == size[0] * size[1] * 4
    return size, bytes(payload)


def iterm_png(wire):
    osc = ESC + b"]1337;"
    parts = commands(wire)
    assert all(p.startswith(osc) and len(p) + len(ST) <= 1 << 20 for p in parts)
    if len(parts) == 1:
        header, data = parts[0].split(b":")
        assert header.startswith(osc + b"File=inline=1;size=")
    else:
        header = parts[0]
        assert header.startswith(osc + b"MultipartFile=inline=1;size=")
        assert parts[-1] == osc + b"FileEnd" and len(parts) > 3
        prefix = osc + b"FilePart="
        assert all(p.startswith(prefix) for p in parts[1:-1])
        data = b"".join(p[len(prefix):] for p in parts[1:-1])
    png = base64.b64decode(data, validate=True)
    assert len(png) == int(header.rsplit(b"=", 1)[1])
    return png


def png_pixels(png):
    """Read non-interlaced RGB(A), validating chunk CRCs and undoing all five PNG filters."""
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    chunks = []
    while pos < len(png):
        size, tag = struct.unpack_from(">I4s", png, pos)
        end = pos + 8 + size
        assert zlib.crc32(png[pos + 4:end]) == struct.unpack_from(">I", png, end)[0]
        chunks.append((tag, png[pos + 8:end]))
        pos = end + 4
    assert chunks[0][0] == b"IHDR" and chunks[-1] == (b"IEND", b"")
    assert all(tag == b"IDAT" for tag, _ in chunks[1:-1])
    width, height, depth, kind, comp, filt, interlace = struct.unpack(">IIBBBBB", chunks[0][1])
    assert kind in (2, 6) and (depth, comp, filt, interlace) == (8, 0, 0, 0)
    step = 3 if kind == 2 else 4
    stride = width * step
    raw = zlib.decompress(b"".join(chunk for _, chunk in chunks[1:-1]))
    assert len(raw) == height * (stride + 1)
    above = bytes(stride)
    pixels = bytearray()
    for pos in range(0, len(raw), stride + 1):
        mode = raw[pos]
        assert mode <= 4
        row = bytearray(raw[pos + 1:pos + 1 + stride])
        for i in range(stride):
            a = row[i - step] if i >= step else 0
            b = above[i]
            c = above[i - step] if i >= step else 0
            if mode == 4:
                prediction = min((a, b, c), key=lambda v: abs(a + b - c - v))
            else:
                prediction = (0, a, b, (a + b) // 2)[mode]
            row[i] = (row[i] + prediction) % 256
        above = row
        if step == 4:
            pixels.extend(row)
        else:
            for i in range(0, stride, step):
                pixels.extend(row[i:i + 3] + b"\xff")
    return (width, height), bytes(pixels)


def sixel(wire):
    """Expand colour planes, carriage returns, repeats and six-row bands."""
    packet, = commands(wire)
    header = re.match(rb'\x1bP0;1q"1;1;(\d+);(\d+)', packet)
    width, height = map(int, header.groups())
    pixels = bytearray(width * height * 4)
    colours = {}
    pos, x, y = header.end(), 0, 0
    token = re.compile(rb"#(\d+)(?:;2;(\d+);(\d+);(\d+))?|(?:!(\d+))?([?-~])|[-$]")
    while pos < len(packet):
        match = token.match(packet, pos)
        assert match, pos
        pos = match.end()
        if match[1]:
            slot = int(match[1])
            assert 0 <= slot <= 255
            if match[2]:
                levels = [int(match[i]) for i in (2, 3, 4)]
                assert slot not in colours and max(levels) <= 100
                colours[slot] = bytes((n * 255 + 50) // 100 for n in levels) + b"\xff"
            ink = colours[slot]
        elif match[6]:
            count, mask = int(match[5] or 1), ord(match[6]) - 63
            assert 1 <= count <= 255 and x + count <= width
            for dy in range(6):
                if (1 << dy) & mask:
                    assert y + dy < height
                    start = ((y + dy) * width + x) * 4
                    end = start + count * 4
                    assert not any(pixels[start + 3:end:4])
                    pixels[start:end] = ink * count
            x += count
        else:
            x = 0
            if match[0] == b"-":
                y += 6
                assert y < height
    assert y + 6 >= height
    return (width, height), bytes(pixels)


def unwrap(wire, via):
    if via == "screen":
        chunks = commands(wire)
        assert all(p.startswith(ESC + b"P") and 0 < len(p) - 2 <= 200 for p in chunks)
        return b"".join(p[2:] for p in chunks)
    # tmux sees a complete command per DCS, with each ESC doubled.
    prefix = ESC + b"Ptmux;"
    pos, data = 0, bytearray()
    while pos < len(wire):
        assert wire.startswith(prefix + ESC * 2, pos)
        end = wire.index(ESC * 2 + b"\\" + ST, pos) + 3
        assert end + len(ST) - pos <= 1 << 20
        inner = wire[pos + len(prefix):end]
        assert ESC not in inner[2:-3]
        data.extend(inner.replace(ESC * 2, ESC))
        pos = end + len(ST)
    return bytes(data)


class GraphicsCLI(unittest.TestCase):
    def render(self, protocol, *args, data=b"", env=None):
        results = []
        for name in NAMES:
            p = run(name, "image", "--graphics", protocol, *args, data=data,
                    start_new_session=True, env=env)
            self.assertEqual((p.returncode, p.stderr), (0, b""), (protocol, args))
            results.append(p.stdout)
        self.assertEqual(*results)
        return results[0]

    def error(self, code, *args, data=WHITE):
        p = run("./gbolt", "image", *args, "--json-errors", data=data, start_new_session=True)
        self.assertEqual((p.returncode, p.stdout), (2, b""), (args, p.stderr))
        self.assertEqual(json.loads(p.stderr)["code"], code)
        self.assertNotIn(ESC, p.stderr)

    def test_rgba_and_png_round_trip_no_source_metadata(self):
        # Include ESC, BEL and ST in pixel data and the input metadata.
        pixels = b"\x1b\\\x07\xff\0\x80\xff\0\xff\xff\xff\x80" * 500
        png = rgba(30, 50, pixels)
        comment = b"tEXtTitle\0private\x1b]52;injected\x07"
        png = (png[:33] + struct.pack(">I", len(comment) - 4) + comment
               + struct.pack(">I", zlib.crc32(comment)) + png[33:])
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "PRIVATE-NAME-\x1b.png"
            source.write_bytes(png)
            for protocol in ("kitty", "iterm2"):
                out = self.render(protocol, source)
                self.assertEqual(out, self.render(protocol, "--input", "-", data=png))
                self.assertNotIn(b"PRIVATE", out)
                self.assertNotIn(b"\x07", out)
                decoded = kitty(out) if protocol == "kitty" else png_pixels(iterm_png(out))
                self.assertEqual(decoded, ((30, 50), pixels))
        raw = self.render("kitty", "--escape-compression", "off", data=png)
        packed = self.render("kitty", "--escape-compression", "on", data=png)
        self.assertEqual(kitty(raw), kitty(packed))
        self.assertGreater(len(commands(raw)), 1)
        self.assertIn(b"o=z,", packed)
        self.assertLess(len(packed), len(raw))

    def test_kitty_exact_chunk_boundary_and_iterm_multipart(self):
        for width in (767, 768, 769, 1536):
            pixels = random.Random(width).randbytes(width * 4)
            wire = self.render("kitty", "--escape-compression", "off", data=rgba(width, 1, pixels))
            self.assertEqual(len(commands(wire)), (width + 767) // 768)
            self.assertEqual(kitty(wire), ((width, 1), pixels))
        pixels = random.Random(42).randbytes(512 * 400 * 4)
        data = rgba(512, 400, pixels)
        out = self.render("iterm2", "--passthrough", "tmux", data=data)
        wire = unwrap(out, "tmux")
        self.assertIn(b"MultipartFile=inline=1;", wire)
        self.assertEqual(png_pixels(iterm_png(wire)), ((512, 400), pixels))

    def test_source_size_after_decoding_orientation_and_svg(self):
        photo = (IMAGES / "f-progressive.jpg").read_bytes()
        rotate = bytes.fromhex("ffe10022 457869660000 49492a00 08000000 0100 12010300 01000000 06000000 00000000")
        tagged = photo[:2] + rotate + photo[2:]
        stored = self.render("kitty", "--no-orient", data=tagged)
        self.assertEqual(stored, self.render("kitty", data=photo))
        self.assertEqual(kitty(stored)[0], (6, 4))
        self.assertEqual(kitty(self.render("kitty", data=tagged))[0], (4, 6))
        svg = b"<svg viewBox='0 0 3 2'><rect width='3' height='2' fill='red'/></svg>"
        self.assertEqual(png_pixels(iterm_png(self.render("iterm2", data=svg))),
                         ((3, 2), b"\xff\0\0\xff" * 6))
        self.assertEqual(self.terminal(KITTY, "--graphics", "auto", data=svg, dims=(5, 10, 0, 0)),
                         self.terminal(KITTY, data=svg, dims=(5, 10, 0, 0)))

    def test_sixel_transparency_colour_planes_edges_and_repeats(self):
        # Leave an entire band blank, then paint a single pixel in the final row.
        clear = b"\xfa\x05\x0c\0"
        red, green = b"\xff\0\0\xff", b"\0\xff\0\x80"
        first = (red * 261 + clear * 5 + green) + (green * 11 + red * 256) * 5
        pixels = first + clear * (267 * 7 - 1) + red
        data = rgba(267, 13, pixels)
        packed = self.render("sixel", data=data)
        raw = self.render("sixel", "--escape-compression", "off", data=data)
        self.assertLess(len(packed), len(raw))
        self.assertNotIn(b"!", raw)
        self.assertEqual(sixel(raw), sixel(packed))
        expected = pixels.replace(clear, bytes(4)).replace(green, b"\0\x80\0\xff")
        self.assertEqual(sixel(raw), ((267, 13), expected))

    def test_sixel_adaptive_palette_preserves_a_gradient_and_a_hard_edge(self):
        pixels = b"".join(bytes((x * 4, y * 8, 255 if x < 32 else 0, 255))
                          for y in range(32) for x in range(64))
        wire = self.render("sixel", data=rgba(64, 32, pixels))
        size, decoded = sixel(wire)
        self.assertEqual(size, (64, 32))
        self.assertEqual(decoded[2::4], pixels[2::4])
        self.assertEqual(decoded[3::4], pixels[3::4])
        self.assertLess(max(abs(a - b) for a, b in zip(decoded, pixels)), 24)

    def test_multiplexers_preserve_every_inner_command(self):
        for protocol in ("kitty", "iterm2", "sixel"):
            direct = self.render(protocol, RIDGE)
            for via in ("tmux", "screen"):
                wire = self.render(protocol, "--passthrough", via, RIDGE)
                self.assertEqual(unwrap(wire, via), direct)

    def test_compress_repeats_only_in_explicit_ansi(self):
        args = (RIDGE, "--width", "80", "--symbols", "half", "--colour", "256")
        plain = self.render("characters", *args)
        self.assertEqual(plain, self.render("characters", *args, "--escape-compression", "off"))
        compressed = self.render("characters", *args, "--escape-compression", "on")
        self.assertLess(len(compressed), len(plain))
        expanded = re.sub(r"(.)\x1b\[(\d+)b", lambda m: m[1] * (int(m[2]) + 1), compressed.decode())
        self.assertEqual(expanded.encode(), plain)

    def test_headless_default_and_auto_stay_plain_even_with_terminal_hints(self):
        expected = Path("benchmarks/image.txt").read_bytes()
        for env in (KITTY, ITERM):
            self.assertEqual(run("./glyphbolt", "image", RIDGE, env=env).stdout, expected)
            self.assertEqual(self.render("auto", RIDGE, env=env), expected)
            self.assertEqual(self.render("characters", RIDGE, env=env), expected)
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "art"
            p = run("./glyphbolt", "image", RIDGE, "--graphics", "auto", "--output", target, env=KITTY)
            self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b"", b""))
            self.assertEqual(target.read_bytes(), expected)
            for protocol in ("kitty", "iterm2", "sixel"):
                self.error("invalid_arguments", "--graphics", protocol, "--output", target, "--overwrite")
                self.assertEqual(target.read_bytes(), expected)
            self.error("invalid_arguments", "--colour", "rgb", "--escape-compression", "on",
                       "--output", target, "--overwrite")
            self.assertEqual(target.read_bytes(), expected)

    def test_batches_keep_layout_and_compression_preserves_label_positions(self):
        args = (RIDGE, "examples/beacon.svg", "--frame", "--grid", "2", "--labels",
                "--centre-y", "--width", "80", "--symbols", "half", "--colour", "256")
        literal = self.render("characters", *args)
        compressed = self.render("characters", *args, "--escape-compression", "on")
        self.assertLess(len(compressed), len(literal))
        expanded = re.sub(r"(.)\x1b\[(\d+)b", lambda m: m[1] * (int(m[2]) + 1), compressed.decode())
        self.assertEqual(expanded.encode(), literal)
        for flags in [args, (RIDGE, RIDGE), (RIDGE, "--format", "png"),
                      ("examples/flight.png", "--snapshot", "1"),
                      ("examples/flight.png", "--play", "--frames", "2", "--format", "webp"),
                      (RIDGE, RIDGE, "--slideshow-ms", "20", "--format", "gif")]:
            with self.subTest(flags=flags):
                result = run("./gbolt", "image", *flags, env=KITTY)
                self.assertEqual((result.returncode, result.stderr), (0, b""))
                self.assertEqual(self.render("auto", *flags, env=KITTY), result.stdout)

    def test_graphics_conflicts_fail_before_reading_the_image_or_list(self):
        for flags in [("--graphics", "kitty", RIDGE, "-"), ("--graphics", "sixel", "--files-from", "-"),
                      ("--graphics", "kitty", "--play"), ("--graphics", "iterm2", "--snapshot", "1"),
                      ("--graphics", "sixel", "--format", "png"),
                      ("--escape-compression", "on", "--colour", "rgb", "--format", "ansi"),
                      ("--escape-compression", "on", "--colour", "auto"),
                      ("--escape-compression", "on", "--colour", "256", "--play")]:
            with self.subTest(flags=flags):
                with subprocess.Popen(["./gbolt", "image", *flags, "--json-errors"], stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True) as p:
                    try:
                        self.assertEqual(p.wait(timeout=3), 2)
                        self.assertEqual(json.loads(p.stderr.read())["code"], "invalid_arguments")
                        self.assertEqual(p.stdout.read(), b"")
                    finally:
                        if p.poll() is None:
                            p.kill()

    def test_invalid_options_and_limits_publish_nothing(self):
        for args in [
            ("--graphics", "bad"), ("--graphics", "kitty", "--graphics", "auto"),
            ("--graphics", "kitty", "--width", "40"), ("--graphics", "sixel", "--no-colour"),
            ("--graphics", "iterm2", "--ascii"), ("--graphics", "kitty", "--flip-x"),
            ("--passthrough", "tmux"), ("--graphics", "auto", "--passthrough", "screen"),
            ("--graphics", "sixel", "--passthrough", "other"), ("--escape-compression", "on"),
            ("--graphics", "auto", "--escape-compression", "on"),
            ("--graphics", "iterm2", "--escape-compression", "off"),
            ("--graphics", "kitty", "--escape-compression", "maybe"),
        ]:
            self.error("invalid_arguments", *args)
        self.error("invalid_image", "--graphics", "sixel", data=RIDGE.read_bytes()[:40])
        self.error("invalid_arguments", "--graphics", "kitty", data=b"")
        for protocol in ("kitty", "iterm2", "sixel"):
            self.error("image_limit", "--graphics", protocol, data=b"P5\n4097 1\n255\n" + bytes(4097))
            # Refuse dimensions over the native pixel limit before reading
            # the raster. Auto can still render large inputs as characters.
            self.error("image_limit", "--graphics", protocol, data=b"P5\n2049 1024\n255\n")
        self.error("invalid_image", "--graphics", "auto", data=b"P5\n2049 1024\n255\n")
        # Use all 256 colour planes across the width of each band.
        row = b"".join(bytes((x % 16 * 16, x // 16 * 16, 0)) for x in range(256)) * 16
        # Two bands are valid directly but exceed tmux's single-packet limit.
        large = b"P6\n4096 12\n255\n" + row * 12
        self.assertGreater(len(self.render("sixel", "--escape-compression", "off", data=large)), 1 << 20)
        self.error("image_limit", "--graphics", "sixel", "--escape-compression", "off",
                   "--passthrough", "tmux", data=large)
        # 16 full bands plus 64 more colour planes fit directly, but the
        # screen wrappers push the stream over 16 MiB. 18 bands always fail.
        near = b"P6\n4096 97\n255\n" + row * 96 + row[:192] * 64
        self.error("image_limit", "--graphics", "sixel", "--escape-compression", "off",
                   "--passthrough", "screen", data=near)
        full = b"P6\n4096 108\n255\n" + row * 108
        self.error("image_limit", "--graphics", "sixel", "--escape-compression", "off", data=full)

    def terminal(self, env, *args, dims=(5, 10, 80, 80), data=WHITE):
        master, slave = pty.openpty()
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", *dims))
            before = termios.tcgetattr(slave)
            p = run("./glyphbolt", "image", *args, data=data, env=env, stdout=slave, start_new_session=True)
            self.assertEqual((p.returncode, p.stderr), (0, b""))
            self.assertEqual(before, termios.tcgetattr(slave))
            os.set_blocking(master, False)
            return os.read(master, 4096)
        finally:
            os.close(master)
            os.close(slave)

    def test_auto_requires_matching_direct_stdout_and_room(self):
        for env, protocol in [(KITTY, "kitty"), (ITERM, "iterm2")]:
            expected = self.render(protocol, data=WHITE) + b"\r\n"
            self.assertEqual(self.terminal(env, "--graphics", "auto"), expected)
            self.assertNotEqual(self.terminal(env), expected)
            for extra in [{"NO_COLOR": "yes"}, {"TMUX": "1"}, {"STY": "test"}, {"ZELLIJ": "0"},
                          {"TERM": "dumb"}, {"TERM": "unknown"}]:
                self.assertEqual(self.terminal(env | extra, "--graphics", "auto"), self.terminal(env | extra))
            for flags in [("--width", "5"), ("--no-colour",), ("--ascii",), ("--symbols", "blocks")]:
                self.assertEqual(self.terminal(env, "--graphics", "auto", *flags), self.terminal(env, *flags))
        for env in [{"TERM": "xterm-kitty"}, {"TERM_PROGRAM": "iTerm.app"}, KITTY | ITERM]:
            self.assertEqual(self.terminal(env, "--graphics", "auto"), self.terminal(env))
        for version in ("", "3", "3.x", "3.4.22", "2.99"):
            env = ITERM | {"TERM_PROGRAM_VERSION": version}
            self.assertEqual(self.terminal(env, "--graphics", "auto"), self.terminal(env))
        for dims in [(5, 10, 0, 0), (5, 10, 1, 1), (1, 10, 80, 16)]:
            self.assertEqual(self.terminal(KITTY, "--graphics", "auto", dims=dims),
                             self.terminal(KITTY, dims=dims))
        # This fits the reported terminal, but exceeds the protocol side limit.
        data = b"P5\n4097 1\n255\n" + bytes(4097)
        dims = (5, 10, 5000, 80)
        self.assertEqual(self.terminal(KITTY, "--graphics", "auto", data=data, dims=dims),
                         self.terminal(KITTY, data=data, dims=dims))

    def test_interrupt_cancels_a_partial_terminal_command(self):
        # A transfer larger than the PTY queue cannot finish before the signal.
        # Keep draining while the runtime writes its cleanup bytes.
        data = b"P6\n512 400\n255\n" + random.Random(42).randbytes(512 * 400 * 3)
        for protocol, via in [("kitty", "none"), ("iterm2", "tmux"), ("sixel", "screen")]:
            with self.subTest(protocol=protocol), tempfile.TemporaryFile() as source:
                source.write(data)
                source.seek(0)
                master, slave = pty.openpty()
                try:
                    before = termios.tcgetattr(slave)
                    flags = fcntl.fcntl(slave, fcntl.F_GETFL)
                    args = ["./gbolt", "image", "--graphics", protocol, "--passthrough", via]
                    with subprocess.Popen(args, start_new_session=True, stdin=source,
                                          stdout=slave, stderr=subprocess.PIPE) as proc:
                        try:
                            self.assertTrue(select.select([master], [], [], 3)[0])
                            out = bytearray(os.read(master, 4096))
                            proc.send_signal(signal.SIGINT)
                            deadline = time.monotonic() + 3
                            while time.monotonic() < deadline:
                                if select.select([master], [], [], 0.02)[0]:
                                    out.extend(os.read(master, 65536))
                                elif proc.poll() is not None:
                                    break
                            self.assertIn(proc.wait(timeout=1), (-signal.SIGINT, 130))
                            self.assertEqual(proc.stderr.read(), b"")
                        finally:
                            if proc.poll() is None:
                                proc.kill()
                    self.assertIn(b"\x18" + ST, out)
                    self.assertTrue(out.endswith(ST))
                    if protocol == "kitty":
                        self.assertTrue(out.endswith(b"a=d,d=p,x=1000000,y=1000000,q=2" + ST))
                    self.assertEqual(before, termios.tcgetattr(slave))
                    self.assertEqual(flags, fcntl.fcntl(slave, fcntl.F_GETFL))
                finally:
                    os.close(master)
                    os.close(slave)

    def test_forced_protocol_on_a_tty_and_closed_pipe(self):
        data = rgba(1, 33, b"\x80\x00\x80\xff" * 33)
        for protocol in ("kitty", "iterm2", "sixel"):
            flags = ("--passthrough", "tmux")
            wire = self.render(protocol, *flags, data=data)
            self.assertEqual(self.terminal({"TERM": "dumb"}, "--graphics", protocol, *flags, data=data),
                             b"\r\n" * 3 + b"\x1b[3A" + wire + b"\r\n" * 3)
            for dims, rows in [((2, 10, 80, 32), 1), ((1, 10, 80, 16), 0), ((5, 10, 0, 0), 0)]:
                prefix = b"\r\n\x1b[1A" if rows else b""
                self.assertEqual(self.terminal({}, "--graphics", protocol, *flags, data=data, dims=dims),
                                 prefix + wire + b"\r\n")
            reader, writer = os.pipe()
            os.close(reader)
            with os.fdopen(writer, "wb") as dest:
                p = run("./gbolt", "image", RIDGE, "--graphics", protocol, stdout=dest)
                self.assertEqual((p.returncode, p.stderr), (0, b""))
            p = run("./gbolt", "image", RIDGE, "--graphics", protocol, data=None,
                    start_new_session=True, preexec_fn=lambda: os.close(0))
            self.assertEqual((p.returncode, p.stderr, p.stdout), (0, b"", self.render(protocol, RIDGE)))
