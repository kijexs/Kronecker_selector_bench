#!/usr/bin/env python3
"""Plot mean measurements for each input matrix."""
import argparse
from pathlib import Path
import pandas as pd
from plots import plot_legacy, plot_jit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_dir', type=Path)
    root = parser.parse_args().run_dir
    params = dict(line.split('=', 1) for line in (root / 'experiment.txt').read_text().splitlines())
    frames = []
    for path in sorted((root / 'raw').glob('*/*/*.csv')):
        variant, jit = path.parts[-3:-1]
        graph, iteration = path.stem.rsplit('_', 1)
        data = pd.read_csv(path)
        if len(data) != int(params['runs']):
            raise ValueError(f'Incomplete series: {path}')
        frames.append(data.assign(graph=graph, iteration=int(iteration), variant=variant, jit=jit))
    if not frames:
        raise ValueError('No measurements')
    data = pd.concat(frames, ignore_index=True)
    keys = ['graph', 'iteration', 'jit', 'variant']
    grouped = data.groupby(keys)
    summary = grouped[['nnz', 'time_total_s', 'time_kron_s', 'time_select_s', 'peak_rss_kib']].mean().add_suffix('_mean').reset_index().rename(columns={'nnz_mean':'nnz'})
    summary['time_total_s_std'] = grouped.time_total_s.std().to_numpy()
    summary['cv_pct'] = ( 100 * summary['time_total_s_std'] / summary['time_total_s_mean'])
    summary['peak_rss_kib_std'] = (grouped.peak_rss_kib.std().to_numpy())
    summary['peak_rss_cv_pct'] = (100 * summary['peak_rss_kib_std'] / summary['peak_rss_kib_mean'])
    print(summary[['graph', 'iteration', 'variant', 'jit', 'time_total_s_mean', 'time_total_s_std', 'cv_pct']].to_string(index=False))
    pairs = summary.groupby(['graph','iteration','jit']).filter(lambda g: set(g.variant) == {'baseline','optimized'})
    if len(pairs) != len(summary):
        raise ValueError('Missing baseline or optimized series')
    if (summary.groupby(['graph','iteration']).nnz.nunique() != 1).any():
        raise ValueError('Result nnz mismatch')
    summary.to_csv(root / 'summary.csv', index=False)
    plot_legacy(summary, pairs[['graph','iteration','jit']].drop_duplicates(), root)
    plot_jit(summary, root)


if __name__ == '__main__':
    main()
