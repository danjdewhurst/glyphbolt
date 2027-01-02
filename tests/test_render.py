"""Release CLI contracts for text, banner, completions and safe file output."""

import fcntl
import json
import os
from pathlib import Path
import pty
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import unittest

NAMES = ("./glyphbolt", "./gbolt")
BANNER = Path("benchmarks/banner.txt").read_bytes()


def run(name, *args, data=b"", **kwargs):
    return subprocess.run(
        [name, *args], input=data, stdout=kwargs.pop("stdout", subprocess.PIPE),
        stderr=subprocess.PIPE, timeout=4, **kwargs,
    )


class RenderTests(unittest.TestCase):
    def both(self, *args, data=b"", **kwargs):
        result = [run(name, *args, data=data, **kwargs) for name in NAMES]
        for proc in result:
            self.assertEqual((proc.returncode, proc.stderr), (0, b""), args)
        self.assertEqual(result[0].stdout, result[1].stdout)
        return result[0].stdout

    def error(self, status, code, *args, data=b"", **kwargs):
        for name in NAMES:
            proc = run(name, "--json-errors", *args, data=data, **kwargs)
            self.assertEqual((proc.returncode, proc.stdout), (status, b""), args)
            self.assertEqual(json.loads(proc.stderr)["code"], code)
            self.assertNotIn(b"\x1b", proc.stderr)

    def test_readme_workflow(self):
        args = ("banner", "--width", "80", "--no-colour")
        data = b"Glyphbolt\n"
        out = self.both(*args, data=data)
        self.assertEqual(out, BANNER)
        self.assertEqual(out, self.both(*args, data=data))
        self.assertNotRegex(out, rb"[^\x20-\x7e\n]| \n")
        self.assertLessEqual(max(map(len, out.splitlines())), 80)
        with tempfile.TemporaryDirectory() as folder:
            for name in NAMES:
                dest = Path(folder) / (Path(name).name + ".txt")
                save = (*args, "--output", dest)
                proc = run(name, *save, data=data)
                self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
                self.assertEqual(dest.read_bytes(), out)
                conflict = run(name, *save, "--json-errors", data=b"changed")
                self.assertEqual((conflict.returncode, conflict.stdout), (1, b""))
                self.assertEqual(json.loads(conflict.stderr)["code"], "output_exists")
                self.assertEqual(dest.read_bytes(), out)
                proc = run(name, *save, "--overwrite", data=b"new")
                self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
                self.assertEqual(dest.read_bytes(), self.both("banner", "new"))

    def test_wrap_at_exact_fit_and_within_words(self):
        self.assertEqual(self.both("banner", "--width", "39", "Glyphbolt"), BANNER)
        self.assertEqual(self.both("banner", "--width", "160", "Glyphbolt"), BANNER)
        self.assertEqual(self.both("banner", "--width", "39", "Glyphbolt Glyphbolt"), BANNER * 2)
        split = self.both("banner", "--width", "38", "Glyphbolt")
        self.assertEqual(len(split.splitlines()), 10)
        self.assertLessEqual(max(map(len, split.splitlines())), 38)
        self.assertNotIn(b" \n", split)
        self.assertEqual(self.both("text", "--width", "3", "ab cd"), b"ab\ncd\n")
        self.assertEqual(self.both("text", "--width", "3", "a \u200b🏽"), "a\n🏽\n".encode())
        self.assertEqual(self.both("text", "--width", "4", "--wrap", "char", "ab cd"), b"ab c\nd\n")
        self.assertEqual(self.both("text", "--", "--json-errors"), b"--json-errors\n")
        self.assertEqual(self.both("text", "--ascii", "a界é"), b"a??\n")
        self.assertEqual(self.both("banner", "--ascii", "界"), self.both("banner", "?"))

    def test_unicode_banner_layout_and_direction(self):
        self.assertEqual(self.both("banner", "--width", "40", "--no-colour", "Go Ω界e\u0301👩🏽‍💻"),
                         Path("benchmarks/unicode-banner.txt").read_bytes())
        pair = "╭───╮ ╭────╮\n│   │ │    │\n│ Ω │ │ 界 │\n│   │ │    │\n╰───╯ ╰────╯\n".encode()
        args = ("banner", "--width", "12", "--wrap", "none")
        self.assertEqual(self.both(*args, data="Ω界\n".encode()), pair)
        self.assertEqual(self.both(*args, "界Ω", "--direction", "rtl"), pair)
        self.assertEqual(self.both("fonts", "preview", "--sample", "Ω界"), b"glyphbolt\n" + pair)
        self.assertEqual(self.both("banner", "Ω界 Ω界", "--width", "12"), pair * 2)
        self.assertEqual(self.both("banner", "Ω界", "--width", "11", "--wrap", "char"),
                         self.both("banner", "Ω") + self.both("banner", "界"))
        self.error(2, "layout_error", *args, "Ω界Δ")
        self.error(2, "layout_error", "banner", "--width", "5", "👩🏽‍💻")
        self.error(2, "layout_error", "banner", "--height", "4", "Ω")
        self.error(2, "layout_error", "banner", "--width", "4096", data="界\n".encode() * 52)
        self.error(2, "invalid_arguments", "text", "--direction", "rtl", "x")

    def test_unicode_banner_keeps_whole_coloured_clusters_and_strips_controls(self):
        source = "\x1b[31me\x1b[32m\u0301👩🏽\x1b[2J‍💻\x1b]0;ignore\x07\u202e".encode()
        plain = self.both("banner", "é👩🏽‍💻")
        self.assertEqual(self.both("banner", data=source), plain)
        self.assertEqual(self.both("banner", "--ascii", data=source), self.both("banner", "??"))
        colour = self.both("banner", "--preserve-colour", "--colour", "rgb", data=source)
        self.assertIn("\x1b[31m│ é │\x1b[32m │ 👩🏽‍💻 │\x1b[0m\n".encode(), colour)
        self.assertEqual(re.sub(rb"\x1b\[[0-9;]+m", b"", colour), plain)
        for fmt in ("html", "svg"):
            output = self.both("banner", "--format", fmt, data=source)
            for label in ("é", "👩🏽‍💻"):
                self.assertEqual(output.count(label.encode()), 1)
        self.assertEqual(self.both("banner", "--filter", "mirror", "--filter", "mirror",
                                   data=source), plain)

    def test_banner_byte_limit_applies_even_to_a_single_cluster(self):
        label = b"e" + "\u0301".encode() * 524287
        for font in ((), ("--font", "examples/keycaps.tlf")):
            args = ("banner", *font, "--width", "5")
            self.assertEqual(self.both(*args, data=label + b"\n").count(label), 1)
            self.error(2, "invalid_input", *args, data=label + b"\n\n")

    def test_paragraphs_and_blank_artwork_rows(self):
        data = b"\n   \nOne \r\n\tTwo\n\n\nThree\n\n"
        self.assertEqual(self.both("text", "--paragraphs", "--blank-lines", "squeeze", data=data),
                         b"One Two\n\nThree\n")
        for width in ("40", "80", "160"):
            for font in ((), ("--font", "examples/keycaps.tlf", "--vertical", "full")):
                args = ("banner", "--width", width, *font)
                single = self.both(*args, "One Two")
                last = self.both(*args, "Three")
                self.assertEqual(self.both(*args, "--paragraphs", "--blank-lines", "squeeze", data=data),
                                 single + b"\n" + last)
                self.assertEqual(self.both(*args, "--paragraphs", "--blank-lines", "trim",
                                           data=b"\nOne\nTwo\n\n"), single)
        self.error(2, "invalid_arguments", "text", "x", "--blank-lines", "bad")

    def test_ordered_filters_and_bounds(self):
        self.assertEqual(self.both("text", "abc", "--filter", "mirror"), b"cba\n")
        self.assertEqual(self.both("text", "abc", "--width", "5", "--filter", "mirror"), b"  cba\n")
        self.assertEqual(self.both("text", "abc", "--filter", "rotate-90"), b"a\nb\nc\n")
        self.assertEqual(self.both("text", "   A", "--filter", "mirror", "--fg", "red"), b"A\n")
        args = ("text", "  ABC", "--width", "6", "--ascii")
        tight = self.both(*args, "--filter", "crop", "--filter", "border")
        fixed = self.both(*args, "--filter", "border", "--filter", "crop")
        self.assertEqual(tight, b"+---+\n|ABC|\n+---+\n")
        self.assertEqual(fixed, b"+------+\n|  ABC |\n+------+\n")
        self.assertEqual(self.both("text", "界é", "--filter", "mirror", "--filter", "border"),
                         "┌───┐\n│é界│\n└───┘\n".encode())
        for angle in range(0, 360, 45):
            out = self.both("text", "aB\ncD", "--filter", f"rotate-{angle}")
            self.assertEqual(sorted(b"".join(out.split())), sorted(b"aBcD"))
            self.assertNotIn(b" \n", out)
        self.assertEqual(self.both("text", "abc", *(["--filter", "mirror"] * 16)), b"abc\n")
        self.error(2, "invalid_arguments", "text", "a", *(["--filter", "flip"] * 17))
        self.error(2, "invalid_arguments", "banner", "a", "--filter", "rotate-42")
        self.error(2, "invalid_arguments", "fonts", "list", "--filter", "flip")
        self.error(2, "layout_error", "text", "x", "--filter", "border", "--viewport", "2x1")
        self.error(2, "layout_error", "text", "x", "--filter", "border", "--width", "4096")
        self.error(2, "layout_error", "text", "x", "--filter", "rotate-45", "--width", "1025")

    def test_position_the_final_filtered_canvas(self):
        for anchor in ("e", "c", "se"):
            args = ("text", "--ascii", "--viewport", "20x5", "--canvas-anchor", anchor)
            framed = self.both(*args, "x", "--filter", "border")
            self.assertEqual(framed, b"\n" * (2 if anchor == "se" else 1) +
                             b"+------------------+\n|x                 |\n+------------------+\n")
            rotated = self.both(*args, "ab", "--width", "7", "--filter", "crop",
                                "--filter", "rotate-90", "--filter", "border")
            left = b" " * (8 if anchor == "c" else 17)
            self.assertEqual(rotated, b"\n" * (1 if anchor == "se" else 0) +
                             b"".join(left + line + b"\n" for line in (b"+-+", b"|a|", b"|b|", b"+-+")))

    def test_filtered_files_colours_and_external_fonts(self):
        for font in ((), ("--font", "examples/keycaps.tlf")):
            args = ("banner", "Glyphbolt", *font, "--filter", "crop", "--filter", "border",
                    "--filter", "rainbow", "--filter", "metallic", "--ascii")
            plain = self.both(*args)
            self.assertNotRegex(plain, rb"[^\x20-\x7e\n]| \n")
            self.assertEqual(plain, self.both(*args, "--no-colour"))
            self.assertTrue(plain.startswith(b"+-"))
            with tempfile.TemporaryDirectory() as folder:
                for colour, tag in (("256", b"\x1b[38;5;"), ("rgb", b"\x1b[38;2;")):
                    path = Path(folder) / f"{colour}.ansi"
                    out = self.both(*args, "--colour", colour)
                    self.assertIn(tag, out)
                    self.assertEqual(re.sub(rb"\x1b\[[0-9;]*m", b"", out), plain)
                    self.assertTrue(out.endswith(b"\x1b[0m\n"))
                    self.assertEqual(run("./gbolt", *args, "--colour", colour, "--output", path).returncode, 0)
                    self.assertEqual(path.read_bytes(), out)

    def test_input_encodings_and_file_protection(self):
        self.assertEqual(self.both("text", "--encoding", "latin1", data=b"caf\xe9"), "café\n".encode())
        self.assertEqual(self.both("text", "--encoding", "cp437", data=b"\xda\xc4\xbf"), "┌─┐\n".encode())
        self.error(2, "invalid_input", "text", data=b"\xff")
        self.error(2, "invalid_arguments", "text", "--encoding", "cp437", "text")
        self.error(2, "invalid_arguments", "text", "--encoding", "auto")
        with tempfile.TemporaryDirectory() as folder:
            table = Path(folder) / "mapped rules.flc"
            alias = table.with_name("alias")
            source = table.with_name("name.txt")
            self.error(1, "control_error", "text", "--control", table, "a")
            rules = b"flc2a\nt a-z A-Z\nf\n0xe9 69\n"
            table.write_bytes(rules)
            os.link(table, alias)
            source.write_bytes(b"caf\xe9")
            self.assertEqual(self.both("text", "--control", table, "café"), b"CAFE\n")
            args = ("banner", "--control", table, "--encoding", "latin1", "--input", source)
            self.assertEqual(self.both(*args), self.both("banner", "CAFE"))
            for dest in (table, alias):
                self.error(1, "output_error", *args, "--output", dest, "--overwrite")
                self.assertEqual(table.read_bytes(), rules)
            for bad in (b"t z-a a-z", b"65 27", b"#" * 262145):
                table.write_bytes(bad)
                self.error(2, "invalid_control", "text", "--control", table, "A")
            table.write_bytes(b"# never echo this payload\n\x1b]52;c;test\x07")
            with subprocess.Popen(["./gbolt", "text", "--json-errors", "--control", table],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
                try:
                    self.assertEqual(proc.wait(timeout=3), 2)  # stdin is open and has no data
                    self.assertEqual(proc.stdout.read(), b"")
                    err = json.loads(proc.stderr.read())
                    self.assertEqual(err["code"], "invalid_control")
                    self.assertIn("line 2", err["message"])
                    self.assertNotIn("\x1b", err["message"])
                finally:
                    if proc.poll() is None:
                        proc.kill()

    def test_generated_figlet_tables(self):
        with tempfile.TemporaryDirectory() as folder:
            table = Path(folder) / "encoding.flc"
            for encoding, value, bad in (("hz", "A~中国", b"~{V"),
                                         ("shift-jis", "B日本ｱ", b"\x93"),
                                         ("iso-2022-jp", "C日本¥", b"\x1b$B!")):
                with self.subTest(encoding=encoding):
                    rules = subprocess.check_output([sys.executable, "tools/make_control.py", encoding], timeout=5)
                    self.assertLessEqual(len(rules), 262144)
                    table.write_bytes(rules)
                    self.assertEqual(self.both("text", "--control", table, data=value.encode(encoding)),
                                     (value + "\n").encode())
                    self.error(2, "invalid_input", "text", "--control", table, data=bad)
                    self.error(2, "invalid_arguments", "text", "--control", table, value)

    def test_file_stdin_and_unsafe_destinations(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "some text"
            alias = source.with_name("alias")
            link = source.with_name("symlink")
            source.write_bytes("界\tx\r\n".encode())
            os.link(source, alias)
            link.symlink_to(source)
            self.assertEqual(self.both("text", "--input", source), "界  x\n".encode())
            for dest in (source, alias, link):
                self.error(1, "output_error", "text", "--input", source, "--output", dest, "--overwrite")
            with source.open("rb") as stream:
                proc = run("./gbolt", "text", "--overwrite", "--output", source, data=None, stdin=stream)
                self.assertEqual(proc.returncode, 1)
            self.assertEqual(source.read_bytes(), "界\tx\r\n".encode())
            self.assertTrue(link.is_symlink())
            self.assertEqual(len(list(Path(folder).iterdir())), 3)
            fifo = source.with_name("fifo")
            os.mkfifo(fifo)
            self.error(2, "invalid_input", "text", "--input", fifo)
            self.error(1, "input_error", "text", "--input", source.with_name("missing\x1b[2J"))

    def test_allow_only_colour_when_requested(self):
        data = b"\x1b[2J\x1b[31mA\x1b]52;c;secret\x07B\x1b[0m\x08C\r\n"
        for flags in ((), ("--preserve-colour",), ("--colour", "rgb"), ("--no-colour",)):
            self.assertEqual(self.both("text", *flags, data=data), b"ABC\n")
        self.assertEqual(self.both("text", "--preserve-colour", "--colour", "256", data=data),
                         b"\x1b[38;5;1mAB\x1b[0mC\n")
        coloured = self.both("banner", "--colour", "rgb", "--fg", "#ff0080", "--bg", "blue", "Glyphbolt")
        self.assertIn(b"\x1b[38;2;255;0;128;44m", coloured)
        self.assertEqual(coloured.count(b"\x1b[0m\n"), 5)
        self.assertEqual(re.sub(rb"\x1b\[[0-9;]+m", b"", coloured), BANNER)

    def test_missing_bad_or_unbounded_input(self):
        for args in (("banner",), ("text", "--width", "0"), ("text", "--height", "16385"),
                     ("text", "--width", "18446744073709551616"), ("text", "--tab-width", "0"),
                     ("text", "--wrap", "bad"), ("text", "--colour", "rgb", "--no-colour"),
                     ("text", "--input", "x", "y"), ("text", "--overwrite"), ("completions", "bad")):
            self.error(2, "invalid_arguments", *args)
        for data in (b"\xff", b"x" * 1048577):
            self.error(2, "invalid_input", "text", data=data)
        self.error(2, "layout_error", "banner", "A", "--width", "3")
        self.error(2, "layout_error", "text", "abc", "--width", "1", "--height", "1")
        self.error(2, "layout_error", "text", "a", "--width", "4096", "--height", "16384")
        self.error(2, "layout_error", "text", "ab", "--wrap", "none", "--width", "1")

    def test_piped_input_uses_output_terminal_size(self):
        for name in NAMES:
            master, slave = pty.openpty()
            try:
                fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 4, 5, 0, 0))
                env = dict(os.environ, TERM="xterm-256color", NO_COLOR="", COLORTERM="truecolor")
                for args, expected in [
                    ((), b"abcde\r\nf\r\n"),
                    (("--ignore-terminal",), b"abcdef\r\n"),
                    (("--width", "3"), b"abc\r\ndef\r\n"),
                    (("--filter", "border", "--ascii"), b"+---+\r\n|abc|\r\n|def|\r\n+---+\r\n"),
                    (("--fg", "red"), b"\x1b[31mabcde\x1b[0m\r\n\x1b[31mf\x1b[0m\r\n"),
                ]:
                    proc = run(name, "text", *args, data=b"abcdef", stdout=slave, env=env)
                    self.assertEqual((proc.returncode, proc.stderr), (0, b""))
                    os.set_blocking(master, False)
                    self.assertEqual(os.read(master, 1024), expected)
                self.error(2, "invalid_arguments", "banner", data=None, stdin=slave)
                fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 10, 12, 0, 0))
                data = "Ω界Δ".encode()
                expected = self.both("banner", "--width", "12", data=data)
                proc = run(name, "banner", "--no-colour", data=data, stdout=slave, env=env)
                self.assertEqual((proc.returncode, proc.stderr), (0, b""))
                self.assertEqual(os.read(master, 1024), expected.replace(b"\n", b"\r\n"))
            finally:
                os.close(master)
                os.close(slave)

    def test_closed_pipe(self):
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer, "wb") as pipe:
            self.both("banner", "Glyphbolt", stdout=pipe)

    def test_completion_scripts(self):
        flags = set(re.findall(rb"--[a-z-]+", self.both("banner", "--help")))
        for shell in ("bash", "zsh"):
            script = self.both("completions", shell)
            self.assertIn(b"glyphbolt gbolt", script)
            self.assertLessEqual(flags, set(re.findall(rb"--[a-z-]+", script)))
            if shutil.which(shell):
                subprocess.run([shell, "-n"], input=script, timeout=3, check=True)

    def test_no_controlling_terminal_and_closed_stdin(self):
        for name in NAMES:
            for args in (("banner", "Glyphbolt"), ("text", "--json-errors")):
                proc = run(name, *args, data=None, start_new_session=True, preexec_fn=lambda: os.close(0))
                if args[0] == "banner":
                    self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, BANNER, b""))
                else:
                    self.assertIn(proc.returncode, (1, 2))
                    self.assertIn(json.loads(proc.stderr)["code"], ("input_error", "invalid_arguments"))
                    self.assertEqual(proc.stdout, b"")
            self.assertEqual(run(name, "banner", data=b"Glyphbolt", start_new_session=True).stdout, BANNER)

    def test_early_pipe_close_and_input_file_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "large"
            source.write_bytes(b"x" * 1048576)
            for name in NAMES:
                with subprocess.Popen([name, "text", "--input", source, "--width", "128"],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
                    try:
                        self.assertEqual(proc.stdout.read(8), b"xxxxxxxx")
                        proc.stdout.close()
                        self.assertEqual(proc.wait(timeout=4), 0)
                        self.assertEqual(proc.stderr.read(), b"")
                    finally:
                        if proc.poll() is None:
                            proc.kill()
            with source.open("ab") as dest:
                dest.write(b"x")
            self.error(2, "invalid_input", "text", "--input", source)

    def test_file_permissions(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "art"
            proc = run("./glyphbolt", "banner", "test", "--output", target, umask=0o027)
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(target.stat().st_mode & 0o777, 0o640)
            target.chmod(0o644)
            proc = run("./gbolt", "banner", "replace", "--output", target, "--overwrite", umask=0o077)
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(target.stat().st_mode & 0o777, 0o644)

    def test_banner_position_and_colour_subparameters(self):
        rows = BANNER.splitlines(keepends=True)
        centred = b"".join(b" " * 20 + row for row in rows)
        self.assertEqual(self.both("banner", "Glyphbolt", "--width", "80", "--text-anchor", "n"), centred)
        self.assertEqual(self.both("text", "--colour", "rgb", "--preserve-colour",
                                   data=b"\x1b[38:2::7:128:98mRGB\x1b[m"),
                         b"\x1b[38;2;7;128;98mRGB\x1b[0m\n")

    def test_sixteen_colours_for_text_and_banners(self):
        source = b"\x1b[38;5;196;48;2;0;0;255mX\x1b[31;49mY"
        self.assertEqual(self.both("text", "--colour", "16", "--preserve-colour", data=source),
                         b"\x1b[91;104mX\x1b[31;49mY\x1b[0m\n")
        self.assertEqual(self.both("banner", "--colour", "16", "--fg", "#00ff00", "A"),
                         self.both("banner", "--colour", "rgb", "--fg", "bright-green", "A"))

    def test_completion_registration_and_candidates(self):
        bash = r'''
            eval "$(./gbolt completions bash)" || exit 1
            complete -p glyphbolt gbolt > /dev/null || exit 2
            [[ $(complete -p gbolt) == *'-o filenames'* ]] || exit 7
            suggestions() {
                COMP_WORDS=(gbolt "$@" "")
                COMP_CWORD=$(( $# + 1 ))
                _glyphbolt
                echo " ${COMPREPLY[*]} "
            }
            [[ $(suggestions --json-errors) == *" banner "* ]] || exit 3
            [[ $(suggestions banner --fg) == *" red "* ]] || exit 4
            [[ $(suggestions text --width) != *"--"* ]] || exit 5
            [[ $(suggestions completions bash) != *"--"* ]] || exit 6
            [[ $(suggestions fonts) == *" install "* ]] || exit 8
            [[ $(suggestions banner --direction) == *" rtl "* ]] || exit 9
            [[ $(suggestions text) != *" --font "* ]] || exit 10
            [[ $(suggestions fonts preview demo.tlf) == *" --sample "* ]] || exit 11
            [[ $(suggestions banner --encoding) == *" cp437 "* ]] || exit 12
            [[ $(suggestions text --blank-lines) == *" squeeze "* ]] || exit 13
            [[ $(suggestions text --filter) == *" rotate-45 "* ]] || exit 14
            [[ $(suggestions draw) == *" --repl "* ]] || exit 15
            [[ $(suggestions draw) == *" --play "* ]] || exit 33
            [[ $(suggestions draw) == *" --step-ms "* ]] || exit 34
            [[ $(suggestions draw --step-ms) != *"--"* ]] || exit 35
            [[ $(suggestions image --symbols) == *" braille "* ]] || exit 16
            [[ $(suggestions image --graphics) == *" kitty "* ]] || exit 40
            [[ $(suggestions image --graphics) == *" probe "* ]] || exit 45
            [[ $(suggestions image --canvas-anchor) == *" se "* ]] || exit 46
            [[ $(suggestions image --graphics) == *" iterm2 "* ]] || exit 41
            [[ $(suggestions image --graphics) == *" sixel "* ]] || exit 42
            [[ $(suggestions image --passthrough) == *" screen "* ]] || exit 43
            [[ $(suggestions image --escape-compression) == *" on "* ]] || exit 44
            [[ $(suggestions image --relative) == *" on "* ]] || exit 52
            [[ $(suggestions image --polite) == *" off "* ]] || exit 53
            [[ $(suggestions image --preprocess) == *" off "* ]] || exit 55
            [[ $(suggestions image --effort) == *" balanced "* ]] || exit 56
            [[ $(suggestions image --threads) == *" 8 "* ]] || exit 57
            [[ $(suggestions image --duration-ms) != *"--"* ]] || exit 54
            [[ $(suggestions diagram) == *" --coordinates "* ]] || exit 23
            [[ $(suggestions animate) == *" --snapshot "* && $(suggestions animate) == *" --plugin "* ]] || exit 27
            [[ $(suggestions --json-errors) == *" replay "* ]] || exit 34
            [[ $(suggestions replay) == *" --shuffle "* && $(suggestions replay) == *" --snapshot "* ]] || exit 35
            [[ $(suggestions animate) == *" --record "* && $(suggestions image) == *" --record "* ]] || exit 36
            [[ $(suggestions animate --effect) == *" slide "* ]] || exit 28
            [[ $(suggestions animate --effect waves --frames 22) == *" --fx-cycles "* ]] || exit 40
            [[ $(suggestions animate --effect slide) != *"--fx-cycles"* ]] || exit 41
            [[ $(suggestions animate --effect waves,slide) != *"--fx-"* ]] || exit 42
            [[ $(suggestions animate --effect random) != *"--fx-"* ]] || exit 43
            [[ $(suggestions animate --picker --effect waves) != *"--fx-"* ]] || exit 44
            [[ $(suggestions animate --effect waves --fx-cycles 3) != *"--fx-"* ]] || exit 45
            [[ $(suggestions animate --colour) == *" 16 "* ]] || exit 29
            [[ $(suggestions animate --gradient-direction) == *" diagonal "* ]] || exit 30
            [[ $(suggestions animate --effect random --exclude) == *" rain "* ]] || exit 31
            [[ $(suggestions animate --effect random --include) != *" random "* ]] || exit 32
            [[ $(suggestions diagram --direction) == *" LR "* ]] || exit 24
            [[ $(suggestions image --symbols) == *" octants "* ]] || exit 20
            [[ $(suggestions image --classes) == *" letters "* ]] || exit 21
            [[ $(suggestions image --exclude) == *" blocks "* ]] || exit 22
            [[ $(suggestions image --palette) == *" greyscale "* ]] || exit 17
            [[ $(suggestions image --palette) == *" amber "* ]] || exit 23
            [[ $(suggestions image --quantise) == *" din99d "* ]] || exit 24
            [[ $(suggestions image --cell-colour) == *" median "* ]] || exit 25
            [[ $(suggestions image --colour) == *" 16 "* ]] || exit 26
            [[ $(suggestions image --dither) == *" diffusion "* ]] || exit 19
            [[ $(suggestions image --grid) != *"--"* ]] || exit 27
            [[ $(suggestions image --margin) != *"--"* ]] || exit 28
            COMP_WORDS=(gbolt replay --shuffle exam); COMP_CWORD=3
            _glyphbolt
            [[ " ${COMPREPLY[*]} " == *" examples "* ]] || exit 38
            COMP_WORDS=(gbolt replay --shuffle examples/bo); COMP_CWORD=3
            _glyphbolt
            [[ " ${COMPREPLY[*]} " != *" examples/bolt.gbr "* ]] || exit 39
            COMP_WORDS=(gbolt animate --record examples/bo); COMP_CWORD=3
            _glyphbolt
            [[ " ${COMPREPLY[*]} " == *" examples/bolt.gbr "* ]] || exit 37
            COMP_WORDS=(gbolt animate --plugin examples/ar); COMP_CWORD=3
            _glyphbolt
            [[ " ${COMPREPLY[*]} " == *" examples/arc.effect "* ]] || exit 33
            COMP_WORDS=(gbolt image --files-from examples/ri); COMP_CWORD=3
            _glyphbolt
            [[ " ${COMPREPLY[*]} " == *" examples/ridge.png "* ]] || exit 29
            for command in image draw replay; do
                COMP_WORDS=(gbolt "$command" examples/ri); COMP_CWORD=2
                _glyphbolt
                [[ " ${COMPREPLY[*]} " == *" examples/ridge.png "* ]] || exit 18
            done
        '''
        for path in {shutil.which("bash"), "/bin/bash"}:
            if path and Path(path).is_file():
                subprocess.run([path, "--noprofile", "--norc", "-c", bash], check=True, timeout=5)
        if shutil.which("zsh"):
            zsh = r'''
                autoload -Uz compinit
                compinit -D -i
                source <(./gbolt completions zsh)
                [[ $_comps[gbolt] == _glyphbolt && $_comps[glyphbolt] == _glyphbolt ]] || exit 1
                compadd() { shift; print -r -- " $* " }
                suggestions() { words=(gbolt "$@" ""); CURRENT=$#words; _glyphbolt; }
                [[ $(suggestions --json-errors) == *" banner "* ]] || exit 2
                [[ $(suggestions banner --bg) == *" blue "* ]] || exit 3
                [[ $(suggestions text --width) != *"--"* ]] || exit 4
                [[ $(suggestions completions zsh) != *"--"* ]] || exit 5
                [[ $(suggestions fonts) == *" install "* ]] || exit 6
                [[ $(suggestions banner --horizontal) == *" smush "* ]] || exit 7
                [[ $(suggestions text) != *" --font "* ]] || exit 8
                [[ $(suggestions fonts install demo.tlf) == *" --to "* ]] || exit 9
                [[ $(suggestions banner --encoding) == *" latin1 "* ]] || exit 10
                [[ $(suggestions text --blank-lines) == *" trim "* ]] || exit 11
                [[ $(suggestions banner --filter) == *" metallic "* ]] || exit 12
                [[ $(suggestions draw) == *" --repl "* ]] || exit 13
                [[ $(suggestions draw) == *" --play "* ]] || exit 33
                [[ $(suggestions draw) == *" --step-ms "* ]] || exit 34
                [[ $(suggestions draw --step-ms) != *"--"* ]] || exit 35
                [[ $(suggestions image --symbols) == *" half "* ]] || exit 14
                [[ $(suggestions image --graphics) == *" kitty "* ]] || exit 40
                [[ $(suggestions image --graphics) == *" probe "* ]] || exit 45
                [[ $(suggestions image --canvas-anchor) == *" se "* ]] || exit 46
                [[ $(suggestions image --graphics) == *" iterm2 "* ]] || exit 41
                [[ $(suggestions image --graphics) == *" sixel "* ]] || exit 42
                [[ $(suggestions image --passthrough) == *" screen "* ]] || exit 43
                [[ $(suggestions image --escape-compression) == *" on "* ]] || exit 44
                [[ $(suggestions image --relative) == *" on "* ]] || exit 52
                [[ $(suggestions image --polite) == *" off "* ]] || exit 53
                [[ $(suggestions image --preprocess) == *" off "* ]] || exit 55
                [[ $(suggestions image --effort) == *" balanced "* ]] || exit 56
                [[ $(suggestions image --threads) == *" 8 "* ]] || exit 57
                [[ $(suggestions image --duration-ms) != *"--"* ]] || exit 54
                [[ $(suggestions diagram) == *" --coordinates "* ]] || exit 21
                [[ $(suggestions animate) == *" --snapshot "* && $(suggestions animate) == *" --plugin "* ]] || exit 27
                [[ $(suggestions --json-errors) == *" replay "* ]] || exit 34
                [[ $(suggestions replay) == *" --shuffle "* && $(suggestions replay) == *" --snapshot "* ]] || exit 35
                [[ $(suggestions animate) == *" --record "* && $(suggestions image) == *" --record "* ]] || exit 36
                [[ $(suggestions animate --effect) == *" slide "* ]] || exit 28
                [[ $(suggestions animate --effect waves --frames 22) == *" --fx-cycles "* ]] || exit 40
                [[ $(suggestions animate --effect slide) != *"--fx-cycles"* ]] || exit 41
                [[ $(suggestions animate --effect waves,slide) != *"--fx-"* ]] || exit 42
                [[ $(suggestions animate --effect random) != *"--fx-"* ]] || exit 43
                [[ $(suggestions animate --picker --effect waves) != *"--fx-"* ]] || exit 44
                [[ $(suggestions animate --effect waves --fx-cycles 3) != *"--fx-"* ]] || exit 45
                [[ $(suggestions animate --colour) == *" 16 "* ]] || exit 29
                [[ $(suggestions animate --gradient-direction) == *" diagonal "* ]] || exit 30
                [[ $(suggestions animate --effect random --exclude) == *" rain "* ]] || exit 31
                [[ $(suggestions animate --effect random --include) != *" random "* ]] || exit 32
                [[ $(suggestions diagram --direction) == *" LR "* ]] || exit 22
                [[ $(suggestions image --symbols) == *" match "* ]] || exit 18
                [[ $(suggestions image --classes) == *" lines "* ]] || exit 19
                [[ $(suggestions image --exclude) == *" digits "* ]] || exit 20
                [[ $(suggestions image --palette) == *" rgb "* ]] || exit 15
                [[ $(suggestions image --palette) == *" sepia "* ]] || exit 21
                [[ $(suggestions image --quantise) == *" din99d "* ]] || exit 22
                [[ $(suggestions image --cell-colour) == *" median "* ]] || exit 23
                [[ $(suggestions image --colour) == *" 16 "* ]] || exit 24
                [[ $(suggestions image --dither) == *" noise "* ]] || exit 17
                [[ $(suggestions image --grid) != *"--"* ]] || exit 25
                [[ $(suggestions image --margin) != *"--"* ]] || exit 26
                _files() { print -r -- "files $PREFIX$1" }
                words=(gbolt replay --shuffle exam); CURRENT=4; PREFIX=exam
                [[ $(_glyphbolt) == "files exam-/" ]] || exit 38
                words=(gbolt animate --record examples/bo); CURRENT=4; PREFIX=examples/bo
                [[ $(_glyphbolt) == "files examples/bo" ]] || exit 37
                words=(gbolt animate --plugin examples/ar); CURRENT=4; PREFIX=examples/ar
                [[ $(_glyphbolt) == "files examples/ar" ]] || exit 33
                words=(gbolt image --files-from examples/ri); CURRENT=4; PREFIX=examples/ri
                [[ $(_glyphbolt) == "files examples/ri" ]] || exit 27
                for command in image draw replay; do
                    words=(gbolt "$command" examples/ri); CURRENT=3; PREFIX=examples/ri
                    [[ $(_glyphbolt) == "files examples/ri" ]] || exit 16
                done
            '''
            subprocess.run(["zsh", "-f", "-c", zsh], check=True, timeout=5)
