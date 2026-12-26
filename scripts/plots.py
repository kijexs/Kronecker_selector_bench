import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

DEFAULT_GRAPHS = ["avrora", "eclipse", "luindex", "lusearch", "sunflow"]
COLORS = {
    "avrora": "#e41a1c",
    "eclipse": "#377eb8",
    "luindex": "#984ea3",
    "lusearch": "#ff7f00",
    "sunflow": "#a65628",
}
METRIC_COLORS = {"normal": "#2171b5", "optimized": "#e6550d"}

GRAPHS = DEFAULT_GRAPHS.copy()
MODE = ""

def filter_graphs(df):
    return df[df["graph"].isin(GRAPHS)].copy()


def plot_by_graph(df, output_path):
    df = filter_graphs(df)
    n_graphs = len(GRAPHS)
    fig, axes = plt.subplots(n_graphs, 2, figsize=(16, 4 * n_graphs), sharex=False)
    if n_graphs == 1:
        axes = axes.reshape(1, -1)

    for ax_row, graph in zip(axes, GRAPHS):
        graph_df = df[df["graph"] == graph].copy()
        iterations = sorted(graph_df["iteration"].unique())

        norm_df = graph_df[graph_df["version"] == "normal"].sort_values("iteration")
        opt_df = graph_df[graph_df["version"] == "optimized"].sort_values("iteration")

        time_norm = (norm_df["time_kron"] + norm_df["time_sel"]).values
        time_opt = opt_df["time_opt"].values

        hwm_norm = norm_df["hwm"].values
        hwm_opt = opt_df["hwm"].values

        x = np.arange(len(iterations))
        width = 0.35

        ax_time, ax_mem = ax_row
        ax_time.bar(
            x - width / 2,
            time_norm,
            width,
            label="Обычная (kron+sel)",
            color=METRIC_COLORS["normal"],
            alpha=0.8,
        )
        ax_time.bar(
            x + width / 2,
            time_opt,
            width,
            label="Оптимизированная",
            color=METRIC_COLORS["optimized"],
            alpha=0.8,
        )
        ax_time.set_title(f"{graph} - Время выполнения (с)")
        ax_time.set_xlabel("Итерация")
        ax_time.set_ylabel("Время (с)")
        ax_time.set_xticks(x)
        ax_time.set_xticklabels(iterations)
        ax_time.legend(fontsize=8)
        ax_time.tick_params(axis="x", rotation=45)
        ax_time.grid(axis="y", alpha=0.3)

        ax_mem.bar(
            x - width / 2,
            hwm_norm / 1e6,
            width,
            label="Обычная",
            color=METRIC_COLORS["normal"],
            alpha=0.8,
        )
        ax_mem.bar(
            x + width / 2,
            hwm_opt / 1e6,
            width,
            label="Оптимизированная",
            color=METRIC_COLORS["optimized"],
            alpha=0.8,
        )
        ax_mem.set_title(f"{graph} - Пиковая память (HWM)")
        ax_mem.set_xlabel("Итерация")
        ax_mem.set_ylabel("Память (ГБ)")
        ax_mem.set_xticks(x)
        ax_mem.set_xticklabels(iterations)
        ax_mem.legend(fontsize=8)
        ax_mem.tick_params(axis="x", rotation=45)
        ax_mem.grid(axis="y", alpha=0.3)

    fig.suptitle(MODE)
    plt.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved: {output_path}")


