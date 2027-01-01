"""Exercise both release entry points from the workspace root."""

import json
import os
from pathlib import Path
import subprocess
import unittest


class CliTests(unittest.TestCase):
    def invoke(self, *args, **kwargs):
        results = []
        for name in ("./glyphbolt", "./gbolt"):
            proc = subprocess.run(
                [name, *args], stderr=subprocess.PIPE, timeout=3,
                stdout=kwargs.get("stdout", subprocess.PIPE),
                stdin=kwargs.get("stdin"), input=kwargs.get("input"),
            )
            results.append((proc.returncode, proc.stdout, proc.stderr))
        self.assertEqual(*results)
        return results[0]

    def test_success(self):
        startup = Path("benchmarks/startup.txt").read_bytes()
        self.assertEqual(self.invoke(stdin=subprocess.DEVNULL), (0, startup, b""))
        self.assertEqual(self.invoke("--json-errors", "--version", input=b"input"),
                         (0, startup, b""))
        status, help_text, err = self.invoke("--help", input=b"")
        self.assertEqual((status, err), (0, b""))
        self.assertEqual(self.invoke("-h", input=b""), (0, help_text, b""))
        for word in (b"glyphbolt", b"gbolt", b"--json-errors", b"--version", b"--help"):
            self.assertIn(word, help_text)
        self.assertNotIn(b"\x1b", help_text)

    def test_usage_errors(self):
        status, out, err = self.invoke("\x1b[2J", input=b"")
        self.assertEqual((status, out), (2, b""))
        self.assertIn(b"--help", err)
        self.assertNotIn(b"\x1b", err)
        for args in (("--unknown", "--json-errors"), ("--json-errors", "banner"),
                     ("--json-errors", "-h", "--version")):
            status, out, err = self.invoke(*args, input=b"")
            self.assertEqual((status, out), (2, b""))
            error = json.loads(err)
            self.assertEqual(error["code"], "invalid_arguments")
            self.assertIn("--help", error["message"])

    def test_closed_pipe(self):
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer, "wb") as pipe:
            self.assertEqual(self.invoke("--help", stdout=pipe, input=b""), (0, None, b""))

    @unittest.skipUnless(Path("/dev/full").exists(), "requires /dev/full")
    def test_output_error(self):
        with open("/dev/full", "wb") as full:
            status, _, err = self.invoke("--json-errors", stdout=full, input=b"")
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(err)["code"], "output_error")
