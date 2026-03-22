#!/usr/bin/env python3
"""
===============================================================================
CADENCE EXTRACTED AND ESTIMATED SRAM METRICS
===============================================================================

Edit this file first when new Cadence measurements become available.

This file is the single source of truth for:
1. Cadence measured metrics
2. Placeholder estimated metrics for values not yet measured
3. Derived metrics used by RTL
4. Cache and subsystem configuration values

Required Cadence metrics to eventually measure
1. t_read_fall_ps
2. t_read_rise_ps
3. t_write_fall_ps
4. t_write_rise_ps
5. E_read_per_word_J or E_read_per_access_J
6. E_write_per_word_J or E_write_per_access_J
7. leakage_power_W for idle macro
8. full macro area in square microns, including periphery if possible
9. optional separate bitcell area and periphery area
10. optional read energy and write energy under different activity patterns
11. optional area and timing at different corners or supply voltages
"""

from __future__ import annotations

import json
import math
import os
from typing import Any, Dict, Iterable, Mapping, MutableMapping, Optional


# Measured Cadence timing anchors for the 16x4 SRAM macro.
CLK_PERIOD_PS = 1000.0

T_READ_FALL_PS = 121.1
T_READ_RISE_PS = 118.9
T_WRITE_FALL_PS = 45.2
T_WRITE_RISE_PS = 137.5

MEASURED_WRITE_POWER_W = 35.2e-6
WRITE_MEAS_CYCLES = 4
WRITE_MEAS_FULL_ARRAY_OPS = 2


# Placeholder estimates to replace with future Cadence measurements.
READ_ENERGY_SCALE = 0.5
LEAKAGE_SCALE = 1.0


# Visible cache and subsystem knobs.
ADDR_WIDTH = 4
DATA_WIDTH = 4
SRAM_NUM_WORDS = 16

CACHE_NUM_LINES = 8
MISS_PENALTY_CYCLES = 20

WRITE_ENERGY_MODE = "per_word"


# Placeholder area model. Replace with Cadence area data later.
BITCELL_AREA_UM2 = 6.0 * (0.022 * 0.022)
PERIPHERY_AREA_UM2 = 4.0 * BITCELL_AREA_UM2 * 16
TOTAL_MACRO_AREA_UM2 = 16 * BITCELL_AREA_UM2 + PERIPHERY_AREA_UM2


REQUIRED_CADENCE_METRICS_TO_COLLECT = [
    "t_read_fall_ps",
    "t_read_rise_ps",
    "t_write_fall_ps",
    "t_write_rise_ps",
    "E_read_per_word_J or E_read_per_access_J",
    "E_write_per_word_J or E_write_per_access_J",
    "leakage_power_W for idle macro",
    "full macro area in square microns, including periphery if possible",
    "optional separate bitcell area and periphery area",
    "optional read energy and write energy under different activity patterns",
    "optional area and timing at different corners or supply voltages",
]

PLACEHOLDER_METRIC_NOTES = {
    "E_READ_PER_WORD_J": (
        "Estimated as E_WRITE_PER_WORD_J * READ_ENERGY_SCALE until Cadence read "
        "energy is measured."
    ),
    "LEAKAGE_POWER_W": (
        "Estimated as 1e-6 * LEAKAGE_SCALE until Cadence idle leakage is measured."
    ),
    "BITCELL_AREA_UM2": (
        "Estimated placeholder bitcell area. Replace with Cadence layout-derived data."
    ),
    "PERIPHERY_AREA_UM2": (
        "Estimated placeholder periphery area. Replace with Cadence layout-derived data."
    ),
    "TOTAL_MACRO_AREA_UM2": (
        "Derived placeholder total macro area. Replace with Cadence macro area data."
    ),
}


BASE_CONFIG_ORDER = [
    "CLK_PERIOD_PS",
    "T_READ_FALL_PS",
    "T_READ_RISE_PS",
    "T_WRITE_FALL_PS",
    "T_WRITE_RISE_PS",
    "MEASURED_WRITE_POWER_W",
    "WRITE_MEAS_CYCLES",
    "WRITE_MEAS_FULL_ARRAY_OPS",
    "READ_ENERGY_SCALE",
    "LEAKAGE_SCALE",
    "ADDR_WIDTH",
    "DATA_WIDTH",
    "SRAM_NUM_WORDS",
    "CACHE_NUM_LINES",
    "MISS_PENALTY_CYCLES",
    "WRITE_ENERGY_MODE",
    "BITCELL_AREA_UM2",
    "PERIPHERY_AREA_UM2",
    "TOTAL_MACRO_AREA_UM2",
]


