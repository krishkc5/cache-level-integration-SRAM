from __future__ import annotations

import os
from pathlib import Path

import cocotb

from tests.reference_model import DirectMappedCacheReference
from tests.utils import (
    DEFAULT_SWEEP_RESULTS_CSV,
    append_summary_csv,
    build_workload,
    compute_expected_energy_from_counts,
    effective_config,
    pretty_print_summary,
    reset_dut,
    run_workload,
    start_clock,
)


@cocotb.test()
async def parameter_sweep_workload(dut):
    cfg = effective_config()
    await start_clock(dut, period_ns=float(cfg["CLK_PERIOD_PS"]) / 1000.0)
    await reset_dut(dut)

    workload_name = os.getenv("SWEEP_WORKLOAD", "random_mixed")
    num_ops = int(os.getenv("WORKLOAD_OPS", "32"))
    results_path = Path(os.getenv("SWEEP_RESULTS_CSV", str(DEFAULT_SWEEP_RESULTS_CSV)))

    reference = DirectMappedCacheReference(cfg)
    ops = build_workload(workload_name, num_ops)
    result = await run_workload(dut, workload_name, ops, reference)

    for key, expected_value in reference.counters.items():
        assert result["metrics"][key] == expected_value, (
            f"{workload_name}: {key} mismatch "
            f"{result['metrics'][key]} != {expected_value}"
        )

    expected_energy = compute_expected_energy_from_counts(result["metrics"], cfg)
    assert result["metrics"]["sram_dynamic_read_energy_aj"] == expected_energy["dynamic_read_energy_aj"]
    assert result["metrics"]["sram_dynamic_write_energy_aj"] == expected_energy["dynamic_write_energy_aj"]
    assert result["metrics"]["sram_leakage_energy_aj"] == expected_energy["leakage_energy_aj"]
    assert result["metrics"]["sram_total_energy_aj"] == expected_energy["total_energy_aj"]

    append_summary_csv(results_path, result["summary"])
    dut._log.info(pretty_print_summary(result["summary"]))


def test_parameter_sweep() -> None:
    from tests.utils import run_cocotb_sim

    run_cocotb_sim("tests.test_parameter_sweeps")