def plot_scatter(df, output_path):
    df = filter_graphs(df)
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))

    norm_df = df[df["version"] == "normal"].copy()
    opt_df = df[df["version"] == "optimized"].copy()

    ax_time, ax_mem = axes

    for graph in GRAPHS:
        g_norm = norm_df[norm_df["graph"] == graph]
        g_opt = opt_df[opt_df["graph"] == graph]
        color = COLORS[graph]
        ax_time.scatter(
            g_norm["nnz"],
            g_norm["time_total"],
            c=color,
            marker="o",
            s=60,
            alpha=0.7,
            label=f"{graph} (обычн)",
        )
        ax_time.scatter(
            g_opt["nnz"],
            g_opt["time_total"],
            c=color,
            marker="^",
            s=60,
            alpha=0.7,
            label=f"{graph} (опт)",
        )

    ax_time.set_xlabel("NNZ (ненулевые элементы результата)")
    ax_time.set_ylabel("Время (с)")
    ax_time.set_title("Время vs NNZ")
    ax_time.legend(fontsize=7, ncol=2, loc="upper left")
    ax_time.grid(alpha=0.3)
    ax_time.set_xscale("log")
    ax_time.set_yscale("log")

    for graph in GRAPHS:
        g_norm = norm_df[norm_df["graph"] == graph]
        g_opt = opt_df[opt_df["graph"] == graph]
        color = COLORS[graph]
        ax_mem.scatter(
            g_norm["nnz"],
            g_norm["hwm"] / 1e6,
            c=color,
            marker="o",
            s=60,
            alpha=0.7,
            label=f"{graph} (обычн)",
        )
        ax_mem.scatter(
            g_opt["nnz"],
            g_opt["hwm"] / 1e6,
            c=color,
            marker="^",
            s=60,
            alpha=0.7,
            label=f"{graph} (опт)",
        )

    ax_mem.set_xlabel("NNZ (ненулевые элементы результата)")
    ax_mem.set_ylabel("HWM (ГБ)")
    ax_mem.set_title("Память vs NNZ")
    ax_mem.legend(fontsize=7, ncol=2, loc="upper left")
    ax_mem.grid(alpha=0.3)
    ax_mem.set_xscale("log")

    fig.suptitle(MODE)
    plt.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved: {output_path}")


def plot_ratios(df, output_path):
    df = filter_graphs(df)
    norm_df = df[df["version"] == "normal"].copy()
    opt_df = df[df["version"] == "optimized"].copy()

    merged = pd.merge(
        norm_df[["graph", "iteration", "nnz", "time_total", "hwm"]],
        opt_df[["graph", "iteration", "time_total", "hwm"]],
        on=["graph", "iteration"],
        suffixes=("_norm", "_opt"),
    )
    merged["time_speedup"] = merged["time_total_norm"] / merged["time_total_opt"]
    merged["mem_reduction"] = merged["hwm_norm"] / merged["hwm_opt"]

    n_graphs = len(GRAPHS)
    fig, axes = plt.subplots(1, 2, figsize=(16, 6))

    ax_speedup, ax_mem = axes

    positions = np.arange(n_graphs)

    for i, graph in enumerate(GRAPHS):
        g = merged[merged["graph"] == graph]
        ax_speedup.boxplot(
            [g["time_speedup"].values],
            positions=[i],
            widths=0.6,
            patch_artist=True,
            boxprops=dict(facecolor=COLORS[graph], alpha=0.7),
            medianprops=dict(color="black"),
        )

    ax_speedup.axhline(
        y=1, color="red", linestyle="--", linewidth=1.5, label="ускорение=1 (базовая)"
    )
    ax_speedup.set_xticks(positions)
    ax_speedup.set_xticklabels(GRAPHS, rotation=15)
    ax_speedup.set_ylabel("Ускорение (Обычная / Оптимизированная)")
    ax_speedup.set_title("Ускорение по графам\n(>1 означает, что оптимизированная быстрее)")
    ax_speedup.grid(axis="y", alpha=0.3)
    ax_speedup.legend()

    for i, graph in enumerate(GRAPHS):
        g = merged[merged["graph"] == graph]
        ax_mem.boxplot(
            [g["mem_reduction"].values],
            positions=[i],
            widths=0.6,
            patch_artist=True,
            boxprops=dict(facecolor=COLORS[graph], alpha=0.7),
            medianprops=dict(color="black"),
        )

    ax_mem.axhline(
        y=1, color="red", linestyle="--", linewidth=1.5, label="отношение=1 (базовая)"
    )
    ax_mem.set_xticks(positions)
    ax_mem.set_xticklabels(GRAPHS, rotation=15)
    ax_mem.set_ylabel("Отношение памяти (Обычная / Оптимизированная)")
    ax_mem.set_title("Сокращение памяти по графам\n(>1 означает, что оптимизированная использует меньше)")
    ax_mem.grid(axis="y", alpha=0.3)
    ax_mem.legend()

    fig.suptitle(MODE)
    plt.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved: {output_path}")


