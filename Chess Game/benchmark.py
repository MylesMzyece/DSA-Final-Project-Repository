"""Measure exact lookup times against the same set of normalized FEN keys."""

import argparse
import csv
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from random import Random
from statistics import median
from time import process_time
from timeit import Timer

from bst import BSTree, Node
from opening_tree import LoadReport, SAMPLE_PGN, position_key, standard_games


DEFAULT_SIZES = (500, 1_000, 2_500, 5_000, 10_000, 20_000)


@dataclass(frozen=True)
class Measurement:
    positions: int
    balanced_bst_ns: float
    degenerate_bst_ns: float
    dict_ns: float
    balanced_height: int
    degenerate_height: int


def collect_keys(path, count):
    """Return the first count distinct position keys in PGN order."""
    keys = {}
    with open(path, encoding="utf-8-sig", errors="replace") as source:
        for game in standard_games(source, LoadReport()):
            board = game.board()
            keys.setdefault(position_key(board))
            if len(keys) == count:
                return list(keys)
            for move in game.mainline_moves():
                board.push(move)
                keys.setdefault(position_key(board))
                if len(keys) == count:
                    return list(keys)
    raise ValueError(f"{path} has {len(keys):,} distinct positions. This run needs {count:,}.")


def degenerate_tree(ascending_keys):
    """Build the right chain produced by ascending inserts in linear setup time."""
    root = None
    for key in reversed(ascending_keys):
        root = Node(key, right=root)
    return BSTree(root)


def nanoseconds_per_lookup(container, queries, repeats):
    def lookup_batch():
        for key in queries:
            key in container

    timer = Timer(lookup_batch, timer=process_time)
    warmup = timer.timeit(number=1)
    # Repeat short batches so fast lookups spend enough time inside each trial.
    batches = max(1, int(0.025 / warmup))
    seconds = median(timer.repeat(repeat=repeats, number=batches))
    return seconds * 1_000_000_000 / (batches * len(queries))


def run_benchmark(pgn, sizes=DEFAULT_SIZES, lookups=1_024, repeats=5, seed=42):
    sizes = sorted(set(sizes))
    if not sizes or min(sizes) < 1 or lookups < 1 or repeats < 1:
        raise ValueError("Sizes, lookups, and repeats must be positive.")
    rng = Random(seed)
    misses = lookups // 4
    keys = collect_keys(pgn, sizes[-1] + misses)
    absent_keys = keys[sizes[-1]:]

    measurements = []
    for size in sizes:
        present_keys = sorted(keys[:size])
        balanced = BSTree.from_sorted(present_keys)
        degenerate = degenerate_tree(present_keys)
        mapping = dict.fromkeys(present_keys)

        queries = rng.choices(present_keys, k=lookups - misses) + absent_keys
        rng.shuffle(queries)
        # Look up equal strings without relying on indexed-key object identity.
        queries = [(" " + key)[1:] for key in queries]
        measurements.append(Measurement(
            positions=size,
            balanced_bst_ns=nanoseconds_per_lookup(balanced, queries, repeats),
            degenerate_bst_ns=nanoseconds_per_lookup(degenerate, queries, repeats),
            dict_ns=nanoseconds_per_lookup(mapping, queries, repeats),
            balanced_height=balanced.height(),
            degenerate_height=degenerate.height(),
        ))
    return measurements


def write_csv(measurements, path):
    with open(path, "w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, [column.name for column in fields(Measurement)])
        writer.writeheader()
        writer.writerows(asdict(row) for row in measurements)


def plot_measurements(measurements, path):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    figure = Figure(figsize=(9.2, 5.2), layout="constrained", dpi=160)
    FigureCanvasAgg(figure)
    axis = figure.subplots()
    sizes = [row.positions for row in measurements]
    series = [
        ("Balanced BST", "balanced_bst_ns", "#176cb3", "o"),
        ("Degenerate BST", "degenerate_bst_ns", "#a8382a", "s"),
        ("Python dict", "dict_ns", "#287b58", "^"),
    ]
    for label, attribute, color, marker in series:
        axis.plot(sizes, [getattr(row, attribute) for row in measurements],
                  label=label, color=color, marker=marker, linewidth=2)

    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xticks(sizes, [f"{size:,}" for size in sizes])
    axis.set_title("FEN lookup time by position index size", loc="left", fontweight="bold")
    axis.set_xlabel("Indexed positions")
    axis.set_ylabel("Median CPU time per lookup (ns)")
    axis.grid(axis="y", which="major", alpha=0.3)
    axis.grid(axis="y", which="minor", alpha=0.12)
    axis.legend(loc="upper left")
    figure.savefig(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pgn", type=Path, default=SAMPLE_PGN, help="source PGN file")
    parser.add_argument("--sizes", type=int, nargs="+", default=DEFAULT_SIZES)
    parser.add_argument("--lookups", type=int, default=1_024, help="lookups per trial")
    parser.add_argument("--repeats", type=int, default=5, help="trials per data structure")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("results"))
    args = parser.parse_args(argv)

    try:
        measurements = run_benchmark(args.pgn, args.sizes, args.lookups, args.repeats, args.seed)
        args.out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = args.out_dir / "lookup_timings.csv"
        plot_path = args.out_dir / "lookup_timings.png"
        write_csv(measurements, csv_path)
        plot_measurements(measurements, plot_path)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Benchmark failed. {error}\n")

    print("Median CPU nanoseconds per lookup")
    print(f"{'Positions':>10}  {'Balanced BST':>12}  {'Degenerate BST':>14}  {'dict':>10}")
    for row in measurements:
        print(f"{row.positions:10,}  {row.balanced_bst_ns:12,.1f}  "
              f"{row.degenerate_bst_ns:14,.1f}  {row.dict_ns:10,.1f}")
    print(f"Saved {csv_path} and {plot_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
