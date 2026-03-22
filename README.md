# Cadence-Informed SRAM Memory Subsystem

## Project Overview

This project models a Cadence-characterized 16-word by 4-bit SRAM macro inside a small RTL memory subsystem, then evaluates cache and memory behavior with cocotb workloads at the system level.

The flow is intentionally split across two abstraction levels:

- Cadence provides macro-level timing, power, and future area/leakage anchors.
- SystemVerilog models the SRAM, cache, and memory subsystem behavior in cycles.
- cocotb and Python drive workload-level verification, metric extraction, and parameter sweeps.

This is not a transistor-accurate SRAM simulation inside RTL. The Cadence data anchors an architectural model that can run many accesses quickly and report hit rate, miss rate, AMAT, cycles, stalls, throughput, and estimated SRAM energy.

## Why Cadence and RTL Are Combined

Cadence is the right place to obtain physically meaningful SRAM macro measurements such as read timing, write timing, write energy, leakage, and area. RTL is the right place to study system behavior over long traces and repeated workloads.

Combining them gives a useful design loop:

1. Measure macro-level timing and energy in Cadence.
2. Convert those measurements into cache-visible cycle latency and access energy.
3. Run workload-driven RTL simulation to see how those macro properties affect hit rate, AMAT, total cycles, and total estimated energy.
4. Replace placeholder values with future Cadence measurements without restructuring the testbench or RTL.

## Top-Level Configuration

The single most important file in this repository is:

- `cadence_config.py`

This file is the single source of truth for:

1. Cadence measured metrics
2. Placeholder estimated metrics for values not yet measured
3. Derived metrics used by RTL
4. Cache and subsystem configuration values

The generated RTL package:

- `rtl/sram_config_pkg.sv`

is derived from `cadence_config.py` by:

- `python3 scripts/generate_sv_config.py`

Edit `cadence_config.py` first whenever new Cadence measurements are available.

## Directory Structure

```text
cadence_informed_sram_subsystem/
├── README.md
├── Makefile
├── requirements.txt
├── cadence_config.py
├── rtl/
│   ├── sram_config_pkg.sv
│   ├── sram16x4_model.sv
│   ├── backing_memory_model.sv
│   ├── direct_mapped_cache.sv
│   └── memory_subsystem_top.sv
├── tests/
│   ├── reference_model.py
│   ├── utils.py
│   ├── test_basic_functionality.py
│   ├── test_cache_metrics.py
│   ├── test_workloads.py
│   └── test_parameter_sweeps.py
├── scripts/
│   ├── generate_sv_config.py
│   ├── generate_plots.py
│   ├── run_all.sh
│   └── run_sweeps.py
└── results/
    ├── plots/
    │   └── *.png
    ├── workload_results.csv
    └── parameter_sweep_results.csv
```

## Cadence Measured Values Currently Available

Measured values from Cadence for the 16x4 SRAM macro:

- `t_read_fall_ps  = 121.1`
- `t_read_rise_ps  = 118.9`
- `t_write_fall_ps = 45.2`
- `t_write_rise_ps = 137.5`

Measured write-power note currently encoded in the model:

- Average write power during the Cadence measurement window: `35.2 uW`
- Measurement window: `4 cycles`
- Number of full-array write operations represented by that window: `2`

The default visible config values in `cadence_config.py` are:

```python
CLK_PERIOD_PS = 1000.0

T_READ_FALL_PS = 121.1
T_READ_RISE_PS = 118.9
T_WRITE_FALL_PS = 45.2
T_WRITE_RISE_PS = 137.5

MEASURED_WRITE_POWER_W = 35.2e-6
WRITE_MEAS_CYCLES = 4
WRITE_MEAS_FULL_ARRAY_OPS = 2

READ_ENERGY_SCALE = 0.5
LEAKAGE_SCALE = 1.0

ADDR_WIDTH = 4
DATA_WIDTH = 4
SRAM_NUM_WORDS = 16

CACHE_NUM_LINES = 8
MISS_PENALTY_CYCLES = 20

WRITE_ENERGY_MODE = "per_word"
```

## Cadence Metrics Still Needed

