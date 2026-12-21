# Individual Viva Preparation Guide

## Quick 2-Minute Live Demo Script

1. **Show architecture** — Open [system_architecture.svg](diagrams/system_architecture.svg) and trace the path: `CPU -> Address Bus A[15:0] -> Address Decoder -> one-hot CS_* -> ROM / RAM / MMIO -> INTC IRQ`.
2. **Run automated suite** — Execute `python -m tests.test_bus_simulator` (`23/23` pass in `0.015 s`).
3. **Run full simulation** — Execute `python main.py --export-all` and point out the `TX` trace showing ROM `1 cyc`, RAM `2 cyc`, MMIO `3 cyc`, `UART TX='HELLO!'`, Timer IRQ, and `9` trapped faults.
4. **Live interactive demo** — Open [visualizer/index.html](../visualizer/index.html) (or run `python gui.py`):
   - Click **ROM Magic** → watch `CS_ROM=1`, `0xDEADBEEF`, `1 cyc`.
   - Click **RAM Write** → watch `CS_RAM=1`, `2 cyc`.
   - Click **Fault: ROM WR** → watch `BUS_ERR_READ_ONLY` and `FAULTS` increment.
5. **Show analysis** — Open [performance_charts.svg](diagrams/performance_charts.svg): `434` vs `200` cycles (`2.17×` slowdown, `53.92%` wait-state overhead).

---

## 28 Likely Viva Questions & Crisp Answers

### Architecture & Bus Fundamentals
1. **What is the difference between an address bus, data bus, and control bus?**  
   Address bus (`A[15:0]`) selects the target byte/register (unidirectional from master). Data bus (`D[31:0]`) carries payload bytes (bidirectional). Control bus carries coordination signals (`RD/WR`, `SIZE`, `CLK`, `CS_*`, `WAIT`, `READY`, `ACK`, `BUS_ERR`, `IRQ`).
2. **How large is your addressable space?**  
   16-bit address bus gives $2^{16} = 65{,}536$ bytes (**64 KB**), from `0x0000` to `0xFFFF`.
3. **Why does the system use wait states?**  
   Different memory/peripheral technologies have different response latencies. Boot ROM responds in 1 cycle (`0 WS`), RAM takes 2 cycles (`1 WS`), and synchronized MMIO peripherals take 3 cycles (`2 WS`). Wait states stretch a bus cycle (`WAIT=1, READY=0`) until the slave is ready.
4. **What is the difference between Memory-Mapped I/O (MMIO) and Port-Mapped I/O (PMIO)?**  
   MMIO maps peripheral registers into the same address space as RAM/ROM, so standard load/store instructions access devices with zero special opcodes (used by ARM, RISC-V). PMIO (e.g., x86 `IN`/`OUT`) uses a separate I/O address space and dedicated control signals.
5. **What are the pros and cons of MMIO?**  
   *Pros:* Unified instructions, rich addressing modes, easy DMA/cache-bypass attributes. *Cons:* Consumes part of the physical address space and requires strict non-cacheable ordering rules in real CPUs.

### Address Decoder
6. **How does your address decoder prevent bus contention?**  
   Its Boolean prefix equations over `A[15:5]` are mutually exclusive (disjoint minterms), guaranteeing one-hot chip-select activation — at most one slave ever drives the data bus.
7. **Give the Boolean equation for `CS_RAM` and `CS_UART`.**  
   `CS_RAM = !A15 · !A14 · !A13 · A12` (`0x1000–0x1FFF`).  
   `CS_UART = CS_MMIO · !A7 · !A6 · A5` where `CS_MMIO = !A15 · A14 · !A13 · !A12 · !A11 · !A10 · !A9 · !A8` (`0x4020–0x403F`).
8. **Why is MMIO split into 32-byte blocks instead of tightly packing 1-byte registers?**  
   Word-aligned 4-byte spacing (`+0x00, +0x04, +0x08...`) mirrors real ARM/RISC-V SoCs, simplifies sub-decoding (`A[7:5]`), and lets us enforce 32-bit alignment checks cleanly with room for future registers.
9. **What happens on an access to `0x2500` or `0x4090`?**  
   No `CS_*` line asserts. The bus raises `BUS_ERR_UNMAPPED`, sets `BUS_ERR=1`, leaves data empty, increments `SYS_ERR_COUNT`, records `SYS_LAST_ERR_ADDR`, and completes in 1 cycle.
10. **What is partial vs. full address decoding?**  
    Full decoding checks every relevant high-order bit so unmapped holes don't alias real devices (our model does full decoding on `A[15:5]`). Partial decoding ignores some bits, causing memory mirroring/aliasing.

### ROM, RAM, Endianness & Alignment
11. **Why must Boot ROM reject writes?**  
    ROM holds immutable reset vectors, firmware signatures (`0xDEADBEEF`), and lookup tables. Rejecting writes with `BUS_ERR_READ_ONLY` enforces hardware write protection.
