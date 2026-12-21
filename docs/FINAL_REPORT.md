# Final Project Report

**Course Topic:** D – Bus, I/O & Communication Architecture  
**Project Title:** Cycle-Accurate Simulation of Memory Read/Write Operations and Memory-Mapped Peripheral Registers (MMIO Bus Simulator)  
**Implementation Environment:** Python 3.15.2 (Zero External Dependencies), VS Code / Jupyter Notebook, Interactive HTML5 Workbench, Optional Tkinter Desktop GUI  

---

## 1. Abstract

This project presents a complete, modular, cycle-accurate functional simulator of a microprocessor system bus featuring a **16-bit address space (64 KB)**, a **32-bit little-endian data bus**, a **combinational Boolean address decoder**, **ROM and RAM memory blocks**, and four **memory-mapped I/O (MMIO) peripherals** (`GPIO`, `UART`, `TIMER`, and `INTC`). The simulator enforces strict access semantics (`RW`, `RO`, `WO`, `W1C`), byte/halfword/word alignment rules, realistic per-device wait states, interrupt priority aggregation, and comprehensive fault trapping. Across **23 automated unit/integration tests**, **32 end-to-end workload checks**, and **11 fault-injection checks**, the system achieved a **100% pass rate**. A **200-transaction mixed benchmark** quantifies wait-state overhead at **53.92%** (`434` vs. `200` clock cycles, a **2.17×** slowdown relative to an ideal zero-wait-state bus), yielding **1.392 B/cycle** (**13.92 MB/s** at an illustrative 10 MHz clock).

---

## 2. Objectives

1. Model explicit **address**, **data**, and **control** bus lines for synchronous `READ`/`WRITE` transactions.
2. Design a conflict-free combinational **address decoder** with one-hot chip-select signals (`CS_ROM`, `CS_RAM`, `CS_GPIO`, `CS_UART`, `CS_TIMER`, `CS_INTC`) and unmapped fault detection.
3. Implement **ROM** (read-only boot memory) and **RAM** (read/write, little-endian, multi-width, dirty-tracking memory).
4. Build realistic **MMIO peripheral registers** with hardware side effects (`FIFO` pop/push, loopback, `W1C` interrupt clearing, rising-edge pin detection, timer prescaling/auto-reload).
5. Capture cycle-level traces (`CSV`/`JSON`), verify behavior via automated tests and fault injection, analyze bus performance quantitatively, and deliver visual diagrams and real simulation screenshots.

---

## 3. System Architecture & Block Diagram

The simulated SoC comprises a single Bus Master (CPU/workload engine) communicating over shared address (`A[15:0]`), data (`D[31:0]`), and control (`CLK`, `RD/WR`, `SIZE`, `WAIT`, `READY`, `ACK`, `BUS_ERR`, `IRQ`) buses with six decoded slaves.

![System Bus Architecture](diagrams/system_architecture.svg)

```mermaid
flowchart LR
    CPU["CPU / Bus Master"] -->|"A[15:0], D[31:0], RD/WR, SIZE"| BUS["Shared System Bus"]
    BUS -->|"A[15:5]"| DEC["Address Decoder"]
    DEC -->|CS_ROM| ROM["Boot ROM 4 KB (0 WS)"]
    DEC -->|CS_RAM| RAM["System RAM 4 KB (1 WS)"]
    DEC -->|CS_GPIO| GPIO["GPIO 0x4000 (2 WS)"]
    DEC -->|CS_UART| UART["UART 0x4020 (2 WS)"]
    DEC -->|CS_TIMER| TMR["Timer 0x4040 (2 WS)"]
    DEC -->|CS_INTC| INTC["INTC/SYS 0x4060 (2 WS)"]
    GPIO -.IRQ.-> INTC
    UART -.IRQ.-> INTC
    TMR -.IRQ.-> INTC
    INTC -.Priority IRQ.-> CPU
```

### 3.1 Address Map & Decoder Logic

![Address Decoder Logic and Memory Map](diagrams/address_decoder_logic.svg)

The decoder uses mutually exclusive prefix equations over `A[15:5]`:

- `CS_ROM   = !A15 · !A14 · !A13 · !A12` (`0x0000 – 0x0FFF`, 4 KB, 0 wait states)
- `CS_RAM   = !A15 · !A14 · !A13 ·  A12` (`0x1000 – 0x1FFF`, 4 KB, 1 wait state)
- `CS_MMIO  = !A15 ·  A14 · !A13 · !A12 · !A11 · !A10 · !A9 · !A8` (`0x4000 – 0x40FF`, 256 B)
  - `CS_GPIO  = CS_MMIO · !A7 · !A6 · !A5` (`0x4000 – 0x401F`, 32 B, 2 wait states)
  - `CS_UART  = CS_MMIO · !A7 · !A6 ·  A5` (`0x4020 – 0x403F`, 32 B, 2 wait states)
  - `CS_TIMER = CS_MMIO · !A7 ·  A6 · !A5` (`0x4040 – 0x405F`, 32 B, 2 wait states)
  - `CS_INTC  = CS_MMIO · !A7 ·  A6 ·  A5` (`0x4060 – 0x407F`, 32 B, 2 wait states)