The current model still uses placeholders for:

- `E_READ_PER_WORD_J`
- direct per-word write energy as a direct Cadence measurement
- `LEAKAGE_POWER_W`
- full macro area
- periphery area

The current RTL and cocotb flow is already wired so these can be replaced directly in `cadence_config.py` without changing module interfaces or test structure.

## Cadence measurements to collect next

Required Cadence metrics to eventually measure:

1. `t_read_fall_ps`
2. `t_read_rise_ps`
3. `t_write_fall_ps`
4. `t_write_rise_ps`
5. `E_read_per_word_J` or `E_read_per_access_J`
6. `E_write_per_word_J` or `E_write_per_access_J`
7. `leakage_power_W` for idle macro
8. full macro area in square microns, including periphery if possible
9. optional separate bitcell area and periphery area
10. optional read energy and write energy under different activity patterns
11. optional area and timing at different corners or supply voltages

The most valuable next measurements for improving system-level fidelity are:

- direct Cadence read energy
- direct Cadence write energy per access
- idle leakage power
- full macro area including periphery

Those four values most directly improve the reported total energy and silicon cost estimates.

## Placeholder Estimation Rules

The current model implements the requested default estimation rules exactly in `cadence_config.py`.

### A. Effective Read and Write Timing

```text
T_READ_PS  = max(t_read_fall_ps,  t_read_rise_ps)
T_WRITE_PS = max(t_write_fall_ps, t_write_rise_ps)
```

With the current Cadence inputs:

- `T_READ_PS  = 121.1 ps`
- `T_WRITE_PS = 137.5 ps`

### B. Clock Period

```text
CLK_PERIOD_PS = 1000.0
```

This corresponds to a default 1 GHz subsystem clock.

### C. Timing to Integer Cycle Latency

```text
READ_LATENCY_CYCLES  = max(1, ceil(T_READ_PS  / CLK_PERIOD_PS))
WRITE_LATENCY_CYCLES = max(1, ceil(T_WRITE_PS / CLK_PERIOD_PS))
```

With the current default clock:

- `READ_LATENCY_CYCLES  = 1`
- `WRITE_LATENCY_CYCLES = 1`

### D. Write Energy Estimation

The measured `35.2 uW` is interpreted as average power over the full Cadence measurement window:

```text
measurement_window_s = WRITE_MEAS_CYCLES * CLK_PERIOD_PS * 1e-12
total_measured_write_energy_J = 35.2e-6 * measurement_window_s
E_WRITE_FULL_ARRAY_J = total_measured_write_energy_J / WRITE_MEAS_FULL_ARRAY_OPS
E_WRITE_PER_WORD_J   = E_WRITE_FULL_ARRAY_J / 16
```

Current default derived values:

- `E_WRITE_FULL_ARRAY_J = 7.04e-14 J`
- `E_WRITE_PER_WORD_J   = 4.4e-15 J`

`WRITE_ENERGY_MODE` is configurable:

- `"per_word"`
- `"full_array"`

### E. Read Energy Placeholder

Until Cadence read energy is measured:

```text
E_READ_PER_WORD_J = E_WRITE_PER_WORD_J * READ_ENERGY_SCALE
```

Current default:

- `READ_ENERGY_SCALE = 0.5`
- `E_READ_PER_WORD_J = 2.2e-15 J`

This is explicitly a placeholder estimate.

### F. Leakage Placeholder

Until Cadence idle leakage is measured:

```text
LEAKAGE_POWER_W = 1e-6 * LEAKAGE_SCALE
```

Current default:

- `LEAKAGE_POWER_W = 1.0e-6 W`

This is explicitly a placeholder estimate.

### G. Area Placeholder

Current visible placeholder model:

```text
BITCELL_AREA_UM2      = 6.0 * (0.022 * 0.022)
PERIPHERY_AREA_UM2    = 4.0 * BITCELL_AREA_UM2 * 16
TOTAL_MACRO_AREA_UM2  = 16 * BITCELL_AREA_UM2 + PERIPHERY_AREA_UM2
```

Current default derived value:

- `TOTAL_MACRO_AREA_UM2 = 0.23232 um^2`

