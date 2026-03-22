#!/usr/bin/env python3
from __future__ import annotations

import csv
from collections import defaultdict
import os
from pathlib import Path
import sys
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CACHE_ROOT = ROOT / ".cache"
CACHE_ROOT.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("XDG_CACHE_HOME", str(CACHE_ROOT))
os.environ.setdefault("MPLCONFIGDIR", str(CACHE_ROOT / "matplotlib"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

import cadence_config  # noqa: E402


RESULTS_DIR = ROOT / "results"
WORKLOAD_RESULTS_CSV = RESULTS_DIR / "workload_results.csv"
SWEEP_RESULTS_CSV = RESULTS_DIR / "parameter_sweep_results.csv"
PLOTS_DIR = RESULTS_DIR / "plots"


ALIASES = {
    "workload_name": ["workload_name", "workload"],
    "workload": ["workload", "workload_name"],
    "hits": ["hits", "cache_hits"],
    "misses": ["misses", "cache_misses"],
    "average_cycles_per_request": ["average_cycles_per_request", "avg_cycles_per_request"],
    "avg_cycles_per_request": ["avg_cycles_per_request", "average_cycles_per_request"],
    "AMAT_cycles": ["AMAT_cycles", "amat_cycles"],
    "amat_cycles": ["amat_cycles", "AMAT_cycles"],
    "effective_sram_read_latency_cycles": [
        "effective_sram_read_latency_cycles",
        "read_latency_cycles",
    ],
    "effective_sram_write_latency_cycles": [
        "effective_sram_write_latency_cycles",
        "write_latency_cycles",
    ],
}


NUMERIC_COLUMNS = {
    "total_requests",
    "total_reads",
    "total_writes",
    "cache_hits",
    "cache_misses",
    "hits",
    "misses",
    "hit_rate",
    "miss_rate",
    "read_hit_rate",
    "write_hit_rate",
    "total_cycles",
    "stall_cycles",
    "average_cycles_per_request",
    "avg_cycles_per_request",
    "AMAT_cycles",
    "amat_cycles",
    "amat_formula_cycles",
    "amat_formula_delta_cycles",
    "dynamic_read_energy_J",
    "dynamic_write_energy_J",
    "leakage_energy_J",
    "total_energy_J",
    "throughput_req_per_cycle",
    "clk_period_ps",
    "read_latency_cycles",
    "write_latency_cycles",
    "effective_sram_read_latency_cycles",
    "effective_sram_write_latency_cycles",
    "miss_penalty_cycles",
    "cache_num_lines",
    "read_energy_scale",
    "t_read_fall_ps",
    "t_read_rise_ps",
    "t_write_fall_ps",
    "t_write_rise_ps",
    "e_read_per_word_J",
    "e_write_per_word_J",
    "e_write_full_array_J",
    "leakage_power_W",
    "total_macro_area_um2",
}


def style_matplotlib() -> None:
    plt.rcParams.update(
        {
            "figure.dpi": 140,
            "savefig.dpi": 220,
            "font.size": 11,
            "axes.titlesize": 13,
            "axes.labelsize": 11,
            "legend.fontsize": 10,
            "xtick.labelsize": 10,
            "ytick.labelsize": 10,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "grid.linestyle": "--",
            "lines.linewidth": 2.0,
            "lines.markersize": 6,
        }
    )


def _coerce_value(key: str, raw_value: str) -> object:
    if raw_value is None:
        return None
    value = raw_value.strip()
    if value == "":
        return None
    if key in NUMERIC_COLUMNS:
        try:
            numeric = float(value)
        except ValueError:
            return value
        if numeric.is_integer():
            return int(numeric)
        return numeric
    return value


def _first_present(row: Mapping[str, object], keys: Sequence[str]) -> object:
    for key in keys:
        if key in row and row[key] is not None:
            return row[key]
    return None


def normalize_row(row: Mapping[str, str]) -> Dict[str, object]:
    normalized = {key: _coerce_value(key, value) for key, value in row.items()}

    for canonical_key, alias_keys in ALIASES.items():
        value = _first_present(normalized, alias_keys)
        if value is not None:
            normalized[canonical_key] = value

    if normalized.get("total_energy_J") is None:
        energy_terms = [
            normalized.get("dynamic_read_energy_J"),
            normalized.get("dynamic_write_energy_J"),
            normalized.get("leakage_energy_J"),
        ]
        if all(term is not None for term in energy_terms):
            normalized["total_energy_J"] = sum(float(term) for term in energy_terms)

    if normalized.get("effective_sram_read_latency_cycles") is None:
        read_delay = max(
            float(normalized["t_read_fall_ps"]),
            float(normalized["t_read_rise_ps"]),
        )
        normalized["effective_sram_read_latency_cycles"] = cadence_config.ceil_ps_to_cycles(
            read_delay,
            float(normalized["clk_period_ps"]),
        )

    if normalized.get("effective_sram_write_latency_cycles") is None:
        write_delay = max(
            float(normalized["t_write_fall_ps"]),
            float(normalized["t_write_rise_ps"]),
        )
        normalized["effective_sram_write_latency_cycles"] = cadence_config.ceil_ps_to_cycles(
            write_delay,
            float(normalized["clk_period_ps"]),
        )

    if normalized.get("cache_organization") is None:
        normalized["cache_organization"] = "direct_mapped"

    return normalized


def load_csv_rows(path: Path) -> Tuple[List[Dict[str, object]], List[str]]:
    if not path.exists():
        return [], []

    with path.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = [normalize_row(row) for row in reader]
        return rows, list(reader.fieldnames or [])


def validate_columns(
    rows: Sequence[Mapping[str, object]],
    required_columns: Sequence[str],
    dataset_name: str,
) -> Tuple[bool, List[str]]:
    if not rows:
        return False, [f"{dataset_name}: dataset is empty."]

    missing = [column for column in required_columns if rows[0].get(column) is None]
    if missing:
        return False, [f"{dataset_name}: missing required columns {', '.join(missing)}."]

    return True, []


def canonical_workload_name(name: object) -> str:
    return str(name).replace("_", " ")


def select_default_slice(
    rows: Sequence[Mapping[str, object]],
    config: Mapping[str, object],
    varying_columns: Sequence[str],
) -> List[Dict[str, object]]:
    defaults = {
        "cache_num_lines": int(config["CACHE_NUM_LINES"]),
        "miss_penalty_cycles": int(config["MISS_PENALTY_CYCLES"]),
        "clk_period_ps": float(config["CLK_PERIOD_PS"]),
        "read_energy_scale": float(config["READ_ENERGY_SCALE"]),
        "write_energy_mode": str(config["WRITE_ENERGY_MODE"]),
    }

    filtered = []
    varying_set = set(varying_columns)
    for row in rows:
        keep = True
        for key, default_value in defaults.items():
            if key in varying_set:
                continue
            row_value = row.get(key)
            if isinstance(default_value, float):
                if row_value is None or abs(float(row_value) - default_value) > 1e-12:
                    keep = False
                    break
            else:
                if row_value != default_value:
                    keep = False
                    break
        if keep:
            filtered.append(dict(row))
    return filtered


def sort_rows(rows: Sequence[Mapping[str, object]], key: str) -> List[Dict[str, object]]:
    return sorted((dict(row) for row in rows), key=lambda row: (float(row[key]), str(row["workload_name"])))


def group_by_workload(rows: Sequence[Mapping[str, object]]) -> Dict[str, List[Dict[str, object]]]:
    grouped: Dict[str, List[Dict[str, object]]] = defaultdict(list)
    for row in rows:
        grouped[str(row["workload_name"])].append(dict(row))
    return grouped


def save_line_plot(
    rows: Sequence[Mapping[str, object]],
    x_key: str,
    y_key: str,
    title: str,
    x_label: str,
    y_label: str,
    filename: str,
    generated_files: List[Path],
    notes: List[str],
) -> None:
    if not rows:
        notes.append(f"Skipped {filename}: no data available after filtering.")
        return

    fig, ax = plt.subplots(figsize=(8.2, 5.0))
    grouped = group_by_workload(rows)

    for workload, workload_rows in sorted(grouped.items()):
        ordered = sort_rows(workload_rows, x_key)
        x_values = [float(row[x_key]) for row in ordered]
        y_values = [float(row[y_key]) for row in ordered]
        ax.plot(x_values, y_values, marker="o", label=canonical_workload_name(workload))

    ax.set_title(title)
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    ax.legend()
    fig.tight_layout()

    output_path = PLOTS_DIR / filename
    fig.savefig(output_path)
    plt.close(fig)
    generated_files.append(output_path)


def save_bar_chart(
    rows: Sequence[Mapping[str, object]],
    value_key: str,
    title: str,
    y_label: str,
    filename: str,
    generated_files: List[Path],
    notes: List[str],
) -> None:
    if not rows:
        notes.append(f"Skipped {filename}: no workload rows available.")
        return

    ordered_rows = list(rows)
    labels = [canonical_workload_name(row["workload_name"]) for row in ordered_rows]
    values = [float(row[value_key]) for row in ordered_rows]

    fig, ax = plt.subplots(figsize=(10.2, 5.8))
    bars = ax.bar(labels, values, edgecolor="black", linewidth=0.6)
    ax.set_title(title)
    ax.set_ylabel(y_label)
    ax.set_xlabel("Workload")
    ax.tick_params(axis="x", rotation=25)

    max_value = max(values) if values else 0.0
    offset = max(max_value * 0.02, 0.01)
    for bar, value in zip(bars, values):
        label_y = value + offset if value > 0 else offset
        ax.text(
            bar.get_x() + (bar.get_width() / 2.0),
            label_y,
            f"{value:.3f}",
            ha="center",
            va="bottom",
            fontsize=9,
        )
    fig.subplots_adjust(left=0.08, right=0.98, bottom=0.24, top=0.9)

    output_path = PLOTS_DIR / filename
    fig.savefig(output_path)
    plt.close(fig)
    generated_files.append(output_path)


def save_energy_breakdown(
    rows: Sequence[Mapping[str, object]],
    generated_files: List[Path],
    notes: List[str],
) -> None:
    if not rows:
        notes.append("Skipped energy_breakdown_by_workload.png: no workload rows available.")
        return

    labels = [canonical_workload_name(row["workload_name"]) for row in rows]
    read_values = [float(row["dynamic_read_energy_J"]) for row in rows]
    write_values = [float(row["dynamic_write_energy_J"]) for row in rows]
    leakage_values = [float(row["leakage_energy_J"]) for row in rows]

    fig, ax = plt.subplots(figsize=(9.5, 5.4))
    ax.bar(labels, read_values, label="Dynamic Read")
    ax.bar(labels, write_values, bottom=read_values, label="Dynamic Write")
    stacked_bottom = [read + write for read, write in zip(read_values, write_values)]
    ax.bar(labels, leakage_values, bottom=stacked_bottom, label="Leakage")
    ax.set_title("Energy Breakdown by Workload")
    ax.set_xlabel("Workload")
    ax.set_ylabel("Energy (J)")
    ax.tick_params(axis="x", rotation=25)
    ax.legend()
    fig.tight_layout()

    output_path = PLOTS_DIR / "energy_breakdown_by_workload.png"
    fig.savefig(output_path)
    plt.close(fig)
    generated_files.append(output_path)


def strongest_latency_sensitivity(rows: Sequence[Mapping[str, object]]) -> Optional[Tuple[str, float]]:
    grouped = group_by_workload(rows)
    strongest: Optional[Tuple[str, float]] = None
    for workload, workload_rows in grouped.items():
        values = [float(row["average_cycles_per_request"]) for row in workload_rows]
        if len(values) < 2:
            continue
        delta = max(values) - min(values)
        if strongest is None or delta > strongest[1]:
            strongest = (workload, delta)
    return strongest


def best_by_metric(
    rows: Sequence[Mapping[str, object]],
    metric_key: str,
) -> List[str]:
    grouped = group_by_workload(rows)
    lines = []
    for workload, workload_rows in sorted(grouped.items()):
        best_row = min(
            workload_rows,
            key=lambda row: (float(row[metric_key]), float(row["cache_num_lines"])),
        )
        lines.append(
            f"{workload}: cache_num_lines={best_row['cache_num_lines']} "
            f"{metric_key}={float(best_row[metric_key]):.4g}"
        )
    return lines


def generate_plots() -> int:
    style_matplotlib()
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)

    config = cadence_config.load_effective_config()
    workload_rows, workload_columns = load_csv_rows(WORKLOAD_RESULTS_CSV)
    sweep_rows, sweep_columns = load_csv_rows(SWEEP_RESULTS_CSV)

    generated_files: List[Path] = []
    notes: List[str] = []

    workload_required = [
        "workload_name",
        "hit_rate",
        "AMAT_cycles",
        "dynamic_read_energy_J",
        "dynamic_write_energy_J",
        "leakage_energy_J",
        "total_energy_J",
    ]
    sweep_required = [
        "workload_name",
        "cache_num_lines",
        "miss_penalty_cycles",
        "clk_period_ps",
        "effective_sram_read_latency_cycles",
        "stall_cycles",
        "hit_rate",
        "AMAT_cycles",
        "average_cycles_per_request",
        "total_energy_J",
    ]

    valid_workloads, workload_errors = validate_columns(
        workload_rows,
        workload_required,
        "workload_results.csv",
    )
    valid_sweeps, sweep_errors = validate_columns(
        sweep_rows,
        sweep_required,
        "parameter_sweep_results.csv",
    )
    notes.extend(workload_errors)
    notes.extend(sweep_errors)

    if valid_sweeps:
        cache_slice = select_default_slice(
            sweep_rows,
            config,
            varying_columns=["cache_num_lines", "workload_name", "workload"],
        )
        save_line_plot(
            cache_slice,
            x_key="cache_num_lines",
            y_key="AMAT_cycles",
            title="AMAT vs Cache Size",
            x_label="Cache Lines",
            y_label="AMAT (cycles)",
            filename="amat_vs_cache_size.png",
            generated_files=generated_files,
            notes=notes,
        )
        save_line_plot(
            cache_slice,
            x_key="cache_num_lines",
            y_key="total_energy_J",
            title="Total Energy vs Cache Size",
            x_label="Cache Lines",
            y_label="Total Energy (J)",
            filename="energy_vs_cache_size.png",
            generated_files=generated_files,
            notes=notes,
        )

        notes.append(
            "Associativity plot not generated: the current design is direct-mapped only, "
            "so associativity is not a swept knob in the dataset."
        )
        save_line_plot(
            cache_slice,
            x_key="cache_num_lines",
            y_key="hit_rate",
            title="Hit Rate vs Cache Size",
            x_label="Cache Lines",
            y_label="Hit Rate",
            filename="hit_rate_vs_cache_size.png",
            generated_files=generated_files,
            notes=notes,
        )

        latency_slice = select_default_slice(
            sweep_rows,
            config,
            varying_columns=[
                "clk_period_ps",
                "read_latency_cycles",
                "write_latency_cycles",
                "effective_sram_read_latency_cycles",
                "effective_sram_write_latency_cycles",
                "workload_name",
                "workload",
            ],
        )
        latency_values = sorted(
            {int(row["effective_sram_read_latency_cycles"]) for row in latency_slice}
        )
        if len(latency_values) < 2:
            notes.append(
                "Performance vs SRAM latency has fewer than two unique latency points in the "
                "current sweep slice, so the plot may have limited interpretability."
            )
        save_line_plot(
            latency_slice,
            x_key="effective_sram_read_latency_cycles",
            y_key="average_cycles_per_request",
            title="Performance vs Effective SRAM Read Latency",
            x_label="Effective SRAM Read Latency (cycles)",
            y_label="Average Cycles per Request",
            filename="performance_vs_sram_latency.png",
            generated_files=generated_files,
            notes=notes,
        )

        miss_penalty_slice = select_default_slice(
            sweep_rows,
            config,
            varying_columns=["miss_penalty_cycles", "workload_name", "workload"],
        )
        save_line_plot(
            miss_penalty_slice,
            x_key="miss_penalty_cycles",
            y_key="stall_cycles",
            title="Stall Cycles vs Miss Penalty",
            x_label="Miss Penalty (cycles)",
            y_label="Stall Cycles",
            filename="stall_cycles_vs_miss_penalty.png",
            generated_files=generated_files,
            notes=notes,
        )

    if valid_workloads:
        ordered_workload_rows = workload_rows
        save_bar_chart(
            ordered_workload_rows,
            value_key="hit_rate",
            title="Workload Hit Rate Comparison",
            y_label="Hit Rate",
            filename="workload_hit_rate_comparison.png",
            generated_files=generated_files,
            notes=notes,
        )
        save_bar_chart(
            ordered_workload_rows,
            value_key="AMAT_cycles",
            title="Workload AMAT Comparison",
            y_label="AMAT (cycles)",
            filename="workload_amat_comparison.png",
            generated_files=generated_files,
            notes=notes,
        )
        save_bar_chart(
            ordered_workload_rows,
            value_key="total_energy_J",
            title="Workload Total Energy Comparison",
            y_label="Total Energy (J)",
            filename="workload_energy_comparison.png",
            generated_files=generated_files,
            notes=notes,
        )
        save_energy_breakdown(
            ordered_workload_rows,
            generated_files=generated_files,
            notes=notes,
        )

    print("Plot generation summary")
    print(f"  workload_results.csv columns: {len(workload_columns)}")
    print(f"  parameter_sweep_results.csv columns: {len(sweep_columns)}")
    for path in generated_files:
        print(f"  saved: {path}")

    print("Analysis")
    if valid_sweeps:
        cache_slice = select_default_slice(
            sweep_rows,
            config,
            varying_columns=["cache_num_lines", "workload_name", "workload"],
        )
        for line in best_by_metric(cache_slice, "AMAT_cycles"):
            print(f"  best AMAT -> {line}")
        for line in best_by_metric(cache_slice, "total_energy_J"):
            print(f"  best energy -> {line}")

        strongest = strongest_latency_sensitivity(
            select_default_slice(
                sweep_rows,
                config,
                varying_columns=[
                    "clk_period_ps",
                    "read_latency_cycles",
                    "write_latency_cycles",
                    "effective_sram_read_latency_cycles",
                    "effective_sram_write_latency_cycles",
                    "workload_name",
                    "workload",
                ],
            )
        )
        if strongest is not None:
            workload, delta = strongest
            strength = "strong" if delta >= 5.0 else "moderate" if delta >= 2.0 else "weak"
            print(
                f"  latency sensitivity -> {canonical_workload_name(workload)} shows the "
                f"largest change ({delta:.3f} avg cycles/request, {strength})."
            )

    if valid_workloads and workload_rows:
        most_cache_friendly = max(workload_rows, key=lambda row: float(row["hit_rate"]))
        print(
            f"  most cache friendly workload -> {most_cache_friendly['workload_name']} "
            f"(hit_rate={float(most_cache_friendly['hit_rate']):.3f})"
        )

    for note in notes:
        print(f"  note: {note}")

    return 0


if __name__ == "__main__":
    raise SystemExit(generate_plots())
