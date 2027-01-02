"""Release checks for deterministic frame streams and terminal playback."""

import fcntl
import json
import os
from pathlib import Path
import pty
import re
import select
import shlex
import signal
import struct
import subprocess
import tempfile
import termios
import time
import unittest


NAMES = ("./glyphbolt", "./gbolt")
ORIGINAL = ("wipe", "slide", "expand", "middleout", "scattered", "rain", "pour", "randomsequence")
LIGHTS = ("colorshift", "highlight", "sweep", "waves", "beams", "laseretch", "spotlights", "synthgrid")
CODES = ("binarypath", "decrypt", "errorcorrect", "matrix")
SIGNAL = ("print", "unstable", "vhstape")
GRAVITY = ("blackhole", "bouncyballs", "bubbles", "crumble")
FORMATIONS = ("orbittingvolley", "rings", "swarm")
ARRIVALS = ("overflow", "slice", "spray")
ATMOSPHERE = ("burn", "fireworks", "smoke", "thunderstorm")
SAMPLED = LIGHTS + CODES + SIGNAL + GRAVITY + FORMATIONS + ARRIVALS + ATMOSPHERE
EFFECTS = ORIGINAL + SAMPLED
HIDE = b"\x1b[?25l"
RESTORE = b"\x1b[0m\x1b[?25h"
ENTER = b"\x1b[?1049h"
LEAVE = b"\x1b[?1049l"
CLEAR = b"\x1b[2K"


def invoke(name, *args, data=b"", **kwargs):
    return subprocess.run(
        [name, "animate", *args], input=data, timeout=4,
        stdout=kwargs.pop("stdout", subprocess.PIPE), stderr=subprocess.PIPE,
        **kwargs,
    )