def plot_breakdown(df, output_path):
    df = filter_graphs(df)
    norm_df = df[df["version"] == "normal"].copy()
    grouped = (
        norm_df.groupby("graph")
        .agg(
            kron_mean=("time_kron", "mean"),
            sel_mean=("time_sel", "mean"),
        )
        .reset_index()
    )

    n_graphs = len(GRAPHS)
    fig, axes = plt.subplots(1, 2, figsize=(16, 6))

    ax_pie, ax_bar = axes

    total_kron = grouped["kron_mean"].sum()
    total_sel = grouped["sel_mean"].sum()
    ax_pie.pie(
        [total_kron, total_sel],
        labels=["Время Кронекера", "Время Select"],
        colors=[METRIC_COLORS["normal"], METRIC_COLORS["optimized"]],
        autopct="%1.1f%%",
        startangle=90,
        explode=(0.05, 0),
    )
    ax_pie.set_title("Средняя разбивка времени\n(Только обычная версия)")

    x = np.arange(n_graphs)
    width = 0.35
    ax_bar.bar(
        x - width / 2,
        grouped["kron_mean"],
        width,
        label="Кронекер",
        color=METRIC_COLORS["normal"],
        alpha=0.8,
    )
    ax_bar.bar(
        x + width / 2,
        grouped["sel_mean"],
        width,
        label="Select (GxB_NONZERO)",
        color=METRIC_COLORS["optimized"],
        alpha=0.8,
    )
    ax_bar.set_xticks(x)
    ax_bar.set_xticklabels(GRAPHS, rotation=15)
    ax_bar.set_ylabel("Время (с)")
    ax_bar.set_title("Разбивка времени по графам (среднее)")
    ax_bar.legend()
    ax_bar.grid(axis="y", alpha=0.3)

    fig.suptitle(MODE)
    plt.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved: {output_path}")


def plot_summary(df, output_path):
    df = filter_graphs(df)
    norm_df = df[df["version"] == "normal"].copy()
    opt_df = df[df["version"] == "optimized"].copy()

    summary = pd.merge(
        norm_df.groupby("graph")
        .agg(
            nnz_mean=("nnz", "mean"),
            time_mean=("time_total", "mean"),
            time_std=("time_total", "std"),
            hwm_mean=("hwm", "mean"),
        )
        .reset_index(),
        opt_df.groupby("graph")
        .agg(
            time_opt_mean=("time_total", "mean"),
            time_opt_std=("time_total", "std"),
            hwm_opt_mean=("hwm", "mean"),
        )
        .reset_index(),
        on="graph",
    )
    summary["speedup"] = summary["time_mean"] / summary["time_opt_mean"]
    summary["mem_reduction"] = summary["hwm_mean"] / summary["hwm_opt_mean"]

    fig, axes = plt.subplots(2, 2, figsize=(14, 12))

    ax_time, ax_mem, ax_speedup, ax_table = axes.flatten()

    x = np.arange(len(GRAPHS))
    width = 0.35

    ax_time.bar(
        x - width / 2,
        summary["time_mean"],
        width,
        yerr=summary["time_std"],
        label="Обычная",
        color=METRIC_COLORS["normal"],
        alpha=0.8,
        capsize=3,
    )
    ax_time.bar(
        x + width / 2,
        summary["time_opt_mean"],
        width,
        yerr=summary["time_opt_std"],
        label="Оптимизированная",
        color=METRIC_COLORS["optimized"],
        alpha=0.8,
        capsize=3,
    )
    ax_time.set_xticks(x)
    ax_time.set_xticklabels(GRAPHS, rotation=15)
    ax_time.set_ylabel("Время (с)")
    ax_time.set_title("Среднее время выполнения по графам")
    ax_time.legend()
    ax_time.grid(axis="y", alpha=0.3)

    ax_mem.bar(
        x - width / 2,
        summary["hwm_mean"] / 1e6,
        width,
        label="Обычная",
        color=METRIC_COLORS["normal"],
        alpha=0.8,
    )
    ax_mem.bar(
        x + width / 2,
        summary["hwm_opt_mean"] / 1e6,
        width,
        label="Оптимизированная",
        color=METRIC_COLORS["optimized"],
        alpha=0.8,
    )
    ax_mem.set_xticks(x)
    ax_mem.set_xticklabels(GRAPHS, rotation=15)
    ax_mem.set_ylabel("HWM (ГБ)")
    ax_mem.set_title("Средняя пиковая память по графам")
    ax_mem.legend()
    ax_mem.grid(axis="y", alpha=0.3)

    colors_speedup = [COLORS[g] for g in summary["graph"]]
    bars = ax_speedup.bar(x, summary["speedup"], color=colors_speedup, alpha=0.8)
    ax_speedup.axhline(y=1, color="red", linestyle="--", linewidth=1.5)
    ax_speedup.set_xticks(x)
    ax_speedup.set_xticklabels(GRAPHS, rotation=15)
    ax_speedup.set_ylabel("Ускорение (Обычная / Оптимизированная)")
    ax_speedup.set_title("Ускорение по графам")
    ax_speedup.grid(axis="y", alpha=0.3)
    for bar, val in zip(bars, summary["speedup"]):
        ax_speedup.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.02,
            f"{val:.2f}x",
            ha="center",
            va="bottom",
            fontsize=8,
        )

    ax_table.axis("off")
    table_data = summary[["graph", "nnz_mean", "speedup", "mem_reduction"]].copy()
    table_data["nnz_mean"] = table_data["nnz_mean"].astype(int)
    table_data["speedup"] = table_data["speedup"].apply(lambda v: f"{v:.3f}x")
    table_data["mem_reduction"] = table_data["mem_reduction"].apply(
        lambda v: f"{v:.2f}x"
    )
    table = ax_table.table(
        cellText=table_data.values,
        colLabels=["Граф", "Среднее NNZ", "Ускорение", "Сокращение памяти"],
        loc="center",
        cellLoc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1.2, 1.8)
    ax_table.set_title("Сводная статистика", pad=20)

    fig.suptitle(MODE)
    plt.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved: {output_path}")


