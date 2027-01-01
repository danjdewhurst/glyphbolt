import unittest

from compare import regressions, summarize


class PerformanceTests(unittest.TestCase):
    def test_summary(self):
        result = summarize([(n, 100) for n in range(1, 21)], 2048)
        self.assertEqual(result, dict(median_ms=10.5, p95_ms=19, rss_kib=100, binary_kib=2))

    def test_gate(self):
        base = dict(median_ms=1, rss_kib=1024, binary_kib=100)
        normal = dict(base=base, candidate=base)
        slow = dict(base=base, candidate=dict(median_ms=1.3, rss_kib=1600, binary_kib=133))
        self.assertEqual(regressions([slow, normal, normal]), [])
        self.assertEqual(regressions([slow, normal, slow]), list(base))

    def test_small_changes_and_boundary_pass(self):
        base = dict(median_ms=0.1, rss_kib=4096, binary_kib=100)
        candidate = dict(median_ms=0.2, rss_kib=5120, binary_kib=131)
        self.assertEqual(regressions([dict(base=base, candidate=candidate)] * 3), [])
