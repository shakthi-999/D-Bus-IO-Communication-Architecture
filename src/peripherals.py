"""Memory-Mapped Peripheral Register Models: GPIO, UART, Timer, and INTC."""

from __future__ import annotations

from collections import deque
from typing import Deque, Dict, List, Optional, Tuple

from .signals import AccessPolicy, AccessSize, BusStatus, RegisterSpec


class PeripheralDevice:
    """Base class for a memory-mapped peripheral with strict register policies."""

    def __init__(self, name: str, base_addr: int, specs: List[RegisterSpec]) -> None:
        self.name = name
        self.base_addr = base_addr
        self.specs: Dict[int, RegisterSpec] = {s.offset: s for s in specs}
        self.regs: Dict[int, int] = {s.offset: s.reset_value for s in specs}
        self.read_count = 0
        self.write_count = 0

    def reset(self) -> None:
        self.regs = {s.offset: s.reset_value for s in self.specs.values()}
        self.read_count = 0
        self.write_count = 0

    def _check_access(self, offset: int, size: AccessSize) -> Tuple[Optional[RegisterSpec], Optional[BusStatus]]:
        if size not in (AccessSize.BYTE, AccessSize.HALFWORD, AccessSize.WORD):
            return None, BusStatus.ERR_SIZE
        if offset % size.value != 0:
            return None, BusStatus.ERR_UNALIGNED
        # Require 4-byte aligned register offsets for MMIO word registers
        spec = self.specs.get(offset)
        if spec is None:
            return None, BusStatus.ERR_RESERVED_REG
        return spec, None

    def read(self, offset: int, size: AccessSize = AccessSize.WORD) -> Tuple[Optional[int], BusStatus, Optional[str], List[str]]:
        spec, err = self._check_access(offset, size)
        if err is not None:
            return None, err, None, [f"{self.name}: invalid register read at +0x{offset:02X} ({err.value})"]
        assert spec is not None
        if spec.policy == AccessPolicy.WO:
            return None, BusStatus.ERR_WRITE_ONLY, spec.name, [f"{self.name}.{spec.name} is write-only"]
        val, notes = self._on_read(offset, spec)
        masked = val & size.mask
        self.read_count += 1
        return masked, BusStatus.OK, spec.name, notes

    def write(
        self, offset: int, value: int, size: AccessSize = AccessSize.WORD
    ) -> Tuple[Optional[int], BusStatus, Optional[str], List[str]]:
        spec, err = self._check_access(offset, size)
        if err is not None:
            return None, err, None, [f"{self.name}: invalid register write at +0x{offset:02X} ({err.value})"]
        assert spec is not None
        if spec.policy == AccessPolicy.RO:
            return None, BusStatus.ERR_READ_ONLY, spec.name, [f"{self.name}.{spec.name} is read-only"]
        masked = value & size.mask & ((1 << spec.width_bits) - 1)
        written, notes = self._on_write(offset, masked, spec)
        self.write_count += 1
        return written, BusStatus.OK, spec.name, notes

    def _on_read(self, offset: int, spec: RegisterSpec) -> Tuple[int, List[str]]:
        return self.regs[offset], []

    def _on_write(self, offset: int, value: int, spec: RegisterSpec) -> Tuple[int, List[str]]:
        if spec.policy == AccessPolicy.W1C:
            before = self.regs[offset]
            after = before & ~value
            self.regs[offset] = after
            cleared = before & value
            notes = [f"{spec.name} W1C cleared 0x{cleared:02X} (0x{before:02X} -> 0x{after:02X})"]
            return after, notes
        self.regs[offset] = value
        return value, []

    @property
    def irq(self) -> bool:
        return False

    def tick(self, cycles: int = 1) -> List[str]:
        return []

    def register_map(self) -> List[Dict[str, object]]:
        rows = []
        for off in sorted(self.specs):
            s = self.specs[off]
            rows.append(
                {
                    "address": f"0x{self.base_addr + off:04X}",
                    "offset": f"0x{off:02X}",
                    "name": s.name,
                    "policy": s.policy.value,
                    "reset": f"0x{s.reset_value:08X}",
                    "value": f"0x{self.snapshot_value(off):08X}",
                    "width_bits": s.width_bits,
                    "description": s.description,
                    "bit_fields": s.bit_fields,
                }
            )
        return rows

    def snapshot_value(self, offset: int) -> int:
        return self.regs[offset]


