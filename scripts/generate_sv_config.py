#!/usr/bin/env python3
"""Generate rtl/sram_config_pkg.sv from the root cadence_config.py source of truth."""

from __future__ import annotations

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import cadence_config  # noqa: E402


def _fmt_real(value: float) -> str:
    numeric = float(value)
    if numeric == 0.0:
        return "0.0"
    if abs(numeric) < 1e-3 or abs(numeric) >= 1e6:
        mantissa, exponent = f"{numeric:.12e}".split("e")
        mantissa = mantissa.rstrip("0").rstrip(".")
        return f"{mantissa}e{int(exponent)}"
    text = f"{numeric:.12f}".rstrip("0").rstrip(".")
    if "." not in text:
        text += ".0"
    return text


def _fmt_str(value: str) -> str:
    return '"' + value.replace('"', '\\"') + '"'


def render_package() -> str:
    cfg = cadence_config.load_effective_config()
    lines = [
        "// -----------------------------------------------------------------------------",
        "// Auto-generated from cadence_config.py.",
        "// Edit cadence_config.py at the project root, then rerun this generator.",
        "// -----------------------------------------------------------------------------",
        "",
        "package sram_config_pkg;",
        "",
        "  // Required Cadence metrics to eventually measure",
    ]
    for idx, metric in enumerate(cadence_config.REQUIRED_CADENCE_METRICS_TO_COLLECT, start=1):
        lines.append(f"  // {idx}. {metric}")
    lines.extend(
        [
            "",
            "  function integer ceil_ps_to_cycles(input real delay_ps, input real clk_period_ps);",
            "    begin",
            "      if (delay_ps <= 0.0) begin",
            "        ceil_ps_to_cycles = 0;",
            "      end else begin",
            "        ceil_ps_to_cycles = $rtoi($ceil(delay_ps / clk_period_ps));",
            "        if (ceil_ps_to_cycles < 1) begin",
            "          ceil_ps_to_cycles = 1;",
            "        end",
            "      end",
            "    end",
            "  endfunction",
            "",
            "  // Cadence measured anchors",
            f"  localparam real CLK_PERIOD_PS = {_fmt_real(cfg['CLK_PERIOD_PS'])};",
            f"  localparam real T_READ_FALL_PS = {_fmt_real(cfg['T_READ_FALL_PS'])};",
            f"  localparam real T_READ_RISE_PS = {_fmt_real(cfg['T_READ_RISE_PS'])};",
            f"  localparam real T_WRITE_FALL_PS = {_fmt_real(cfg['T_WRITE_FALL_PS'])};",
            f"  localparam real T_WRITE_RISE_PS = {_fmt_real(cfg['T_WRITE_RISE_PS'])};",
            f"  localparam real MEASURED_WRITE_POWER_W = {_fmt_real(cfg['MEASURED_WRITE_POWER_W'])};",
            f"  localparam integer WRITE_MEAS_CYCLES = {int(cfg['WRITE_MEAS_CYCLES'])};",
            f"  localparam integer WRITE_MEAS_FULL_ARRAY_OPS = {int(cfg['WRITE_MEAS_FULL_ARRAY_OPS'])};",
            "",
            "  // Placeholder estimates awaiting future Cadence data",
            f"  localparam real READ_ENERGY_SCALE = {_fmt_real(cfg['READ_ENERGY_SCALE'])};",
            f"  localparam real LEAKAGE_SCALE = {_fmt_real(cfg['LEAKAGE_SCALE'])};",
            f"  localparam real BITCELL_AREA_UM2 = {_fmt_real(cfg['BITCELL_AREA_UM2'])};",
            f"  localparam real PERIPHERY_AREA_UM2 = {_fmt_real(cfg['PERIPHERY_AREA_UM2'])};",
            f"  localparam real TOTAL_MACRO_AREA_UM2 = {_fmt_real(cfg['TOTAL_MACRO_AREA_UM2'])};",
            "",
            "  // Visible subsystem configuration knobs",
            f"  localparam integer ADDR_WIDTH = {int(cfg['ADDR_WIDTH'])};",
            f"  localparam integer DATA_WIDTH = {int(cfg['DATA_WIDTH'])};",
            f"  localparam integer SRAM_NUM_WORDS = {int(cfg['SRAM_NUM_WORDS'])};",
            f"  localparam integer CACHE_NUM_LINES = {int(cfg['CACHE_NUM_LINES'])};",
            f"  localparam integer MISS_PENALTY_CYCLES = {int(cfg['MISS_PENALTY_CYCLES'])};",
            f"  localparam string WRITE_ENERGY_MODE = {_fmt_str(cfg['WRITE_ENERGY_MODE'])};",
            "",
            "  // Derived timing",
            f"  localparam real T_READ_PS = {_fmt_real(cfg['T_READ_PS'])};",
            f"  localparam real T_WRITE_PS = {_fmt_real(cfg['T_WRITE_PS'])};",
            f"  localparam integer READ_LATENCY_CYCLES = {int(cfg['READ_LATENCY_CYCLES'])};",
            f"  localparam integer WRITE_LATENCY_CYCLES = {int(cfg['WRITE_LATENCY_CYCLES'])};",
            "",
            "  // Derived energy estimates",
            f"  localparam real MEASUREMENT_WINDOW_S = {_fmt_real(cfg['MEASUREMENT_WINDOW_S'])};",
            f"  localparam real TOTAL_MEASURED_WRITE_ENERGY_J = {_fmt_real(cfg['TOTAL_MEASURED_WRITE_ENERGY_J'])};",
            f"  localparam real E_WRITE_FULL_ARRAY_J = {_fmt_real(cfg['E_WRITE_FULL_ARRAY_J'])};",
            f"  localparam real E_WRITE_PER_WORD_J = {_fmt_real(cfg['E_WRITE_PER_WORD_J'])};",
            f"  localparam real E_READ_PER_WORD_J = {_fmt_real(cfg['E_READ_PER_WORD_J'])};",
            f"  localparam real LEAKAGE_POWER_W = {_fmt_real(cfg['LEAKAGE_POWER_W'])};",
            f"  localparam real LEAKAGE_ENERGY_PER_CYCLE_J = {_fmt_real(cfg['LEAKAGE_ENERGY_PER_CYCLE_J'])};",
            f"  localparam integer E_WRITE_FULL_ARRAY_AJ = {int(cfg['E_WRITE_FULL_ARRAY_AJ'])};",
            f"  localparam integer E_WRITE_PER_WORD_AJ = {int(cfg['E_WRITE_PER_WORD_AJ'])};",
            f"  localparam integer E_READ_PER_WORD_AJ = {int(cfg['E_READ_PER_WORD_AJ'])};",
            f"  localparam integer LEAKAGE_ENERGY_PER_CYCLE_AJ = {int(cfg['LEAKAGE_ENERGY_PER_CYCLE_AJ'])};",
            f"  localparam integer WRITE_ENERGY_MODE_IS_PER_WORD = {int(cfg['WRITE_ENERGY_MODE_IS_PER_WORD'])};",
            f"  localparam integer WRITE_ENERGY_MODE_IS_FULL_ARRAY = {int(cfg['WRITE_ENERGY_MODE_IS_FULL_ARRAY'])};",
            "",
            "  // Derived cache geometry",
            f"  localparam integer SRAM_ADDR_WIDTH = {int(cfg['SRAM_ADDR_WIDTH'])};",
            f"  localparam integer CACHE_INDEX_BITS = {int(cfg['CACHE_INDEX_BITS'])};",
            f"  localparam integer NATURAL_CACHE_TAG_BITS = {int(cfg['NATURAL_CACHE_TAG_BITS'])};",
            f"  localparam integer CACHE_TAG_WIDTH = {int(cfg['CACHE_TAG_WIDTH'])};",
            f"  localparam integer HIT_TIME_APPROX_CYCLES = {int(cfg['HIT_TIME_APPROX_CYCLES'])};",
            "",
            "endpackage",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    output_path = ROOT / "rtl" / "sram_config_pkg.sv"
    output_path.write_text(render_package(), encoding="utf-8")
    print(f"Generated {output_path}")


if __name__ == "__main__":
    main()
