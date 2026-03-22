from __future__ import annotations

import csv
import hashlib
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from random import Random
from typing import Dict, List, Mapping, Optional, Sequence

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge
from cocotb_test.simulator import run


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import cadence_config  # noqa: E402


RTL_SOURCES = [
    ROOT / "rtl" / "sram_config_pkg.sv",
    ROOT / "rtl" / "sram16x4_model.sv",
    ROOT / "rtl" / "backing_memory_model.sv",
    ROOT / "rtl" / "direct_mapped_cache.sv",
    ROOT / "rtl" / "memory_subsystem_top.sv",
]

DEFAULT_RESULTS_CSV = ROOT / "results" / "workload_results.csv"
DEFAULT_SWEEP_RESULTS_CSV = ROOT / "results" / "parameter_sweep_results.csv"


@dataclass
class Operation:
    write: bool
    addr: int
    data: int = 0


@dataclass
class TransactionResult:
    latency_cycles: int
    response_data: int


def merged_env(extra_env: Optional[Mapping[str, object]] = None) -> Dict[str, str]:
    env = dict(os.environ)
    if extra_env:
        for key, value in extra_env.items():
            env[key] = str(value)
    return env


def effective_config(extra_env: Optional[Mapping[str, object]] = None) -> Dict[str, object]:
    env = merged_env(extra_env)
    return cadence_config.load_effective_config(env=env)


def ensure_generated_sv_config(extra_env: Optional[Mapping[str, object]] = None) -> Dict[str, object]:
    env = merged_env(extra_env)
    subprocess.check_call([sys.executable, str(ROOT / "scripts" / "generate_sv_config.py")], env=env)
    return cadence_config.load_effective_config(env=env)


def run_cocotb_sim(test_module: str, extra_env: Optional[Mapping[str, object]] = None) -> None:
    env = merged_env(extra_env)
    ensure_generated_sv_config(env)

    relevant_env = {}
    if extra_env:
        relevant_env = {key: str(value) for key, value in extra_env.items()}
    build_hash = hashlib.md5(repr(sorted(relevant_env.items())).encode("utf-8")).hexdigest()[:8]
    sim_build = ROOT / "sim_build" / f"{test_module.replace('.', '_')}_{build_hash}"

    run(
        verilog_sources=[str(path) for path in RTL_SOURCES],
        toplevel="memory_subsystem_top",
        module=test_module,
        sim_build=str(sim_build),
        simulator=env.get("SIM", "icarus"),
        compile_args=["-g2012"],
        extra_env=env,
    )


async def start_clock(dut, period_ns: float = 1.0) -> None:
    cocotb.start_soon(Clock(dut.clk, period_ns, unit="ns").start())


async def reset_dut(dut, cycles: int = 5) -> None:
    dut.req_valid.value = 0
    dut.req_write.value = 0
    dut.addr.value = 0
    dut.wdata.value = 0
    dut.rst_n.value = 0
    for _ in range(cycles):
        await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)


async def issue_request(dut, write: bool, addr: int, data: int = 0) -> TransactionResult:
    while int(dut.ready.value) == 0:
        await RisingEdge(dut.clk)

    dut.req_valid.value = 1
    dut.req_write.value = int(write)
    dut.addr.value = addr
    dut.wdata.value = data
    await RisingEdge(dut.clk)
    accept_cycle = int(dut.cycle_count.value)

    dut.req_valid.value = 0
    dut.req_write.value = 0

    while True:
        await RisingEdge(dut.clk)
        if int(dut.resp_valid.value):
            response_cycle = int(dut.cycle_count.value)
            return TransactionResult(
                latency_cycles=response_cycle - accept_cycle,
                response_data=int(dut.rdata.value),
            )


async def write_word(dut, addr: int, data: int) -> TransactionResult:
    return await issue_request(dut, True, addr, data)


async def read_word(dut, addr: int) -> TransactionResult:
    return await issue_request(dut, False, addr, 0)


