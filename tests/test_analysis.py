import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.analyze import compare, describe, normality
from scripts.run_cases import discover
from scripts.legacy_plots import legacy_frames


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


    def test_legacy_frames_separate_jit_and_use_only_paired_cases(self):
        rows = []
        for jit, time in (("on", 2.0), ("off", 20.0)):
            for variant in ("baseline", "optimized"):
                baseline = variant == "baseline"
                rows.append(dict(graph="avrora", iteration=1, jit=jit,
                                 variant=variant, nnz=5,
                                 time_kron_s_mean=time,
                                 time_select_s_mean=time / 2 if baseline else 0,
                                 time_total_s_mean=time * 1.5 if baseline else time,
                                 peak_rss_kib_mean=100 if baseline else 50))
        rows.append(dict(rows[0], iteration=2))
        summary = pd.DataFrame(rows)
        pairs = pd.DataFrame([dict(graph="avrora", iteration=1, jit=jit)
                              for jit in ("on", "off")])
        frames = dict(legacy_frames(summary, pairs))
        self.assertEqual(len(frames["on"]), 2)
        self.assertEqual(len(frames["off"]), 2)
        for jit, time in (("on", 2.0), ("off", 20.0)):
            df = frames[jit].set_index("version")
            self.assertEqual(df.loc["normal", "time_total"], time * 1.5)
            self.assertEqual(df.loc["optimized", "time_opt"], time)
            self.assertEqual(df.loc["normal", "hwm"], 100)
            self.assertTrue(np.isnan(df.loc["optimized", "time_sel"]))


if __name__ == "__main__":
    unittest.main()