class GPIOController(PeripheralDevice):
    """8-pin General Purpose I/O controller with edge-triggered IRQ."""

    DIR = 0x00
    OUT = 0x04
    IN = 0x08
    INT_EN = 0x0C
    INT_STAT = 0x10
    TOGGLE = 0x14

    def __init__(self, base_addr: int = 0x4000) -> None:
        super().__init__(
            name="GPIO",
            base_addr=base_addr,
            specs=[
                RegisterSpec("GPIO_DIR", self.DIR, AccessPolicy.RW, 0x00, 8, "Pin direction (1=output, 0=input)"),
                RegisterSpec("GPIO_OUT", self.OUT, AccessPolicy.RW, 0x00, 8, "Output latch value for output pins"),
                RegisterSpec("GPIO_IN", self.IN, AccessPolicy.RO, 0x00, 8, "Sampled pin states (DIR=1->OUT, DIR=0->EXT)"),
                RegisterSpec("GPIO_INT_EN", self.INT_EN, AccessPolicy.RW, 0x00, 8, "Rising-edge IRQ enable mask"),
                RegisterSpec("GPIO_INT_STAT", self.INT_STAT, AccessPolicy.W1C, 0x00, 8, "Latched IRQ flags (W1C)"),
                RegisterSpec("GPIO_TOGGLE", self.TOGGLE, AccessPolicy.WO, 0x00, 8, "Write 1 bits to toggle GPIO_OUT"),
            ],
        )
        self.external_pins = 0x00

    def reset(self) -> None:
        super().reset()
        self.external_pins = 0x00

    def set_external_input(self, value: int) -> List[str]:
        """Simulate external hardware driving input pins (triggers rising-edge IRQs)."""
        new_ext = value & 0xFF
        rising = (~self.external_pins) & new_ext & 0xFF
        input_mask = (~self.regs[self.DIR]) & 0xFF
        irq_mask = self.regs[self.INT_EN] & input_mask
        triggered = rising & irq_mask
        self.external_pins = new_ext
        notes = [f"GPIO ext pins -> 0x{new_ext:02X}"]
        if triggered:
            self.regs[self.INT_STAT] |= triggered
            notes.append(f"GPIO rising-edge IRQ latched: 0x{triggered:02X}")
        return notes

    def effective_pins(self) -> int:
        d = self.regs[self.DIR] & 0xFF
        return (self.regs[self.OUT] & d) | (self.external_pins & (~d & 0xFF))

    def snapshot_value(self, offset: int) -> int:
        if offset == self.IN:
            return self.effective_pins()
        return super().snapshot_value(offset)

    def _on_read(self, offset: int, spec: RegisterSpec) -> Tuple[int, List[str]]:
        if offset == self.IN:
            return self.effective_pins(), []
        return super()._on_read(offset, spec)

    def _on_write(self, offset: int, value: int, spec: RegisterSpec) -> Tuple[int, List[str]]:
        if offset == self.TOGGLE:
            before = self.regs[self.OUT]
            after = (before ^ value) & 0xFF
            self.regs[self.OUT] = after
            self.regs[self.TOGGLE] = value
            return after, [f"GPIO_OUT toggled by 0x{value:02X} (0x{before:02X} -> 0x{after:02X})"]
        return super()._on_write(offset, value, spec)

    @property
    def irq(self) -> bool:
        return (self.regs[self.INT_STAT] & self.regs[self.INT_EN]) != 0