def get_base_config() -> Dict[str, Any]:
    """Return a mutable copy of the visible top-level configuration."""
    return {
        "CLK_PERIOD_PS": CLK_PERIOD_PS,
        "T_READ_FALL_PS": T_READ_FALL_PS,
        "T_READ_RISE_PS": T_READ_RISE_PS,
        "T_WRITE_FALL_PS": T_WRITE_FALL_PS,
        "T_WRITE_RISE_PS": T_WRITE_RISE_PS,
        "MEASURED_WRITE_POWER_W": MEASURED_WRITE_POWER_W,
        "WRITE_MEAS_CYCLES": WRITE_MEAS_CYCLES,
        "WRITE_MEAS_FULL_ARRAY_OPS": WRITE_MEAS_FULL_ARRAY_OPS,
        "READ_ENERGY_SCALE": READ_ENERGY_SCALE,
        "LEAKAGE_SCALE": LEAKAGE_SCALE,
        "ADDR_WIDTH": ADDR_WIDTH,
        "DATA_WIDTH": DATA_WIDTH,
        "SRAM_NUM_WORDS": SRAM_NUM_WORDS,
        "CACHE_NUM_LINES": CACHE_NUM_LINES,
        "MISS_PENALTY_CYCLES": MISS_PENALTY_CYCLES,
        "WRITE_ENERGY_MODE": WRITE_ENERGY_MODE,
        "BITCELL_AREA_UM2": BITCELL_AREA_UM2,
        "PERIPHERY_AREA_UM2": PERIPHERY_AREA_UM2,
        "TOTAL_MACRO_AREA_UM2": TOTAL_MACRO_AREA_UM2,
    }


def ceil_ps_to_cycles(delay_ps: float, clk_period_ps: float) -> int:
    """Ceiling conversion from picoseconds to cycles with a minimum non-zero latency of 1."""
    if delay_ps <= 0.0:
        return 0
    return max(1, int(math.ceil(delay_ps / clk_period_ps)))


def _coerce_like(raw_value: str, reference_value: Any) -> Any:
    if isinstance(reference_value, str):
        return raw_value
    if isinstance(reference_value, int) and not isinstance(reference_value, bool):
        return int(raw_value, 0)
    if isinstance(reference_value, float):
        return float(raw_value)
    raise TypeError(f"Unsupported override type for value {reference_value!r}")