This should be replaced with Cadence-derived macro area data later.

## Architecture

### 1. `cadence_config.py`

Contains:

- Cadence measured timing and write-power anchors
- placeholder estimates for read energy, leakage, and area
- derived timing and energy values
- cache and subsystem configuration knobs
- environment override support for sweeps

### 2. `rtl/sram16x4_model.sv`

Behavioral SRAM macro model with:

- internal 16x4 storage array
- Cadence-derived read and write latencies in cycles
- request/response handshake
- read, write, and idle counters
- dynamic read energy, dynamic write energy, and leakage energy counters
- configurable write-energy accounting for `"per_word"` or `"full_array"`

The energy counters are accumulated in attojoules to avoid real-valued scoreboard issues in RTL.

### 3. `rtl/backing_memory_model.sv`

Simple fixed-latency backing memory with:

- deterministic initial contents
- stored writes
- read/write counters
- idle cycle counter

### 4. `rtl/direct_mapped_cache.sv`

Direct-mapped cache subsystem with:

- parameterizable cache line count
- valid bits
- dirty bits
- tag array
- SRAM-based data array
- read and write support
- miss handling through a fixed-latency backing memory interface
- counters for accesses, hits, misses, read/write breakdown, total cycles, and stall cycles

Because the modeled cache line size is one 4-bit word, write misses can allocate directly without a backing read. Dirty evictions are written back to the backing memory model.

### 5. `rtl/memory_subsystem_top.sv`

Top-level DUT wrapper exposing:

- request interface: `req_valid`, `req_write`, `addr`, `wdata`
- response interface: `ready`, `resp_valid`, `rdata`
- cache and SRAM counters for cocotb collection

### 6. Python and cocotb testbench

`tests/utils.py` provides:

- reset and clock helpers
- single read/write transactions
- workload generators
- metric collection
- energy cross-check helpers
- CSV logging

`tests/reference_model.py` provides a software direct-mapped cache model used to cross-check functional behavior and hit/miss counters.

## Verification and Workloads

### Basic functionality checks

`tests/test_basic_functionality.py` verifies:

- reset and request/response flow
- miss then hit behavior
- write then readback behavior
- dirty eviction and writeback behavior

### Metrics checks

`tests/test_cache_metrics.py` verifies:

- counter consistency
- expected SRAM read/write access counts
- exact dynamic energy accounting from the configured placeholder model
- monotonic energy accumulation

### Workload suite

`tests/test_workloads.py` runs:

1. `sequential_reads`
2. `sequential_writes`
3. `random_mixed`
4. `strided_access`
5. `locality_heavy_hotset`
6. `write_then_readback`

Each workload reports:

- total requests
- total reads
- total writes
- cache hits
- cache misses
- hit rate
- miss rate
- read hit rate
- write hit rate
- total cycles
- stall cycles
- average cycles per request
- AMAT in cycles
- AMAT formula estimate
- estimated dynamic read energy
- estimated dynamic write energy
- estimated leakage energy
- estimated total energy
- configuration used
- Cadence anchors and placeholder values used

### Parameter sweep support

`tests/test_parameter_sweeps.py` runs one sweep case at a time, while:

- `scripts/run_sweeps.py`

automates sweeps across:

- `CACHE_NUM_LINES`
- `MISS_PENALTY_CYCLES`
- `CLK_PERIOD_PS`
- `READ_ENERGY_SCALE`
- `WRITE_ENERGY_MODE`

The default sweep matrix covers:

- `CACHE_NUM_LINES = {1, 2, 4, 8, 16}`
- `MISS_PENALTY_CYCLES = {10, 20}`
- `CLK_PERIOD_PS = {50.0, 100.0, 500.0, 1000.0}`
- `READ_ENERGY_SCALE = {0.25, 0.5}`
- `WRITE_ENERGY_MODE = {"per_word", "full_array"}`
- workloads: `random_mixed`, `locality_heavy_hotset`

That default run produces `320` sweep points.

## How to Run RTL Plus cocotb Tests

Create a local virtual environment and install dependencies:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Generate the SystemVerilog package from the root config:

```bash
python3 scripts/generate_sv_config.py
```

Run the directed and workload tests:

```bash
make test
```

Or run individual groups:

```bash
make basic
make metrics
make workloads
```

The test flow was exercised in this repository with:

- Python `3.9`
- Icarus Verilog `12.0`
- cocotb `2.0.1`
- cocotb-test `0.2.6`
- pytest `8.4.2`

## How to Run Workload Sweeps

Run the default sweep matrix:

```bash
make sweep
```

Equivalent direct command:

```bash
.venv/bin/python scripts/run_sweeps.py
```

Example smaller sweep:

```bash
.venv/bin/python scripts/run_sweeps.py \
  --ops 16 \
  --workloads random_mixed \
  --cache-lines 1 2 4 8 16 \
  --miss-penalties 10 20 \
  --clk-periods-ps 50.0 100.0 500.0 1000.0 \
  --read-energy-scales 0.25 0.5 \
  --write-energy-modes per_word full_array
```

## Generating Plots

The plotting flow reads the simulation CSV outputs directly and regenerates report-quality figures automatically after new sweeps.

Run plotting only:

```bash
make plots
```

Equivalent direct command:

```bash
.venv/bin/python scripts/generate_plots.py
```

Regenerate the full study and all plots:

```bash
make regen-all
```

Plots are written into:

- `results/plots/amat_vs_cache_size.png`
- `results/plots/energy_vs_cache_size.png`
- `results/plots/hit_rate_vs_cache_size.png`
- `results/plots/performance_vs_sram_latency.png`
- `results/plots/stall_cycles_vs_miss_penalty.png`
- `results/plots/workload_hit_rate_comparison.png`
- `results/plots/workload_amat_comparison.png`
- `results/plots/workload_energy_comparison.png`
- `results/plots/energy_breakdown_by_workload.png`

What each plot shows:

- `amat_vs_cache_size.png`: default-slice AMAT sensitivity as cache lines change
- `energy_vs_cache_size.png`: default-slice total energy sensitivity as cache lines change
- `hit_rate_vs_cache_size.png`: direct-mapped fallback plot in place of associativity
- `performance_vs_sram_latency.png`: average cycles per request versus effective SRAM read latency
- `stall_cycles_vs_miss_penalty.png`: backing-memory sensitivity through miss penalty
- `workload_*_comparison.png`: default-configuration workload comparison charts
- zero-hit workloads are still annotated numerically in the hit-rate bar chart so all workloads remain explicit
- `energy_breakdown_by_workload.png`: dynamic-read, dynamic-write, and leakage breakdown per workload

Associativity note:

- the current cache is direct-mapped only, so an associativity sweep plot is not applicable yet
- the plotting script prints this explicitly and substitutes `hit_rate_vs_cache_size.png`

## How to Replace Placeholder Metrics with Real Measured Values

1. Open `cadence_config.py`.
2. Replace the placeholder values with newly measured Cadence values.
3. The most important placeholder fields today are:
   - `READ_ENERGY_SCALE` / resulting `E_READ_PER_WORD_J`
   - `LEAKAGE_SCALE` / resulting `LEAKAGE_POWER_W`
   - `BITCELL_AREA_UM2`
   - `PERIPHERY_AREA_UM2`
   - `TOTAL_MACRO_AREA_UM2`
4. If you later get direct Cadence read or write energies, replace the placeholder derivation logic with those direct values.
5. Regenerate the RTL package:

```bash
python3 scripts/generate_sv_config.py
```

6. Re-run:

```bash
make test
make sweep
```

No RTL interface changes are required when swapping in better Cadence numbers.

## Example Output Tables

The repository currently includes real CSV output from the executed verification run in:

- `results/workload_results.csv`
- `results/parameter_sweep_results.csv`
- `results/plots/*.png`

Default workload results at `CACHE_NUM_LINES=8`, `MISS_PENALTY_CYCLES=20`, `CLK_PERIOD_PS=1000`, `READ_ENERGY_SCALE=0.5`, `WRITE_ENERGY_MODE=per_word`:

