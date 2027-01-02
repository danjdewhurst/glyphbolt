"""Run the public skill's recipes against the release CLI."""

from pathlib import Path
import re
import shlex
import subprocess
import unittest


class SkillTests(unittest.TestCase):
    def test_recipes(self):
        skill = Path("skills/glyphbolt/SKILL.md").read_text()
        recipes = re.findall(r"^```sh\n(.*?)^```$", skill, re.M | re.S)
        self.assertEqual(len(recipes), 10)
        banner, image, braille, colour, sheet, flight, flowchart, sequence, entity, snapshot = map(self.render, recipes)
        self.assertEqual(banner, Path("benchmarks/banner.txt").read_bytes())
        self.assertEqual(image, Path("benchmarks/image.txt").read_bytes())
        self.assertRegex(braille.decode(), r"[\u2801-\u28ff]")
        self.assertNotIn(b"\x1b", braille)
        self.assertLessEqual(max(map(len, braille.decode().splitlines())), 40)
        self.assertIn(b"\x1b[38;2;", colour)
        self.assertRegex(colour.decode(), "[▀▄]")
        self.assertEqual(sheet, Path("benchmarks/sheet.txt").read_bytes())
        self.assertEqual(flight, b"".join(Path("benchmarks/flight.txt").read_bytes().splitlines(keepends=True)[-7:]))
        self.assertEqual(flowchart, Path("benchmarks/flowchart.txt").read_bytes())
        self.assertEqual(sequence, Path("benchmarks/sequence.txt").read_bytes())
        self.assertEqual(entity, Path("benchmarks/entity.txt").read_bytes())
        self.assertEqual(snapshot, b"Glyph\n")

    def render(self, recipe):
        name, *args = shlex.split(recipe)
        self.assertEqual(name, "glyphbolt")
        result = subprocess.run(
            [Path("glyphbolt").resolve(), *args], cwd="examples",
            input=b"", capture_output=True, timeout=4,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        return result.stdout
