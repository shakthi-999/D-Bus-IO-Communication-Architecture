# Formal Test Cases & Verification Results

All tests were executed using Python `unittest` ([tests/test_bus_simulator.py](../tests/test_bus_simulator.py)) and scripted JSON workloads ([workloads/](../workloads/)). Raw captured logs are saved in [outputs/test_results.txt](../outputs/test_results.txt) and [outputs/console_demo.txt](../outputs/console_demo.txt).

## 1. Automated Unit & Integration Test Matrix (`23 / 23 PASS`)

| ID | Category | Test Case | Input / Operation | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-01 | Decoder | ROM range boundaries | `0x0000`, `0x0555`, `0x0FFF` | `CS_ROM=1`, `WS=0`, `mapped=True` | Matched | PASS |
| TC-02 | Decoder | RAM range boundaries | `0x1000`, `0x1800`, `0x1FFF` | `CS_RAM=1`, `WS=1`, offset `0..0xFFF` | Matched | PASS |
| TC-03 | Decoder | MMIO sub-decoding | `0x4000..407F` endpoints | Exact one-hot `CS_GPIO/UART/TIMER/INTC`, `WS=2` | Matched | PASS |
| TC-04 | Decoder | Unmapped & out-of-range | `0x2000`, `0x3FFF`, `0x4080`, `0xFFFF`, `0x10000`, `-1` | `mapped=False`, `CS=NONE` | Matched | PASS |
| TC-05 | ROM | Preset firmware words | Read `0x0000`, `0x0004`, `0x0008`, `0x0104(1B)` | `0x10`, `0xDEADBEEF`, `0x10200`, `0x62` | Matched | PASS |
| TC-06 | ROM | Write protection | `WRITE 0x0004 = 0x12345678` | `BUS_ERR_READ_ONLY`, content unchanged | Matched | PASS |
| TC-07 | RAM | Little-endian multi-width | `WRITE 0x1000 = 0xAABBCCDD (4B)`, read 4B/2B/1B | `0xAABBCCDD`, `0xCCDD`, `0xAABB`, `0xDD`, `0xAA` | Matched | PASS |
| TC-08 | RAM | Partial byte overwrite | `WRITE 0x1010=0x11223344`, then `0x1011=0xFF(1B)` | `0x1122FF44` | Matched | PASS |
| TC-09 | RAM | Alignment & boundary check | `READ 0x1002(4B)`, `0x1001(2B)`, `0x1FFE(4B)`, `WRITE 0x1FFC(4B)` | First 3 fault `BUS_ERR_UNALIGNED`; last `OK` | Matched | PASS |
| TC-10 | Bus | Invalid transfer size | `READ 0x1000(3B)` | `BUS_ERR_INVALID_SIZE`, `bus_err=True` | Matched | PASS |
| TC-11 | GPIO | Direction, OUT & TOGGLE | `DIR=0x0F`, `OUT=0x0A`, `TOGGLE=0x0F` | `GPIO_OUT` becomes `0x05` | Matched | PASS |
| TC-12 | GPIO | Rising-edge external IRQ | `DIR=0x0F`, `INT_EN=0x10`, `ext=0x50`, then W1C | `IN=0x50`, `INTC_CAUSE=1`, clears to `irq=False` | Matched | PASS |
| TC-13 | GPIO | RO / WO / reserved faults | `WR 0x4008`, `RD 0x4014`, `RD 0x4018` | `RO`, `WO`, `RESERVED_REG` faults | Matched | PASS |
| TC-14 | UART | Loopback FIFO & IRQ | `CTRL=0x0F`, write `"OK!"`, read 3 bytes | `RX_AVAIL=1`, `irq=True`, read `"OK!"`, `irq=False` | Matched | PASS |
| TC-15 | UART | RX FIFO overrun & W1C | Inject 10 bytes into 8 B FIFO, write `ERR_CLR=0x10` | `OVERRUN` set (`0x10`) then cleared | Matched | PASS |
| TC-16 | UART | Access policy enforcement | `RD 0x4020`, `WR 0x4024` | `BUS_ERR_WRITE_ONLY`, `BUS_ERR_READ_ONLY` | Matched | PASS |
| TC-17 | Timer | Auto-reload & timeout IRQ | `LOAD=16`, `CTRL=0x07`, tick 14, read/W1C status | `TIMEOUT=1`, `CAUSE=3`, W1C clears `irq=False` | Matched | PASS |
| TC-18 | Timer | Prescaler divider | `LOAD=3`, `PRESCALER=4`, tick 4 cycles | `TIMER_COUNT == 2` | Matched | PASS |
| TC-19 | INTC | Fixed priority & masking | Assert GPIO+UART+TIMER, then mask GPIO (`0x06`) | `CAUSE=1` (GPIO), then `CAUSE=2` (UART) | Matched | PASS |
| TC-20 | Timing | Realistic vs Zero-WS model | ROM RD + RAM WR + MMIO RD + Fault | WS: `1+2+3+1 = 7 cyc`; 0-WS: `4 cyc` | Matched | PASS |
| TC-21 | Workload | Sample end-to-end workload | [sample_workload.json](../workloads/sample_workload.json) | `32/32` checks OK, `UART='HELLO!'`, `err=0` | `32/32` OK | PASS |
| TC-22 | Workload | Fault injection workload | [fault_workload.json](../workloads/fault_workload.json) | `11/11` checks OK, `err=9`, `last=0x4090` | `11/11` OK | PASS |
| TC-23 | Benchmark | 200-tx comparison metrics | [benchmark_workload.json](../workloads/benchmark_workload.json) | `realistic_cycles > ideal_cycles`, `slowdown > 1.0` | `434 vs 200` (`2.17×`) | PASS |

## 2. Fault Injection Workload Summary (`11 / 11 PASS`)

Every illegal access in `fault_workload.json` was trapped deterministically without modifying protected memory or crashing the bus:

1. `WRITE 0x0000` (Boot ROM) → `BUS_ERR_READ_ONLY`
2. `READ 0x2500` (unmapped gap) → `BUS_ERR_UNMAPPED`
3. `WRITE 0x9000` (high unmapped) → `BUS_ERR_UNMAPPED`
4. `READ 0x1002` (unaligned 4 B RAM) → `BUS_ERR_UNALIGNED`
5. `WRITE 0x4008` (`GPIO_IN`, RO) → `BUS_ERR_READ_ONLY`
6. `READ 0x4014` (`GPIO_TOGGLE`, WO) → `BUS_ERR_WRITE_ONLY`
7. `READ 0x4020` (`UART_TX_DATA`, WO) → `BUS_ERR_WRITE_ONLY`
8. `READ 0x4018` (reserved GPIO offset) → `BUS_ERR_RESERVED_REG`
9. `READ 0x4090` (reserved MMIO space) → `BUS_ERR_UNMAPPED`
10. `READ 0x4070` (`SYS_ERR_COUNT`) → `0x00000009` (`OK`)
11. `READ 0x4074` (`SYS_LAST_ERR_ADDR`) → `0x00004090` (`OK`)
