from __future__ import annotations

import cocotb

from tests.reference_model import DirectMappedCacheReference
from tests.utils import (
    effective_config,
    read_word,
    reset_dut,
    snapshot_counters,
    start_clock,
    write_word,
)


@cocotb.test()
async def basic_functionality_and_writeback(dut):
    cfg = effective_config()
    await start_clock(dut, period_ns=float(cfg["CLK_PERIOD_PS"]) / 1000.0)
    await reset_dut(dut)

    reference = DirectMappedCacheReference(cfg)

    expected = reference.access(False, 3)
    first_read = await read_word(dut, 3)
    assert first_read.response_data == expected.read_data
    assert first_read.latency_cycles >= int(cfg["MISS_PENALTY_CYCLES"])

    expected = reference.access(False, 3)
    second_read = await read_word(dut, 3)
    assert second_read.response_data == expected.read_data
    assert second_read.latency_cycles >= int(cfg["READ_LATENCY_CYCLES"])
    assert second_read.latency_cycles < first_read.latency_cycles

    reference.access(True, 3, 0x5)
    write_resp = await write_word(dut, 3, 0x5)
    assert write_resp.latency_cycles >= int(cfg["WRITE_LATENCY_CYCLES"])

    expected = reference.access(False, 3)
    readback = await read_word(dut, 3)
    assert readback.response_data == 0x5
    assert readback.response_data == expected.read_data

    expected = reference.access(False, 11)
    evicting_read = await read_word(dut, 11)
    assert evicting_read.response_data == expected.read_data

    expected = reference.access(False, 3)
    post_evict_read = await read_word(dut, 3)
    assert post_evict_read.response_data == 0x5
    assert post_evict_read.response_data == expected.read_data

    counters = snapshot_counters(dut)
    for key, expected_value in reference.counters.items():
        assert counters[key] == expected_value, f"{key} mismatch: {counters[key]} != {expected_value}"

    assert counters["backing_write_count"] >= 1
    assert int(dut.ready.value) == 1


def test_basic_functionality() -> None:
    from tests.utils import run_cocotb_sim

    run_cocotb_sim("tests.test_basic_functionality")
