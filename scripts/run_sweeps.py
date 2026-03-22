#!/usr/bin/env python3
from __future__ import annotations

import argparse
import itertools
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RESULTS_CSV = ROOT / "results" / "parameter_sweep_results.csv"
DEFAULT_WORKLOADS = ["random_mixed", "locality_heavy_hotset"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run cocotb parameter sweeps over the Cadence-informed SRAM subsystem."
    )
    parser.add_argument("--ops", type=int, default=32, help="Operations per workload case.")
    parser.add_argument(
        "--workloads",
        nargs="+",
        default=DEFAULT_WORKLOADS,
        help="Workloads to sweep. Defaults to representative mixed/locality cases.",
    )
    parser.add_argument(
        "--cache-lines",
        nargs="+",
        default=["1", "2", "4", "8", "16"],
        help="CACHE_NUM_LINES sweep values.",
    )
    parser.add_argument(
        "--miss-penalties",
        nargs="+",
        default=["10", "20"],
        help="MISS_PENALTY_CYCLES sweep values.",
    )
    parser.add_argument(
        "--clk-periods-ps",
        nargs="+",
        default=["50.0", "100.0", "500.0", "1000.0"],
        help="CLK_PERIOD_PS sweep values.",
    )
    parser.add_argument(
        "--read-energy-scales",
        nargs="+",
        default=["0.25", "0.5"],
        help="READ_ENERGY_SCALE sweep values.",
    )
    parser.add_argument(
        "--write-energy-modes",
        nargs="+",
        default=["per_word", "full_array"],
        help="WRITE_ENERGY_MODE sweep values.",
    )
    parser.add_argument(
        "--results-csv",
        default=str(DEFAULT_RESULTS_CSV),
        help="CSV path for aggregated sweep results.",
    )
    parser.add_argument(
        "--pytest-args",
        nargs="*",
        default=[],
        help="Extra pytest args forwarded to the parameter sweep test.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    results_csv = Path(args.results_csv)
    results_csv.parent.mkdir(parents=True, exist_ok=True)
    if results_csv.exists():
        results_csv.unlink()

    sweep_space = itertools.product(
        args.workloads,
        args.cache_lines,
        args.miss_penalties,
        args.clk_periods_ps,
        args.read_energy_scales,
        args.write_energy_modes,
    )

    case_count = 0
    for (
        workload,
        cache_lines,
        miss_penalty,
        clk_period_ps,
        read_energy_scale,
        write_energy_mode,
    ) in sweep_space:
        case_count += 1
        env = os.environ.copy()
        env.update(
            {
                "SWEEP_WORKLOAD": workload,
                "WORKLOAD_OPS": str(args.ops),
                "SWEEP_RESULTS_CSV": str(results_csv),
                "CACHE_NUM_LINES": str(cache_lines),
                "MISS_PENALTY_CYCLES": str(miss_penalty),
                "CLK_PERIOD_PS": str(clk_period_ps),
                "READ_ENERGY_SCALE": str(read_energy_scale),
                "WRITE_ENERGY_MODE": str(write_energy_mode),
            }
        )

        print(
            f"[case {case_count}] workload={workload} lines={cache_lines} "
            f"miss_penalty={miss_penalty} clk_ps={clk_period_ps} "
            f"read_scale={read_energy_scale} write_mode={write_energy_mode}"
        )

        cmd = [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "tests/test_parameter_sweeps.py::test_parameter_sweep",
        ] + list(args.pytest_args)
        subprocess.check_call(cmd, cwd=ROOT, env=env)

    print(f"Sweep complete. Results saved to {results_csv}")


if __name__ == "__main__":
    main()
