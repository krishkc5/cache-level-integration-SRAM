from __future__ import annotations

import os
from pathlib import Path

import cocotb

from tests.reference_model import DirectMappedCacheReference
from tests.utils import (
    DEFAULT_RESULTS_CSV,
    WORKLOAD_BUILDERS,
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
async def workload_suite(dut):
    cfg = effective_config()
    await start_clock(dut, period_ns=float(cfg["CLK_PERIOD_PS"]) / 1000.0)

    results_path = Path(os.getenv("WORKLOAD_RESULTS_CSV", str(DEFAULT_RESULTS_CSV)))
    if results_path.exists():
        results_path.unlink()

    num_ops = int(os.getenv("WORKLOAD_OPS", "32"))
    for workload_name in WORKLOAD_BUILDERS:
        await reset_dut(dut)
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


def test_workloads() -> None:
    from tests.utils import run_cocotb_sim

    run_cocotb_sim("tests.test_workloads")
