# Algorithm & Circuit Design Specification

## 1. Bus Transaction Finite State Machine (FSM)

Every memory or MMIO transaction traverses the following deterministic bus cycle state machine:

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> ADDR_PHASE : CPU issues READ/WRITE (addr, size, data)
    ADDR_PHASE --> DECODE : Latch A[15:0], RD/WR, SIZE[1:0]
    DECODE --> FAULT : No CS active or invalid size
    DECODE --> WAIT_STATE : CS active and wait_states > 0
    DECODE --> DATA_PHASE : CS active and wait_states == 0
    WAIT_STATE --> WAIT_STATE : ws_rem > 0 (WAIT=1, READY=0, tick timer)
    WAIT_STATE --> DATA_PHASE : ws_rem == 0
    DATA_PHASE --> FAULT : Unaligned / RO write / WO read / Reserved reg
    DATA_PHASE --> COMPLETE : Access OK (ACK=1, READY=1, BUS_ERR=0)
    FAULT --> COMPLETE : Latch err_count++, last_err_addr (ACK=0, BUS_ERR=1)
    COMPLETE --> LOG_TRACE : Advance clock, sync INTC, append trace entry
    LOG_TRACE --> IDLE
```

## 2. Bus Transaction Algorithm (Pseudocode)

```text
FUNCTION ExecuteTransaction(op, address, write_value, size, master):
    start_cycle ← bus.cycle
    IF size ∉ {1, 2, 4}:
        status ← BUS_ERR_INVALID_SIZE
        wait_states ← 0
    ELSE:
        dec ← AddressDecoder.Decode(address)     // Combinational prefix match
        wait_states ← dec.wait_states IF use_wait_states ELSE 0
        SyncINTC()                                // Ensure telemetry/IRQ flags current

        IF NOT dec.mapped:
            status ← BUS_ERR_UNMAPPED
        ELSE IF dec.cs == CS_ROM:
            (data, status) ← ROM.Access(op, dec.offset, write_value, size)
        ELSE IF dec.cs == CS_RAM:
            (data, status) ← RAM.Access(op, dec.offset, write_value, size)
        ELSE IF dec.cs ∈ {CS_GPIO, CS_UART, CS_TIMER, CS_INTC}:
            (data, status, reg_name) ← Peripheral[dec.cs].Access(op, dec.offset, write_value, size)

    IF status ≠ OK:
        bus.err_count ← bus.err_count + 1
        bus.last_err_addr ← address & 0xFFFF

    latency ← 1 + wait_states
    AdvanceClock(latency)                         // Ticks Timer prescaler & counter
    SyncINTC()                                    // Re-evaluate GPIO > UART > TIMER IRQ
    RecordTrace(tx_id, start_cycle, bus.cycle, op, address, size, data, dec.cs, status, irq)
    RETURN transaction