class AnimationTests(unittest.TestCase):
    def both(self, *args, **kwargs):
        procs = [invoke(name, *args, **kwargs) for name in NAMES]
        for proc in procs:
            self.assertEqual((proc.returncode, proc.stderr), (0, b""), args)
        self.assertEqual(procs[0].stdout, procs[1].stdout)
        return procs[0].stdout

    def error(self, code, *args, status=2, **kwargs):
        for name in NAMES:
            proc = invoke(name, "--json-errors", *args, **kwargs)
            self.assertEqual((proc.returncode, proc.stdout), (status, b""), args)
            error = json.loads(proc.stderr)
            self.assertEqual(error["code"], code, (args, error))
            self.assertTrue(error["message"])
            self.assertNotIn(b"\x1b", proc.stderr)

    def test_help_and_completions(self):
        help_text = self.both("--help")
        listing = self.both("--list-effects", data=None, preexec_fn=lambda: os.close(0))
        self.assertEqual(listing, "".join(f"{e}\n" for e in EFFECTS).encode())
        self.assertIn(b"--list-effects", help_text)
        self.assertIn(b"--picker", help_text)
        self.assertIn(b"Left/Right", help_text)
        for name in EFFECTS:
            self.assertIn(name.encode(), help_text)
        self.assertIn(b"--snapshot", help_text)
        self.assertNotIn(b"\x1b", help_text)
        root = subprocess.check_output(["./gbolt", "--help"], timeout=3)
        self.assertIn(b"animate", root)
        self.assertIn(b"--picker", root)
        for shell in ("bash", "zsh"):
            script = subprocess.check_output(["./gbolt", "completions", shell], timeout=3)
            self.assertLessEqual(set(re.findall(rb"--[a-z-]+", help_text)),
                                 set(re.findall(rb"--[a-z-]+", script)))
            self.assertIn(b"animate)", script)
            self.assertIn(b" ".join((*listing.splitlines(), b"random")), script)
        bash = b'eval "$(./gbolt completions bash)"\n' \
               b'COMP_WORDS=(glyphbolt animate --effect s); COMP_CWORD=3\n' \
               b'_glyphbolt; printf "%s\\n" "${COMPREPLY[@]}"\n' \
               b'COMP_WORDS=(gbolt animate --effect random --include rain,po); COMP_CWORD=5\n' \
               b'_glyphbolt; printf "%s\\n" "${COMPREPLY[@]}"\n'
        bash += b'COMP_WORDS=(gbolt animate --effect pour,ra); COMP_CWORD=3\n' \
                b'_glyphbolt; printf "%s\\n" "${COMPREPLY[@]}"\n'
        bash += b'COMP_WORDS=(gbolt animate --effect random --exclude matrix,de); COMP_CWORD=5\n' \
                b'_glyphbolt; printf "%s\\n" "${COMPREPLY[@]}"\n'
        bash += b'COMP_WORDS=(gbolt animate --effect matrix,vh); COMP_CWORD=3\n' \
                b'_glyphbolt; printf "%s\\n" "${COMPREPLY[@]}"\n'
        bash += b'COMP_WORDS=(gbolt animate --effect random --include matrix,bo); COMP_CWORD=5\n' \
                b'_glyphbolt; printf "%s\\n" "${COMPREPLY[@]}"\n'
        bash += b'COMP_WORDS=(gbolt animate --effect rings,or); COMP_CWORD=3\n' \
                b'_glyphbolt; printf "%s\\n" "${COMPREPLY[@]}"\n'
        bash += b'COMP_WORDS=(gbolt animate --effect random --exclude spray,ov); COMP_CWORD=5\n' \
                b'_glyphbolt; printf "%s\\n" "${COMPREPLY[@]}"\n'
        bash += b'COMP_WORDS=(gbolt animate --effect fireworks,th); COMP_CWORD=3\n' \
                b'_glyphbolt; printf "%s\\n" "${COMPREPLY[@]}"\n'
        bash += b'COMP_WORDS=(glyphbolt animate --pic); COMP_CWORD=2\n' \
                b'_glyphbolt; printf "%s\\n" "${COMPREPLY[@]}"\n'
        self.assertEqual(subprocess.check_output(["bash"], input=bash, timeout=3),
                         b"slide\nscattered\nsweep\nspotlights\nsynthgrid\nswarm\nslice\nspray\nsmoke\nrain,pour\npour,rain\n"
                         b"pour,randomsequence\nmatrix,decrypt\nmatrix,vhstape\nmatrix,bouncyballs\n"
                         b"rings,orbittingvolley\nspray,overflow\nfireworks,thunderstorm\n--picker\n")

    def test_all_named_effects_advertise_and_apply_their_generated_flag(self):
        closed = dict(data=None, preexec_fn=lambda: os.close(0))
        common = self.both("--help", **closed)
        self.assertIn(b"animate --effect waves --help", common)
        for name in EFFECTS:
            with self.subTest(name=name):
                help_text = self.both("--effect", name, "--help", **closed)
                self.assertTrue(help_text.endswith(common))
                header = help_text[:-len(common)].decode()
                self.assertTrue(header.startswith(f"Built-in effect {name}\n"))
                flag, low, high, default = re.findall(
                    r"^  (--fx-[a-z-]+) N  (\d+)\.\.(\d+) \(default (\d+)\)$", header, re.M,
                )[0]
                self.assertLessEqual(int(low), int(default))
                self.assertLessEqual(int(default), int(high))
                example = shlex.split(header.split("\n\n")[1].replace("\\\n", ""))
                self.assertEqual(example[:2], ["gbolt", "animate"])
                self.assertEqual(example[-2], flag)
                args = (*example[2:-2], "--colour", "rgb")
                normal = self.both(*args)
                self.assertEqual(self.both(flag, default, *args), normal)
                self.assertNotEqual(self.both(*example[2:], "--colour", "rgb"), normal)
                self.error("invalid_arguments", "--effect", name, flag, str(int(high) + 1), "--help")

    def test_settings_require_a_single_explicit_selection_and_reject_untrusted_input(self):
        for flags in ((), ("--effect", "random"), ("--effect", "waves,slide"),
                      ("--effect", "waves,waves"), ("--effect", "waves", "--picker"),
                      ("--effect", "slide"), ("--effect", "waves", "--fx-cycles", "3"),
                      ("--effect", "waves", "--fx-stagger", "1"), ("--list-effects",),
                      ("--plugin", "missing", "--effect", "waves")):
            self.error("invalid_arguments", "--fx-cycles", "4", *flags)
        for value in ("0", "13", "-1", "1.5", "000001", "1e0", "#012345", "\x1b[2J"):
            self.error("invalid_arguments", "--effect", "waves", "--fx-cycles", value)
        self.error("invalid_arguments", "--effect", "waves", "--fx-\x1b[2J", "1")
        self.assertEqual(self.both("--frames", "1", "--", "--fx-cycles"), b"--fx-cycles\n")
        # A local plugin owns its own namespace, even for an identical option name.
        with tempfile.TemporaryDirectory() as folder:
            plugin = Path(folder) / "demo.effect"
            plugin.write_text("effect demo\nnumber cycles 1 0 2\noffset $cycles 0\n")
            help_text = self.both("--plugin", plugin, "--help")
            self.assertIn(b"--fx-cycles N  0..2 (default 1)", help_text)
            self.assertEqual(self.both("--fx-cycles", "0", "--plugin", plugin, "AB", "--frames", "2"),
                             b"\nAB\n")
            self.error("invalid_plugin", "--plugin", plugin, "--fx-cycles", "4")

    def test_configured_loops_snapshots_and_recording_preserve_the_selected_motion(self):
        args = ("A界é\nBCD", "--effect", "waves", "--fx-cycles", "5", "--seed", "7",
                "--frames", "25", "--loops", "2", "--colour", "rgb", "--bg", "blue",
                "--width", "12", "--height", "5", "--text-anchor", "s")
        frames = self.both(*args).splitlines(keepends=True)
        self.assertEqual(len(frames), 250)
        self.assertEqual(frames[:125], frames[125:])
        direct = self.both(*args, "--snapshot", "36")
        self.assertEqual(direct, b"".join(frames[55:60]))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "waves.gbr"
            saved = invoke("./gbolt", *args, "--record", path)
            self.assertEqual((saved.returncode, saved.stdout, saved.stderr), (0, b"", b""))
            replay = subprocess.check_output(["./glyphbolt", "replay", path, "--colour", "rgb"], timeout=3)
            self.assertEqual(replay, b"".join(frames))
            old = path.read_bytes()
            self.error("invalid_arguments", "--effect", "waves", "--fx-cycles", "13",
                       "--record", path, "--overwrite", "X")
            self.assertEqual(path.read_bytes(), old)

    def test_configured_light_changes_the_exported_movie(self):
        args = ("Glyphbolt", "--effect", "highlight", "--width", "9", "--height", "3",
                "--frames", "11", "--seed", "7", "--format")
        for fmt, header in (("gif", b"GIF89a"), ("webp", b"RIFF")):
            default = self.both(*args, fmt)
            self.assertEqual(self.both(*args, fmt, "--fx-width", "6"), default)
            wide = self.both(*args, fmt, "--fx-width", "30")
            self.assertTrue(wide.startswith(header))
            self.assertNotEqual(wide, default)

    def test_effects_replay_unicode_gradient_frames_without_a_terminal(self):
        text = "A界é!\nB\tC\nGlyphbolt"
        opts = ("--width", "13", "--height", "7", "--text-anchor", "c", "--frames", "31",
                "--seed", "7", "--gradient", "#ef7935,#168cd5", "--colour", "rgb")
        final = self.both(*opts, "--snapshot", "30", text)
        streams = set()
        for effect in EFFECTS:
            with self.subTest(effect=effect):
                args = (*opts, "--effect", effect)
                stream = self.both(*args, data=text.encode())
                streams.add(stream)
                lines = stream.splitlines(keepends=True)
                self.assertEqual(len(lines), 7 * 31)
                self.assertEqual(stream[:7], b"\n" * 7)
                self.assertEqual(b"".join(lines[-7:]), final)
                for i in (0, 15, 30):
                    frame = self.both(*args, "--snapshot", str(i), text)
                    self.assertEqual(frame, b"".join(lines[7 * i:7 * (i + 1)]))
        self.assertEqual(len(streams), len(EFFECTS))

    def test_sampled_effects_have_distinct_plain_streams_and_seek_into_mixed_sequences(self):
        flags = ("--width", "12", "--height", "4", "--text-anchor", "c", "--frames", "17",
                 "--seed", "7", "--ascii", "--no-colour", "Hello\nA界é!\nWorld")
        streams = {name: self.both(*flags, "--effect", name) for name in EFFECTS}
        self.assertEqual(len(set(streams.values())), len(EFFECTS))
        for name in SAMPLED:
            self.assertNotRegex(streams[name], rb"[^\x20-\x7e\n]| \n")
        order = ("rain", *SAMPLED, "slide", "highlight", "pour")
        expected = b"".join(streams[name] for name in order) * 2
        seq = (*flags, "--effect", ",".join(order), "--loops", "2")
        self.assertEqual(self.both(*seq), expected)
        i = (len(order) + 2) * 17 + 8
        self.assertEqual(self.both(*seq, "--snapshot", str(i)),
                         b"".join(expected.splitlines(keepends=True)[4*i:4*(i+1)]))

    def test_sampled_effects_fit_one_glyph_and_share_short_endpoints(self):
        for text, width in (("Z", "1"), ("é", "1"), ("界", "2")):
            flags = (text, "--width", width, "--height", "1", "--effect", ",".join(SAMPLED),
                     "--seed", "7", "--no-colour")
            end = text.encode() + b"\n"
            self.assertEqual(self.both(*flags, "--frames", "2"), (b"\n" + end) * len(SAMPLED))
            lines = self.both(*flags, "--frames", "3").splitlines(keepends=True)
            for i, name in enumerate(SAMPLED):
                self.assertEqual(lines[3*i], b"\n", name)
                self.assertEqual(lines[3*i+2], end, name)
                if width == "2":
                    self.assertIn(lines[3*i+1], (b"\n", end), name)
                elif name in SIGNAL:
                    middle = {"print": b"_\n", "unstable": b"*\n", "vhstape": b".\n"}
                    self.assertEqual(lines[3*i+1], middle[name], name)

    def test_sampled_effects_seek_to_the_same_phase_on_a_cropped_million_frame_timeline(self):
        text = "   A界é!\n   B\x1b[45m  \x1b[0mZ"
        opts = ("--width", "80", "--height", "6", "--filter", "crop", "--colour", "rgb",
                "--preserve-colour", "--seed", "18446744073709551615", text)
        final = self.both(*opts, "--frames", "1")
        for effect in SAMPLED:
            with self.subTest(effect=effect):
                flags = (*opts, "--effect", effect)
                self.assertEqual(self.both(*flags, "--frames", "1"), final)
                self.assertEqual(self.both(*flags, "--frames", "1000000", "--snapshot", "999999"), final)
                for short, long in (("10", "333333"), ("20", "666666")):
                    self.assertEqual(self.both(*flags, "--frames", "31", "--snapshot", short),
                                     self.both(*flags, "--frames", "1000000", "--snapshot", long))

    def test_blackhole_collapse_is_visible_at_the_default_frame_count(self):
        cmd = ("--effect", "blackhole", "--input", "benchmarks/banner.txt", "--seed", "7",
               "--width", "40", "--height", "9", "--text-anchor", "s", "--no-colour")
        self.assertEqual(self.both(*cmd, "--snapshot", "18").strip(), b"@")
        self.assertEqual(self.both(*cmd, "--frames", "31", "--snapshot", "19").strip(), b"@")

    def test_rain_does_not_reveal_wide_text_before_the_first_flash(self):
        flags = ("--effect", "thunderstorm", "--width", "2", "--frames", "31", "--snapshot", "1",
                 "--seed", "1", "--preserve-colour", "--colour", "rgb")
        drop = self.both(*flags, "AA")
        self.assertIn(b".", drop)
        for text in ("界", "👩‍💻", "\x1b[45m\u3000\x1b[0m", "\x1b[45mAA\x1b[0m"):
            with self.subTest(text=text):
                self.assertEqual(self.both(*flags, text), drop)

    def test_sampled_effects_reject_blank_input_and_keep_a_painted_two_column_space_intact(self):
        painted = "\x1b[45m\u3000\x1b[0m"
        for effect in GRAVITY + FORMATIONS + ARRIVALS + ATMOSPHERE:
            with self.subTest(effect=effect):
                flags = ("--effect", effect, "--frames", "9", "--seed", "7", "--width", "5", "--height", "3")
                self.error("animation_error", *flags, data=b"   \n")
                rgb = self.both(*flags, "--preserve-colour", "--colour", "rgb", painted)
                visible = rgb.count("45m\u3000\x1b[0m".encode())
                if effect in ("slice", "burn", "thunderstorm"):
                    self.assertTrue(1 < visible < 8)
                else:
                    self.assertEqual(visible, 8)
                self.assertTrue(rgb.endswith(painted.encode() + b"\n\n\n"))

    def test_effects_clip_a_mixed_line_only_between_graphemes(self):
        glyphs = ("界", "👩‍💻", "é")
        text = "".join(glyphs)
        for name in ARRIVALS + ATMOSPHERE:
            with self.subTest(effect=name):
                stream = self.both("--effect", name, "--width", "5", "--height", "1", "--frames", "41",
                                   "--seed", "7", "--no-colour", text)
                lines = stream.decode().splitlines()
                self.assertEqual((len(lines), lines[0], lines[-1]), (41, "", text))
                for row in lines:
                    for glyph in glyphs:
                        row = row.replace(glyph, "")
                    self.assertLessEqual(set(row), set(" \\/^*.+:~,|"))

    def test_rain_preserves_coloured_spaces_in_flight(self):
        text = "A\x1b[41m   \x1b[0mB"
        flags = ("--effect", "rain", "--seed", "7", "--frames", "30", "--width", "5",
                 "--height", "4", "--text-anchor", "s", "--preserve-colour", "--colour", "rgb")
        lines = self.both(*flags, text).splitlines()
        self.assertIn(b"48;2;", lines[8])
        self.assertEqual(re.sub(rb"\x1b\[[0-9;]*m", b"", lines[8]), b"   ")
        self.assertEqual(lines[-1], text.encode())
        for space in ("\u00a0", "\u2007", "\u3000"):
            styled = f"\x1b[45m{space}\x1b[0m"
            with self.subTest(space=space):
                stream = self.both(*flags, styled)
                self.assertNotIn(b"|", stream)
                self.assertIn(space.encode(), stream.splitlines()[32])
                self.assertTrue(stream.endswith(styled.encode() + b"\n"))

    def test_random_selection_picks_once_and_preserves_the_effect_seed(self):
        opts = ("--frames", "31", "--width", "12", "--height", "5", "--text-anchor", "c",
                "--no-colour", "GLYPHBOLT\n123456789")
        for seed, flags, expected in (
            ("0", ("--include", "rain,pour"), "rain"),
            ("1", ("--include", "pour,rain,pour"), "pour"),
            ("7", ("--include", "rain,slide,scattered", "--exclude", "slide,scattered"), "rain"),
            ("42", ("--exclude", ",".join(("slide", "randomsequence", *SAMPLED))), "expand"),
            ("18446744073709551615", ("--include", ",".join(ORIGINAL)), "randomsequence"),
            ("0", ("--include", ",".join(ORIGINAL + LIGHTS)), "wipe"),
            ("0", ("--include", ",".join(ORIGINAL + LIGHTS + CODES)), "binarypath"),
            ("18446744073709551615", ("--include", ",".join(ORIGINAL + LIGHTS + CODES)), "synthgrid"),
            ("0", ("--include", ",".join(ORIGINAL + LIGHTS + CODES + SIGNAL)), "expand"),
            ("18446744073709551615", ("--exclude", ",".join(GRAVITY + FORMATIONS + ARRIVALS + ATMOSPHERE)), "binarypath"),
            ("18446744073709551615", ("--exclude", ",".join(FORMATIONS + ARRIVALS + ATMOSPHERE)), "randomsequence"),
            ("0", ("--exclude", ",".join(ARRIVALS + ATMOSPHERE)), "crumble"),
            ("18446744073709551615", ("--exclude", ",".join(ARRIVALS + ATMOSPHERE)), "bubbles"),
            ("0", ("--exclude", ",".join(ATMOSPHERE)), "blackhole"),
            ("18446744073709551615", ("--exclude", ",".join(ATMOSPHERE)), "slide"),
            ("0", (), "spotlights"),
            ("18446744073709551615", (), "burn"),
            ("7", ("--include", "sweep,highlight", "--exclude", "sweep"), "highlight"),
            ("7", ("--include", "decrypt,matrix", "--exclude", "matrix"), "decrypt"),
            ("7", ("--include", "unstable,print,vhstape", "--exclude", "vhstape,print"), "unstable"),
            ("7", ("--include", "bubbles,crumble", "--exclude", "crumble"), "bubbles"),
            ("7", ("--include", "rings,swarm,orbittingvolley", "--exclude", "rings,swarm"), "orbittingvolley"),
            ("7", ("--include", "overflow,slice,spray", "--exclude", "spray,slice"), "overflow"),
            ("7", ("--include", "fireworks,smoke,burn,thunderstorm", "--exclude", "smoke,burn,thunderstorm"), "fireworks"),
        ):
            with self.subTest(seed=seed, flags=flags):
                args = (*opts, *flags, "--effect", "random", "--seed", seed)
                direct = self.both(*opts, "--seed", seed, "--effect", expected)
                self.assertEqual(self.both(*args), direct)
                self.assertEqual(self.both(*args, "--snapshot", "15"),
                                 b"".join(direct.splitlines(keepends=True)[75:80]))

    def test_effect_lists_and_loops_reuse_the_layout_and_seed(self):
        flags = ("--width", "12", "--height", "4", "--text-anchor", "s", "--colour", "rgb",
                 "--gradient", "#7733e0,#ffab55", "--seed", "42", "--frames", "9", "A界é\nHello")
        names = ("slide", "rain", "wipe", "rain")
        expected = b"".join(self.both(*flags, "--effect", name) for name in names) * 2
        seq = (*flags, "--effect", ",".join(names), "--loops", "2")
        self.assertEqual(self.both(*seq), expected)
        self.assertEqual(self.both(*seq, "--no-newline"), expected[:-1])
        for n in (0, 8, 9, 12, 27, 35, 36, 65, 71):
            want = expected.splitlines(keepends=True)[4*n:4*(n+1)]
            self.assertEqual(self.both(*seq, "--snapshot", str(n)), b"".join(want))
        random = (*flags, "--effect", "random", "--include", "rain,slide,pour")
        self.assertEqual(self.both(*random, "--loops", "3"), self.both(*random) * 3)
        self.assertEqual(self.both("--effect", "rain,pour", "--frames", "1", "--loops", "2", "TXT"),
                         b"TXT\n" * 4)
        self.assertEqual(self.both("--frames", "1", "--loops", "1000000", "--snapshot", "999999", "X"),
                         b"X\n")

    def test_sequence_limits_apply_before_playback(self):
        for flags in (("--loops", "0"), ("--loops", "1000001"), ("--effect", "random,wipe"),
                      ("--effect", "wipe,,rain"), ("--effect", "pour,"), ("--effect", "rain," * 103 + "slide"),
                      ("--effect", "pour,rain", "--frames", "5", "--loops", "2", "--snapshot", "20"),
                      ("--effect", "rain,pour", "--frames", "500001"),
                      ("--loops", "2", "--frames", "500001"), ("--loops", "1", "--continuous")):
            with self.subTest(flags=flags):
                self.error("invalid_arguments", *flags, "Hello")
        self.error("animation_error", "--width", "4096", "--height", "256", "--frames", "33",
                   "--effect", "wipe,rain", "--loops", "2", "X")

    def test_effect_filter_errors_and_listing_conflicts(self):
        for flags in (
            ("--include", "wipe"), ("--effect", "slide", "--exclude", "rain"),
            ("--effect", "random", "--include", "rain", "--exclude", "rain"),
            ("--effect", "random", "--exclude", ",".join(EFFECTS)),
            ("--effect", "random", "--include", "rain,random"),
            ("--effect", "random", "--include", "wipe,,slide"),
            ("--effect", "random", "--exclude", "rain,"),
            ("--effect", "random", "--exclude", "no\x1b[2J"),
            ("--effect", "random", "--include", "rain," * 103 + "slide"),
            ("--list-effects", "X"), ("--list-effects", "--width", "9"),
            ("--list-effects", "--input", "missing"),
        ):
            self.error("invalid_arguments", *flags, data=b"Hello")

    def test_pipes_are_finite_unpaced_and_plain(self):
        default = self.both(data=b"Hello\n", start_new_session=True)
        self.assertEqual(len(default.splitlines()), 30)
        self.assertTrue(default.endswith(b"Hello\n"))
        self.assertNotRegex(default, rb"[^\x20-\x7e\n]| \n")
        for effect, expected in (
            ("wipe", b"\nG\nGl\nGlyp\nGlyph\nGlyphb\nGlyphbol\nGlyphbolt\nGlyphbolt\n"),
            ("slide", b"\nlt\nbolt\nhbolt\nyphbolt\nlyphbolt\nlyphbolt\nGlyphbolt\nGlyphbolt\n"),
        ):
            opts = ("--effect", effect, "--frames", "9", "--width", "9", "--seed", "7")
            # At 1 fps the process would time out if it slept in a pipe.
            self.assertEqual(self.both(*opts, "--fps", "1", data=b"Glyphbolt"), expected)
            self.assertEqual(self.both(*opts, "--no-newline", "Glyphbolt"), expected[:-1])
            for frame in (0, 4, 8):
                out = self.both(*opts, "--snapshot", str(frame), "Glyphbolt")
                self.assertEqual(out, expected.splitlines(keepends=True)[frame])
        self.assertEqual(self.both("--frames", "1", "--", "--seed"), b"--seed\n")

    def test_seed_and_clock_snapshots_at_display_widths(self):
        # At 29 fps, 500000 us is in frame 14. Indentation is in columns.
        text = "A界é!\nB\tC"
        for seed, expected in (
            ("0", ((7, 7), (17, 17), (38, 38))),
            ("7", ((7, 27), (17, 56), (38, 114))),
            ("42", ((7, 28), (18, 57), (41, 116))),
        ):
            for width, (first, second) in zip((40, 80, 160), expected):
                opts = ("--effect", "slide", "--fps", "29", "--frames", "37", "--seed", seed,
                        "--width", str(width), "--text-anchor", "c")
                frame = self.both(*opts, "--snapshot", "14", text)
                self.assertEqual(frame, (" " * first + "A界é!\n" + " " * second + "B   C\n").encode())
                stream = self.both(*opts, data=text.encode()).splitlines(keepends=True)
                self.assertEqual(len(stream), 74)
                self.assertEqual(frame, b"".join(stream[28:30]))
        self.assertEqual(self.both("--width", "5", "--frames", "1", "--ascii", text), b"A??!\nB   C\n")

    def test_gradient_steps_directions_and_fade_background(self):
        black = b"\x1b[38;2;0;0;0m"
        white = b"\x1b[38;2;255;255;255m"
        grey = b"\x1b[38;2;128;128;128m"
        reset = b"\x1b[0m\n"
        for direction, expected in (
            ("horizontal", black + b"a" + white + b"b" + reset + black + b"c" + white + b"d" + reset),
            ("vertical", black + b"ab" + reset + white + b"cd" + reset),
            ("diagonal", black + b"a" + grey + b"b" + reset + grey + b"c" + white + b"d" + reset),
            ("reverse-diagonal", grey + b"a" + white + b"b" + reset + black + b"c" + grey + b"d" + reset),
        ):
            args = ("--frames", "1", "--width", "2", "--gradient-direction", direction,
                    "--gradient-steps", "3", "--gradient", "#000000,#ffffff", "ab\ncd")
            self.assertEqual(self.both(*args, "--colour", "rgb"), expected)
            self.assertEqual(self.both(*args), b"ab\ncd\n")
        mid = self.both("A", "--frames", "3", "--snapshot", "1", "--colour", "rgb",
                        "--fade-background", "#102030")
        self.assertEqual(mid, b"\x1b[38;2;136;144;152mA\x1b[0m\n")

    def test_projections_respect_the_display_width_and_active_beam(self):
        grid = self.both("界界界界", "--width", "12", "--height", "3", "--text-anchor", "c",
                         "--frames", "31", "--seed", "7", "--snapshot", "15", "--effect", "synthgrid")
        top, middle, bottom = grid.decode().splitlines()
        self.assertEqual(top, " +--+--+--+")
        self.assertEqual(bottom, top)
        self.assertTrue(middle.startswith(" |") and middle.endswith("|"))
        self.assertEqual(len(middle) + middle.count("界"), 11)
        trail = self.both("abc", "--width", "3", "--seed", "0", "--frames", "11",
                          "--effect", "beams", "--colour", "rgb", "--snapshot", "8")
        self.assertIn(b"\x1b[38;2;82;218;255mc", trail)

    def test_16_colour_gradient_snapshots_match_the_stream(self):
        args = ("xy", "--width", "2", "--frames", "5", "--colour", "16",
                "--gradient", "#ff0000,#00ff00")
        for effect in EFFECTS:
            opts = (*args, "--effect", effect)
            frames = self.both(*opts).splitlines(keepends=True)
            self.assertEqual(frames[-1], b"\x1b[91mx\x1b[92my\x1b[0m\n")
            self.assertEqual(frames[2], self.both(*opts, "--snapshot", "2"))
            self.assertNotIn(b"38;", b"".join(frames))

    def test_input_safety_and_colour_restoration(self):
        text = b"\x1b[2J\x1b[31mA\x1b]52;c;hidden\x07B\x1b[0m\x08C\r\n"
        accents = {"rain": b"|", "highlight": b"*", "sweep": b"\\/+*", "waves": b"~",
                   "beams": b"-|+", "laseretch": b"\\/+|*", "synthgrid": b"-|+", "binarypath": b"01",
                   "decrypt": b"@#$%&*?=:+<>/[]0123456789ABCDEF", "errorcorrect": b"!?+",
                   "matrix": b"0123456789ABCDEF", "print": b"_", "unstable": b"*", "vhstape": b".-=~",
                   "blackhole": b"@*+", "bouncyballs": b"O_o", "bubbles": b"o.+", "crumble": b"#:.,",
                   "orbittingvolley": b"<^>v*", "rings": b"O", "swarm": b"*+.",
                   "overflow": b"^", "slice": b"\\/", "spray": b"*.", "burn": b"^*+:",
                   "fireworks": b".^*+", "smoke": b"~:.", "thunderstorm": b"\\/.,*+|"}
        for effect in EFFECTS:
            args = ("--effect", effect, "--frames", "7", "--width", "3", "--preserve-colour")
            plain = self.both(*args, data=text)
            self.assertLessEqual(set(plain), set(b"ABC \n" + accents.get(effect, b"")))
            self.assertNotIn(b" \n", plain)
            self.assertTrue(plain.endswith(b"ABC\n"))
            colour = self.both(*args, "--colour", "256", data=text)
            self.assertEqual(re.sub(rb"\x1b\[[0-9;]+m", b"", colour), plain)
            self.assertTrue(colour.endswith(b"\x1b[38;5;1mAB\x1b[0mC\n"))

    def test_file_input_snapshot_and_overwrite_protection(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "text"
            source.write_text("Hello\n")
            for name in NAMES:
                target = source.with_name(Path(name).name + ".txt")
                opts = ("--input", source, "--frames", "2", "--snapshot", "1", "--no-newline")
                proc = invoke(name, *opts, "--output", target)
                self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
                self.assertEqual(target.read_bytes(), b"Hello")
                self.error("output_exists", *opts, "--output", target, status=1)
                self.error("output_error", *opts, "--overwrite", "--output", source, status=1)
                self.assertEqual(source.read_bytes(), b"Hello\n")
            self.error("invalid_arguments", "--input", source, "--output", target)
            self.error("input_error", "--input", source.with_name("missing\x1b[2J"), status=1)

    def test_early_pipe_close_and_write_error(self):
        for name in NAMES:
            with subprocess.Popen(
                [name, "animate", "--frames", "1000000", "--width", "9", "Glyphbolt"],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            ) as proc:
                try:
                    self.assertTrue(proc.stdout.read(8))
                    proc.stdout.close()
                    self.assertEqual(proc.wait(timeout=4), 0)
                    self.assertEqual(proc.stderr.read(), b"")
                finally:
                    if proc.poll() is None:
                        proc.kill()
            if Path("/dev/full").exists():
                with open("/dev/full", "wb") as full:
                    proc = invoke(name, "--json-errors", "X", stdout=full)
                    self.assertEqual(proc.returncode, 1)
                    self.assertEqual(json.loads(proc.stderr)["code"], "output_error")

    def test_no_terminal_and_missing_input(self):
        self.error("invalid_arguments", start_new_session=True)
        self.error("invalid_input", data=b"\xff")
        self.error("invalid_input", data=b"x" * 1048577)
        self.error("animation_error", data=b" \n\t")
        self.error("layout_error", "界", "--width", "1")
        for name in NAMES:
            proc = invoke(name, "X", "--width", "4096", "--height", "257", "--json-errors")
            self.assertEqual((proc.returncode, proc.stdout), (2, b""))
            error = json.loads(proc.stderr)
            self.assertEqual(error["code"], "layout_error")
            self.assertIn("animate --help", error["message"])
        closed = dict(data=None, start_new_session=True, preexec_fn=lambda: os.close(0))
        for name in NAMES:
            proc = invoke(name, "--json-errors", **closed)
            self.assertIn(proc.returncode, (1, 2))
            self.assertEqual(proc.stdout, b"")
            self.assertIn(json.loads(proc.stderr)["code"], ("invalid_arguments", "input_error"))
        self.assertEqual(self.both("--frames", "1", "OK", **closed), b"OK\n")

    def test_invalid_playback_fails_before_waiting_for_input(self):
        for name, args in (
            ("./glyphbolt", ("--continuous",)),
            ("./gbolt", ("--continuous",)),
            ("./gbolt", ("--effect", "random", "--include", "pour", "--exclude", "pour")),
            ("./glyphbolt", ("--effect", "waves", "--fx-cycles", "999")),
        ):
            with subprocess.Popen(
                [name, "animate", *args, "--json-errors"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            ) as proc:
                try:
                    self.assertEqual(proc.wait(timeout=2), 2)
                    self.assertEqual(proc.stdout.read(), b"")
                    self.assertEqual(json.loads(proc.stderr.read())["code"], "invalid_arguments")
                finally:
                    if proc.poll() is None:
                        proc.kill()

    def test_work_budget_counts_both_canvas_and_input_before_writing(self):
        # At 128 frames a 1 Mi-cell canvas is exactly on the limit.
        canvas = ("--width", "4096", "--height", "256", "X")
        output = self.both("--frames", "128", *canvas)
        self.assertEqual(output.count(b"\n"), 128 * 256)
        self.error("animation_error", "--frames", "129", *canvas)
        self.error("animation_error", "--frames", "128", "--width", "1", "--viewport", "4096x257",
                   "--canvas-anchor", "se", "X")
        # Ignored controls still count towards the input limit.
        data = b"\0" * 1048575 + b"X"
        self.assertTrue(self.both("--frames", "128", "--width", "1", data=data).endswith(b"X\n"))
        self.error("animation_error", "--frames", "129", "--width", "1", data=data)

    def test_invalid_arguments_and_limits(self):
        bad = (
            ("--effect", "unknown"), ("--fps", "0"), ("--fps", "1001"), ("--frames", "0"),
            ("--frames", "1000001"), ("--snapshot", "30"), ("--frames", "1", "--snapshot", "1"),
            ("--snapshot", "-1"), ("--seed", "18446744073709551616"), ("--hold-ms", "60001"),
            ("--continuous",), ("--alternate-screen",), ("--hold-ms", "0"), ("--hold-ms", "1"),
            ("--continuous", "--frames", "1"), ("--continuous", "--snapshot", "0"),
            ("--alternate-screen", "--snapshot", "1"), ("--hold-ms", "1", "--snapshot", "1"),
            ("--gradient", "#ffffff"), ("--gradient", "#ffffff,#zzzzzz"), ("--fade-background", "blue"),
            ("--gradient", ",".join(["#000000"] * 65)), ("--gradient-steps", "3"),
            ("--gradient-direction", "vertical"), ("--gradient-direction", "unknown"),
            ("--gradient-steps", "1"), ("--gradient-steps", "65537"), ("--fps", "5", "--fps", "5"),
            ("--no-colour", "--colour", "rgb"), ("--repl",), ("--formats",), ("--font", "foo"),
        )
        for flags in bad:
            with self.subTest(args=flags):
                self.error("invalid_arguments", *flags, "X")
        self.error("animation_error", "--width", "4096", "--frames", "1000000", "X")
        # Each effect must fit the key budget even at maximum sprite density.
        for effect in EFFECTS:
            maximum = self.both("--width", "4096", "--effect", effect, "--frames", "1000000",
                                "--snapshot", "999999", data=b"x" * 65536)
            self.assertEqual(maximum, (b"x" * 4096 + b"\n") * 16)
        self.error("animation_error", "--width", "4096", data=b"x" * 65537)
        self.error("animation_error", "e" + "\u0301" * 128)
        last = self.both("--fps", "1000", "--frames", "1000000", "--snapshot", "999999",
                         "--seed", "18446744073709551615", "--width", "4096", "X")
        self.assertEqual(last, b"X\n")


def resize(fd, rows, columns):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))