- All remaining addresses (`0x2000–0x3FFF`, `0x4080–0xFFFF`) assert no chip-select and trigger `BUS_ERR_UNMAPPED`.

---

## 4. Detailed Design & Timing Model

Complete FSM diagrams, pseudocode, Boolean equations, endianness rules, and register bit-field maps are documented in [ALGORITHM_AND_DESIGN.md](ALGORITHM_AND_DESIGN.md).

### 4.1 Bus Read/Write Timing Waveforms

![Cycle-Accurate Timing Waveforms](diagrams/bus_timing_waveform.svg)

Key hardware behaviors modeled:
- **Zero-wait-state ROM reads** complete in **1 clock cycle** (`READY=1` immediately).
- **RAM reads/writes** incur **1 wait state** (**2 cycles total**), supporting 1-, 2-, and 4-byte little-endian accesses with strict alignment checks.
- **MMIO peripheral accesses** incur **2 wait states** (**3 cycles total**) reflecting synchronization bridge overhead.
- **Synchronous peripherals** (Timer prescaler and down-counter) tick during bus wait cycles, accurately surfacing real-time race conditions (for example, an auto-reload timer with period ≤ ISR latency re-triggering during status clearing).

### 4.2 Software Module Organization

| File | Responsibility |
|---|---|
| [src/signals.py](../src/signals.py) | Enums (`BusOp`, `AccessSize`, `AccessPolicy`, `BusStatus`), `RegisterSpec`, `BusSignals`, `BusTransaction` |
| [src/address_decoder.py](../src/address_decoder.py) | Combinational 16-bit prefix decoder, chip-select bitmask, hit counter |
| [src/memory.py](../src/memory.py) | `MemoryBlock`, preloaded `ROMBlock`, dirty-tracking `RAMBlock` |
| [src/peripherals.py](../src/peripherals.py) | `GPIOController`, `UARTController`, `ProgrammableTimer`, `InterruptController` |
| [src/bus.py](../src/bus.py) | `SystemBus` coordinator, clock advancement, fault logging, CSV/JSON export |
| [src/workload.py](../src/workload.py) | JSON workload loader, executor, and assertion verifier |
| [src/analyzer.py](../src/analyzer.py) | Realistic vs. zero-wait-state benchmark comparison and report generator |
| [src/diagrams.py](../src/diagrams.py) | Pure-Python SVG generator for architecture, decoder, timing, and charts |
| [src/visualizer_export.py](../src/visualizer_export.py) | Self-contained interactive HTML5 simulator export |
| [main.py](../main.py), [gui.py](../gui.py) | CLI runner/interactive shell and optional Tkinter desktop GUI |

---

## 5. Verification & Test Results

Full case-by-case expected vs. actual verification tables appear in [TEST_CASES.md](TEST_CASES.md) and raw logs in [outputs/test_results.txt](../outputs/test_results.txt).

| Verification Suite | Checks / Tests | Passed | Failed | Key Verified Outcomes |
|---|---:|---:|---:|---|
| Automated Unit & Integration Suite | 23 | 23 | 0 | Decoder, ROM, RAM endianness, GPIO/UART/TIMER/INTC, timing (`0.015 s`) |
| `sample_workload.json` | 32 | 32 | 0 | `ROM` boot check, `RAM` 4B/2B/1B LE, `GPIO` IRQ, `UART 'HELLO!'`, Timer IRQ |
| `fault_workload.json` | 11 | 11 | 0 | All 9 illegal accesses trapped (`ERR_COUNT=9`, `LAST_ERR=0x4090`) |

---

## 6. Performance & Functional Analysis

A 200-transaction mixed synthetic benchmark ([benchmark_workload.json](../workloads/benchmark_workload.json)) was executed under both **Realistic Wait-State** and **Ideal Zero-Wait-State** configurations.

![Performance Charts](diagrams/performance_charts.svg)

| Metric | Realistic Bus (WS) | Ideal Bus (0 WS) | Analytical Comparison |
|---|---:|---:|---|
| Total Transactions | 200 | 200 | 126 reads (63%), 74 writes (37%) |
| Successful / Faults | 188 / 12 | 188 / 12 | 6.0% fault rate (all trapped cleanly) |
| Elapsed Clock Cycles | **434** | **200** | +234 cycles (**2.17× slowdown**) |
| Wait-State Cycles | **234 (53.92%)** | 0 (0.00%) | Dominant latency contributor |
| Avg Latency / Transaction | **2.17 cyc** | 1.00 cyc | Weighted across ROM/RAM/MMIO |
| Total Valid Payload | 604 B | 604 B | 144×4 B, 20×2 B, 36×1 B |
| Throughput | **1.392 B/cyc** | 3.020 B/cyc | Ideal is 2.17× higher |
| Est. Bandwidth (@ 10 MHz) | **13.92 MB/s** | 30.20 MB/s | Scaled illustrative reference |
| ROM / RAM Utilization | 1.07% / 3.61% | 1.07% / 3.61% | Unique bytes touched |

