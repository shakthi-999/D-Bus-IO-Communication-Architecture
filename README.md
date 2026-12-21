# MMIO Bus Simulator — Bus, I/O & Communication Architecture

A cycle-accurate functional simulator of a **16-bit address (64 KB), 32-bit little-endian data bus** with a combinational **Address Decoder**, **ROM/RAM memory blocks**, and **Memory-Mapped I/O (MMIO) peripheral registers** (`GPIO`, `UART`, `TIMER`, `INTC`).

Built with **zero external dependencies** using pure Python 3 standard library, plus an interactive browser-based workbench (`visualizer/index.html`), optional Tkinter desktop GUI (`gui.py`), Jupyter notebook (`mmio_bus_simulator.ipynb`), automated tests, SVG architecture/timing diagrams, and real simulation screenshots.

## Quick Start

```powershell
# 1. Run all workloads, benchmark comparison, diagrams, CSV/JSON trace, and interactive HTML viewer
python main.py --export-all

# 2. Run the automated verification suite (23 unit & integration tests)
python -m tests.test_bus_simulator

# 3. Launch the interactive CLI bus console
python main.py --interactive

# 4. Run a specific JSON workload
python main.py --workload workloads/sample_workload.json

# 5. Launch the optional Tkinter desktop GUI
python gui.py
```

Open [visualizer/index.html](visualizer/index.html) in any browser to step through the recorded trace, decode address bits `A[15:0]` live, inspect peripheral registers, and execute custom read/write transactions interactively.

## Project Requirements Mapping

| Requirement | Implementation |
|---|---|
| Working simulation model (Python 3) | [src/](src/) package, [main.py](main.py), [gui.py](gui.py), [mmio_bus_simulator.ipynb](mmio_bus_simulator.ipynb) |
| Address decoder | [src/address_decoder.py](src/address_decoder.py) — Boolean prefix equations, one-hot `CS_*`, unmapped fault detection |
| RAM / ROM blocks | [src/memory.py](src/memory.py) — 4 KB Boot ROM (RO) + 4 KB System RAM (RW, little-endian, dirty tracking) |
| I/O register model | [src/peripherals.py](src/peripherals.py) — `GPIO`, `UART`, `TIMER`, `INTC` with `RW`, `RO`, `WO`, `W1C` policies |
| Test operations & sample workloads | [workloads/](workloads/) (`sample`, `fault`, `benchmark`) + [tests/test_bus_simulator.py](tests/test_bus_simulator.py) |
| Architecture / block diagram | [docs/diagrams/system_architecture.svg](docs/diagrams/system_architecture.svg), [docs/diagrams/address_decoder_logic.svg](docs/diagrams/address_decoder_logic.svg), [docs/diagrams/bus_timing_waveform.svg](docs/diagrams/bus_timing_waveform.svg) |
| Algorithm / circuit design | [docs/ALGORITHM_AND_DESIGN.md](docs/ALGORITHM_AND_DESIGN.md) |
| Test cases & expected outputs | [docs/TEST_CASES.md](docs/TEST_CASES.md), [outputs/test_results.txt](outputs/test_results.txt) |
| Performance / functional analysis | [outputs/performance_report.md](outputs/performance_report.md), [docs/diagrams/performance_charts.svg](docs/diagrams/performance_charts.svg) |
| Screenshots of simulation | [docs/screenshots/](docs/screenshots/) |
| Limitations & Final Report | [docs/FINAL_REPORT.md](docs/FINAL_REPORT.md) |
| Individual Viva Preparation | [docs/VIVA_GUIDE.md](docs/VIVA_GUIDE.md) |

## Key Verified Results

- **Sample End-to-End Workload:** `32 / 32` assertions passed (`UART TX = 'HELLO!'`, `0` bus faults)
- **Fault Injection Workload:** `11 / 11` negative/protection assertions passed (`9` faults cleanly trapped & logged)
- **Unit & Integration Tests:** `23 / 23` passed in `0.015 s`
- **200-Transaction Benchmark:** Realistic Wait-State Bus = `434 cycles` (`2.17 cyc/tx`, `53.92%` wait overhead) vs. Ideal Zero-Wait-State Bus = `200 cycles` (`1.00 cyc/tx`, `2.17×` slowdown)

## Address Map Summary

| Range | Size | Chip Select | Wait States | Device |
|---|---|---|---:|---|
| `0x0000 – 0x0FFF` | 4 KB | `CS_ROM` | 0 (1 cyc) | Boot ROM (Read-Only) |
| `0x1000 – 0x1FFF` | 4 KB | `CS_RAM` | 1 (2 cyc) | System RAM (Read/Write, Little-Endian) |
| `0x2000 – 0x3FFF` | 8 KB | `NONE` | 0 (1 cyc) | Unmapped (`BUS_ERR_UNMAPPED`) |
| `0x4000 – 0x401F` | 32 B | `CS_GPIO` | 2 (3 cyc) | GPIO Controller |
| `0x4020 – 0x403F` | 32 B | `CS_UART` | 2 (3 cyc) | UART Controller (8 B TX/RX FIFOs) |
| `0x4040 – 0x405F` | 32 B | `CS_TIMER` | 2 (3 cyc) | Programmable Interval Timer |
| `0x4060 – 0x407F` | 32 B | `CS_INTC` | 2 (3 cyc) | Interrupt & System Controller |
| `0x4080 – 0xFFFF` | ~47.8 KB | `NONE` | 0 (1 cyc) | Unmapped (`BUS_ERR_UNMAPPED`) |