def snapshot_counters(dut) -> Dict[str, int]:
    fields = [
        "total_accesses",
        "total_reads",
        "total_writes",
        "cache_hits",
        "cache_misses",
        "read_hits",
        "write_hits",
        "read_misses",
        "write_misses",
        "cycle_count",
        "stall_cycle_count",
        "sram_read_count",
        "sram_write_count",
        "sram_idle_cycle_count",
        "sram_dynamic_read_energy_aj",
        "sram_dynamic_write_energy_aj",
        "sram_leakage_energy_aj",
        "sram_total_energy_aj",
        "backing_read_count",
        "backing_write_count",
        "backing_idle_cycle_count",
    ]
    return {name: int(getattr(dut, name).value) for name in fields}


def delta_counters(before: Mapping[str, int], after: Mapping[str, int]) -> Dict[str, int]:
    return {key: after[key] - before[key] for key in before}


def aJ_to_J(value_aj: int) -> float:
    return value_aj * 1e-18


def compute_expected_energy_from_counts(
    metrics: Mapping[str, int], config: Mapping[str, object]
) -> Dict[str, int]:
    write_increment = (
        int(config["E_WRITE_PER_WORD_AJ"])
        if int(config["WRITE_ENERGY_MODE_IS_PER_WORD"])
        else int(config["E_WRITE_FULL_ARRAY_AJ"])
    )
    dynamic_read = metrics["sram_read_count"] * int(config["E_READ_PER_WORD_AJ"])
    dynamic_write = metrics["sram_write_count"] * write_increment
    leakage = metrics["sram_idle_cycle_count"] * int(config["LEAKAGE_ENERGY_PER_CYCLE_AJ"])
    return {
        "dynamic_read_energy_aj": dynamic_read,
        "dynamic_write_energy_aj": dynamic_write,
        "leakage_energy_aj": leakage,
        "total_energy_aj": dynamic_read + dynamic_write + leakage,
    }


def safe_rate(num: int, den: int) -> float:
    return 0.0 if den == 0 else float(num) / float(den)