def apply_env_overrides(
    config: Optional[MutableMapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Apply environment variable overrides using the same names as config keys."""
    effective_env = env if env is not None else os.environ
    updated = dict(get_base_config() if config is None else config)
    for key, current in list(updated.items()):
        if key in effective_env:
            updated[key] = _coerce_like(effective_env[key], current)
    return updated


def _validate_config(config: Mapping[str, Any]) -> None:
    if config["WRITE_ENERGY_MODE"] not in {"per_word", "full_array"}:
        raise ValueError("WRITE_ENERGY_MODE must be 'per_word' or 'full_array'")

    cache_num_lines = int(config["CACHE_NUM_LINES"])
    sram_num_words = int(config["SRAM_NUM_WORDS"])

    if cache_num_lines <= 0 or (cache_num_lines & (cache_num_lines - 1)) != 0:
        raise ValueError("CACHE_NUM_LINES must be a positive power of two")
    if sram_num_words <= 0 or (sram_num_words & (sram_num_words - 1)) != 0:
        raise ValueError("SRAM_NUM_WORDS must be a positive power of two")
    if cache_num_lines > sram_num_words:
        raise ValueError("CACHE_NUM_LINES must be <= SRAM_NUM_WORDS")
    if int(config["ADDR_WIDTH"]) < int(math.log2(sram_num_words)):
        raise ValueError("ADDR_WIDTH must be large enough to address SRAM_NUM_WORDS")


def derive_config(base_config: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Return a full configuration including all derived latency and energy values."""
    cfg = dict(get_base_config() if base_config is None else base_config)
    _validate_config(cfg)

    cfg["T_READ_PS"] = max(cfg["T_READ_FALL_PS"], cfg["T_READ_RISE_PS"])
    cfg["T_WRITE_PS"] = max(cfg["T_WRITE_FALL_PS"], cfg["T_WRITE_RISE_PS"])

    cfg["READ_LATENCY_CYCLES"] = ceil_ps_to_cycles(
        float(cfg["T_READ_PS"]), float(cfg["CLK_PERIOD_PS"])
    )
    cfg["WRITE_LATENCY_CYCLES"] = ceil_ps_to_cycles(
        float(cfg["T_WRITE_PS"]), float(cfg["CLK_PERIOD_PS"])
    )

    cfg["MEASUREMENT_WINDOW_S"] = (
        int(cfg["WRITE_MEAS_CYCLES"]) * float(cfg["CLK_PERIOD_PS"]) * 1e-12
    )
    cfg["TOTAL_MEASURED_WRITE_ENERGY_J"] = (
        float(cfg["MEASURED_WRITE_POWER_W"]) * float(cfg["MEASUREMENT_WINDOW_S"])
    )
    cfg["E_WRITE_FULL_ARRAY_J"] = (
        float(cfg["TOTAL_MEASURED_WRITE_ENERGY_J"])
        / int(cfg["WRITE_MEAS_FULL_ARRAY_OPS"])
    )
    cfg["E_WRITE_PER_WORD_J"] = (
        float(cfg["E_WRITE_FULL_ARRAY_J"]) / int(cfg["SRAM_NUM_WORDS"])
    )
    cfg["E_READ_PER_WORD_J"] = (
        float(cfg["E_WRITE_PER_WORD_J"]) * float(cfg["READ_ENERGY_SCALE"])
    )
    cfg["LEAKAGE_POWER_W"] = 1e-6 * float(cfg["LEAKAGE_SCALE"])
    cfg["LEAKAGE_ENERGY_PER_CYCLE_J"] = (
        float(cfg["LEAKAGE_POWER_W"]) * float(cfg["CLK_PERIOD_PS"]) * 1e-12
    )

    cfg["CACHE_INDEX_BITS"] = int(math.log2(int(cfg["CACHE_NUM_LINES"])))
    cfg["NATURAL_CACHE_TAG_BITS"] = max(
        0, int(cfg["ADDR_WIDTH"]) - int(cfg["CACHE_INDEX_BITS"])
    )
    cfg["CACHE_TAG_WIDTH"] = max(1, int(cfg["NATURAL_CACHE_TAG_BITS"]))
    cfg["SRAM_ADDR_WIDTH"] = int(cfg["ADDR_WIDTH"])

    cfg["WRITE_ENERGY_MODE_IS_PER_WORD"] = int(cfg["WRITE_ENERGY_MODE"] == "per_word")
    cfg["WRITE_ENERGY_MODE_IS_FULL_ARRAY"] = int(
        cfg["WRITE_ENERGY_MODE"] == "full_array"
    )

    cfg["E_WRITE_FULL_ARRAY_AJ"] = int(round(cfg["E_WRITE_FULL_ARRAY_J"] * 1e18))
    cfg["E_WRITE_PER_WORD_AJ"] = int(round(cfg["E_WRITE_PER_WORD_J"] * 1e18))
    cfg["E_READ_PER_WORD_AJ"] = int(round(cfg["E_READ_PER_WORD_J"] * 1e18))
    cfg["LEAKAGE_ENERGY_PER_CYCLE_AJ"] = int(
        round(cfg["LEAKAGE_ENERGY_PER_CYCLE_J"] * 1e18)
    )

    cfg["HIT_TIME_APPROX_CYCLES"] = 2 + int(cfg["READ_LATENCY_CYCLES"])
    cfg["AMAT_FORMULA_NOTES"] = (
        "Approximate AMAT uses hit_time_cycles + miss_rate * miss_penalty_cycles. "
        "Simulated average cycles/request may be larger because the RTL models lookup "
        "launch cycles, refill installs, and write-hit update latency explicitly."
    )

    return cfg


def load_effective_config(
    overrides: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Load base config, apply env and explicit overrides, then derive dependent values."""
    cfg = apply_env_overrides(get_base_config(), env=env)
    if overrides:
        cfg.update(overrides)
    return derive_config(cfg)


def format_config_summary(config: Optional[Mapping[str, Any]] = None) -> str:
    cfg = load_effective_config() if config is None else dict(config)
    lines = [
        "Cadence-informed SRAM/cache configuration summary",
        f"  CLK_PERIOD_PS              = {cfg['CLK_PERIOD_PS']}",
        f"  T_READ_PS                  = {cfg['T_READ_PS']}",
        f"  T_WRITE_PS                 = {cfg['T_WRITE_PS']}",
        f"  READ_LATENCY_CYCLES        = {cfg['READ_LATENCY_CYCLES']}",
        f"  WRITE_LATENCY_CYCLES       = {cfg['WRITE_LATENCY_CYCLES']}",
        f"  E_READ_PER_WORD_J          = {cfg['E_READ_PER_WORD_J']:.6e}",
        f"  E_WRITE_PER_WORD_J         = {cfg['E_WRITE_PER_WORD_J']:.6e}",
        f"  E_WRITE_FULL_ARRAY_J       = {cfg['E_WRITE_FULL_ARRAY_J']:.6e}",
        f"  LEAKAGE_POWER_W            = {cfg['LEAKAGE_POWER_W']:.6e}",
        f"  CACHE_NUM_LINES            = {cfg['CACHE_NUM_LINES']}",
        f"  MISS_PENALTY_CYCLES        = {cfg['MISS_PENALTY_CYCLES']}",
        f"  WRITE_ENERGY_MODE          = {cfg['WRITE_ENERGY_MODE']}",
        f"  TOTAL_MACRO_AREA_UM2       = {cfg['TOTAL_MACRO_AREA_UM2']:.6f}",
    ]
    return "\n".join(lines)


def config_as_json(config: Optional[Mapping[str, Any]] = None) -> str:
    cfg = load_effective_config() if config is None else dict(config)
    return json.dumps(cfg, indent=2, sort_keys=True)


if __name__ == "__main__":
    effective = load_effective_config()
    if "--json" in os.sys.argv:
        print(config_as_json(effective))
    else:
        print(format_config_summary(effective))
