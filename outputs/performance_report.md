# Performance & Functional Analysis Report

**Workload:** Mixed 200-Transaction System Bus Benchmark  
**Description:** Balanced synthetic workload spanning Boot ROM (18%), System RAM (42%), GPIO (12%), UART (12%), Timer/INTC (8%), and fault probes (6%) with multi-width accesses.  
**Assumed Reference Clock:** 10.0 MHz (100 ns/cycle)

## 1. Realistic Wait-State vs. Ideal Zero-Wait-State Comparison

| Metric | Realistic Bus (WS) | Ideal Bus (0 WS) | Delta / Notes |
|---|---:|---:|---|
| Total Transactions | 200 | 200 | Identical workload |
| Successful / Faults | 188 / 12 | 188 / 12 | Fault rate: 6.0% |
| Reads / Writes | 126 (63.0%) / 74 (37.0%) | 126 / 74 | Mixed workload |
| Elapsed Clock Cycles | 434 | 200 | +234 cycles (2.17×) |
| Wait-State Cycles | 234 (53.92%) | 0 (0.0%) | Per-device timing penalty |
| Avg Cycles / Transaction | 2.17 | 1.0 | Weighted by target mix |
| Total Bytes Transferred | 604 B | 604 B | Valid R/W payload |
| Throughput (Bytes/Cycle) | 1.392 | 3.02 | Ideal is 2.17× higher |
| Est. Bandwidth @ 10 MHz | 13.92 MB/s | 30.2 MB/s | Scaled illustrative rate |
| ROM / RAM Utilization | 1.07% / 3.61% | 1.07% / 3.61% | Unique bytes touched |

## 2. Target Breakdown (Realistic Wait-State Bus)

| Target | Transactions | Share | Reads | Writes | Faults | Cycles | Avg Latency | Bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| UART | 27 | 13.5% | 14 | 13 | 2 | 81 | 3.0 cyc | 28 B |
| GPIO | 29 | 14.5% | 14 | 15 | 4 | 87 | 3.0 cyc | 100 B |
| TIMER | 10 | 5.0% | 8 | 2 | 0 | 30 | 3.0 cyc | 40 B |
| ROM | 38 | 19.0% | 36 | 2 | 2 | 38 | 1.0 cyc | 108 B |
| RAM | 86 | 43.0% | 44 | 42 | 2 | 172 | 2.0 cyc | 296 B |
| INTC | 8 | 4.0% | 8 | 0 | 0 | 24 | 3.0 cyc | 32 B |
| UNMAPPED | 2 | 1.0% | 2 | 0 | 2 | 2 | 1.0 cyc | 0 B |

## 3. Transfer Width Distribution

| Width | Count |
|---|---:|
| 1B (Byte) | 36 |
| 2B (Halfword) | 20 |
| 4B (Word) | 144 |

## 4. Key Analytical Observations

1. **Wait-State Overhead:** Adding realistic slave latency (ROM: 0 WS, RAM: 1 WS, MMIO: 2 WS) increases total execution time from **200** to **434 cycles** (**+234 cycles**, a **53.92%** share of transaction cycles).
2. **Bandwidth Efficiency:** At an illustrative 10 MHz system clock, effective bandwidth drops from **30.2 MB/s** to **13.92 MB/s** because multi-cycle RAM and MMIO accesses serialize on the shared single-master bus.
3. **Design Trade-off:** ROM executes at 1 cycle/access (fastest), making it ideal for boot code and lookup tables, while MMIO incurs 3 cycles/access due to peripheral synchronization logic — justifying burst transfers, DMA, or write buffers in real SoCs.
4. **Fault Robustness:** All **12** injected fault accesses (6.0%) terminated cleanly in 1–3 cycles with `BUS_ERR=1`, preventing silent corruption.