### Target Distribution (Realistic Wait-State Bus)

| Target | Transactions | Share | Reads | Writes | Faults | Total Cycles | Avg Latency | Bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RAM | 86 | 43.0% | 44 | 42 | 2 | 172 | 2.0 cyc | 296 B |
| ROM | 38 | 19.0% | 36 | 2 | 2 | 38 | 1.0 cyc | 108 B |
| GPIO | 29 | 14.5% | 14 | 15 | 4 | 87 | 3.0 cyc | 100 B |
| UART | 27 | 13.5% | 14 | 13 | 2 | 81 | 3.0 cyc | 28 B |
| TIMER | 10 | 5.0% | 8 | 2 | 0 | 30 | 3.0 cyc | 40 B |
| INTC | 8 | 4.0% | 8 | 0 | 0 | 24 | 3.0 cyc | 32 B |
| UNMAPPED | 2 | 1.0% | 2 | 0 | 2 | 2 | 1.0 cyc | 0 B |

**Key Insight:** More than half of total execution time (**53.92%**) is spent in wait states. While RAM accounts for 43% of transactions, slower MMIO devices (`GPIO` + `UART` + `TIMER` + `INTC` = 37% of ops) consume **222 / 434 cycles (51.15%)**. In real SoCs, this motivates write buffers, burst protocols, DMA engines, and cache hierarchies.

---

## 7. Simulation Screenshots

Real rendered screenshots captured directly from the generated interactive HTML workbench and SVG/CLI outputs are stored in [docs/screenshots/](screenshots/):

- [01_interactive_simulator.png](screenshots/01_interactive_simulator.png) — Interactive MMIO Bus Simulator Workbench (live decoder, registers, trace, KPIs)
- [02_system_architecture.png](screenshots/02_system_architecture.png) — System Bus, Address Decoder & MMIO Block Diagram
- [03_address_decoder_logic.png](screenshots/03_address_decoder_logic.png) — Address Bit-Slice Matrix, Boolean Equations & 64 KB Map
- [04_bus_timing_waveform.png](screenshots/04_bus_timing_waveform.png) — Cycle-Accurate Read/Write/Wait-State/Fault Timing Waveforms
- [05_performance_charts.png](screenshots/05_performance_charts.png) — Benchmark Results & Latency Distribution Charts
- [06_cli_simulation_output.png](screenshots/06_cli_simulation_output.png) — Captured CLI Console Execution & Transaction Trace Log

---

## 8. Limitations

1. **Single Bus Master:** No multi-master arbitration (e.g., CPU + DMA sharing the bus with round-robin or priority grant logic).
2. **Functional Timing vs. Electrical/Gate-Level Simulation:** Wait states are modeled at clock-cycle granularity; physical gate propagation delays, setup/hold violations, and capacitive loading are not simulated.
3. **No Memory Hierarchy or Burst Support:** Every transaction is an isolated single-beat transfer without L1 cache, write buffers, TLB/MMU virtual memory translation, or pipelined split transactions.
4. **Simplified UART Physical Layer:** `UART_BAUD_DIV` is stored and validated as a configurable register, but TX/RX transfers occur immediately per bus transaction rather than bit-by-bit serial shifting.
5. **Single Clock Domain:** All peripherals share the system bus clock directly without asynchronous clock-domain crossing (CDC) synchronizers.
6. **Fixed 16-bit Address Space:** Larger 32-bit/64-bit physical addressing and bank switching are outside the current scope.

---

## 9. Future Scope

- Implement a **Bus Arbiter + DMA Controller** to offload block ROM→RAM and RAM→UART transfers.
- Add a **Verilog RTL** counterpart and testbench (e.g., Icarus Verilog / GTKWave) for synthesis-level validation alongside the Python golden model.
- Support **burst transfers** (4/8-beat `INCR`/`WRAP`) and a small **direct-mapped cache** to quantify hit-rate speedups against the baseline `434`-cycle benchmark.
- Model **bit-accurate UART shift timing**, **SPI/I2C** serial buses, and **vectored nested interrupt servicing (ISR stack)**.

---

## 10. References

1. Patterson, D. A., & Hennessy, J. L., *Computer Organization and Design: The Hardware/Software Interface*, Morgan Kaufmann.
2. Harris, D. M., & Harris, S. L., *Digital Design and Computer Architecture*, Morgan Kaufmann.
3. ARM Ltd., *AMBA 3 APB / AHB-Lite Protocol Specification*.
4. Python Software Foundation, *Python 3 Standard Library Documentation* (`unittest`, `csv`, `json`, `collections`, `tkinter`).
