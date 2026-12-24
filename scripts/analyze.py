#!/usr/bin/env python3
"""Summarize complete runs; preserve all raw samples, including outliers."""
import argparse
import csv
from pathlib import Path
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

KEY = ["graph", "iteration", "jit", "variant"]
METRICS = ["time_total_s", "time_kron_s", "time_select_s", "peak_rss_kib", "peak_extra_kib"]
COLORS = {"baseline": "#3565a4", "optimized": "#d46a22"}


def describe(values):
    n = len(values)
    mean = float(np.mean(values))
    sd = float(np.std(values, ddof=1)) if n > 1 else np.nan
    ci = float(stats.t.ppf(0.975, df=n - 1) * sd / np.sqrt(n)) if n > 1 else np.nan
    return {"mean": mean, "std": sd, "cv_pct": 100 * sd / mean if mean else np.nan,
            "ci95_half": ci, "min": float(np.min(values)), "max": float(np.max(values))}


def normality(values):
    if np.ptp(values) == 0:
        return np.nan, np.nan, "constant"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        shapiro = float(stats.shapiro(values).pvalue) if 3 <= len(values) <= 5000 else np.nan
        normal = float(stats.normaltest(values).pvalue) if len(values) >= 20 else np.nan
    available = [p for p in (shapiro, normal) if np.isfinite(p)]
    decision = ("not_rejected" if any(p > 0.05 for p in available) else "review") if available else "not_tested"
    return shapiro, normal, decision


def load(root):
    params = dict(line.split("=", 1) for line in (root / "experiment.txt").read_text().splitlines())
    expected_runs = int(params["runs"])
    jit_modes = params["jit_modes"].split()
    cases = pd.read_csv(root / "cases.csv")
    status_path = root / "status.csv"
    status = pd.read_csv(status_path) if status_path.exists() else pd.DataFrame(columns=KEY + ["status", "raw_file"])
    if status.duplicated(KEY).any():
        raise ValueError("Duplicate case statuses")
    status_index = status.set_index(KEY)
    frames, issues = [], []
    for case in cases.itertuples():
        for jit in jit_modes:
            for variant in ("baseline", "optimized"):
                key = (case.graph, case.iteration, jit, variant)
                attrs = dict(zip(KEY, key))
                if key not in status_index.index:
                    issues.append(dict(attrs, reason="not_run"))
                    continue
                entry = status_index.loc[key]
                if entry.status != "ok":
                    issues.append(dict(attrs, reason=entry.status))
                    continue
                try:
                    frame = pd.read_csv(root / entry.raw_file)
                    if len(frame) != expected_runs or frame.run.tolist() != list(range(expected_runs)):
                        raise ValueError("incorrect sample count")
                    columns = METRICS + ["nnz", "nnz_a", "nnz_b", "clock_resolution_s"]
                    values = frame[columns].to_numpy(dtype=float)
                    if not np.isfinite(values).all() or (values < 0).any():
                        raise ValueError("invalid measurement")
                    if any(frame[c].nunique() != 1 for c in ("nnz", "nnz_a", "nnz_b")):
                        raise ValueError("inconsistent nnz within a case")
                    frames.append(frame.assign(**attrs))
                except (OSError, ValueError, KeyError) as e:
                    issues.append(dict(attrs, reason=str(e)))
    data = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=KEY + METRICS + ["nnz"])
    # A matching nnz is a cheap sanity check, not a proof of matrix equality.
    for (graph, iteration), group in data.groupby(["graph", "iteration"]):
        if any(group[c].nunique() != 1 for c in ("nnz", "nnz_a", "nnz_b")):
            issues.append(dict(graph=graph, iteration=iteration, jit="all", variant="all", reason="nnz mismatch"))
    return data, issues