def build_summary(
    workload_name: str,
    metrics: Mapping[str, int],
    latencies: Sequence[int],
    config: Mapping[str, object],
) -> Dict[str, object]:
    total_requests = int(metrics["total_accesses"])
    hit_rate = safe_rate(metrics["cache_hits"], total_requests)
    miss_rate = safe_rate(metrics["cache_misses"], total_requests)
    read_hit_rate = safe_rate(metrics["read_hits"], metrics["total_reads"])
    write_hit_rate = safe_rate(metrics["write_hits"], metrics["total_writes"])
    total_cycles = int(metrics["cycle_count"])
    stall_cycles = int(metrics["stall_cycle_count"])
    avg_cycles = safe_rate(total_cycles, total_requests)
    simulated_amat = safe_rate(sum(latencies), len(latencies))
    amat_formula = float(config["HIT_TIME_APPROX_CYCLES"]) + (
        miss_rate * float(config["MISS_PENALTY_CYCLES"])
    )

    summary = {
        "workload": workload_name,
        "workload_name": workload_name,
        "total_requests": total_requests,
        "total_reads": int(metrics["total_reads"]),
        "total_writes": int(metrics["total_writes"]),
        "cache_hits": int(metrics["cache_hits"]),
        "cache_misses": int(metrics["cache_misses"]),
        "hits": int(metrics["cache_hits"]),
        "misses": int(metrics["cache_misses"]),
        "hit_rate": hit_rate,
        "miss_rate": miss_rate,
        "read_hit_rate": read_hit_rate,
        "write_hit_rate": write_hit_rate,
        "total_cycles": total_cycles,
        "stall_cycles": stall_cycles,
        "avg_cycles_per_request": avg_cycles,
        "average_cycles_per_request": avg_cycles,
        "amat_cycles": simulated_amat,
        "AMAT_cycles": simulated_amat,
        "amat_formula_cycles": amat_formula,
        "amat_formula_delta_cycles": simulated_amat - amat_formula,
        "dynamic_read_energy_J": aJ_to_J(int(metrics["sram_dynamic_read_energy_aj"])),
        "dynamic_write_energy_J": aJ_to_J(int(metrics["sram_dynamic_write_energy_aj"])),
        "leakage_energy_J": aJ_to_J(int(metrics["sram_leakage_energy_aj"])),
        "total_energy_J": aJ_to_J(int(metrics["sram_total_energy_aj"])),
        "throughput_req_per_cycle": safe_rate(total_requests, total_cycles),
        "clk_period_ps": float(config["CLK_PERIOD_PS"]),
        "read_latency_cycles": int(config["READ_LATENCY_CYCLES"]),
        "write_latency_cycles": int(config["WRITE_LATENCY_CYCLES"]),
        "effective_sram_read_latency_cycles": int(config["READ_LATENCY_CYCLES"]),
        "effective_sram_write_latency_cycles": int(config["WRITE_LATENCY_CYCLES"]),
        "miss_penalty_cycles": int(config["MISS_PENALTY_CYCLES"]),
        "cache_num_lines": int(config["CACHE_NUM_LINES"]),
        "cache_organization": "direct_mapped",
        "write_energy_mode": str(config["WRITE_ENERGY_MODE"]),
        "read_energy_scale": float(config["READ_ENERGY_SCALE"]),
        "t_read_fall_ps": float(config["T_READ_FALL_PS"]),
        "t_read_rise_ps": float(config["T_READ_RISE_PS"]),
        "t_write_fall_ps": float(config["T_WRITE_FALL_PS"]),
        "t_write_rise_ps": float(config["T_WRITE_RISE_PS"]),
        "e_read_per_word_J": float(config["E_READ_PER_WORD_J"]),
        "e_write_per_word_J": float(config["E_WRITE_PER_WORD_J"]),
        "e_write_full_array_J": float(config["E_WRITE_FULL_ARRAY_J"]),
        "leakage_power_W": float(config["LEAKAGE_POWER_W"]),
        "total_macro_area_um2": float(config["TOTAL_MACRO_AREA_UM2"]),
        "amat_formula_note": str(config["AMAT_FORMULA_NOTES"]),
    }
    return summary


def pretty_print_summary(summary: Mapping[str, object]) -> str:
    lines = [
        f"Workload: {summary['workload']}",
        (
            "  requests={total_requests} reads={total_reads} writes={total_writes} "
            "hits={cache_hits} misses={cache_misses}"
        ).format(**summary),
        (
            "  hit_rate={hit_rate:.3f} miss_rate={miss_rate:.3f} "
            "read_hit_rate={read_hit_rate:.3f} write_hit_rate={write_hit_rate:.3f}"
        ).format(**summary),
        (
            "  total_cycles={total_cycles} stall_cycles={stall_cycles} "
            "avg_cycles_per_request={avg_cycles_per_request:.3f}"
        ).format(**summary),
        (
            "  simulated_amat={amat_cycles:.3f} formula_amat={amat_formula_cycles:.3f} "
            "delta={amat_formula_delta_cycles:.3f}"
        ).format(**summary),
        (
            "  energy[J]: read={dynamic_read_energy_J:.6e} "
            "write={dynamic_write_energy_J:.6e} leakage={leakage_energy_J:.6e} "
            "total={total_energy_J:.6e}"
        ).format(**summary),
        (
            "  cfg: lines={cache_num_lines} miss_penalty={miss_penalty_cycles} "
            "clk_ps={clk_period_ps:.1f} write_mode={write_energy_mode} "
            "read_scale={read_energy_scale:.3f}"
        ).format(**summary),
    ]
    return "\n".join(lines)