class PlaybackTerminal:
    def setUp(self):
        self.master, self.slave = pty.openpty()
        self.addCleanup(os.close, self.master)
        self.addCleanup(os.close, self.slave)
        os.set_blocking(self.master, False)
        resize(self.slave, 6, 9)
        self.original = termios.tcgetattr(self.slave)
        self.flags = fcntl.fcntl(self.slave, fcntl.F_GETFL)

    def terminal(self, name, *args, data=None, term="xterm-256color", action=None, after=1, stall=0,
                 command="animate"):
        env = dict(os.environ, TERM=term, NO_COLOR="", COLORTERM="truecolor")
        output = bytearray()
        started = time.monotonic()
        with subprocess.Popen(
            [name, command, "--json-errors", *args], env=env, stdout=self.slave,
            stdin=self.slave if data is None else subprocess.PIPE, stderr=subprocess.PIPE,
            preexec_fn=os.setpgrp if action == "suspend" else None,
        ) as proc:
            try:
                if data is not None:
                    proc.stdin.write(data)
                    proc.stdin.close()
                while time.monotonic() - started < 5:
                    if select.select([self.master], [], [], 0.01)[0]:
                        output.extend(os.read(self.master, 65536))
                        if stall and output.count(CLEAR) >= after:
                            # Pause transmission like Ctrl+S, including on
                            # systems with a large pseudo-terminal buffer.
                            termios.tcflow(self.slave, termios.TCOOFF)
                            try:
                                time.sleep(stall)
                                if action:
                                    proc.send_signal(action)
                                    action = None
                            finally:
                                termios.tcflow(self.slave, termios.TCOON)
                            self.unblocked = time.monotonic()
                            stall = 0
                        if action and output.count(CLEAR) >= after:
                            if action == "shrink":
                                resize(self.slave, 1, 2)
                            elif action == "suspend":
                                proc.send_signal(signal.SIGTSTP)
                                while time.monotonic() - started < 3:
                                    pid, status = os.waitpid(proc.pid, os.WUNTRACED | os.WNOHANG)
                                    if pid:
                                        self.assertTrue(os.WIFSTOPPED(status))
                                        break
                                    # Make room for cleanup bytes if a partial
                                    # frame filled the terminal's output queue.
                                    if select.select([self.master], [], [], 0.005)[0]:
                                        output.extend(os.read(self.master, 65536))
                                else:
                                    self.fail("player did not suspend")
                                os.write(self.slave, b"$ fg\n")
                                proc.send_signal(signal.SIGCONT)
                            else:
                                if action == signal.SIGHUP:
                                    # Let the one-millisecond frame finish before interrupting the hold.
                                    time.sleep(0.03)
                                proc.send_signal(action)
                            action = None
                    elif proc.poll() is not None:
                        break
                else:
                    self.fail(f"playback timed out after {len(output)} bytes")
                self.assertIsNone(action, "the expected frame never reached the terminal")
                self.assertEqual(termios.tcgetattr(self.slave), self.original)
                self.assertEqual(fcntl.fcntl(self.slave, fcntl.F_GETFL), self.flags)
                return proc.returncode, bytes(output), proc.stderr.read()
            finally:
                if proc.poll() is None:
                    proc.kill()