def legacy_frames(summary, comparisons):
    """Adapt new per-case means to the old plot input, without mixing JIT modes."""
    for jit, pairs in comparisons.groupby("jit", sort=True):
        if pairs.empty:
            continue
        keys = pairs[["graph", "iteration"]].drop_duplicates()
        source = summary[summary["jit"] == jit].merge(
            keys, on=["graph", "iteration"], validate="many_to_one"
        )
        baseline = source["variant"] == "baseline"
        frame = pd.DataFrame({
            "graph": source["graph"],
            "iteration": source["iteration"],
            "version": source["variant"].map(
                {"baseline": "normal", "optimized": "optimized"}
            ),
            "nnz": source["nnz"],
            "time_kron": source["time_kron_s_mean"].where(baseline),
            "time_sel": source["time_select_s_mean"].where(baseline),
            "time_total": source["time_total_s_mean"],
            "time_opt": source["time_total_s_mean"].where(~baseline),
            "hwm": source["peak_rss_kib_mean"],
        })
        yield jit, frame


def plot_legacy(summary, comparisons, root):
    """Generate the five original plots for each completed JIT mode."""
    global GRAPHS, MODE
    for jit, df in legacy_frames(summary, comparisons):
        MODE = "JIT" if jit == "on" else "Generic"
        present = set(df["graph"])
        GRAPHS = [g for g in DEFAULT_GRAPHS if g in present]
        GRAPHS += sorted(present - set(GRAPHS))
        for i, graph in enumerate(GRAPHS):
            COLORS.setdefault(graph, matplotlib.colors.to_hex(plt.get_cmap("tab10")(i % 10)))
        dest = root / "plots" / ("jit" if jit == "on" else "generic")
        dest.mkdir(parents=True, exist_ok=True)
        for plotter, name in (
            (plot_by_graph, "01_by_graph.pdf"),
            (plot_scatter, "02_scatter.pdf"),
            (plot_ratios, "03_ratios.pdf"),
            (plot_breakdown, "04_breakdown.pdf"),
            (plot_summary, "05_summary.pdf"),
        ):
            plotter(df, dest / name)
    GRAPHS = DEFAULT_GRAPHS.copy()


def plot_jit(summary, root):
    if set(summary.jit) != {"on", "off"}:
        return
    paired = summary.pivot(index=["graph", "iteration", "variant"], columns="jit", values="time_total_s_mean").dropna()
    paired["speedup"] = paired["off"] / paired["on"]
    fig, axes = plt.subplots(1, 2, figsize=(14, 5), sharey=True)
    for ax, variant, title in zip(axes, ("baseline", "optimized"), ("Кронекер + Select", "Кронекер с селектором")):
        frame = paired.xs(variant, level="variant").reset_index()
        graphs = [g for g in DEFAULT_GRAPHS if g in set(frame.graph)]
        for i, graph in enumerate(graphs):
            ax.boxplot([frame.loc[frame.graph == graph, "speedup"]], positions=[i], widths=.6,
                       patch_artist=True, boxprops=dict(facecolor=COLORS[graph], alpha=.7), medianprops=dict(color="black"))
        ax.set_xticks(range(len(graphs)), graphs, rotation=15)
        ax.axhline(1, color="red", linestyle="--")
        ax.set_title(title)
        ax.set_ylabel("Ускорение JIT (JIT off / JIT on)")
        ax.grid(axis="y", alpha=.3)
    fig.tight_layout()
    fig.savefig(root / "plots" / "06_jit_comparison.pdf", bbox_inches="tight")
    plt.close(fig)
