#!/usr/bin/env python3
"""Discover inputs and run one GraphBLAS revision; each case is a separate process."""
import argparse
import csv
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CASE_FIELDS = ("graph", "iteration", "rsa", "matrix", "metadata")


def discover(data, graphs):
    cases = []
    names = [name for name in graphs.read_text().split() if not name.startswith("#")]
    if not names or len(set(names)) != len(names):
        raise ValueError("graphs.txt must list unique graph names")
    for graph in names:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", graph):
            raise ValueError(f"Invalid graph name: {graph}")
        rsa = data / f"rsa_{graph}.csv"
        meta = data / f"types_{graph}.txt"
        for path in (rsa, meta):
            if not path.is_file():
                raise FileNotFoundError(f"Missing input: {path}")
        pattern = re.compile(rf"graph_{re.escape(graph)}_(\d+)\.csv$")
        matches = [(int(m.group(1)), path) for path in data.glob(f"graph_{graph}_*.csv")
                   if (m := pattern.fullmatch(path.name)) and path.is_file()]
        if not matches:
            raise FileNotFoundError(f"Missing graph_{graph}_<iteration>.csv in {data}")
        if len({it for it, _ in matches}) != len(matches):
            raise ValueError(f"Duplicate iteration numbers for {graph}")
        for it, path in sorted(matches):
            cases.append(dict(graph=graph, iteration=it, rsa=rsa, matrix=path, metadata=meta))
    return cases


def prepare(args):
    cases = discover(args.data.resolve(), args.graphs)
    with (args.run_dir / "cases.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CASE_FIELDS)
        writer.writeheader()
        writer.writerows(cases)
    print(f"Found {len(cases)} matrix pairs", flush=True)


def run(args):
    with (args.run_dir / "cases.csv").open(newline="") as f:
        cases = list(csv.DictReader(f))
    failed = False
    for jit in args.jit_modes.split():
        for case in cases:
            stem = f"{case['graph']}_{case['iteration']}"
            output = args.run_dir / "raw" / args.variant / jit / f"{stem}.csv"
            output.parent.mkdir(parents=True, exist_ok=True)
            print(f"{args.variant} / JIT {jit} / {stem}", flush=True)
            command = [str(args.binary.resolve()), case["rsa"], case["matrix"],
                       case["metadata"], str(args.warmups), str(args.runs),
                       str(args.threads), jit, str(output.resolve())]
            try:
                subprocess.run(command, check=True)
            except subprocess.CalledProcessError as e:
                output.unlink(missing_ok=True)
                print(f"{stem}: {e}", file=sys.stderr)
                failed = True
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--graphs", type=Path, default=ROOT / "graphs.txt")
    p.add_argument("--run-dir", type=Path, required=True)
    p = sub.add_parser("run")
    p.add_argument("--run-dir", type=Path, required=True)
    p.add_argument("--variant", choices=("baseline", "optimized"), required=True)
    p.add_argument("--binary", type=Path, required=True)
    p.add_argument("--warmups", type=int, required=True)
    p.add_argument("--runs", type=int, required=True)
    p.add_argument("--threads", type=int, required=True)
    p.add_argument("--jit-modes", required=True)
    args = parser.parse_args()
    try:
        return prepare(args) if args.action == "prepare" else run(args)
    except (OSError, ValueError) as e:
        parser.exit(1, f"{e}\n")


if __name__ == "__main__":
    sys.exit(main())