class UARTController(PeripheralDevice):
    """UART serial controller with 8-byte TX/RX FIFOs and optional loopback."""

    TX_DATA = 0x00
    RX_DATA = 0x04
    STATUS = 0x08
    CTRL = 0x0C
    BAUD_DIV = 0x10
    ERR_CLR = 0x14

    # Status bits
    ST_TX_READY = 1 << 0
    ST_TX_EMPTY = 1 << 1
    ST_RX_AVAIL = 1 << 2
    ST_RX_FULL = 1 << 3
    ST_OVERRUN = 1 << 4
    ST_TX_FULL = 1 << 5

    # Control bits
    CR_TX_EN = 1 << 0
    CR_RX_EN = 1 << 1
    CR_LOOPBACK = 1 << 2
    CR_RX_INT_EN = 1 << 3
    CR_TX_INT_EN = 1 << 4

    def __init__(self, base_addr: int = 0x4020, fifo_depth: int = 8) -> None:
        self.fifo_depth = fifo_depth
        super().__init__(
            name="UART",
            base_addr=base_addr,
            specs=[
                RegisterSpec("UART_TX_DATA", self.TX_DATA, AccessPolicy.WO, 0x00, 8, "Transmit byte FIFO input"),
                RegisterSpec("UART_RX_DATA", self.RX_DATA, AccessPolicy.RO, 0x00, 8, "Receive byte FIFO output (pops on read)"),
                RegisterSpec(
                    "UART_STATUS",
                    self.STATUS,
                    AccessPolicy.RO,
                    self.ST_TX_READY | self.ST_TX_EMPTY,
                    8,
                    "UART FIFO & error status flags",
                    bit_fields={
                        "0": "TX_READY",
                        "1": "TX_EMPTY",
                        "2": "RX_AVAIL",
                        "3": "RX_FULL",
                        "4": "OVERRUN",
                        "5": "TX_FULL",
                    },
                ),
                RegisterSpec(
                    "UART_CTRL",
                    self.CTRL,
                    AccessPolicy.RW,
                    self.CR_TX_EN | self.CR_RX_EN,
                    8,
                    "TX/RX enable, loopback, and IRQ enable",
                    bit_fields={
                        "0": "TX_EN",
                        "1": "RX_EN",
                        "2": "LOOPBACK",
                        "3": "RX_INT_EN",
                        "4": "TX_INT_EN",
                    },
                ),
                RegisterSpec("UART_BAUD_DIV", self.BAUD_DIV, AccessPolicy.RW, 104, 16, "Baud rate clock divisor"),
                RegisterSpec("UART_ERR_CLR", self.ERR_CLR, AccessPolicy.W1C, 0x00, 8, "Write bit4 (0x10) to clear OVERRUN"),
            ],
        )
        self.tx_fifo: Deque[int] = deque(maxlen=fifo_depth)
        self.rx_fifo: Deque[int] = deque(maxlen=fifo_depth)
        self.tx_history: List[int] = []
        self.rx_history: List[int] = []
        self.overrun = False

    def reset(self) -> None:
        super().reset()
        self.tx_fifo.clear()
        self.rx_fifo.clear()
        self.tx_history.clear()
        self.rx_history.clear()
        self.overrun = False

    def _compute_status(self) -> int:
        status = 0
        if len(self.tx_fifo) < self.fifo_depth:
            status |= self.ST_TX_READY
        if len(self.tx_fifo) == 0:
            status |= self.ST_TX_EMPTY
        if len(self.rx_fifo) > 0:
            status |= self.ST_RX_AVAIL
        if len(self.rx_fifo) >= self.fifo_depth:
            status |= self.ST_RX_FULL
        if self.overrun:
            status |= self.ST_OVERRUN
        if len(self.tx_fifo) >= self.fifo_depth:
            status |= self.ST_TX_FULL
        return status

    def inject_rx_bytes(self, data: bytes) -> List[str]:
        notes: List[str] = []
        for b in data:
            if len(self.rx_fifo) >= self.fifo_depth:
                self.overrun = True
                notes.append(f"UART RX overrun dropping 0x{b:02X}")
            else:
                self.rx_fifo.append(b)
        if data:
            notes.append(f"UART RX injected {len(data)} byte(s): {data.decode('ascii', errors='replace')!r}")
        return notes

    def snapshot_value(self, offset: int) -> int:
        if offset == self.STATUS:
            return self._compute_status()
        if offset == self.RX_DATA:
            return self.rx_fifo[0] if self.rx_fifo else 0
        if offset == self.ERR_CLR:
            return self.ST_OVERRUN if self.overrun else 0
        return super().snapshot_value(offset)

    def _on_read(self, offset: int, spec: RegisterSpec) -> Tuple[int, List[str]]:
        if offset == self.STATUS:
            return self._compute_status(), []
        if offset == self.RX_DATA:
            if not self.rx_fifo:
                return 0x00, ["UART RX FIFO empty (returned 0x00)"]
            byte = self.rx_fifo.popleft()
            self.rx_history.append(byte)
            ch = chr(byte) if 32 <= byte < 127 else f"\\x{byte:02X}"
            return byte, [f"UART RX popped '{ch}' (0x{byte:02X}), remaining={len(self.rx_fifo)}"]
        if offset == self.ERR_CLR:
            return (self.ST_OVERRUN if self.overrun else 0), []
        return super()._on_read(offset, spec)

    def _on_write(self, offset: int, value: int, spec: RegisterSpec) -> Tuple[int, List[str]]:
        if offset == self.TX_DATA:
            ctrl = self.regs[self.CTRL]
            if not (ctrl & self.CR_TX_EN):
                return 0, ["UART TX disabled; byte ignored"]
            byte = value & 0xFF
            self.tx_history.append(byte)
            ch = chr(byte) if 32 <= byte < 127 else f"\\x{byte:02X}"
            notes = [f"UART TX '{ch}' (0x{byte:02X})"]
            if ctrl & self.CR_LOOPBACK:
                if len(self.rx_fifo) >= self.fifo_depth:
                    self.overrun = True
                    notes.append("UART loopback RX overrun!")
                else:
                    self.rx_fifo.append(byte)
                    notes.append(f"UART loopback -> RX FIFO (depth={len(self.rx_fifo)})")
            else:
                self.tx_fifo.append(byte)
                if len(self.tx_fifo) == self.fifo_depth:
                    self.tx_fifo.popleft()
            return byte, notes
        if offset == self.ERR_CLR:
            if value & self.ST_OVERRUN:
                self.overrun = False
                return 0, ["UART OVERRUN flag cleared (W1C)"]
            return self.snapshot_value(self.ERR_CLR), []
        return super()._on_write(offset, value, spec)

    @property
    def tx_text(self) -> str:
        return "".join(chr(b) if 32 <= b < 127 or b in (10, 13) else "." for b in self.tx_history)

    @property
    def irq(self) -> bool:
        ctrl = self.regs[self.CTRL]
        rx_irq = bool((ctrl & self.CR_RX_INT_EN) and len(self.rx_fifo) > 0)
        tx_irq = bool((ctrl & self.CR_TX_INT_EN) and len(self.tx_fifo) == 0)
        return rx_irq or tx_irq


