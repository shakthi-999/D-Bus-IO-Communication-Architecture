"""16-bit Address Decoder modeling explicit chip-select logic and wait states."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class MemoryRegion:
    """Contiguous region in the 16-bit system address space."""

    name: str
    chip_select: str
    start_addr: int
    end_addr: int
    wait_states: int
    is_mmio: bool
    access_summary: str
    boolean_expr: str
    description: str

    @property
    def size_bytes(self) -> int:
        return self.end_addr - self.start_addr + 1

    def contains(self, address: int) -> bool:
        return self.start_addr <= address <= self.end_addr

    def to_dict(self) -> Dict[str, object]:
        return {
            "name": self.name,
            "chip_select": self.chip_select,
            "start_addr": f"0x{self.start_addr:04X}",
            "end_addr": f"0x{self.end_addr:04X}",
            "size_bytes": self.size_bytes,
            "wait_states": self.wait_states,
            "is_mmio": self.is_mmio,
            "access_summary": self.access_summary,
            "boolean_expr": self.boolean_expr,
            "description": self.description,
        }


@dataclass(frozen=True)
class DecodeResult:
    """Output of the combinational address decoder."""

    address: int
    address_bin: str
    mapped: bool
    region: Optional[MemoryRegion]
    chip_select: str
    offset: Optional[int]
    wait_states: int
    cs_lines: Dict[str, int]
    active_rule: str


class AddressDecoder:
    """Combinational 16-bit address decoder using Boolean prefix logic.

    Address map (64 KB total, A[15:0]):
      0x0000 - 0x0FFF (4 KB)  : CS_ROM   (A[15:12] == 0000)
      0x1000 - 0x1FFF (4 KB)  : CS_RAM   (A[15:12] == 0001)
      0x4000 - 0x40FF (256 B) : CS_MMIO  (A[15:8]  == 0100_0000)
        0x4000 - 0x401F (32 B): CS_GPIO  (A[7:5] == 000)
        0x4020 - 0x403F (32 B): CS_UART  (A[7:5] == 001)
        0x4040 - 0x405F (32 B): CS_TIMER (A[7:5] == 010)
        0x4060 - 0x407F (32 B): CS_INTC  (A[7:5] == 011)
      All other addresses     : UNMAPPED (BUS_ERR)
    """

    ADDR_SPACE_SIZE = 0x10000  # 64 KB (16-bit address bus)

    def __init__(self, regions: Optional[List[MemoryRegion]] = None) -> None:
        self.regions: List[MemoryRegion] = regions or self.default_regions()
        self.decode_counts: Dict[str, int] = {r.chip_select: 0 for r in self.regions}
        self.decode_counts["UNMAPPED"] = 0

    @staticmethod
    def default_regions() -> List[MemoryRegion]:
        return [
            MemoryRegion(
                name="ROM",
                chip_select="CS_ROM",
                start_addr=0x0000,
                end_addr=0x0FFF,
                wait_states=0,
                is_mmio=False,
                access_summary="RO",
                boolean_expr="!A15 · !A14 · !A13 · !A12",
                description="4 KB Boot ROM (reset vectors, firmware constants, lookup tables)",
            ),
            MemoryRegion(
                name="RAM",
                chip_select="CS_RAM",
                start_addr=0x1000,
                end_addr=0x1FFF,
                wait_states=1,
                is_mmio=False,
                access_summary="RW",
                boolean_expr="!A15 · !A14 · !A13 · A12",
                description="4 KB System RAM (read/write little-endian data memory)",
            ),
            MemoryRegion(
                name="GPIO",
                chip_select="CS_GPIO",
                start_addr=0x4000,
                end_addr=0x401F,
                wait_states=2,
                is_mmio=True,
                access_summary="MMIO (RW/RO/WO/W1C)",
                boolean_expr="CS_MMIO · !A7 · !A6 · !A5",
                description="General-Purpose I/O controller (DIR, OUT, IN, INT_EN, INT_STAT, TOGGLE)",
            ),
            MemoryRegion(
                name="UART",
                chip_select="CS_UART",
                start_addr=0x4020,
                end_addr=0x403F,
                wait_states=2,
                is_mmio=True,
                access_summary="MMIO (WO/RO/RW/W1C)",
                boolean_expr="CS_MMIO · !A7 · !A6 · A5",
                description="UART serial controller with 8-byte TX/RX FIFOs and loopback",
            ),
            MemoryRegion(
                name="TIMER",
                chip_select="CS_TIMER",
                start_addr=0x4040,
                end_addr=0x405F,
                wait_states=2,
                is_mmio=True,
                access_summary="MMIO (RW/RO/W1C)",
                boolean_expr="CS_MMIO · !A7 · A6 · !A5",
                description="Programmable interval down-counter with prescaler and auto-reload",
            ),
            MemoryRegion(
                name="INTC",
                chip_select="CS_INTC",
                start_addr=0x4060,
                end_addr=0x407F,
                wait_states=2,
                is_mmio=True,
                access_summary="MMIO (RO/RW)",
                boolean_expr="CS_MMIO · !A7 · A6 · A5",
                description="Interrupt & system status controller (IRQ aggregation, cycle & fault counters)",
            ),
        ]

    @staticmethod
    def decode_bits(address: int) -> Dict[str, int]:
        """Extract individual address lines A0..A15."""
        return {f"A{i}": (address >> i) & 1 for i in range(16)}

    @staticmethod
    def format_address_bits(address: int) -> str:
        raw = f"{address:016b}"
        return f"{raw[0:4]} {raw[4:8]} {raw[8:12]} {raw[12:16]}"

    def decode(self, address: int, record_hit: bool = True) -> DecodeResult:
        """Decode a 16-bit address into chip-select lines and region offset."""
        if not (0 <= address < self.ADDR_SPACE_SIZE):
            cs_lines = {r.chip_select: 0 for r in self.regions}
            cs_lines["CS_MMIO"] = 0
            if record_hit:
                self.decode_counts["UNMAPPED"] += 1
            return DecodeResult(
                address=address,
                address_bin="OUT_OF_RANGE",
                mapped=False,
                region=None,
                chip_select="NONE",
                offset=None,
                wait_states=0,
                cs_lines=cs_lines,
                active_rule="ADDR >= 0x10000 (out of 16-bit range)",
            )

        a = self.decode_bits(address)
        cs_rom = int(not a["A15"] and not a["A14"] and not a["A13"] and not a["A12"])
        cs_ram = int(not a["A15"] and not a["A14"] and not a["A13"] and a["A12"])
        cs_mmio = int(
            not a["A15"]
            and a["A14"]
            and not a["A13"]
            and not a["A12"]
            and not a["A11"]
            and not a["A10"]
            and not a["A9"]
            and not a["A8"]
        )
        cs_gpio = int(cs_mmio and not a["A7"] and not a["A6"] and not a["A5"])
        cs_uart = int(cs_mmio and not a["A7"] and not a["A6"] and a["A5"])
        cs_timer = int(cs_mmio and not a["A7"] and a["A6"] and not a["A5"])
        cs_intc = int(cs_mmio and not a["A7"] and a["A6"] and a["A5"])

        cs_lines: Dict[str, int] = {
            "CS_ROM": cs_rom,
            "CS_RAM": cs_ram,
            "CS_MMIO": cs_mmio,
            "CS_GPIO": cs_gpio,
            "CS_UART": cs_uart,
            "CS_TIMER": cs_timer,
            "CS_INTC": cs_intc,
        }

        matched_region: Optional[MemoryRegion] = None
        for region in self.regions:
            if cs_lines.get(region.chip_select, 0) == 1:
                matched_region = region
                break

        if matched_region is not None:
            if record_hit:
                self.decode_counts[matched_region.chip_select] = (
                    self.decode_counts.get(matched_region.chip_select, 0) + 1
                )
            return DecodeResult(
                address=address,
                address_bin=self.format_address_bits(address),
                mapped=True,
                region=matched_region,
                chip_select=matched_region.chip_select,
                offset=address - matched_region.start_addr,
                wait_states=matched_region.wait_states,
                cs_lines=cs_lines,
                active_rule=matched_region.boolean_expr,
            )

        if record_hit:
            self.decode_counts["UNMAPPED"] += 1
        return DecodeResult(
            address=address,
            address_bin=self.format_address_bits(address),
            mapped=False,
            region=None,
            chip_select="NONE",
            offset=None,
            wait_states=0,
            cs_lines=cs_lines,
            active_rule="!(CS_ROM + CS_RAM + CS_GPIO + CS_UART + CS_TIMER + CS_INTC)",
        )

    def reset_stats(self) -> None:
        for k in self.decode_counts:
            self.decode_counts[k] = 0

    def memory_map_table(self) -> List[Dict[str, object]]:
        return [r.to_dict() for r in self.regions]
