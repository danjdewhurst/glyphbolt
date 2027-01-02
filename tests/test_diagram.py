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
        self.assertIn(b"erDiagram", help_text)
        self.assertIn(b"title: |", help_text)
        self.assertIn(b"examples/orders.mmd", help_text)
        self.assertIn(b"examples/frames.mmd", help_text)
        self.assertIn(b"@{ shape: cyl", help_text)
        self.assertIn(b"examples/order-shapes.mmd", help_text)
        self.assertIn(b"examples/labels.mmd", help_text)
        self.assertIn(b"examples/handoff.mmd", help_text)
        self.assertIn(rb"sequenceDiagram\n", help_text)
        # A crow's-foot operator like ||--o{ contains two hyphens.
        flags = set(re.findall(rb"(?<!\S)--[a-z][a-z-]*", help_text))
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

    def test_multiline_nodes_match_escaped_labels_in_files_pipes_and_arguments(self):
        path = Path("examples/labels.mmd")
        source = path.read_text()
        escaped = source.replace("Read\norder", r"Read\norder").replace("Order\nqueue", r"Order\nqueue")
        escaped = escaped.replace("Pack\nand ship", r"Pack\nand ship")
        for flags in ((), ("--padding", "0", "--width", "40", "--ascii"),
                      ("--direction", "BT", "--coordinates", "--colour", "rgb")):
            expected = self.render(*flags, escaped)
            self.assertEqual(self.render(*flags, "--input", path), expected)
            self.assertEqual(self.render(*flags, "--", source), expected)
            self.assertEqual(self.render(*flags, data=source.replace("\n", "\r\n").encode()), expected)
            self.assertNotIn(b"\r", expected)
            self.assertNotIn(b" \n", expected)
        opts = ("--padding", "0", "--ascii", "--no-colour")
        self.assertEqual(self.render(*opts, "--width", "80", source), Path("benchmarks/labels.txt").read_bytes())
        compact = self.render(*opts, "--width", "37", escaped)
        for name in NAMES:
            result = run(name, "diagram", *opts, "--width", "36", "--json-errors",
                         data=source.encode(), start_new_session=True)
            self.assertEqual((result.returncode, result.stdout), (0, compact))
            warning = json.loads(result.stderr)
            self.assertEqual((warning["code"], warning["actual"], warning["target"]),
                             ("diagram_width", 37, 36))

    def test_graph_statement_separators_preserve_quoted_line_breaks_and_styles(self):
        src = 'graph LR\nA["界é ] ; %%\nR&D"]:::hot -->|go| B\nclassDef hot color:#f30'
        for flags in ((), ("--ascii",), ("--colour", "rgb")):
            actual = self.render(*flags, "--padding", "0", src)
            self.assertEqual(actual, self.render(*flags, "--padding", "0", src.replace("\n", r"\n")))
            self.assertIn(b"R&D", actual)
            self.assertIn(b"] ; %%", actual)
            self.assertIn(b"???" if "--ascii" in flags else "界é".encode(), actual)

    def test_flowchart_brackets_and_angles_are_scoped_to_their_field(self):
        for source, label in [(r"A((Build (CI)\nstep))", b"Build (CI)"), (r"A(((End (x)\nstep)))", b"End (x)"),
                              (r"A{{Use {x}\nstep}}", b"Use {x}"), (r"A>x -> y\nstep]", b"x -> y")]:
            art = self.render("graph LR; " + source + " --> B", "--ascii")
            self.assertIn(label, art)
            self.assertIn(b"step", art)
        src = "graph LR\nA -- [0, 10) --> B\nC[Next]"
        art = self.render(data=src.encode())
        self.assertIn(b"[0, 10)", art)
        for field in ("f(x; y)", "[a; b]", "{50%%}", "|a;b|"):
            bare = "graph LR; A -- " + field + " --> B"
            self.assertEqual(self.render(bare), self.render('graph LR; A -- "' + field + '" --> B'))
        self.assertIn(b"Next", art)
        self.assertEqual(art, self.render(src.replace("\n", r"\n")))
        self.assertEqual(self.render(r"graph\nsubgraph A > B\nX\nend"),
                         self.render("graph\nsubgraph A > B\nX\nend"))

    def test_bracketed_label_errors_keep_physical_lines_after_frontmatter(self):
        for bad, line, kind in (
            ('A["one\ntwo]', 5, "label"), ("A[one\nB[other]", 5, "label"),
            ("A[one\ntwo] -->", 6, "edge"), ("A[one\ntwo]:::missing", 6, "class"),
            ("A[one\ntwo] --> B[three\nfour]; C -->", 7, "edge"),
            ("A[one\ntwo]\nB:::missing", 7, "class"),
            ("A[one\n%% \x1b[2J]", 6, "control"), ("A[one\nbad\rtext]", 6, "control"),
            ("A[" + "x\n" * 32 + "y]", 5, "limit"), ("A[one\n" + "Y" * 1021 + "]", 5, "limit"),
            (r"A --> B\nC -->", 5, "edge"),
        ):
            src = "---\ntitle: Checks\n---\nflowchart LR\n" + bad
            self.error("invalid_diagram", data=src.encode(), line=line, kind=kind)

    def test_frame_links_match_the_example_and_preserve_styles_at_narrow_widths(self):
        source = Path("examples/frames.mmd")
        opts = ("--padding", "0", "--width", "80")
        full = self.render("--input", source, *opts)
        self.assertEqual(full, self.render(*opts, data=source.read_bytes()))
        self.assertEqual(full, self.render(*opts, "--", source.read_text()))
        self.assertIn("│Push├───▶║".encode(), full)
        self.assertIn("╟━pass━▶║ │Package│ ╟┈┈┈▶│Live│".encode(), full)
        self.assertNotIn(b" \n", full)
        rgb = self.render("--input", source, *opts, "--colour", "rgb")
        for name in (b"Test", b"Live"):
            self.assertIn(b"\x1b[38;2;39;193;135m" + name + b"\x1b[0m", rgb)
        self.assertEqual(re.sub(rb"\x1b\[[0-9;]*m", b"", rgb), full)
        flags = ("--input", source, "--padding", "0", "--ascii", "--no-colour")
        exact = self.render(*flags, "--width", "52")
        self.assertEqual(exact, Path("benchmarks/frames.txt").read_bytes())
        self.assertTrue(exact.isascii())
        compact = self.render(*flags, "--width", "47")
        self.assertIn(b"|Push+>|     v    +=pass=>| |Package| +.>|Live|", compact)
        for cmd in NAMES:
            proc = run(cmd, "diagram", *flags, "--width", "46", "--json-errors", start_new_session=True)
            self.assertEqual((proc.returncode, proc.stdout), (0, compact))
            warning = json.loads(proc.stderr)
            self.assertEqual((warning["code"], warning["actual"], warning["target"]),
                             ("diagram_width", 47, 46))

    def test_nested_frame_links_keep_local_direction_wide_titles_and_rulers(self):
        src = ("graph LR; S --> inner; subgraph outer [Outer]; direction TD; "
               "subgraph inner [界é]; X; end; subgraph other [Other]; Y; end; end; "
               "inner -->|ok| other; outer --> T")
        opts = ("--padding", "0", "--coordinates")
        plain = self.render(src, *opts)
        self.assertIn("╫─▶║".encode(), plain)
        self.assertIn("╟───▶│T│".encode(), plain)
        self.assertIn("╔═ 界é ═╗".encode(), plain)
        self.assertIn("▼".encode(), plain)
        ascii_art = self.render(src, *opts, "--ascii")
        self.assertTrue(ascii_art.isascii())
        self.assertIn(b"+= ??? =+", ascii_art)
        self.assertEqual(plain.splitlines()[:2], ascii_art.splitlines()[:2])
        reverse = self.render(src, *opts, "--direction", "RL")
        self.assertIn("│T│◀───╢".encode(), reverse)
        self.assertIn("▼".encode(), reverse)
        self.assertLess(reverse.index(b"X"), reverse.index(b"Y"))

    def test_blocked_frame_link_reports_its_line_and_recovers_with_padding(self):
        # With no padding this frame has 17 usable ports. Open links cannot share them.
        targets = " & ".join(f"P{i}" for i in range(18))
        src = f"graph LR\nsubgraph F; X; end\nF --- {targets}".encode()
        self.error("invalid_diagram", "--padding", "0", data=src, line=3, kind="route")
        out = self.render("--padding", "1", data=src)
        for i in range(18):
            self.assertIn(f" P{i} ".encode(), out)

    def test_multiline_titles_are_separate_from_diagram_syntax_and_configuration(self):
        title = ("---\nconfig:\n  title: unused\n  direction: RL\n"
                 "'options: local': &preset {\ntitle: hidden\n}\ntitle: >- # folded\n"
                 "  Build\n  界\n\n  #1; %%\nnotes: |\n  title: hidden\n---\n")
        for body in ("graph LR; A-->B", "flowchart TD; Read-->Write",
                     "sequenceDiagram; A->>B: go", "erDiagram; A ||--o{ B : has"):
            for flags, first in (((), "Build 界"), (("--ascii",), "Build ??")):
                opts = (*flags, "--padding", "0", "--coordinates")
                chart = self.render(body, *opts)
                source = title + body
                result = self.render(*opts, data=source.encode())
                self.assertEqual(result, self.render(*opts, "--", source))
                head, tail = result.split(b"\n\n", 1)
                self.assertEqual([s.strip() for s in head.decode().splitlines()], [first, "#1; %%"])
                self.assertEqual(tail, chart)
        source = "---\ntitle: |+\n  界界界\n  é\n\n---\ngraph; A"
        for name in NAMES:
            p = run(name, "diagram", "--json-errors", "--padding", "0", "--width", "5",
                    data=source.encode(), start_new_session=True)
            self.assertEqual(p.returncode, 0)
            self.assertTrue(p.stdout.decode().startswith("界界界\n  é\n\n\n"))
            warning = json.loads(p.stderr)
            self.assertEqual((warning["code"], warning["actual"], warning["target"]),
                             ("diagram_width", 6, 5))

    def test_plain_metadata_continuations_cannot_hide_a_later_title(self):
        for continuation in ("'twas", '"midnight', "[chapter", "{notes"):
            for start in ("notes: Once", "notes:\n  Once", "notes: # header\n    Once"):
                source = f"---\n{start}\n  {continuation}\ntitle: Report\n---\ngraph; A"
                self.assertEqual(self.render(data=source.encode()).splitlines()[0], b"Report")

    def test_invalid_title_blocks_and_ignored_controls_have_safe_diagnostics(self):
        for fields, line, kind in (
            ("title: >+9-\n  bad", 2, "frontmatter"), ("title: |2\n bad", 3, "frontmatter"),
            ("title: |\n  ok\n  \x1b]52;c;bad\x07", 4, "control"),
            ("config:\n  title: \u202e", 3, "control"),
            ("title: >-\n  " + "a" * 1024 + "\n  b", 4, "limit"),
            ("title: |-\n" + "  line\n" * 33, 35, "limit"),
        ):
            source = f"---\n{fields}\n---\nsequenceDiagram; actor A"
            self.error("invalid_diagram", data=source.encode(), line=line, kind=kind)
        self.error("invalid_diagram", data=b"---\ntitle: >-\n  a\n  b\n---\nerDiagram\nA ||--|| B",
                   line=7, kind="relationship")

    def test_escaped_quote_does_not_absorb_a_later_slanted_node(self):
        src = r'graph LR; A[\"open] --> B[\"slant"\] --> C[End]'
        out = self.render("--padding", "0", src)
        self.assertEqual(out.count("▶".encode()), 2)
        self.assertIn(b'"open', out)
        self.assertIn(b"slant", out)
        self.assertNotIn(b"-->", out)

    def test_compound_example_keeps_visible_ports_and_width_in_both_modes(self):
        source = Path("examples/orders.mmd")
        flags = ("--padding", "0", "--width", "80")
        art = self.render("--input", source, *flags)
        self.assertEqual(art, self.render(*flags, data=source.read_bytes()))
        self.assertIn("╱Order╱────▶││Validate│├───▶⟨ Paid? ⟩".encode(), art)
        self.assertIn("─yes─▶│ Orders ├".encode(), art)
        self.assertIn("─no─▶⟩Review│".encode(), art)
        self.assertIn("▶( Ship )".encode(), art)
        rgb = self.render("--input", source, *flags, "--colour", "rgb")
        self.assertIn(b"\x1b[38;2;39;193;135mShip\x1b[0m", rgb)
        self.assertEqual(re.sub(rb"\x1b\[[0-9;]*m", b"", rgb), art)
        ascii_art = self.render("--input", source, *flags, "--ascii")
        self.assertTrue(ascii_art.isascii())
        self.assertEqual(len(art.splitlines()), len(ascii_art.splitlines()))
        self.assertNotIn(b" \n", ascii_art)
        self.assertIn(b"(________)", ascii_art)
        self.assertIn(b"/Order/---->||Validate|+--->< Paid? >", ascii_art)
        for direction, marker in (("RL", "◀"), ("TD", "▼"), ("BT", "▲")):
            other = self.render("--input", source, *flags, "--direction", direction)
            self.assertIn(marker.encode(), other)
            self.assertIn(b"Validate", other)

    def test_compound_exact_fit_compaction_and_bad_labels(self):
        src = "graph LR; A[[Go]]-->B[(DB)]"
        opts = (src, "--padding", "0", "--ascii")
        exact = self.render(*opts, "--width", "16")
        self.assertIn(b"||Go|+--->| DB |", exact)
        compact = self.render(*opts, "--width", "13")
        self.assertIn(b"||Go|+>| DB |", compact)
        for name in NAMES:
            p = run(name, "diagram", *opts, "--json-errors", "--width", "12")
            self.assertEqual((p.returncode, p.stdout), (0, compact))
            warning = json.loads(p.stderr)
            self.assertEqual((warning["code"], warning["actual"], warning["target"]),
                             ("diagram_width", 13, 12))
        for bad in ("A[(Store)] --> B[[Missing]", "A(((Bad))", "A[//]", "A>Open"):
            self.error("invalid_diagram", data=("graph\n" + bad).encode(), line=2, kind="label")

    def test_named_shapes_match_the_order_example_at_default_exact_and_narrow_widths(self):
        src = Path("examples/order-shapes.mmd")
        old = Path("examples/orders.mmd")
        for flags in ((), ("--padding", "0", "--width", "68", "--ascii", "--no-colour"),
                      ("--direction", "BT", "--coordinates", "--colour", "rgb")):
            expected = self.render(*flags, "--input", old)
            self.assertEqual(self.render(*flags, "--input", src), expected)
            self.assertEqual(self.render(*flags, data=src.read_bytes()), expected)
            self.assertEqual(self.render(*flags, "--", src.read_text()), expected)
        opts = ("--padding", "0", "--ascii", "--no-colour")
        checked = self.render(*opts, "--input", src, "--width", "80")
        self.assertEqual(checked, Path("benchmarks/orders.txt").read_bytes())
        compact = self.render(*opts, "--input", old, "--width", "60")
        for name in NAMES:
            result = run(name, "diagram", *opts, "--width", "59", "--json-errors",
                         data=src.read_bytes(), start_new_session=True)
            self.assertEqual((result.returncode, result.stdout), (0, compact))
            warning = json.loads(result.stderr)
            self.assertEqual((warning["code"], warning["actual"], warning["target"]),
                             ("diagram_width", 60, 59))

    def test_shape_labels_keep_punctuation_and_styles_inside_named_frames(self):
        prefix = "graph LR; In --> G --> Out; subgraph G [Stage]; direction TB; "
        suffix = "; end; classDef hot color:red"
        src = (prefix + r'A:::hot@{ label: "界é\n\"R&D\", :::", shape: hex }'
               " -->|ok| B@{ shape: 'pill', label: 'It''s } ; %% ok' }" + suffix)
        old = prefix + r'''A{{"界é\n\"R&D\", :::"}}:::hot -->|ok| B(["It's } ; %% ok"])''' + suffix
        for flags in ((), ("--ascii",), ("--colour", "rgb", "--coordinates")):
            art = self.render("--padding", "0", *flags, src)
            self.assertEqual(art, self.render("--padding", "0", *flags, old))
            self.assertIn(b"It's } ; %% ok", art)
            if "--ascii" in flags:
                self.assertTrue(art.isascii())
                self.assertIn(b"???", art)
            else:
                self.assertIn("界é".encode(), art)

    def test_invalid_shape_attributes_report_the_line_without_artwork(self):
        for bad, kind in (
            ("A@{shape:unknown}", "node"), ("A@{shape: db, shape: rect}", "node"),
            ("A@{label: one, label: two}", "node"), ("A@{shape: circ,}", "node"),
            ("A@{img: 'https://example.invalid/test'}", "node"),
            ("A@{label: !include file}", "label"), ("A@{label: [one, two]}", "label"),
            ('A@{label:"unterminated}', "label"), ("A@{shape: odd, label: ''}", "label"),
            ("A@{shape: 'hex', label: 'bad\x1b[2J'}", "control"),
            ("A@{label:" + "a" * 1025 + "}", "limit"),
            ("A@{label: '" + "''" * 8100, "label"),
            ("G@{shape: cyl} --> B\nsubgraph G; C; end", "frame_node"),
        ):
            src = f"---\ntitle: Shapes\n---\nflowchart LR\nA --> B\n{bad}".encode()
            self.error("invalid_diagram", data=src, line=6, kind=kind)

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
            ("pie\nA", 1, "header"), ("erDiagram", 1, "entity"),
            ("---\ntitle: Build\n---\nflowchart TD\nA --> B\nB -->", 6, "edge"),
            ("%% comment\ngraph LR; A[missing", 2, "label"),
            ("graph LR\nsubgraph Tasks\nA", 2, "subgraph"),
            ("graph TD\nsubgraph one [Inputs]; A; end\none[Node] --> B", 3, "frame_node"),
            ("graph TD\nA --> Jobs\nJobs\nsubgraph Jobs; B; end", 3, "frame_node"),
            ("graph LR\nsubgraph J; X; end\nclass J red\nclassDef red color:red", 3, "frame_node"),
            ("graph LR\nJ:::hot --> B\nsubgraph J; X; end", 2, "frame_node"),
            ("---\ntitle: Stages\n---\nflowchart\nA --> J\nsubgraph J; X; end\nsubgraph J; Y; end",
             5, "frame_node"),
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

    def test_sequence_benchmark_and_aliases(self):
        source = Path("examples/build.mmd")
        art = self.render("--input", source, "--ascii", "--no-colour", "--width", "80")
        self.assertEqual(art, Path("benchmarks/sequence.txt").read_bytes())
        self.assertEqual(art, self.render("--ascii", data=source.read_bytes()))
        self.assertEqual(art, self.render("--ascii", "--", source.read_text()))
        self.assertNotRegex(art, rb"[^\x20-\x7e\n]")
        unicode_art = self.render(data=source.read_bytes())
        self.assertEqual(len(art.splitlines()), len(unicode_art.splitlines()))
        for label in (b"Build report", b"Build service", b"Dev", b"Builder", b"Tests",
                      b"1. Commit", b"2. Run checks", b"3. OK", b"4. Retry", b"5. Result",
                      b"loop Up to two attempts", b"alt All pass", b"else Failed", b"Report saved"):
            self.assertIn(label, art)
            self.assertIn(label, unicode_art)
        self.assertNotIn(b"test-x", art)
        self.assertNotIn(b" \n", art)
        self.assertIn("╱│╲".encode(), unicode_art)
        self.assertIn("╂".encode(), unicode_art)
        for mode, prefix in (("rgb", b"\x1b[38;2;82;159;234m"), ("256", b"\x1b[38;5;")):
            coloured = self.render("--input", source, "--colour", mode)
            self.assertIn(prefix, coloured)
            self.assertEqual(re.sub(rb"\x1b\[[0-9;]*m", b"", coloured), unicode_art)

    def test_sequence_literal_quote_does_not_hide_a_reply_or_comment(self):
        art = self.render('sequenceDiagram; A->>B: 5" screen; B-->>A: "Yes" she said %% private')
        self.assertIn(b'5" screen', art)
        self.assertIn(b'"Yes" she said', art)
        self.assertIn("◀".encode(), art)
        self.assertNotIn(b"private", art)

    def test_sequence_handoff_matches_files_inline_escaped_and_multiline(self):
        path = Path("examples/handoff.mmd")
        source = path.read_text()
        statements = [line.strip() for line in source.splitlines()]
        for mode in (("--ascii",), ("--no-colour",), ("--colour", "rgb")):
            flags = ("--width", "80", "--padding", "0", *mode)
            art = self.render(*flags, "--input", path)
            self.assertEqual(self.render(*flags, data=source.replace("\n", "\r\n").encode()), art)
            self.assertEqual(self.render(*flags, "; ".join(statements)), art)
            self.assertEqual(self.render(*flags, r"\n".join(statements)), art)
            self.assertNotIn(b" \n", art)
            self.assertNotIn(b"LightBlue", art)
            self.assertNotIn(b"wrap:", art)
            for label in (b"Jobs", b"Submit", b"Ready", b"to run", b"2. Start", b"opt Finished",
                          b"3. Result", b"4. Done"):
                self.assertIn(label, art)
            self.assertEqual(art.count(b"Worker"), 1)
            if mode == ("--ascii",):
                self.assertTrue(art.isascii())
                self.assertEqual(art, Path("benchmarks/handoff.txt").read_bytes())
            elif mode == ("--no-colour",):
                plain = art
                self.assertIn("▶○".encode(), plain)
                self.assertIn("╳".encode(), plain)
                self.assertNotIn(b"\x1b", plain)
            else:
                self.assertIn(b"\x1b[38;2;173;216;230m", art)
                self.assertEqual(re.sub(rb"\x1b\[[0-9;]*m", b"", art), plain)
        flags = ("--input", path, "--padding", "0", "--ascii", "--json-errors")
        exact = self.render(*flags, "--width", "33")
        self.assertEqual(max(map(len, exact.splitlines())), 33)
        for name in NAMES:
            p = run(name, "diagram", *flags, "--width", "32")
            self.assertEqual((p.returncode, p.stdout), (0, exact))
            warning = json.loads(p.stderr)
            self.assertEqual((warning["code"], warning["actual"], warning["target"]),
                             ("diagram_width", 33, 32))

    def test_sequence_annotations_and_directives_do_not_lose_messages(self):
        src = (r'sequenceDiagram\nA->B: first %% hidden\ncreate actor C as 界\n'
               r'destroy B\nNote over B,A:NoWrAp: "é; %% text"\nopt work\n'
               r'B->> + () C: go\nend\nC-->> - () A: reply')
        text = self.render(src, "--padding", "0", "--coordinates").decode()
        self.assertIn("é; %% text", text)
        self.assertIn("界", text)
        self.assertNotIn("hidden", text)
        self.assertLess(text.index("é; %% text"), text.index("界"))
        self.assertLess(text.index("go"), text.index("╳"))
        self.assertLess(text.index("╳"), text.index("reply"))
        plain = self.render(src, "--padding", "0", "--coordinates", "--ascii")
        self.assertTrue(plain.isascii())
        self.assertEqual(len(plain.splitlines()), len(text.splitlines()))
        self.assertIn(b"??", plain)

    def test_late_box_skips_unrelated_lanes_without_moving_them(self):
        statements = ["sequenceDiagram", "A->>B: queue", "B->>C: notify", "box #87bbef Edge",
                      "participant C as Notify", "participant A as Client", "end",
                      "participant B as Queue", "C-->>A: ready"]
        flags = ("--padding", "0", "--spacing-x", "1")
        source = "; ".join(statements)
        plain = self.render(*flags, source, "--ascii", "--no-colour")
        self.assertTrue(plain.isascii())
        self.assertEqual(plain.count(b"Edge"), 2)
        self.assertEqual(plain.count(b"Queue"), 2)
        title = next(row for row in plain.splitlines() if b"Edge" in row)
        lanes = next(row for row in plain.splitlines() if b"Queue" in row)
        self.assertLess(lanes.index(b"Client"), lanes.index(b"Queue"))
        self.assertLess(lanes.index(b"Queue"), lanes.index(b"Notify"))
        self.assertLess(title.index(b"Edge"), lanes.index(b"Queue"))
        self.assertLess(lanes.index(b"Queue"), title.rindex(b"Edge"))
        width = str(max(map(len, plain.splitlines())))
        self.assertEqual(self.render(*flags, "--width", width, "--ascii", data="\n".join(statements).encode()), plain)
        colour = self.render(*flags, r"\n".join(statements), "--colour", "rgb")
        self.assertGreaterEqual(colour.count(b"\x1b[38;2;135;187;239m"), 2)
        self.assertEqual(re.sub(rb"\x1b\[[0-9;]*m", b"", colour), self.render(*flags, source, "--no-colour"))
        self.assertNotIn(b" \n", plain)

    def test_sequence_entities_match_literal_labels_without_adding_statements(self):
        pairs = [("sequenceDiagram", "sequenceDiagram"), ("box #123", "box #123"),
                 ("participant A as Agent #35;1", 'participant A as "Agent #1"'), ("end", "end"),
                 ("actor B as #9829;", "actor B as ♥"), ("opt #infin; #amp; #8800;", "opt ∞ & ≠"),
                 ("A->>B: One#59; #37;#37; B->>A#58; two", 'A->>B: "One; %% B->>A: two"'),
                 ("Note over B: wrap: e#769; #30028;", "Note over B: wrap: é 界"),
                 ('B-->>A: "#10003; #quot;ok#quot;"', r'B-->>A: "✓ \"ok\""'), ("end", "end")]
        encoded, literal = zip(*pairs)
        for mode in ("--no-colour", "--ascii"):
            expected = self.render("; ".join(literal), "--padding", "0", mode)
            for sep in ("\n", r"\n", "; "):
                art = self.render(sep.join(encoded), "--padding", "0", mode)
                self.assertEqual(art, expected)
                self.assertIn(b"One; %% B->>A: two", art)
                self.assertEqual(art.isascii(), mode == "--ascii")
        # The other diagram families and quoted sequence IDs keep literal hashes.
        self.assertIn(b"#59;", self.render('graph LR; A["#59;"]'))
        self.assertIn(b"#59;", self.render('sequenceDiagram; participant "#59;"'))

    def test_sequence_entities_cannot_insert_controls_or_invalid_scalars(self):
        for label, kind in (("#27;[2J", "control"), ("#155;2J", "control"),
                            ("#10;", "control"), ("#8238;", "control"), ("#lrm;", "control"),
                            ("#55296;", "label"), ("#1114112;", "label")):
            self.error("invalid_diagram", f"sequenceDiagram\nA->B: safe\nB->A: left{label}right",
                       line=3, kind=kind)
        self.error("invalid_diagram", "sequenceDiagram; A->B: a" + "#769;" * 128, line=1, kind="limit")

    def test_sequence_intervening_statements_and_escaped_errors_keep_source_lines(self):
        for body, line, kind in (
            ("create actor W\nNote over A: wait\nA->>B: wrong", 2, "lifetime"),
            ("A->>B: hi\ndestroy A\nactivate B\nB->>C: wrong", 3, "lifetime"),
            ("create actor W\nloop work\nNote over A: wait\nend", 2, "lifetime"),
            ("A->>B: hi\nbox Team\nactor A\nB->>A: no\nend", 5, "participant_box"),
            ("Note over A,,B: missing", 2, "note"),
            ("Note over A:nowrap: \"unclosed", 2, "label"),
            ("A->>+()()B: invalid", 2, "participant"),
        ):
            self.error("invalid_diagram", data=("sequenceDiagram\n" + body).encode(), line=line, kind=kind)
        self.error("invalid_diagram", r"sequenceDiagram\nA->>B: hi\nB->>C", line=1, kind="message")
        self.error("invalid_diagram", "sequenceDiagram\\nA->B: ok %% \x1b[2J\\nB->A: done",
                   line=1, kind="control")

    def test_sequence_header_comment_and_hyphenated_senders(self):
        body = "opt-xml->>end-xfer: one\\ntwo\nend-xfer-->>opt-xml: reply"
        plain = self.render("sequenceDiagram\n" + body)
        self.assertEqual(self.render(data=("sequenceDiagram %% C:\\notes\r\n" + body).encode()), plain)
        for token in (b"opt-xml", b"end-xfer", b"one", b"two", b"reply"):
            self.assertIn(token, plain)

    def test_sequence_quoted_participants(self):
        src = 'sequenceDiagram; "Input->Output" ->> "Build: CI": Start; Note over "Build: CI": Ready'
        art = self.render(src, "--width", "72")
        for name in (b"Input->Output", b"Build: CI"):
            self.assertEqual(art.count(name), 2)
        self.assertIn(b"Ready", art)

    def test_sequence_exact_fit_wrap_and_lifetime_warnings(self):
        src = "sequenceDiagram; A->>B: hi; B-->>A: ok"
        args = ("--padding", "0", "--ascii")
        plain = self.render(src, *args, "--width", "10")
        self.assertIn(b" +----->|\n", plain)
        compact = self.render(src, *args, "--width", "8")
        self.assertIn(b" +--->|\n", compact)
        self.assertEqual(len(plain.splitlines()), 13)
        spaced = self.render(src, *args, "--spacing-x", "7", "--spacing-y", "3")
        self.assertEqual((max(map(len, spaced.splitlines())), len(spaced.splitlines())), (13, 15))
        ruled = self.render(src, *args, "--coordinates")
        self.assertIn(b"   0123456789\n 0 +-+    +-+\n", ruled)
        for name in NAMES:
            p = run(name, "diagram", src, *args, "--json-errors", "--width", "7")
            self.assertEqual((p.returncode, p.stdout), (0, compact))
            warning = json.loads(p.stderr)
            self.assertEqual((warning["code"], warning["actual"], warning["target"]),
                             ("diagram_width", 8, 7))
        long = "sequenceDiagram; A->>B: abcde fghij klmno"
        wrapped = self.render(long, *args, "--width", "12")
        self.assertLessEqual(max(map(len, wrapped.splitlines())), 12)
        for word in (b"abcde", b"fghij", b"klmno"):
            self.assertIn(word, wrapped)
        dead = "sequenceDiagram; actor A; actor B; A->>B: hi; destroy B; B-->>A: ok"
        ended = self.render(dead, "--width", "9", "--ascii")
        self.assertEqual(max(map(len, ended.splitlines())), 9)
        self.assertIn(b"X", ended)
        self.assertNotIn(b"B", ended.split(b"X")[1])

    def test_sequence_activation_cross_arrows_and_participant_lifetime(self):
        src = """sequenceDiagram
participant client-x as Client
participant box-x as Server
client-x->>+box-x: request
activate box-x
box-x-->>-client-x: partial
client-x-xbox-x: retry
box-x-->>-client-x: return
create actor Temp as Worker
client-x->>Temp: start
Temp-)Temp: self
destroy Temp
Temp--xclient-x: stop
client-x->>box-x: after
"""
        art = self.render(src, "--padding", "0").decode()
        self.assertEqual(art.count("Client"), 2)
        self.assertEqual(art.count("Server"), 2)
        self.assertEqual(art.count("Worker"), 1)
        self.assertIn("▶┃", art)
        self.assertIn("✕┃", art)
        self.assertEqual(art.count("┨"), 2)
        self.assertIn("◁─────┘", art)
        self.assertIn("╳", art)
        self.assertIn("▶│", art.split("╳")[1])
        self.assertNotIn("┃", art.split("╳")[1])
        self.assertIn("start", art.split("Worker")[0].splitlines()[-2])
        self.assertIn("✕┈", art)
        self.assertNotIn("client-x", art)
        self.assertIn("▶┃", self.render("sequenceDiagram; A->>+B: Request; B-->>-A: Reply").decode())

    def test_invalid_sequence_has_one_safe_line_specific_diagnostic(self):
        for body, line, kind in (
            ("", 1, "sequence"), ("participant A as", 2, "participant"),
            ('A->>B: "unfinished', 2, "label"), ('opt "unfinished', 2, "label"),
            ("box Group\nactor A", 2, "participant_box"),
            ("A->>B: start\ndeactivate B", 3, "activation"),
            ("A-->>-B: too early", 2, "activation"),
            ("A-xB-xC: ambiguous", 2, "message"), ("A->>B", 2, "message"),
            ("participant client-xray\nclient-xray: missing arrow", 3, "message"),
            ("create participant A\nB->>C: wrong", 2, "lifetime"),
            ("A->>B: hello\ndestroy B\nB-->>A: exit\nA->>B: late", 5, "lifetime"),
            ("autonumber 1 0", 2, "numbering"), ("Note under A: test", 2, "note"),
            ("alt example\nA->>B: ok\nand bad", 4, "fragment"),
            ("loop example\nA->>B: ok", 2, "fragment"),
            ("A->>B: ok\n%% \x1b[2J", 3, "control"), ("A->>B: \u202e", 2, "control"),
            ("Note over A: \x1b]52;c;secret\x07", 2, "control"),
            ("activate A\n" * 17, 18, "limit"),
        ):
            self.error("invalid_diagram", data=("sequenceDiagram\n" + body).encode(),
                       line=line, kind=kind)
        self.error("invalid_arguments", "--direction", "LR", "sequenceDiagram; participant A")

    def test_entity_benchmark_and_cli_sources(self):
        source = Path("examples/catalogue.mmd")
        art = self.render("--input", source, "--ascii", "--width", "80", "--no-colour")
        self.assertEqual(art, Path("benchmarks/entity.txt").read_bytes())
        self.assertEqual(art, self.render("--ascii", data=source.read_bytes()))
        self.assertEqual(art, self.render("--ascii", "--", source.read_text()))
        self.assertNotRegex(art, rb"[^\x20-\x7e\n]")
        self.assertNotIn(b" \n", art)
        plain = self.render(data=source.read_bytes())
        for label in (b"Library catalogue", b"Author", b"Book", b"Copy", b"PK, FK",
                      b"lead author", b"writes", b"has", b"follows"):
            self.assertIn(label, art)
            self.assertIn(label, plain)
        for mode in ("16", "256", "rgb"):
            coloured = self.render("--input", source, "--colour", mode)
            self.assertIn(b"\x1b[", coloured)
            self.assertEqual(re.sub(rb"\x1b\[[0-9;]*m", b"", coloured), plain)

    def test_entity_paired_stacked_and_warned(self):
        src = "erDiagram; A ||--o{ B : has"
        opts = ("--padding", "0", "--ascii")
        natural = self.render(src, *opts, "--width", "19")
        self.assertIn(b"|A+||-- has --o{+B|", natural)
        self.assertEqual(len(natural.splitlines()), 3)
        self.assertIn(b"|A+|| has -o{+B|", self.render(src, *opts, "--width", "16"))
        compact = self.render(src, *opts, "--width", "12")
        self.assertIn(b"|B+}o", compact)
        self.assertEqual(len(compact.splitlines()), 8)
        for name in NAMES:
            p = run(name, "diagram", src, *opts, "--width", "11", "--json-errors")
            self.assertEqual((p.returncode, p.stdout), (0, compact))
            warning = json.loads(p.stderr)
            self.assertEqual((warning["code"], warning["actual"], warning["target"]),
                             ("diagram_width", 12, 11))

    def test_entity_unicode_and_self_links(self):
        src = 'erDiagram; 店 ["書店"] { int id PK "番号" }; 店 |o..o{ 店 : 紹介'
        plain = self.render(src, "--padding", "0", "--coordinates")
        for text in ("書店", "紹介", "番号", "├|o┈", "├}o┈"):
            self.assertIn(text.encode(), plain)
        ascii_art = self.render(src, "--padding", "0", "--coordinates", "--ascii")
        self.assertNotRegex(ascii_art, rb"[^\x20-\x7e\n]")
        self.assertEqual(len(plain.splitlines()), len(ascii_art.splitlines()))
        quoted = 'erDiagram; A ||--o{ B: 5" screen; B ||--|| C: "ok; %%" %% secret'
        output = self.render(quoted)
        self.assertIn(b'5" screen', output)
        self.assertIn(b"ok; %%", output)
        self.assertNotIn(b"secret", output)

    def test_entity_metadata_stays_out_of_the_artwork(self):
        src = 'erDiagram\naccDescr{ Shows books }\naccTitle : Library; catalogue\nBOOK'
        self.assertEqual(self.render(src), self.render("erDiagram; BOOK"))

    def test_invalid_entity_does_not_emit_partial_tables(self):
        for body, line, kind in (
            ("A[]", 2, "entity"), ("A {\nint id PK,\n}", 3, "attribute"),
            ("A {\nint id", 2, "attribute"), ("A\nB ||-- C : name", 3, "relationship"),
            ("A ||..o{ B", 2, "relationship"), ('A ||--|| B : "bad', 2, "label"),
            ('A { int id PK "xx\x1b]52;c;hidden\x07" }', 2, "control"),
            ("B ||--|| C : \u202e", 2, "control"), ("A" * 129, 2, "limit"),
            ("A ||--|| B : r\n" * 257, 258, "limit"),
        ):
            self.error("invalid_diagram", data=("erDiagram\n" + body).encode(),
                       line=line, kind=kind)
        self.error("invalid_arguments", "--direction", "LR", "erDiagram; CUSTOMER")