class ProgrammableTimer(PeripheralDevice):
    """32-bit programmable interval down-counter with prescaler and auto-reload."""

    CTRL = 0x00
    LOAD = 0x04
    COUNT = 0x08
    STATUS = 0x0C
    PRESCALER = 0x10

    CR_ENABLE = 1 << 0
    CR_AUTO_RELOAD = 1 << 1
    CR_INT_EN = 1 << 2
    ST_TIMEOUT = 1 << 0

    def __init__(self, base_addr: int = 0x4040) -> None:
        super().__init__(
            name="TIMER",
            base_addr=base_addr,
            specs=[
                RegisterSpec(
                    "TIMER_CTRL",
                    self.CTRL,
                    AccessPolicy.RW,
                    0x00,
                    8,
                    "Timer enable, auto-reload, and interrupt enable",
                    bit_fields={"0": "ENABLE", "1": "AUTO_RELOAD", "2": "INT_EN"},
                ),
                RegisterSpec("TIMER_LOAD", self.LOAD, AccessPolicy.RW, 10, 32, "Reload counter value"),
                RegisterSpec("TIMER_COUNT", self.COUNT, AccessPolicy.RO, 10, 32, "Current down-counter value"),
                RegisterSpec("TIMER_STATUS", self.STATUS, AccessPolicy.W1C, 0x00, 8, "Bit0: TIMEOUT flag (W1C)"),
                RegisterSpec("TIMER_PRESCALER", self.PRESCALER, AccessPolicy.RW, 1, 16, "Bus cycles per timer tick"),
            ],
        )
        self._prescale_acc = 0

    def reset(self) -> None:
        super().reset()
        self._prescale_acc = 0

    def _on_write(self, offset: int, value: int, spec: RegisterSpec) -> Tuple[int, List[str]]:
        if offset == self.LOAD:
            self.regs[self.LOAD] = value
            self.regs[self.COUNT] = value
            return value, [f"TIMER_COUNT reloaded to {value}"]
        if offset == self.PRESCALER:
            clamped = max(1, value)
            self.regs[self.PRESCALER] = clamped
            self._prescale_acc = 0
            return clamped, [f"TIMER_PRESCALER set to {clamped}"]
        return super()._on_write(offset, value, spec)

    def tick(self, cycles: int = 1) -> List[str]:
        notes: List[str] = []
        ctrl = self.regs[self.CTRL]
        if not (ctrl & self.CR_ENABLE):
            return notes
        prescaler = max(1, self.regs[self.PRESCALER])
        for _ in range(cycles):
            self._prescale_acc += 1
            if self._prescale_acc < prescaler:
                continue
            self._prescale_acc = 0
            if self.regs[self.COUNT] > 0:
                self.regs[self.COUNT] -= 1
            if self.regs[self.COUNT] == 0:
                self.regs[self.STATUS] |= self.ST_TIMEOUT
                notes.append("TIMER timeout reached (TIMEOUT=1)")
                if ctrl & self.CR_AUTO_RELOAD:
                    self.regs[self.COUNT] = self.regs[self.LOAD]
                else:
                    self.regs[self.CTRL] &= ~self.CR_ENABLE
        return notes

    @property
    def irq(self) -> bool:
        return bool((self.regs[self.STATUS] & self.ST_TIMEOUT) and (self.regs[self.CTRL] & self.CR_INT_EN))


