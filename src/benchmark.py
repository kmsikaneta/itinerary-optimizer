"""Benchmark: brute force vs. OR-Tools.

Run from the project root:
    python3 -m src.benchmark

Prints a results table, saves results/benchmark.csv and results/benchmark.png.
"""
from __future__ import annotations

import random
import time
from pathlib import Path

import pandas as pd

from .distance import build_time_matrix
from .models import Place, Trip, parse_time
from . import brute_force, ortools_solver
from .schedule import DEFAULT_WAIT_WEIGHT, cost

TIME_LIMIT_S = 1  # OR-Tools search time cap used in the benchmark

# Rough bounding box around Charlotte, NC
LAT_RANGE = (35.15, 35.35)
LON_RANGE = (-80.95, -80.70)


def random_instance(n: int, seed: int) -> tuple[Trip, list[Place]]:
    """Make a reproducible random trip with n places and generous time windows."""
    rng = random.Random(seed)
    trip = Trip("Start", 35.2271, -80.8431, parse_time("08:30"))
    places = []
    for i in range(n):
        if n <= 10:
            # Small instances: moderately tight windows so ordering matters
            open_min = rng.choice([8, 9, 10, 11]) * 60
            close_min = open_min + rng.choice([6, 8, 10]) * 60
            duration = rng.choice([20, 30, 45, 60])
        else:
            # Large instances: short visits and wide windows so a full day fits
            open_min = rng.choice([6, 8, 10, 12]) * 60
            close_min = 23 * 60
            duration = rng.choice([5, 10, 15])
        places.append(
            Place(
                name=f"Place {i + 1}",
                lat=rng.uniform(*LAT_RANGE),
                lon=rng.uniform(*LON_RANGE),
                duration_min=duration,
                open_min=open_min,
                close_min=close_min,
            )
        )
    return trip, places


def timed(fn, *args, **kwargs):
    start = time.perf_counter()
    result = fn(*args, **kwargs)
    return result, time.perf_counter() - start


def run(sizes_brute=(4, 5, 6, 7, 8, 9), sizes_ortools=(4, 5, 6, 7, 8, 9, 10, 15, 20, 30, 50),
        trials: int = 3, wait_weight: float = DEFAULT_WAIT_WEIGHT) -> pd.DataFrame:
    rows = []
    for n in sorted(set(sizes_brute) | set(sizes_ortools)):
        for trial in range(trials):
            trip, places = random_instance(n, seed=1000 * n + trial)
            matrix = build_time_matrix(trip, places)
            row = {"n": n, "trial": trial}

            if n in sizes_brute:
                best, t = timed(brute_force.solve, trip, places, matrix, wait_weight=wait_weight)
                row["brute_s"] = t
                row["brute_cost"] = cost(best, wait_weight) if best else None

            if n in sizes_ortools:
                res, t = timed(ortools_solver.solve, trip, places, matrix,
                               wait_weight=wait_weight, time_limit_s=TIME_LIMIT_S, metaheuristic=False)
                row["ortools_fast_s"] = t
                row["ortools_fast_cost"] = cost(res, wait_weight) if res else None

                res, t = timed(ortools_solver.solve, trip, places, matrix,
                               wait_weight=wait_weight, time_limit_s=TIME_LIMIT_S, metaheuristic=True)
                row["ortools_gls_s"] = t
                row["ortools_gls_cost"] = cost(res, wait_weight) if res else None
            rows.append(row)
            print(f"n={n:<3} trial={trial} done", flush=True)
    return pd.DataFrame(rows)


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("n")
    out = pd.DataFrame({
        "brute_s": g["brute_s"].mean(),
        "ortools_fast_s": g["ortools_fast_s"].mean(),
        "ortools_gls_s": g["ortools_gls_s"].mean(),
    })
    # Quality gap vs. the brute-force optimum (only where brute force ran)
    for col, name in (("ortools_fast_cost", "fast_gap_%"), ("ortools_gls_cost", "gls_gap_%")):
        gap = (df[col] - df["brute_cost"]) / df["brute_cost"] * 100
        out[name] = gap.groupby(df["n"]).mean()
    # Where brute force didn't run, compare the two OR-Tools modes to each other
    both = (df["ortools_fast_cost"] - df["ortools_gls_cost"]) / df["ortools_gls_cost"] * 100
    out["fast_worse_than_gls_%"] = both.groupby(df["n"]).mean()
    return out.round(4)


def plot(summary: pd.DataFrame, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(summary.index, summary["brute_s"], "o-", label="Brute force (exact)")
    ax.plot(summary.index, summary["ortools_fast_s"], "s-", label="OR-Tools (fast)")
    ax.plot(summary.index, summary["ortools_gls_s"], "^-", label="OR-Tools (guided local search)")
    ax.axhline(TIME_LIMIT_S, color="gray", linestyle="--", linewidth=1)
    ax.text(summary.index.min(), TIME_LIMIT_S * 1.15, f"OR-Tools time limit ({TIME_LIMIT_S}s)",
            color="gray", fontsize=8)
    ax.set_yscale("log")
    ax.set_xlabel("Number of places")
    ax.set_ylabel("Runtime (seconds, log scale)")
    ax.set_title("Solver runtime vs. problem size")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)


def main() -> None:
    out_dir = Path("results")
    out_dir.mkdir(exist_ok=True)
    df = run()
    df.to_csv(out_dir / "benchmark_raw.csv", index=False)
    summary = summarize(df)
    summary.to_csv(out_dir / "benchmark.csv")
    plot(summary, out_dir / "benchmark.png")
    print("\n", summary.to_string())
    print(f"\nSaved to {out_dir}/ (benchmark.csv, benchmark.png)")


if __name__ == "__main__":
    main()
