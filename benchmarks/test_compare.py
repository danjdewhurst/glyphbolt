import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from compare import benchmark, comparable_builds, linux_rss, regressions, summarize


class PerformanceTests(unittest.TestCase):
    def test_keycaps_compares_only_identical_fonts_with_each_builds_own_expected_art(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = {}
            for name in ("base", "candidate"):
                root = Path(folder) / name
                (root / "benchmarks").mkdir(parents=True)
                (root / "benchmarks/keycaps.txt").write_text(name)
                (root / "sample.tlf").write_text("same input")
                paths[name] = root / "glyphbolt"
                paths[name].touch()
            builds = comparable_builds(paths, "keycaps.txt", "sample.tlf")
            self.assertEqual(builds, paths)
            with patch("compare.measure", return_value=(1, 1024)) as measure:
                benchmark(builds, "keycaps-v1", "keycaps.txt")
                self.assertEqual({call.args[0]: call.args[1] for call in measure.call_args_list},
                                 {path: name.encode() for name, path in paths.items()})
            (paths["candidate"].parent / "sample.tlf").write_text("changed input")
            self.assertEqual(comparable_builds(paths, "keycaps.txt", "sample.tlf"),
                             {"candidate": paths["candidate"]})

    def test_matching_compares_both_the_font_and_the_image(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = {}
            for name in ("base", "candidate"):
                root = Path(folder) / name
                (root / "benchmarks").mkdir(parents=True)
                (root / "benchmarks/truetype.txt").touch()
                (root / "image").write_bytes(b"png")
                (root / "font").write_bytes(b"ttf")
                paths[name] = root / "glyphbolt"
            args = (paths, "truetype.txt", "image", "font")
            self.assertEqual(comparable_builds(*args), paths)
            (paths["base"].parent / "font").write_bytes(b"different")
            self.assertEqual(comparable_builds(*args), {"candidate": paths["candidate"]})

    def test_summary(self):
        result = summarize([(n, 100) for n in range(1, 21)], 2048)
        self.assertEqual(result, dict(median_ms=10.5, p95_ms=19, rss_kib=100, binary_kib=2))

    def test_gate(self):
        base = dict(median_ms=1, rss_kib=1024, binary_kib=100)
        normal = dict(base=base, candidate=base)
        slow = dict(base=base, candidate=dict(median_ms=1.3, rss_kib=1600, binary_kib=133))
        self.assertEqual(regressions([slow, normal, normal]), [])
        self.assertEqual(regressions([slow, normal, slow]), ["median_ms", "rss_kib"])

    def test_small_changes_and_boundary_pass(self):
        base = dict(median_ms=0.1, rss_kib=4096, binary_kib=100)
        candidate = dict(median_ms=0.2, rss_kib=5120, binary_kib=131)
        self.assertEqual(regressions([dict(base=base, candidate=candidate)] * 3), [])

    def test_size_is_informational(self):
        base = dict(median_ms=1, rss_kib=1000, binary_kib=100)
        pair = dict(base=base, candidate=dict(base, binary_kib=200))
        self.assertEqual(regressions([pair] * 3), [])

    @unittest.skipUnless(sys.platform == "linux", "Linux RSS control")
    def test_linux_rss_tracks_child_memory(self):
        small = linux_rss(["/usr/bin/true"], b"")
        large = linux_rss(["/usr/bin/dd", "if=/dev/zero", "of=/dev/null",
                           "bs=8M", "count=1", "status=none"], b"")
        self.assertLess(small, 4096)
        self.assertGreater(large - small, 4096)