def summarize(data):
    rows = []
    for keys, group in data.groupby(KEY, sort=True):
        row = dict(zip(KEY, keys), n=len(group), nnz=int(group.nnz.iloc[0]),
                   nnz_a=int(group.nnz_a.iloc[0]), nnz_b=int(group.nnz_b.iloc[0]),
                   clock_resolution_s=group.clock_resolution_s.max())
        for metric in METRICS:
            row.update({f"{metric}_{name}": value for name, value in describe(group[metric]).items()})
        row["shapiro_p"], row["normaltest_p"], row["normality"] = normality(group.time_total_s.to_numpy())
        row["review_variability"] = bool(row["time_total_s_cv_pct"] > 10)
        rows.append(row)
    return pd.DataFrame(rows)


def compare(summary, issues):
    bad = {(i["graph"], i["iteration"]) for i in issues if i["reason"] == "nnz mismatch"}
    rows = []
    for (graph, iteration, jit), group in summary.groupby(KEY[:3]):
        if (graph, iteration) in bad or set(group.variant) != {"baseline", "optimized"}:
            continue
        baseline, optimized = (group.set_index("variant").loc[v] for v in ("baseline", "optimized"))
        btime, otime = (v.time_total_s_mean for v in (baseline, optimized))
        bmem, omem = (v.peak_rss_kib_mean for v in (baseline, optimized))
        bextra, oextra = (v.peak_extra_kib_mean for v in (baseline, optimized))
        candidates = int(baseline.nnz_a) * int(baseline.nnz_b)
        rows.append(dict(graph=graph, iteration=iteration, jit=jit, nnz=baseline.nnz,
                         nnz_a=baseline.nnz_a, nnz_b=baseline.nnz_b,
                         candidate_pairs=candidates,
                         retained_fraction=baseline.nnz / candidates if candidates else np.nan,
                         baseline_time_s=btime, optimized_time_s=otime,
                         speedup=btime / otime if otime else np.nan,
                         baseline_peak_rss_kib=bmem, optimized_peak_rss_kib=omem,
                         peak_rss_reduction_pct=100 * (bmem - omem) / bmem if bmem else np.nan,
                         baseline_peak_extra_kib=bextra, optimized_peak_extra_kib=oextra,
                         peak_extra_reduction_pct=100 * (bextra - oextra) / bextra if bextra else np.nan))
    return pd.DataFrame(rows, columns=["graph", "iteration", "jit", "nnz",
                                      "nnz_a", "nnz_b", "candidate_pairs", "retained_fraction",
                                      "baseline_time_s", "optimized_time_s", "speedup",
                                      "baseline_peak_rss_kib", "optimized_peak_rss_kib",
                                      "peak_rss_reduction_pct", "baseline_peak_extra_kib",
                                      "optimized_peak_extra_kib", "peak_extra_reduction_pct"])