class InterruptController(PeripheralDevice):
    """System interrupt aggregator and bus performance counters."""

    PENDING = 0x00
    ENABLE = 0x04
    CAUSE = 0x08
    CYCLE_LO = 0x0C
    ERR_COUNT = 0x10
    LAST_ERR_ADDR = 0x14

    IRQ_GPIO = 1 << 0
    IRQ_UART = 1 << 1
    IRQ_TIMER = 1 << 2

    def __init__(self, base_addr: int = 0x4060) -> None:
        super().__init__(
            name="INTC",
            base_addr=base_addr,
            specs=[
                RegisterSpec("INTC_PENDING", self.PENDING, AccessPolicy.RO, 0x00, 8, "Pending IRQ bits (GPIO/UART/TIMER)"),
                RegisterSpec("INTC_ENABLE", self.ENABLE, AccessPolicy.RW, 0x07, 8, "Enabled IRQ mask (default all 3)"),
                RegisterSpec("INTC_CAUSE", self.CAUSE, AccessPolicy.RO, 0x00, 8, "Highest-priority active IRQ (0=None,1=GPIO,2=UART,3=TIMER)"),
                RegisterSpec("SYS_CYCLE_LO", self.CYCLE_LO, AccessPolicy.RO, 0x00, 32, "Elapsed system bus clock cycles"),
                RegisterSpec("SYS_ERR_COUNT", self.ERR_COUNT, AccessPolicy.RO, 0x00, 32, "Total bus fault/error count"),
                RegisterSpec("SYS_LAST_ERR_ADDR", self.LAST_ERR_ADDR, AccessPolicy.RO, 0x00, 32, "Address of last faulting access"),
            ],
        )
        self.pending_bits = 0
        self.cycle_count = 0
        self.err_count = 0
        self.last_err_addr = 0

    def reset(self) -> None:
        super().reset()
        self.pending_bits = 0
        self.cycle_count = 0
        self.err_count = 0
        self.last_err_addr = 0

    def update_state(self, gpio_irq: bool, uart_irq: bool, timer_irq: bool, cycle_count: int, err_count: int, last_err_addr: int) -> None:
        bits = 0
        if gpio_irq:
            bits |= self.IRQ_GPIO
        if uart_irq:
            bits |= self.IRQ_UART
        if timer_irq:
            bits |= self.IRQ_TIMER
        self.pending_bits = bits
        self.cycle_count = cycle_count
        self.err_count = err_count
        self.last_err_addr = last_err_addr

    @property
    def cause(self) -> int:
        active = self.pending_bits & self.regs[self.ENABLE]
        if active & self.IRQ_GPIO:
            return 1
        if active & self.IRQ_UART:
            return 2
        if active & self.IRQ_TIMER:
            return 3
        return 0

    @property
    def active_irq(self) -> bool:
        return self.cause != 0

    def snapshot_value(self, offset: int) -> int:
        if offset == self.PENDING:
            return self.pending_bits
        if offset == self.CAUSE:
            return self.cause
        if offset == self.CYCLE_LO:
            return self.cycle_count & 0xFFFFFFFF
        if offset == self.ERR_COUNT:
            return self.err_count & 0xFFFFFFFF
        if offset == self.LAST_ERR_ADDR:
            return self.last_err_addr & 0xFFFFFFFF
        return super().snapshot_value(offset)

    def _on_read(self, offset: int, spec: RegisterSpec) -> Tuple[int, List[str]]:
        return self.snapshot_value(offset), []
