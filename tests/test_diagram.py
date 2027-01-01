"""Local Mermaid input, diagnostics, terminal behaviour and safe output."""

import fcntl
import json
import os
from pathlib import Path
import pty
import re
import select
import struct
import subprocess
import tempfile
import termios
import unittest

from test_render import NAMES, run


FLOW = Path("examples/publish.mmd")


class DiagramCLI(unittest.TestCase):
    def render(self, *args, data=b"", **kwargs):
        results = [run(name, "diagram", *args, data=data, start_new_session=True, **kwargs)
                   for name in NAMES]
        for proc in results:
            self.assertEqual((proc.returncode, proc.stderr), (0, b""), args)
        self.assertEqual(results[0].stdout, results[1].stdout)
        return results[0].stdout

    def error(self, code, *args, data=b"", status=2, line=None, kind=None):
        for name in NAMES:
            p = run(name, "diagram", "--json-errors", *args, data=data, start_new_session=True)
            self.assertEqual((p.returncode, p.stdout), (status, b""), args)
            error = json.loads(p.stderr)
            self.assertEqual((error["code"], error.get("line"), error.get("kind")), (code, line, kind))
            self.assertTrue(error["message"])
            self.assertNotRegex(p.stderr, rb"[^\x20-\x7e\n]")

    def test_help_examples_and_completions(self):
        help_text = self.render("--help")
        self.assertIn(b"diagram", run("./gbolt", "--help").stdout)
        self.assertIn(b"flowchart", help_text)
        flags = set(re.findall(rb"--[a-z][a-z-]*", help_text))
        for shell in ("bash", "zsh"):
            script = run("./gbolt", "completions", shell).stdout
            self.assertIn(b"diagram", script)
            self.assertLessEqual(flags, set(re.findall(rb"--[a-z][a-z-]*", script)))
        self.assertIn("│Read├─ok─▶│Write│".encode(),
                      self.render("graph LR; Read -->|ok| Write", "--padding", "0"))

    def test_flowchart_sources_and_benchmark_match(self):
        for flags in ((), ("--ascii",)):
            art = self.render("--input", FLOW, "--width", "80", *flags)
            self.assertEqual(self.render(data=FLOW.read_bytes(), *flags), art)
            self.assertEqual(self.render(*flags, "--", FLOW.read_text()), art)
            self.assertNotIn(b" \n", art)
            self.assertNotIn(b"\x1b", art)
            for label in (b"Publish", b"Input", b"Output", b"Cache", b"retry", b"valid", b"Ship"):
                self.assertIn(label, art)
            if flags:
                self.assertNotRegex(art, rb"[^\x20-\x7e\n]")
                self.assertEqual(art, Path("benchmarks/flowchart.txt").read_bytes())
            else:
                self.assertIn("▶".encode(), art)

    def test_flowchart_width_spacing_orientation_and_rulers(self):
        src = "flowchart LR; A-->B"
        flags = ("--padding", "0", "--ascii")
        normal = b"+-+    +-+\n|A+--->|B|\n+-+    +-+\n"
        compact = b"+-+ +-+\n|A+>|B|\n+-+ +-+\n"
        self.assertEqual(self.render(src, *flags, "--width", "10"), normal)
        self.assertEqual(self.render(src, *flags, "--width", "7"), compact)
        self.assertIn(b"|B|<-----+A|", self.render(src, *flags, "--direction", "RL", "--spacing-x", "6"))
        ascending = self.render(src, *flags, "--direction", "BT", "--spacing-y", "3")
        self.assertEqual(len(ascending.splitlines()), 9)
        self.assertLess(ascending.index(b"B"), ascending.index(b"A"))
        self.assertIn(b"^", ascending)
        self.assertEqual(self.render("graph LR; A[界]-->B", *flags, "--coordinates"),
                         b"            1\n  01234567890\n0 +--+    +-+\n1 |??+--->|B|\n2 +--+    +-+\n")
        for name in NAMES:
            p = run(name, "--json-errors", "diagram", src, *flags, "--width", "6")
            self.assertEqual((p.returncode, p.stdout), (0, compact))
            warning = json.loads(p.stderr)
            self.assertEqual((warning["code"], warning["actual"], warning["target"]),
                             ("diagram_width", 7, 6))
            p = run(name, "diagram", src, *flags, "--width", "6")
            self.assertEqual((p.returncode, p.stdout), (0, compact))
            self.assertIn(b"7 columns", p.stderr)

    def test_classes_colour_only_the_label(self):
        source = "graph LR; A[界]:::hot-->B; classDef hot fill:white,color:#f30"
        plain = self.render(source, "--padding", "0")
        self.assertIn("│界├───▶│B│".encode(), plain)
        self.assertEqual(plain, self.render(source, "--padding", "0", "--no-colour"))
        for mode, prefix in (("rgb", b"\x1b[38;2;255;51;0m"), ("256", b"\x1b[38;5;"),
                             ("16", b"\x1b[91m")):
            art = self.render(source, "--padding", "0", "--colour", mode)
            self.assertIn(prefix, art)
            self.assertIn("界\x1b[0m".encode(), art)
            self.assertEqual(re.sub(rb"\x1b\[[0-9;]*m", b"", art), plain)

    def test_line_numbers_and_input_controls(self):
        for src, line, kind in (
            ("pie\nA", 1, "header"), ("erDiagram", 1, "unsupported"),
            ("---\ntitle: Build\n---\nflowchart TD\nA --> B\nB -->", 6, "edge"),
            ("%% comment\ngraph LR; A[missing", 2, "label"),
            ("graph LR\nsubgraph Tasks\nA", 2, "subgraph"),
            ("graph TD\nsubgraph one [Inputs]; A; end\none --> B", 3, "frame_node"),
            ("graph TD\nA --> Jobs\nsubgraph Jobs; B; end", 2, "frame_node"),
            ("graph LR\nA:::missing", 2, "class"),
            ('---\ntitle: "\\u001b[2J"\n---\ngraph; A', 2, "control"),
            ("graph LR\nA\n%% \x1b]52;c;secret\x07", 3, "control"),
            ("graph LR\nA[\u202etest]", 2, "control"),
            ("graph LR\nA[\x9b31m]", 2, "control"),
            ("graph LR\nA[\rX]", 2, "control"),
            ("graph LR\nA[" + "a" * 1025 + "]", 2, "limit"),
            ("graph\n" + "\n".join(f"N{i}" for i in range(129)), 130, "limit"),
        ):
            self.error("invalid_diagram", data=src.encode(), line=line, kind=kind)
        p = run("./gbolt", "diagram", data=b"graph\nA\nB -->")
        self.assertEqual((p.returncode, p.stdout), (2, b""))
        self.assertIn(b"Line 3", p.stderr)
        self.assertIn(b"diagram --help", p.stderr)

    def test_bad_options_and_missing_or_invalid_input(self):
        for flags in (("--direction", "ltr"), ("--padding", "17"), ("--padding", "oops"),
                      ("--spacing-x", "0"), ("--spacing-y", "65"), ("--width", "4097"),
                      ("--colour", "ansi"), ("--height", "10"), ("--repl",), ("--overwrite",),
                      ("--font", "missing"), ("--input", FLOW, "graph; A"),
                      ("--ascii", "--ascii"), ("--filter", "border")):
            self.error("invalid_arguments", *flags, data=b"graph; A")
        self.error("invalid_arguments")
        self.error("invalid_input", data=b"graph; \xff")
        self.error("invalid_input", data=b"x" * 1048577)
        self.error("input_error", "--input", "examples/missing.mmd", status=1)
        for name in NAMES:
            p = run(name, "diagram", "--json-errors", data=None, start_new_session=True,
                    preexec_fn=lambda: os.close(0))
            self.assertIn(p.returncode, (1, 2))
            self.assertEqual(p.stdout, b"")
            self.assertIn(json.loads(p.stderr)["code"], ("input_error", "invalid_arguments"))

    def test_save_protection_and_failed_render(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "source.mmd")
            source.write_bytes(FLOW.read_bytes())
            dest = Path(folder, "art.txt")
            alias = Path(folder, "alias.txt")
            alias.hardlink_to(source)
            p = run("./gbolt", "diagram", "--input", source, "--output", dest)
            self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b"", b""))
            original = self.render("--input", source)
            self.assertEqual(dest.read_bytes(), original)
            self.error("output_exists", "--output", dest, "--width", "1", data=source.read_bytes(), status=1)
            for target in (source, alias):
                self.error("output_error", "--input", source, "--output", target, "--overwrite", status=1)
                self.assertEqual(target.read_bytes(), FLOW.read_bytes())
            self.error("invalid_diagram", "--output", dest, "--overwrite", data=b"graph; A-->",
                       line=1, kind="edge")
            self.assertEqual(dest.read_bytes(), original)

    def test_terminal_width_colour_and_no_interactive_prompt(self):
        master, slave = pty.openpty()
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 7, 0, 0))
            before = termios.tcgetattr(slave)
            env = dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor", NO_COLOR="")
            source = b"graph LR; A:::hot-->B; classDef hot color:#a23"
            for args, expected, colour in (((), b"+>", True),
                                           (("--ignore-terminal",), b"+--->", True),
                                           (("--no-colour",), b"+>", False)):
                p = run("./gbolt", "diagram", "--ascii", "--padding", "0", *args,
                        stdout=slave, data=source, env=env, start_new_session=True)
                self.assertEqual((p.returncode, p.stderr), (0, b""))
                self.assertTrue(select.select([master], [], [], 1)[0])
                art = os.read(master, 4096)
                self.assertIn(expected, art)
                self.assertEqual(b"\x1b[38;2;170;34;51m" in art, colour)
            p = subprocess.run(["./glyphbolt", "diagram", "--json-errors"], stdin=slave,
                               capture_output=True, timeout=3, start_new_session=True)
            self.assertEqual((p.returncode, p.stdout), (2, b""))
            self.assertIn("--input", json.loads(p.stderr)["message"])
            self.assertEqual(termios.tcgetattr(slave), before)
        finally:
            os.close(master)
            os.close(slave)
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer, "wb") as pipe:
            self.render("graph LR; A --> B", stdout=pipe)
