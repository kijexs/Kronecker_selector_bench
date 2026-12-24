import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.analyze import compare, describe, normality
from scripts.run_cases import discover


class TestDiscovery(unittest.TestCase):
    def test_numeric_order_and_missing_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            graphs = path / "graphs.txt"
            graphs.write_text("sample\n")
            with self.assertRaises(FileNotFoundError):
                discover(path, graphs)
            for name in ("rsa_sample.csv", "types_sample.txt", "graph_sample_10.csv",
                         "graph_sample_2.csv"):
                (path / name).touch()
            self.assertEqual([x["iteration"] for x in discover(path, graphs)], [2, 10])


class TestStatistics(unittest.TestCase):
    def test_sample_standard_deviation(self):
        result = describe(np.array([1.0, 2.0, 3.0]))
        self.assertEqual(result["mean"], 2.0)
        self.assertEqual(result["std"], 1.0)
        self.assertAlmostEqual(result["ci95_half"], 2.4841377, places=6)
        self.assertEqual(normality(np.ones(40))[2], "constant")

    def test_comparison_and_nnz_mismatch(self):
        def row(variant, time, memory):
            return dict(graph="sample", iteration=1, jit="on", variant=variant,
                        nnz=2, nnz_a=2, nnz_b=3, time_total_s_mean=time,
                        peak_rss_kib_mean=memory, peak_extra_kib_mean=memory)
        data = pd.DataFrame([row("baseline", 4, 100), row("optimized", 2, 25)])
        values = compare(data, []).iloc[0]
        self.assertEqual(values.speedup, 2)
        self.assertEqual(values.peak_rss_reduction_pct, 75)
        self.assertEqual(values.candidate_pairs, 6)
        self.assertTrue(compare(data, [dict(graph="sample", iteration=1, reason="nnz mismatch")]).empty)


if __name__ == "__main__":
    unittest.main()