| Workload | Hit Rate | Avg Cycles/Req | AMAT | Total Energy (J) |
|---|---:|---:|---:|---:|
| sequential_reads | 0.000 | 30.000 | 29.000 | 1.0432e-12 |
| sequential_writes | 0.000 | 24.500 | 23.500 | 8.6720e-13 |
| random_mixed | 0.500 | 15.500 | 14.500 | 5.6000e-13 |
| strided_access | 0.000 | 27.250 | 26.250 | 9.5520e-13 |
| locality_heavy_hotset | 0.781 | 10.812 | 9.812 | 3.9560e-13 |
| write_then_readback | 0.500 | 12.000 | 11.000 | 4.2880e-13 |

Representative sweep rows from `results/parameter_sweep_results.csv`:

| Workload | Lines | Miss Penalty | Clock (ps) | Read Scale | Write Mode | Hit Rate | Total Energy (J) |
|---|---:|---:|---:|---:|---|---:|---:|
| random_mixed | 4 | 10 | 500 | 0.25 | per_word | 0.344 | 2.6180e-13 |
| random_mixed | 4 | 10 | 500 | 0.25 | full_array | 0.344 | 1.1198e-12 |
| locality_heavy_hotset | 8 | 20 | 1000 | 0.50 | per_word | see CSV | see CSV |

Example CSV format:

```csv
workload,workload_name,total_requests,total_reads,total_writes,cache_hits,cache_misses,hits,misses,hit_rate,miss_rate,total_cycles,stall_cycles,avg_cycles_per_request,average_cycles_per_request,amat_cycles,AMAT_cycles,dynamic_read_energy_J,dynamic_write_energy_J,leakage_energy_J,total_energy_J,clk_period_ps,read_latency_cycles,effective_sram_read_latency_cycles,miss_penalty_cycles,cache_num_lines,cache_organization,write_energy_mode
random_mixed,random_mixed,32,16,16,16,16,16,16,0.5,0.5,496,432,15.5,15.5,14.5,14.5,7.04e-14,1.056e-13,3.84e-13,5.6e-13,1000.0,1,1,20,8,direct_mapped,per_word
```

## AMAT Interpretation

The cocotb suite reports both:

- simulated AMAT from observed transaction latencies
- formula AMAT using:

```text
hit_time_cycles + miss_rate * miss_penalty_cycles
```

These values are intentionally compared rather than forced to match exactly.

Expected differences exist because the RTL explicitly models:

- lookup launch overhead
- SRAM refill install writes
- write-hit update latency
- dirty writeback behavior

So the formula remains a useful architectural approximation, while the simulated value remains the cycle-accurate result for this RTL model.

## Module-by-Module Notes

- `sram16x4_model.sv`: Cadence timing and energy anchors enter here first.
- `direct_mapped_cache.sv`: converts macro behavior into cache-visible hit/miss and cycle behavior.
- `memory_subsystem_top.sv`: exposes all counters needed by cocotb.
- `tests/reference_model.py`: checks correctness independently of RTL state machine details.
- `tests/utils.py`: centralizes workload generation, transaction driving, metric collection, AMAT reporting, and CSV logging.
- `scripts/generate_plots.py`: validates CSV inputs, derives any missing plotting fields, and renders report-ready figures.

## Possible Next Steps

- replace placeholder read energy with direct Cadence read-energy measurements
- replace leakage placeholder with measured idle macro leakage
- replace area placeholders with extracted macro and periphery area
- sweep additional operating points such as PVT corners and supply voltage
- add set-associativity or a wider address space
- model separate tag-array energy and control overhead
- add waveform dump targets and CI automation
- extend the cache organization so a true associativity sweep plot becomes meaningful

## Verified Flow Summary

The following commands were run successfully in this workspace:

```bash
.venv/bin/python -m pytest -q tests/test_basic_functionality.py
.venv/bin/python -m pytest -q tests/test_cache_metrics.py
.venv/bin/python -m pytest -q tests/test_workloads.py
.venv/bin/python -m pytest -q tests/test_parameter_sweeps.py
.venv/bin/python scripts/run_sweeps.py
.venv/bin/python scripts/generate_plots.py
```