12. **Explain little-endian storage using an example from your simulator.**  
    Writing `0x12345678` to `0x1000` stores LSB `0x78` at `0x1000`, `0x56` at `0x1001`, `0x34` at `0x1002`, and MSB `0x12` at `0x1003`. Reading a halfword at `0x1002` returns `0x1234`.
13. **What happens on an unaligned word read at `0x1002`?**  
    Since `offset % 4 != 0`, `BUS_ERR_UNALIGNED` is raised instead of silently splitting across two words.
14. **Why track dirty bytes in RAM?**  
    Dirty tracking mirrors cache/write-back and MMU concepts — showing which addresses were modified during execution and computing exact utilization (`3.61%` in our benchmark).

### MMIO Peripheral Register Semantics
15. **What does `W1C` (Write-1-to-Clear) mean and why do hardware designers use it?**  
    Reading returns status bits, writing `1` clears only those specific bits (`reg &= ~val`), and writing `0` leaves other bits unchanged. This prevents race conditions where a CPU accidentally wipes a newly arrived interrupt flag.
16. **Why is `GPIO_TOGGLE` write-only (`WO`) and `GPIO_IN` read-only (`RO`)?**  
    `GPIO_TOGGLE` is a command strobe (XOR mask applied to `GPIO_OUT`), not a stored readable state; reading it triggers `BUS_ERR_WRITE_ONLY`. `GPIO_IN` reflects physical pins, so writing it triggers `BUS_ERR_READ_ONLY`.
17. **What side effect happens when reading `UART_RX_DATA`?**  
    It pops the oldest byte from the 8-byte RX FIFO, updates `RX_AVAIL` / `RX_FULL` in `UART_STATUS`, and may de-assert `UART_IRQ` once the FIFO empties.
18. **How does UART loopback work?**  
    Setting `CR_LOOPBACK` (`bit 2` of `UART_CTRL`) internally routes bytes written to `UART_TX_DATA` directly into the RX FIFO, enabling self-test without external wiring.
19. **What happened when the timer load was `4` during your early unit test?**  
    The test caught genuine hardware behavior: with `AUTO_RELOAD=1`, the timer's period (4 cycles) was shorter than the MMIO status-clear transaction + preceding reads (3 cycles each), so it wrapped and re-asserted `TIMEOUT` before the clear finished! Increasing `LOAD` to `16` fixed the test cleanly.
20. **How does `INTC` prioritize simultaneous interrupts?**  
    Fixed priority: `GPIO (1) > UART (2) > TIMER (3)`. Masked bits in `INTC_ENABLE` are excluded before selecting `INTC_CAUSE`.

### Verification & Performance Analysis
21. **Why is `realistic` slowdown `2.17×` instead of `3.0×`?**  
    Because the benchmark mixes ROM (`1 cyc`), RAM (`2 cyc`), MMIO (`3 cyc`), and unmapped faults (`1 cyc`). The weighted average is `434 / 200 = 2.17 cyc/tx`.
22. **How could you reduce the `53.92%` wait-state overhead in a real SoC?**  
    Add an instruction/data cache, burst transfers (amortize address/wait overhead), write buffers, or a DMA controller for bulk memory-peripheral transfers.
23. **How did you validate correctness?**  
    Three layers: (1) 23 automated `unittest` cases, (2) 32 functional assertions in `sample_workload.json`, and (3) 11 negative/fault assertions in `fault_workload.json` — all 100% passing.
24. **Why did you use zero external dependencies?**  
    So the entire simulator, test suite, SVG diagram generator, interactive HTML dashboard, and Tkinter GUI run cleanly on any machine with standard Python 3.

### Limitations & Extensions
25. **What are the main limitations of this model?**  
    Single bus master (no arbitration), no cache/TLB hierarchy, no DMA controller, no true electrical timing/propagation delay (cycle-level functional model rather than gate-level HDL/SPICE), and synchronous single-clock domain.
26. **How would you add a second master (e.g., DMA controller)?**  
    Add a Bus Arbiter (round-robin or fixed priority) accepting `REQ_i` lines and issuing `GNT_i`, plus a DMA slave register block (`SRC`, `DST`, `LEN`, `START`).
27. **How does this relate to real protocols like AMBA APB/AHB or Wishbone?**  
    Our handshake (`ADDR_PHASE → WAIT_STATE → DATA_PHASE` with `READY`/`BUS_ERR`) closely mirrors AMBA APB (for MMIO) and simple single-beat AHB-Lite transfers.
28. **Could this design be synthesized in Logisim Evolution or Verilog?**  
    Yes — the combinational Boolean equations in `address_decoder.py` map directly to NOT/AND/OR gates, and the bus FSM translates cleanly into a Verilog `always @(posedge clk)` state machine.