def plot(data, summary, comparisons, root):
    dest = root / "plots"
    dest.mkdir(exist_ok=True)
    histogram_dir = dest / "histograms"
    histogram_dir.mkdir(exist_ok=True)
    for (graph, iteration), group in data.groupby(["graph", "iteration"]):
        fig, axes = plt.subplots(2, 2, figsize=(9, 6), squeeze=False)
        for row, jit in enumerate(("on", "off")):
            for col, variant in enumerate(("baseline", "optimized")):
                ax = axes[row, col]
                values = group[(group.jit == jit) & (group.variant == variant)].time_total_s
                if len(values):
                    ax.hist(values * 1000, bins="auto", color=COLORS[variant], edgecolor="white")
                    ax.axvline(values.mean() * 1000, color="black", linestyle="--")
                else:
                    ax.text(0.5, 0.5, "No complete run", ha="center", transform=ax.transAxes)
                ax.set(title=f"{variant}, JIT {jit}", xlabel="Time (ms)", ylabel="Count")
        fig.suptitle(f"{graph}, matrix iteration {iteration}")
        fig.tight_layout()
        fig.savefig(histogram_dir / f"{graph}_{iteration}.png", dpi=140)
        plt.close(fig)

    for (graph, jit), group in summary.groupby(["graph", "jit"]):
        fig, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
        for variant, samples in group.groupby("variant"):
            samples = samples.sort_values("iteration")
            axes[0].errorbar(samples.iteration, samples.time_total_s_mean * 1000,
                             yerr=samples.time_total_s_ci95_half.fillna(0) * 1000,
                             color=COLORS[variant], label=variant, marker="o", capsize=3)
            axes[1].plot(samples.iteration, samples.peak_rss_kib_mean / 1024,
                         color=COLORS[variant], label=variant, marker="o")
        axes[0].set_ylabel("Mean total time (ms)")
        axes[1].set_ylabel("Mean peak RSS (MiB)")
        axes[1].set_xlabel("Matrix iteration")
        for ax in axes:
            ax.legend()
            ax.grid(alpha=0.25)
        fig.suptitle(f"{graph}, JIT {jit} (time: 95% t-interval)")
        fig.tight_layout()
        fig.savefig(dest / f"{graph}_jit_{jit}.png", dpi=160)
        plt.close(fig)
    if not comparisons.empty:
        for jit, group in comparisons.groupby("jit"):
            fig, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
            for graph, samples in group.groupby("graph"):
                samples = samples.sort_values("iteration")
                axes[0].plot(samples.iteration, samples.speedup, label=graph, marker="o")
                axes[1].plot(samples.iteration, samples.peak_rss_reduction_pct, label=graph, marker="o")
            axes[0].axhline(1, color="gray", linestyle="--")
            axes[1].axhline(0, color="gray", linestyle="--")
            axes[0].set_ylabel("Speedup (baseline / optimized)")
            axes[1].set_ylabel("Peak RSS reduction (%)")
            axes[1].set_xlabel("Matrix iteration")
            axes[0].legend(ncol=2)
            fig.suptitle(f"Optimization comparison, JIT {jit}")
            fig.tight_layout()
            fig.savefig(dest / f"comparison_jit_{jit}.png", dpi=160)
            plt.close(fig)
            fig, axes = plt.subplots(1, 2, figsize=(11, 4))
            for graph, samples in group.groupby("graph"):
                positive = samples[samples.candidate_pairs > 0]
                axes[0].scatter(positive.candidate_pairs, positive.speedup, label=graph)
                axes[1].scatter(samples.retained_fraction * 100, samples.peak_rss_reduction_pct, label=graph)
            axes[0].set_xscale("log")
            axes[0].axhline(1, color="gray", linestyle="--")
            axes[0].set(xlabel="Candidate pairs (nnz(A) × nnz(B))", ylabel="Speedup")
            axes[1].axhline(0, color="gray", linestyle="--")
            axes[1].set(xlabel="Retained elements (%)", ylabel="Peak RSS reduction (%)")
            axes[0].legend()
            fig.suptitle(f"Input size and filtering selectivity, JIT {jit}")
            fig.tight_layout()
            fig.savefig(dest / f"scatter_jit_{jit}.png", dpi=160)
            plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    root = args.run_dir
    data, issues = load(root)
    data.to_csv(root / "measurements.csv", index=False)
    with (root / "issues.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=KEY + ["reason"])
        writer.writeheader()
        writer.writerows(issues)
    if data.empty:
        print("No complete measurements; see issues.csv and logs", file=sys.stderr)
        return 1
    summary = summarize(data)
    comparisons = compare(summary, issues)
    summary.to_csv(root / "summary.csv", index=False)
    comparisons.to_csv(root / "comparison.csv", index=False)
    plot(data, summary, comparisons, root)
    flagged = summary[(summary.normality == "review") | summary.review_variability]
    print(f"Analyzed {len(data)} samples; {len(flagged)} series require review; {len(issues)} failed/missing/inconsistent cases.")
    return int(bool(issues))


if __name__ == "__main__":
    sys.exit(main())