```

## 3. Combinational Address Decoder Circuit Equations

Input lines: `A15 .. A5` (lower bits `A4 .. A0` pass directly to slave offset decoding).

| Signal | Boolean Expression | Address Range | Wait States |
|---|---|---|---:|
| `CS_ROM` | `¬A15 · ¬A14 · ¬A13 · ¬A12` | `0x0000 – 0x0FFF` | 0 |
| `CS_RAM` | `¬A15 · ¬A14 · ¬A13 · A12` | `0x1000 – 0x1FFF` | 1 |
| `CS_MMIO` | `¬A15 · A14 · ¬A13 · ¬A12 · ¬A11 · ¬A10 · ¬A9 · ¬A8` | `0x4000 – 0x40FF` | 2 |
| `CS_GPIO` | `CS_MMIO · ¬A7 · ¬A6 · ¬A5` | `0x4000 – 0x401F` | 2 |
| `CS_UART` | `CS_MMIO · ¬A7 · ¬A6 · A5` | `0x4020 – 0x403F` | 2 |
| `CS_TIMER` | `CS_MMIO · ¬A7 · A6 · ¬A5` | `0x4040 – 0x405F` | 2 |
| `CS_INTC` | `CS_MMIO · ¬A7 · A6 · A5` | `0x4060 – 0x407F` | 2 |
| `UNMAPPED` | `¬(CS_ROM + CS_RAM + CS_GPIO + CS_UART + CS_TIMER + CS_INTC)` | All other addresses | 0 |

**Mutual Exclusivity Property:** Because the prefix minterms over `A[15:5]` are disjoint, at most **one** slave chip-select line (`CS_ROM`, `CS_RAM`, `CS_GPIO`, `CS_UART`, `CS_TIMER`, `CS_INTC`) can ever be asserted for any 16-bit address, preventing bus contention.

## 4. Endianness & Alignment Design

- **Byte Order:** Little-endian (`LSB` at lowest offset). Writing `0x12345678` (word) to `0x1000` stores:
  - `0x1000`: `0x78` | `0x1001`: `0x56` | `0x1002`: `0x34` | `0x1003`: `0x12`
- **Alignment Rule:** `offset % size == 0`.
  - Byte (`1 B`): any offset
  - Halfword (`2 B`): even offsets only (`offset % 2 == 0`)
  - Word (`4 B`): 4-byte aligned offsets only (`offset % 4 == 0`)
  - Violation returns `BUS_ERR_UNALIGNED` and increments `SYS_ERR_COUNT`.

## 5. Complete MMIO Register Map & Bit-Field Definitions

### 5.1 GPIO Controller (`0x4000 – 0x401F`, `CS_GPIO`)

| Address | Offset | Name | Policy | Reset | Width | Function / Side Effects |
|---|---|---|---|---|---:|---|
| `0x4000` | `+0x00` | `GPIO_DIR` | `RW` | `0x00` | 8 b | Pin direction (`1` = output, `0` = input) |
| `0x4004` | `+0x04` | `GPIO_OUT` | `RW` | `0x00` | 8 b | Output latch register |
| `0x4008` | `+0x08` | `GPIO_IN` | `RO` | `0x00` | 8 b | Effective pin readback: `(OUT & DIR) \| (EXT & ~DIR)` |
| `0x400C` | `+0x0C` | `GPIO_INT_EN` | `RW` | `0x00` | 8 b | Rising-edge interrupt enable mask for input pins |
| `0x4010` | `+0x10` | `GPIO_INT_STAT` | `W1C` | `0x00` | 8 b | Latched IRQ flags; writing `1` clears the bit |
| `0x4014` | `+0x14` | `GPIO_TOGGLE` | `WO` | `0x00` | 8 b | Writing `1` bits XOR-toggles `GPIO_OUT` |

### 5.2 UART Serial Controller (`0x4020 – 0x403F`, `CS_UART`)

| Address | Offset | Name | Policy | Reset | Width | Function / Bit Fields |
|---|---|---|---|---|---:|---|
| `0x4020` | `+0x00` | `UART_TX_DATA` | `WO` | `0x00` | 8 b | Push byte to TX FIFO (or RX FIFO in loopback) |
| `0x4024` | `+0x04` | `UART_RX_DATA` | `RO` | `0x00` | 8 b | Pop oldest byte from 8-byte RX FIFO |
| `0x4028` | `+0x08` | `UART_STATUS` | `RO` | `0x03` | 8 b | `b0:TX_READY`, `b1:TX_EMPTY`, `b2:RX_AVAIL`, `b3:RX_FULL`, `b4:OVERRUN`, `b5:TX_FULL` |
| `0x402C` | `+0x0C` | `UART_CTRL` | `RW` | `0x03` | 8 b | `b0:TX_EN`, `b1:RX_EN`, `b2:LOOPBACK`, `b3:RX_INT_EN`, `b4:TX_INT_EN` |
| `0x4030` | `+0x10` | `UART_BAUD_DIV` | `RW` | `104` | 16 b | Baud clock divisor (~9600 baud @ 1 MHz ref) |
| `0x4034` | `+0x14` | `UART_ERR_CLR` | `W1C` | `0x00` | 8 b | Write `0x10` (`b4`) to clear `OVERRUN` |

### 5.3 Programmable Interval Timer (`0x4040 – 0x405F`, `CS_TIMER`)

| Address | Offset | Name | Policy | Reset | Width | Function / Bit Fields |
|---|---|---|---|---|---:|---|
| `0x4040` | `+0x00` | `TIMER_CTRL` | `RW` | `0x00` | 8 b | `b0:ENABLE`, `b1:AUTO_RELOAD`, `b2:INT_EN` |
| `0x4044` | `+0x04` | `TIMER_LOAD` | `RW` | `10` | 32 b | Reload value (also reloads `TIMER_COUNT` on write) |
| `0x4048` | `+0x08` | `TIMER_COUNT` | `RO` | `10` | 32 b | Current down-counter value |
| `0x404C` | `+0x0C` | `TIMER_STATUS` | `W1C` | `0x00` | 8 b | `b0:TIMEOUT` sticky flag (write `1` to clear) |
| `0x4050` | `+0x10` | `TIMER_PRESCALER` | `RW` | `1` | 16 b | Bus cycles per timer decrement (`≥ 1`) |

### 5.4 Interrupt & System Controller (`0x4060 – 0x407F`, `CS_INTC`)

| Address | Offset | Name | Policy | Reset | Width | Function |
|---|---|---|---|---|---:|---|
| `0x4060` | `+0x00` | `INTC_PENDING` | `RO` | `0x00` | 8 b | `b0:GPIO_IRQ`, `b1:UART_IRQ`, `b2:TIMER_IRQ` |
| `0x4064` | `+0x04` | `INTC_ENABLE` | `RW` | `0x07` | 8 b | Per-source IRQ enable mask |
| `0x4068` | `+0x08` | `INTC_CAUSE` | `RO` | `0x00` | 8 b | Fixed priority vector: `0`=None, `1`=GPIO, `2`=UART, `3`=TIMER |
| `0x406C` | `+0x0C` | `SYS_CYCLE_LO` | `RO` | `0x00` | 32 b | Elapsed bus clock cycles |
| `0x4070` | `+0x10` | `SYS_ERR_COUNT` | `RO` | `0x00` | 32 b | Total faulting transactions |
| `0x4074` | `+0x14` | `SYS_LAST_ERR_ADDR` | `RO` | `0x00` | 32 b | Address of most recent faulting access |

## 6. Complexity Analysis

- **Address Decoding:** $O(1)$ combinational evaluation (fixed 11-bit prefix mask checks).
- **ROM / RAM Access:** $O(s)$ where $s \in \{1, 2, 4\}$ bytes.
- **MMIO Access:** $O(1)$ dictionary lookup by offset plus $O(1)$ deque FIFO operations.
- **Simulation Memory Overhead:** 4 KB ROM + 4 KB RAM + trace list $O(N)$ for $N$ transactions.