def append_summary_csv(path: Path, summary: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    row = dict(summary)
    row["amat_formula_note"] = str(summary["amat_formula_note"])
    write_header = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row.keys()))
        if write_header:
            writer.writeheader()
        writer.writerow(row)


def sequential_reads(num_ops: int, addr_space: int = 16) -> List[Operation]:
    return [Operation(write=False, addr=(idx % addr_space), data=0) for idx in range(num_ops)]


def sequential_writes(num_ops: int, addr_space: int = 16) -> List[Operation]:
    return [
        Operation(write=True, addr=(idx % addr_space), data=((idx * 3) + 1) & 0xF)
        for idx in range(num_ops)
    ]


def random_mixed(num_ops: int, addr_space: int = 16, seed: int = 13) -> List[Operation]:
    rand = Random(seed)
    ops: List[Operation] = []
    for _ in range(num_ops):
        addr = rand.randrange(addr_space)
        write = bool(rand.randrange(2))
        data = rand.randrange(1 << 4)
        ops.append(Operation(write=write, addr=addr, data=data))
    return ops


def strided_access(num_ops: int, stride: int = 3, addr_space: int = 16) -> List[Operation]:
    ops: List[Operation] = []
    addr = 0
    for idx in range(num_ops):
        ops.append(Operation(write=bool(idx & 1), addr=addr, data=((addr + idx) * 5) & 0xF))
        addr = (addr + stride) % addr_space
    return ops


def locality_heavy_hotset(
    num_ops: int,
    hotset: Sequence[int] = (0, 1, 2, 3),
    addr_space: int = 16,
    seed: int = 37,
) -> List[Operation]:
    rand = Random(seed)
    ops: List[Operation] = []
    for idx in range(num_ops):
        if rand.random() < 0.8:
            addr = hotset[rand.randrange(len(hotset))]
        else:
            addr = rand.randrange(addr_space)
        write = rand.random() < 0.35
        data = ((addr << 1) + idx) & 0xF
        ops.append(Operation(write=write, addr=addr, data=data))
    return ops


def write_then_readback(num_ops: int, addr_space: int = 16) -> List[Operation]:
    ops: List[Operation] = []
    last_written = {}
    for idx in range(num_ops):
        pair_index = (idx // 2) % addr_space
        data = ((pair_index * 7) + idx + 3) & 0xF
        if idx % 2 == 0:
            last_written[pair_index] = data
            ops.append(Operation(write=True, addr=pair_index, data=data))
        else:
            ops.append(Operation(write=False, addr=pair_index, data=last_written[pair_index]))
    return ops


WORKLOAD_BUILDERS = {
    "sequential_reads": sequential_reads,
    "sequential_writes": sequential_writes,
    "random_mixed": random_mixed,
    "strided_access": strided_access,
    "locality_heavy_hotset": locality_heavy_hotset,
    "write_then_readback": write_then_readback,
}


def build_workload(name: str, num_ops: int) -> List[Operation]:
    if name not in WORKLOAD_BUILDERS:
        raise KeyError(f"Unknown workload '{name}'")
    return WORKLOAD_BUILDERS[name](num_ops)


async def run_workload(dut, workload_name: str, ops: Sequence[Operation], reference) -> Dict[str, object]:
    config = effective_config()
    before = snapshot_counters(dut)
    latencies: List[int] = []

    for op in ops:
        expected = reference.access(op.write, op.addr, op.data)
        result = await issue_request(dut, op.write, op.addr, op.data)
        latencies.append(result.latency_cycles)

        if not op.write:
            assert (
                result.response_data == expected.read_data
            ), f"Read mismatch at addr {op.addr}: expected {expected.read_data}, saw {result.response_data}"

    after = snapshot_counters(dut)
    metrics = delta_counters(before, after)
    summary = build_summary(workload_name, metrics, latencies, config)
    return {
        "metrics": metrics,
        "latencies": latencies,
        "summary": summary,
    }