class TerminalAnimationTests(PlaybackTerminal, unittest.TestCase):
    def test_sampled_effects_replay_rgb_rows_on_an_exact_fit_terminal(self):
        args = ("Glyphbolt", "--width", "9", "--height", "3", "--text-anchor", "s",
                "--effect", ",".join(SAMPLED), "--frames", "7", "--fps", "500",
                "--seed", "7", "--colour", "rgb")
        pipe = invoke("./glyphbolt", *args)
        self.assertEqual((pipe.returncode, pipe.stderr), (0, b""))
        rows = pipe.stdout.splitlines()
        self.assertEqual(len(rows), 3 * 7 * len(SAMPLED))
        frames = [b"\r\n\r".join(CLEAR + row for row in rows[i:i+3])
                  for i in range(0, len(rows), 3)]
        status, out, err = self.terminal("./gbolt", *args, "--alternate-screen")
        self.assertEqual((status, err), (0, b""))
        self.assertEqual(out, ENTER + b"\x1b[H" + HIDE + b"\r" +
                         b"\r\x1b[2A".join(frames) + RESTORE + LEAVE)

    def test_configured_effects_reject_errors_before_entering_the_alternate_screen(self):
        args = ("ABCDEF", "--effect", "errorcorrect", "--alternate-screen", "--frames", "21",
                "--fps", "500", "--no-colour", "--fx-group")
        status, out, err = self.terminal("./gbolt", *args, "0")
        self.assertEqual((status, out, json.loads(err)["code"]), (2, b"", "invalid_arguments"))
        status, out, err = self.terminal("./gbolt", *args, "1")
        self.assertEqual((status, err), (0, b""))
        self.assertIn(b"??????", out)
        self.assertTrue(out.endswith(b"ABCDEF\x1b[?25h" + LEAVE))

    def test_one_screen_and_one_cursor_for_the_entire_sequence(self):
        status, out, err = self.terminal("./gbolt", "--effect", "slide,pour", "--height", "3", "--frames", "3",
                                         "--loops", "2", "--fps", "250", "--alternate-screen", data=b"AB")
        self.assertEqual((status, err), (0, b""))
        for control in (ENTER, HIDE, RESTORE, LEAVE):
            self.assertEqual(out.count(control), 1)
        self.assertEqual(out.count(CLEAR), 36)
        self.assertEqual(out.count(b"\x1b[2A"), 11)
        self.assertTrue(out.endswith(RESTORE + LEAVE))

    def test_inline_output_uses_stdout_size_and_preserves_other_rows(self):
        for name in NAMES:
            status, out, err = self.terminal(name, "--frames", "2", "--fps", "100", data=b"abcdefghij")
            self.assertEqual((status, err), (0, b""))
            self.assertTrue(out.startswith(HIDE))
            self.assertEqual(out.count(CLEAR), 4)
            self.assertEqual(out.count(b"\x1b[1A"), 1)
            self.assertIn(b"abcdefghi\r\n\r" + CLEAR + b"j", out)
            self.assertNotIn(b"\x1b[2J", out)
            self.assertNotIn(ENTER, out)
            self.assertTrue(out.endswith(RESTORE + b"\r\n"))
            status, out, err = self.terminal(name, "--frames", "1", "--no-colour", "--no-newline", "Ready")
            self.assertEqual((status, err), (0, b""))
            self.assertTrue(out.endswith(b"Ready\x1b[?25h"))
            self.assertNotRegex(out, rb"\x1b\[[0-9;]*m")

    def test_alternate_screen_timing_and_hold(self):
        started = time.monotonic()
        status, out, err = self.terminal("./gbolt", "Bolt", "--frames", "3", "--fps", "25",
                                         "--fg", "#0099ff", "--alternate-screen", "--hold-ms", "80")
        # Three 40 ms frames and the extra hold. Allow timer quantisation.
        self.assertGreaterEqual(time.monotonic() - started, 0.18)
        self.assertEqual((status, err), (0, b""))
        self.assertTrue(out.startswith(ENTER))
        self.assertIn(HIDE, out)
        self.assertEqual(out.count(CLEAR), 3)
        self.assertIn(b"\x1b[38;2;0;153;255mBolt\x1b[0m", out)
        self.assertTrue(out.endswith(RESTORE + LEAVE))

    def test_stalled_writer_resumes_without_skipping_or_rushing_frames(self):
        status, out, err = self.terminal("./gbolt", "Bolt", "--frames", "6", "--fps", "10",
                                         "--alternate-screen", stall=2.2)
        self.assertEqual((status, err), (0, b""))
        self.assertEqual(out.count(CLEAR), 6)
        self.assertTrue(out.endswith(b"Bolt" + RESTORE + LEAVE))
        self.assertGreaterEqual(time.monotonic() - self.unblocked, 0.4)

    def test_stall_during_last_frame_still_restores_cursor(self):
        status, out, err = self.terminal("./gbolt", "Bolt", "--frames", "1", "--fps", "5",
                                         stall=1.5)
        self.assertEqual((status, err), (0, b""))
        self.assertTrue(out.endswith(b"Bolt" + RESTORE + b"\r\n"))

    def test_signal_while_unblocking_writer(self):
        for sig, flags in ((signal.SIGINT, ("--frames", "1")), (signal.SIGTERM, ("--continuous",))):
            status, out, err = self.terminal("./glyphbolt", "Bolt", *flags, "--fps", "30",
                                             "--alternate-screen", action=sig, stall=0.15)
            self.assertIn(status, (-sig, 128 + sig))
            self.assertEqual(err, b"")
            self.assertTrue(out.endswith(RESTORE + LEAVE))

    def test_loop_boundaries_and_interrupt_restore(self):
        for name, sig, flags, ending in (
            ("./glyphbolt", signal.SIGINT, (), RESTORE + b"\r\n"),
            ("./gbolt", signal.SIGTERM, ("--alternate-screen",), RESTORE + LEAVE),
            ("./gbolt", signal.SIGINT, ("--effect", "random", "--include", "rain,pour", "--seed", "7"),
             RESTORE + b"\r\n"),
        ):
            status, out, err = self.terminal(name, "--continuous", "--fps", "500",
                                             "Bolt", *flags, action=sig, after=60)
            self.assertIn(status, (-sig, 128 + sig))
            self.assertEqual(err, b"")
            self.assertTrue(out.endswith(ending))
            self.assertEqual(out.count(HIDE), 1)
            self.assertEqual(out.count(RESTORE), 1)
            frames = out.split(b"\r" + CLEAR)[1:]
            self.assertEqual(frames[:29], frames[30:59])
            self.assertEqual(frames[29], b"Bolt")
            self.assertEqual(frames[30], b"")
            if "--effect" in flags:
                self.assertIn(b"|", out)

    def test_resume_starts_below_the_shell_prompt(self):
        status, out, err = self.terminal("./gbolt", "abc\n123", "--frames", "10", "--fps", "30",
                                         action="suspend", after=2)
        self.assertEqual((status, err), (0, b""))
        self.assertEqual(out.count(HIDE), 2)
        self.assertEqual(out.count(RESTORE), 2)
        self.assertIn(RESTORE + b"\r\n$ fg\r\n" + HIDE + b"\r" + CLEAR, out)
        self.assertTrue(out.endswith(RESTORE + b"\r\n"))

    def test_resume_restores_the_held_frame_on_the_alternate_screen(self):
        status, out, err = self.terminal("./gbolt", "Held", "--frames", "1", "--fps", "1000",
                                         "--alternate-screen", "--hold-ms", "250", action="suspend")
        self.assertEqual((status, err), (0, b""))
        self.assertIn(RESTORE + LEAVE + b"$ fg\r\n" + ENTER, out)
        self.assertEqual(out.count(b"Held"), 2)
        self.assertTrue(out.endswith(RESTORE + LEAVE))

    def test_interrupt_hold_and_shrink(self):
        status, out, err = self.terminal("./glyphbolt", "Done", "--frames", "1", "--fps", "1000",
                                         "--hold-ms", "60000", "--alternate-screen", action=signal.SIGHUP)
        self.assertIn(status, (-signal.SIGHUP, 128 + signal.SIGHUP))
        self.assertIn(b"Done", out)
        self.assertTrue(out.endswith(RESTORE + LEAVE))
        self.assertEqual(err, b"")
        status, out, err = self.terminal("./gbolt", "resize", "--continuous", "--alternate-screen",
                                         action="shrink")
        self.assertEqual(status, 2)
        self.assertTrue(out.endswith(RESTORE + LEAVE))
        self.assertEqual(json.loads(err)["code"], "layout_error")

    def test_no_playback_modes_for_snapshots_dumb_terminals_or_errors(self):
        for name in NAMES:
            status, out, err = self.terminal(name, "Done", "--snapshot", "29")
            self.assertEqual((status, out, err), (0, b"Done\r\n", b""))
            status, out, err = self.terminal(name, "AB", "--frames", "2", term="dumb")
            self.assertEqual((status, out, err), (0, b"\r\nAB\r\n", b""))
            for args, code in (((), "invalid_arguments"), (("X", "--width", "10"), "layout_error"),
                               (("X", "--height", "7"), "layout_error")):
                status, out, err = self.terminal(name, *args)
                self.assertEqual((status, out), (2, b""))
                self.assertEqual(json.loads(err)["code"], code)
