"""Comprehensive unit and integration test suite for the MMIO Bus Simulator."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from src.address_decoder import AddressDecoder
from src.analyzer import run_benchmark_comparison
from src.bus import SystemBus
from src.signals import AccessSize, BusStatus
from src.workload import load_workload, run_workload

ROOT = Path(__file__).resolve().parent.parent


class TestAddressDecoder(unittest.TestCase):
    def setUp(self) -> None:
        self.dec = AddressDecoder()

    def test_rom_boundaries(self) -> None:
        for addr in (0x0000, 0x0555, 0x0FFF):
            r = self.dec.decode(addr)
            self.assertTrue(r.mapped)
            self.assertEqual(r.chip_select, "CS_ROM")
            self.assertEqual(r.wait_states, 0)
            self.assertEqual(r.cs_lines["CS_ROM"], 1)
            self.assertEqual(r.cs_lines["CS_RAM"], 0)

    def test_ram_boundaries(self) -> None:
        for addr in (0x1000, 0x1800, 0x1FFF):
            r = self.dec.decode(addr)
            self.assertTrue(r.mapped)
            self.assertEqual(r.chip_select, "CS_RAM")
            self.assertEqual(r.offset, addr - 0x1000)
            self.assertEqual(r.wait_states, 1)

    def test_mmio_subdecoding(self) -> None:
        cases = [
            (0x4000, "CS_GPIO"),
            (0x401F, "CS_GPIO"),
            (0x4020, "CS_UART"),
            (0x403F, "CS_UART"),
            (0x4040, "CS_TIMER"),
            (0x405F, "CS_TIMER"),
            (0x4060, "CS_INTC"),
            (0x407F, "CS_INTC"),
        ]
        for addr, expected_cs in cases:
            r = self.dec.decode(addr)
            self.assertTrue(r.mapped)
            self.assertEqual(r.chip_select, expected_cs)
            self.assertEqual(r.cs_lines["CS_MMIO"], 1)
            self.assertEqual(r.wait_states, 2)

    def test_unmapped_and_out_of_range(self) -> None:
        for addr in (0x2000, 0x3FFF, 0x4080, 0x40FF, 0x8000, 0xFFFF, 0x10000, -1):
            r = self.dec.decode(addr)
            self.assertFalse(r.mapped)
            self.assertEqual(r.chip_select, "NONE")


class TestMemoryBlocks(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = SystemBus(use_wait_states=True)

    def test_rom_default_words(self) -> None:
        self.assertEqual(self.bus.read(0x0000).data, 0x00000010)
        self.assertEqual(self.bus.read(0x0004).data, 0xDEADBEEF)
        self.assertEqual(self.bus.read(0x0008).data, 0x00010200)
        self.assertEqual(self.bus.read(0x0104, size=1).data, 0x62)

    def test_rom_write_rejected(self) -> None:
        tx = self.bus.write(0x0004, 0x12345678)
        self.assertEqual(tx.status, BusStatus.ERR_READ_ONLY)
        self.assertTrue(tx.bus_err)
        self.assertEqual(self.bus.read(0x0004).data, 0xDEADBEEF)

    def test_ram_word_halfword_byte_little_endian(self) -> None:
        tx = self.bus.write(0x1000, 0xAABBCCDD, size=4)
        self.assertEqual(tx.status, BusStatus.OK)
        self.assertEqual(self.bus.read(0x1000, size=4).data, 0xAABBCCDD)
        self.assertEqual(self.bus.read(0x1000, size=2).data, 0xCCDD)
        self.assertEqual(self.bus.read(0x1002, size=2).data, 0xAABB)
        self.assertEqual(self.bus.read(0x1000, size=1).data, 0xDD)
        self.assertEqual(self.bus.read(0x1003, size=1).data, 0xAA)

    def test_ram_partial_byte_overwrite(self) -> None:
        self.bus.write(0x1010, 0x11223344, size=4)
        self.bus.write(0x1011, 0xFF, size=1)
        self.assertEqual(self.bus.read(0x1010, size=4).data, 0x1122FF44)

    def test_ram_unaligned_and_boundary_fault(self) -> None:
        self.assertEqual(self.bus.read(0x1002, size=4).status, BusStatus.ERR_UNALIGNED)
        self.assertEqual(self.bus.read(0x1001, size=2).status, BusStatus.ERR_UNALIGNED)
        self.assertEqual(self.bus.read(0x1FFE, size=4).status, BusStatus.ERR_UNALIGNED)
        self.assertEqual(self.bus.write(0x1FFC, 0x12345678, size=4).status, BusStatus.OK)

    def test_invalid_access_size(self) -> None:
        tx = self.bus.read(0x1000, size=3)
        self.assertEqual(tx.status, BusStatus.ERR_SIZE)
        self.assertTrue(tx.bus_err)


class TestGPIOPeripheral(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = SystemBus()

    def test_gpio_output_and_toggle(self) -> None:
        self.bus.write(0x4000, 0x0F)  # DIR: lower nibble output
        self.bus.write(0x4004, 0x0A)  # OUT: 1010
        self.assertEqual(self.bus.read(0x4008).data, 0x0A)
        self.bus.write(0x4014, 0x0F)  # TOGGLE
        self.assertEqual(self.bus.read(0x4004).data, 0x05)

    def test_gpio_external_input_and_rising_edge_irq(self) -> None:
        self.bus.write(0x4000, 0x0F)  # pins[7:4] inputs
        self.bus.write(0x400C, 0x10)  # enable IRQ on pin4
        self.bus.inject_gpio(0x50)
        self.assertTrue(self.bus.gpio.irq)
        self.assertEqual(self.bus.read(0x4008).data, 0x50)
        self.assertEqual(self.bus.read(0x4068).data, 1)  # INTC_CAUSE = GPIO
        self.bus.write(0x4010, 0x10)  # W1C clear
        self.assertFalse(self.bus.gpio.irq)

    def test_gpio_ro_wo_and_reserved_faults(self) -> None:
        self.assertEqual(self.bus.write(0x4008, 0xFF).status, BusStatus.ERR_READ_ONLY)
        self.assertEqual(self.bus.read(0x4014).status, BusStatus.ERR_WRITE_ONLY)
        self.assertEqual(self.bus.read(0x4018).status, BusStatus.ERR_RESERVED_REG)


class TestUARTPeripheral(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = SystemBus()

    def test_uart_loopback_fifo_and_irq(self) -> None:
        self.bus.write(0x402C, 0x0F)  # TX|RX|LOOPBACK|RX_INT_EN
        for ch in "OK!":
            self.bus.write(0x4020, ord(ch), size=1)
        st = self.bus.read(0x4028).data
        self.assertTrue(st & 0x04)  # RX_AVAIL
        self.assertTrue(self.bus.uart.irq)
        received = "".join(chr(self.bus.read(0x4024, size=1).data) for _ in range(3))
        self.assertEqual(received, "OK!")
        self.assertFalse(self.bus.uart.irq)

    def test_uart_rx_overrun_and_w1c_clear(self) -> None:
        self.bus.inject_uart_rx("ABCDEFGHIJ")  # 10 bytes > 8-byte FIFO
        self.assertTrue(self.bus.read(0x4028).data & 0x10)  # OVERRUN set
        self.bus.write(0x4034, 0x10)  # W1C clear OVERRUN
        self.assertFalse(self.bus.read(0x4028).data & 0x10)

    def test_uart_tx_write_only_and_rx_read_only(self) -> None:
        self.assertEqual(self.bus.read(0x4020).status, BusStatus.ERR_WRITE_ONLY)
        self.assertEqual(self.bus.write(0x4024, 0x41).status, BusStatus.ERR_READ_ONLY)


class TestTimerAndINTC(unittest.TestCase):
    def setUp(self) -> None:
        self.bus = SystemBus()

    def test_timer_auto_reload_and_irq(self) -> None:
        self.bus.write(0x4044, 16)    # LOAD = 16 (longer than MMIO read/write latency)
        self.bus.write(0x4050, 1)     # PRESCALER = 1
        self.bus.write(0x4040, 0x07)  # ENABLE|AUTO_RELOAD|INT_EN (ticks 3 cycles during write)
        self.bus.advance_cycles(14)   # crosses 0 and reloads to 16
        self.assertTrue(self.bus.timer.irq)
        self.assertEqual(self.bus.read(0x404C).data, 1)
        self.assertEqual(self.bus.read(0x4068).data, 3)  # TIMER cause
        self.bus.write(0x404C, 1)  # W1C clear
        self.assertFalse(self.bus.timer.irq)

    def test_timer_prescaler_divides_ticks(self) -> None:
        self.bus.write(0x4044, 3)
        self.bus.write(0x4050, 4)     # 4 bus cycles per tick
        self.bus.write(0x4040, 0x01)  # ENABLE only
        self.bus.advance_cycles(4)
        self.assertEqual(self.bus.timer.regs[0x08], 2)

    def test_intc_priority_order(self) -> None:
        self.bus.write(0x400C, 0x01)
        self.bus.inject_gpio(0x01)
        self.bus.write(0x402C, 0x0F)
        self.bus.write(0x4020, ord("X"), size=1)
        self.bus.write(0x4044, 2)
        self.bus.write(0x4040, 0x07)
        self.bus.advance_cycles(3)
        # All three pending -> GPIO (1) has highest priority
        self.assertEqual(self.bus.read(0x4060).data, 0x07)
        self.assertEqual(self.bus.read(0x4068).data, 1)
        # Mask GPIO in INTC_ENABLE -> UART (2) becomes highest
        self.bus.write(0x4064, 0x06)
        self.assertEqual(self.bus.read(0x4068).data, 2)


class TestTimingWorkloadsAndExports(unittest.TestCase):
    def test_wait_state_timing_model(self) -> None:
        ws_bus = SystemBus(use_wait_states=True)
        self.assertEqual(ws_bus.read(0x0000).latency_cycles, 1)  # ROM 0 WS
        self.assertEqual(ws_bus.write(0x1000, 1).latency_cycles, 2)  # RAM 1 WS
        self.assertEqual(ws_bus.read(0x4000).latency_cycles, 3)  # MMIO 2 WS
        self.assertEqual(ws_bus.read(0x3000).latency_cycles, 1)  # Unmapped fault
        self.assertEqual(ws_bus.cycle, 7)

        ideal_bus = SystemBus(use_wait_states=False)
        ideal_bus.read(0x0000)
        ideal_bus.write(0x1000, 1)
        ideal_bus.read(0x4000)
        ideal_bus.read(0x3000)
        self.assertEqual(ideal_bus.cycle, 4)

    def test_sample_workload_all_checks_pass(self) -> None:
        bus = SystemBus()
        res = run_workload(bus, load_workload(ROOT / "workloads" / "sample_workload.json"))
        self.assertTrue(res.all_passed, f"Failed checks: {[c for c in res.checks if not c.passed]}")
        self.assertEqual(bus.uart.tx_text, "HELLO!")
        self.assertEqual(bus.err_count, 0)

    def test_fault_workload_all_checks_pass(self) -> None:
        bus = SystemBus()
        res = run_workload(bus, load_workload(ROOT / "workloads" / "fault_workload.json"))
        self.assertTrue(res.all_passed, f"Failed checks: {[c for c in res.checks if not c.passed]}")
        self.assertEqual(bus.err_count, 9)

    def test_benchmark_comparison_metrics(self) -> None:
        comp = run_benchmark_comparison(ROOT / "workloads" / "benchmark_workload.json")
        self.assertGreater(comp["realistic"]["elapsed_cycles"], comp["ideal"]["elapsed_cycles"])
        self.assertGreater(comp["realistic"]["total_transactions"], 150)
        self.assertGreater(comp["comparison"]["slowdown_factor"], 1.0)


def run_and_save_results() -> unittest.TestResult:
    suite = unittest.defaultTestLoader.loadTestsFromModule(__import__(__name__))
    lines: list[str] = []

    class CaptureStream:
        def write(self, s: str) -> None:
            lines.append(s)

        def flush(self) -> None:
            pass

    stream = CaptureStream()
    runner = unittest.TextTestRunner(stream=stream, verbosity=2)
    result = runner.run(suite)
    output_text = "".join(lines)
    out_dir = ROOT / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "test_results.txt").write_text(output_text, encoding="utf-8")
    (out_dir / "test_results.json").write_text(
        json.dumps(
            {
                "tests_run": result.testsRun,
                "failures": len(result.failures),
                "errors": len(result.errors),
                "passed": result.testsRun - len(result.failures) - len(result.errors),
                "all_passed": result.wasSuccessful(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(output_text)
    return result


if __name__ == "__main__":
    res = run_and_save_results()
    raise SystemExit(0 if res.wasSuccessful() else 1)
