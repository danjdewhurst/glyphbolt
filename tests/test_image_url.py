"""Explicit HTTP inputs. All transfers use a temporary loopback fixture."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import tempfile
import threading
import unittest

from test_image import ImageCommands, RIDGE
from test_render import NAMES, run


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.visits.append(self.path)
        path = self.path.partition("?")[0]
        if path.startswith("/hop/"):
            count = int(path.rsplit("/", 1)[1])
            target = f"/hop/{count-1}" if count > 1 else "/still"
        elif path == "/local":
            target = "file:///missing"
        elif path == "/login":
            target = f"http://test@127.0.0.1:{self.server.server_port}/still"
        else:
            target = None
        if target:
            self.send_response(302)
            self.send_header("Location", target)
            self.end_headers()
            return

        status = {"/denied": 403, "/redirect": 302}.get(path, 200)
        data = (Path("examples/flight.png") if path == "/movie" else RIDGE).read_bytes()
        data = {"/empty": b"", "/bad": b"untrusted\x1b[2Jdata"}.get(path, data)
        if path == "/limit":
            # A 4096-byte header followed by 4095 complete, white rows.
            header = b"P5\n4096 4095\n255\n"
            data = header[:3] + b" " * (4096 - len(header)) + header[3:] + b"\xff" * (4096 * 4095)
        self.send_response(status)
        if path == "/chunks":
            self.send_header("Transfer-Encoding", "chunked")
        else:
            size = 16 * 1024 * 1024 + 1 if path == "/large" else len(data)
            self.send_header("Content-Length", str(size))
        self.end_headers()
        if path == "/chunks":
            block = b"10000\r\n" + b"\0" * 65536 + b"\r\n"
            try:
                for _ in range(257):
                    self.wfile.write(block)
                self.wfile.write(b"0\r\n\r\n")
            except (BrokenPipeError, ConnectionResetError):
                pass  # Expected when the client reaches the byte limit.
        elif path != "/large":
            self.wfile.write(data)


class ImageURL(ImageCommands, unittest.TestCase):
    def test_url_syntax_and_mutually_exclusive_sources(self):
        for value in ("file:///x", "ftp://host/a", "https:///a", "http://", "http://:80",
                      "http://u@s/", "http://u:s@host/", "http://h\\a", "https://h/a\nb",
                      "https://h/\t", "https://h/a b", "https://h/Ω", "https://h/" + "x" * 4087):
            self.error("invalid_arguments", "--url", value)
        for extra in [("-",), ("photo",), ("--input", "-"), ("--input", "photo"),
                      ("--files-from", "-"), ("--url", "http://example.invalid"),
                      ("--watch",), ("--labels",), ("--links",), ("--slideshow-ms", "1"),
                      ("--formats",)]:
            self.error("invalid_arguments", "--url", "https://example.invalid/image", *extra)
        help_text = self.render("--url", "https://example.invalid/", "--help")
        self.assertIn(b"--url", help_text)
        self.assertIn(b"/usr/bin/curl 7.63.0", help_text)
        if not os.access("/usr/bin/curl", os.X_OK):
            self.error("input_error", "--url", "https://example.invalid/", status=1)


@unittest.skipUnless(os.access("/usr/bin/curl", os.X_OK), "optional /usr/bin/curl unavailable")
class Download(ImageCommands, unittest.TestCase):
    def setUp(self):
        server = HTTPServer(("127.0.0.1", 0), Fixture)
        self.addCleanup(server.server_close)
        self.visits = server.visits = []
        self.url = f"http://127.0.0.1:{server.server_port}"
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)

    def test_binary_input_matches_local_file_and_animation(self):
        for args in [("--width", "24", "--colour", "rgb"), ("--graphics", "kitty"),
                     ("--format", "png", "--width", "16")]:
            self.assertEqual(self.render("--url", self.url + "/still", *args, data=b"ignored"),
                             self.render(RIDGE, *args))
        for args in [("--snapshot", "1"), ("--play", "--frames", "5", "--loops", "3"),
                     ("--play", "--format", "gif")]:
            self.assertEqual(self.render("--url", self.url + "/movie", "--width", "11", *args),
                             self.render("examples/flight.png", "--width", "11", *args))
        self.assertEqual(self.visits, 6 * ["/still"] + 6 * ["/movie"])

    def test_only_url_fetches_and_query_is_literal(self):
        target = self.url + "/still?x={1,2}&y=[3-5]&z=$USER"
        self.error("input_error", target, status=1)
        self.error("input_error", "--input", target, status=1)
        self.error("input_error", "--files-from", "-", data=target.encode(), status=1)
        self.assertFalse(self.visits)
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, ".curlrc").write_text('url = "' + self.url + '/extra"\n')
            env = dict(os.environ, HOME=tmp, CURL_HOME=tmp, PATH=tmp, http_proxy="http://127.0.0.1:1",
                       NO_PROXY="", no_proxy="")
            actual = run("/bin/sh", "-c", 'exec 0<&-; exec "$@"', "sh", "./gbolt", "image", "--url", target, "--width", "24", "--no-colour",
                         data=None, env=env)
            self.assertEqual((actual.returncode, actual.stderr), (0, b""))
            self.assertEqual(actual.stdout, self.render(RIDGE, "--width", "24", "--no-colour"))
        self.assertEqual(self.visits, ["/still?x={1,2}&y=[3-5]&z=$USER"])

    def test_three_redirects_and_no_credential_or_protocol_changes(self):
        self.assertEqual(self.render("--url", self.url + "/hop/3"), self.render(RIDGE))
        self.assertEqual(self.visits, ["/hop/3", "/hop/2", "/hop/1", "/still"] * 2)
        self.visits.clear()
        for path in ("/hop/4", "/local", "/login", "/redirect"):
            self.error("input_error", "--url", self.url + path, status=1)
        self.assertNotIn("/still", self.visits)

    def test_exact_byte_limit_includes_the_last_row(self):
        size = ("--width", "2", "--height", "2", "--ascii")
        white = self.render(*size, data=b"P5\n2 2\n255\n" + b"\xff" * 4)
        self.assertEqual(self.render("--url", self.url + "/limit", *size), white)

    def test_interrupt_reaches_a_stalled_download(self):
        # Wait for the HTTP request before sending the foreground group
        # a terminal interrupt. A leaked curl would leave this socket open.
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen(1)
            server.settimeout(4)
            url = f"http://127.0.0.1:{server.getsockname()[1]}/stall"
            with subprocess.Popen([NAMES[0], "image", "--url", url], start_new_session=True,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
                try:
                    conn, _ = server.accept()
                    with conn:
                        conn.settimeout(3)
                        with conn.makefile("rb") as request:
                            self.assertTrue(request.readline().startswith(b"GET /stall "))
                            while request.readline() not in (b"", b"\r\n"):
                                pass
                            os.killpg(proc.pid, signal.SIGINT)
                            self.assertEqual(proc.communicate(timeout=3), (b"", b""))
                            self.assertNotEqual(proc.returncode, 0)
                            self.assertEqual(request.read(1), b"")
                finally:
                    if proc.poll() is None:
                        os.killpg(proc.pid, signal.SIGKILL)

    def test_limits_and_failures_keep_the_output_and_hide_the_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp, "present.txt")
            destination.write_text("saved")
            for path, status, code in [("/large", 2, "invalid_input"), ("/chunks", 2, "invalid_input"),
                                       ("/empty", 2, "invalid_input"), ("/bad", 2, "unsupported_image"),
                                       ("/denied", 1, "input_error")]:
                for name in NAMES:
                    p = run(name, "image", "--url", self.url + path + "?private-marker",
                            "--json-errors", "--output", destination, "--overwrite")
                    self.assertEqual((p.returncode, p.stdout), (status, b""), (path, p.stderr))
                    self.assertEqual(json.loads(p.stderr)["code"], code)
                    self.assertNotIn(b"private-marker", p.stderr)
                    self.assertNotIn(b"127.0.0.1", p.stderr)
                    self.assertNotIn(b"untrusted", p.stderr)
                    self.assertEqual(destination.read_text(), "saved")
