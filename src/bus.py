"""System Bus integrating Address Decoder, ROM, RAM, MMIO peripherals, timing & trace."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Dict, List, Optional

from .address_decoder import AddressDecoder
from .memory import RAMBlock, ROMBlock
from .peripherals import GPIOController, InterruptController, PeripheralDevice, ProgrammableTimer, UARTController
from .signals import AccessSize, BusOp, BusSignals, BusStatus, BusTransaction


class SystemBus:
    """Cycle-accurate functional model of a 16-bit address / 32-bit data system bus."""

    def __init__(self, use_wait_states: bool = True) -> None:
        self.use_wait_states = use_wait_states
        self.decoder = AddressDecoder()
        self.rom = ROMBlock()
        self.ram = RAMBlock()
        self.gpio = GPIOController(base_addr=0x4000)
        self.uart = UARTController(base_addr=0x4020)
        self.timer = ProgrammableTimer(base_addr=0x4040)
        self.intc = InterruptController(base_addr=0x4060)

        self.peripherals: Dict[str, PeripheralDevice] = {
            "CS_GPIO": self.gpio,
            "CS_UART": self.uart,
            "CS_TIMER": self.timer,
            "CS_INTC": self.intc,
        }

        self.cycle = 0
        self.err_count = 0
        self.last_err_addr = 0
        self.trace: List[BusTransaction] = []
        self.last_signals: Optional[BusSignals] = None
        self._tx_counter = 0

    def reset(self) -> None:
        self.decoder.reset_stats()
        self.rom.reset_stats()
        self.ram.reset()
        for dev in self.peripherals.values():
            dev.reset()
        self.cycle = 0
        self.err_count = 0
        self.last_err_addr = 0
        self.trace.clear()
        self.last_signals = None
        self._tx_counter = 0

    def _sync_intc(self) -> None:
        self.intc.update_state(
            gpio_irq=self.gpio.irq,
            uart_irq=self.uart.irq,
            timer_irq=self.timer.irq,
            cycle_count=self.cycle,
            err_count=self.err_count,
            last_err_addr=self.last_err_addr,
        )

    def advance_cycles(self, cycles: int = 1) -> List[str]:
        """Advance system clock by N cycles, ticking synchronous peripherals."""
        events: List[str] = []
        self.cycle += cycles
        events.extend(self.timer.tick(cycles))
        self._sync_intc()
        return events

    def _execute(
        self,
        op: BusOp,
        address: int,
        value: Optional[int],
        size: int | AccessSize,
        master: str,
        note: str,
    ) -> BusTransaction:
        access_size = AccessSize(size) if isinstance(size, int) and size in (1, 2, 4) else (
            size if isinstance(size, AccessSize) else AccessSize.WORD
        )
        size_invalid = isinstance(size, int) and size not in (1, 2, 4)

        self._tx_counter += 1
        start_cycle = self.cycle
        side_effects: List[str] = []
        reg_name: Optional[str] = None
        result_data: Optional[int] = None
        status = BusStatus.OK

        dec = self.decoder.decode(address)
        wait_states = dec.wait_states if self.use_wait_states else 0
        latency = 1 + wait_states

        # Refresh INTC before reading system counters/status so values are exact
        self._sync_intc()

        if size_invalid:
            status = BusStatus.ERR_SIZE
            side_effects.append(f"Invalid access size: {size} bytes (expected 1, 2, or 4)")
        elif not dec.mapped:
            status = BusStatus.ERR_UNMAPPED
            side_effects.append(f"No slave asserted CS for 0x{address:04X}")
        elif dec.chip_select == "CS_ROM":
            assert dec.offset is not None
            if op == BusOp.READ:
                result_data, status, notes = self.rom.read(dec.offset, access_size)
            else:
                result_data, status, notes = self.rom.write(dec.offset, value or 0, access_size)
            side_effects.extend(notes)
        elif dec.chip_select == "CS_RAM":
            assert dec.offset is not None
            if op == BusOp.READ:
                result_data, status, notes = self.ram.read(dec.offset, access_size)
            else:
                result_data, status, notes = self.ram.write(dec.offset, value or 0, access_size)
            side_effects.extend(notes)
        elif dec.chip_select in self.peripherals:
            assert dec.offset is not None
            dev = self.peripherals[dec.chip_select]
            if op == BusOp.READ:
                result_data, status, reg_name, notes = dev.read(dec.offset, access_size)
            else:
                result_data, status, reg_name, notes = dev.write(dec.offset, value or 0, access_size)
            side_effects.extend(notes)
        else:
            status = BusStatus.ERR_UNMAPPED

        bus_err = status != BusStatus.OK
        if bus_err:
            self.err_count += 1
            self.last_err_addr = address & 0xFFFF

        # Advance bus clock and tick timer/peripherals across transaction duration
        side_effects.extend(self.advance_cycles(latency))
        end_cycle = self.cycle

        self.last_signals = BusSignals(
            address=address,
            data=0 if result_data is None else result_data,
            op=op,
            size=access_size,
            chip_select=dec.chip_select,
            wait_states=wait_states,
            ready=True,
            ack=not bus_err,
            bus_err=bus_err,
            irq=self.intc.active_irq,
            irq_vector=self.intc.cause,
        )

        tx = BusTransaction(
            tx_id=self._tx_counter,
            start_cycle=start_cycle,
            end_cycle=end_cycle,
            latency_cycles=latency,
            wait_states=wait_states,
            master=master,
            op=op,
            address=address,
            size=access_size,
            requested_value=None if value is None else (value & access_size.mask),
            data=result_data,
            target=dec.region.name if dec.region else "UNMAPPED",
            chip_select=dec.chip_select,
            offset=dec.offset,
            register_name=reg_name,
            status=status,
            bus_err=bus_err,
            irq_asserted=self.intc.active_irq,
            irq_cause=self.intc.cause,
            note=note,
            side_effects=side_effects,
        )
        self.trace.append(tx)
        return tx

    def read(
        self,
        address: int,
        size: int | AccessSize = AccessSize.WORD,
        master: str = "CPU",
        note: str = "",
    ) -> BusTransaction:
        return self._execute(BusOp.READ, address, None, size, master, note)

    def write(
        self,
        address: int,
        value: int,
        size: int | AccessSize = AccessSize.WORD,
        master: str = "CPU",
        note: str = "",
    ) -> BusTransaction:
        return self._execute(BusOp.WRITE, address, value, size, master, note)

    def inject_gpio(self, pin_state: int) -> List[str]:
        notes = self.gpio.set_external_input(pin_state)
        self._sync_intc()
        return notes

    def inject_uart_rx(self, text: str) -> List[str]:
        notes = self.uart.inject_rx_bytes(text.encode("ascii", errors="replace"))
        self._sync_intc()
        return notes

    def snapshot(self) -> Dict[str, object]:
        self._sync_intc()
        return {
            "cycle": self.cycle,
            "transactions": len(self.trace),
            "err_count": self.err_count,
            "last_err_addr": f"0x{self.last_err_addr:04X}",
            "irq_active": self.intc.active_irq,
            "irq_cause": self.intc.cause,
            "use_wait_states": self.use_wait_states,
            "uart_tx_text": self.uart.tx_text,
            "gpio_external_pins": f"0x{self.gpio.external_pins:02X}",
            "memory_map": self.decoder.memory_map_table(),
            "decode_counts": dict(self.decoder.decode_counts),
            "rom_stats": self.rom.stats(),
            "ram_stats": self.ram.stats(),
            "rom_dump": self.rom.dump(0x0000, 64),
            "ram_dump": self.ram.dump(0x0000, 64),
            "peripherals": {
                "GPIO": self.gpio.register_map(),
                "UART": self.uart.register_map(),
                "TIMER": self.timer.register_map(),
                "INTC": self.intc.register_map(),
            },
        }

    def export_trace_csv(self, path: str | Path) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = [
            "tx_id",
            "start_cycle",
            "end_cycle",
            "latency_cycles",
            "wait_states",
            "master",
            "op",
            "address",
            "size_bytes",
            "data",
            "target",
            "chip_select",
            "register_name",
            "status",
            "bus_err",
            "irq",
            "irq_cause",
            "note",
            "side_effects",
        ]
        with out.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for tx in self.trace:
                writer.writerow(tx.to_csv_row())
        return out

    def export_trace_json(self, path: str | Path) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "summary": self.snapshot(),
            "trace": [tx.to_dict() for tx in self.trace],
        }
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return out
