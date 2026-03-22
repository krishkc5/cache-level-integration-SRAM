from __future__ import annotations

import cocotb

from tests.reference_model import DirectMappedCacheReference
from tests.utils import (
    build_summary,
    compute_expected_energy_from_counts,
    effective_config,
    issue_request,
    pretty_print_summary,
    reset_dut,
    snapshot_counters,
    start_clock,
)


@cocotb.test()
async def cache_metrics_and_energy_consistency(dut):
    cfg = effective_config()
    await start_clock(dut, period_ns=float(cfg["CLK_PERIOD_PS"]) / 1000.0)
    await reset_dut(dut)

    reference = DirectMappedCacheReference(cfg)
    operations = [
        (False, 0, 0),
        (False, 0, 0),
        (True, 0, 0x6),
        (False, 8, 0),
        (False, 0, 0),
        (True, 8, 0x2),
        (False, 8, 0),
    ]

    latencies = []
    snapshots = [snapshot_counters(dut)]

    for write, addr, data in operations:
        expected = reference.access(write, addr, data)
        result = await issue_request(dut, write, addr, data)
        latencies.append(result.latency_cycles)
        if not write:
            assert result.response_data == expected.read_data
        snapshots.append(snapshot_counters(dut))

    metrics = snapshots[-1]
    for key, expected_value in reference.counters.items():
        assert metrics[key] == expected_value, f"{key} mismatch: {metrics[key]} != {expected_value}"

    assert metrics["sram_read_count"] == metrics["total_accesses"]
    assert metrics["sram_write_count"] == (
        metrics["read_misses"] + metrics["write_hits"] + metrics["write_misses"]
    )
    assert metrics["backing_write_count"] >= 1

    for previous, current in zip(snapshots, snapshots[1:]):
        assert current["sram_dynamic_read_energy_aj"] >= previous["sram_dynamic_read_energy_aj"]
        assert current["sram_dynamic_write_energy_aj"] >= previous["sram_dynamic_write_energy_aj"]
        assert current["sram_leakage_energy_aj"] >= previous["sram_leakage_energy_aj"]
        assert current["sram_total_energy_aj"] >= previous["sram_total_energy_aj"]

    expected_energy = compute_expected_energy_from_counts(metrics, cfg)
    assert metrics["sram_dynamic_read_energy_aj"] == expected_energy["dynamic_read_energy_aj"]
    assert metrics["sram_dynamic_write_energy_aj"] == expected_energy["dynamic_write_energy_aj"]
    assert metrics["sram_leakage_energy_aj"] == expected_energy["leakage_energy_aj"]
    assert metrics["sram_total_energy_aj"] == expected_energy["total_energy_aj"]

    summary = build_summary("metrics_pattern", metrics, latencies, cfg)
    dut._log.info(pretty_print_summary(summary))


def test_cache_metrics() -> None:
    from tests.utils import run_cocotb_sim

    run_cocotb_sim("tests.test_cache_metrics")
