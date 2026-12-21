"""ROM and RAM memory block models with little-endian multi-width access."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .signals import AccessSize, BusStatus


class MemoryBlock:
    """Base byte-addressable little-endian memory array."""

    def __init__(self, name: str, size_bytes: int, read_only: bool = False) -> None:
        self.name = name
        self.size_bytes = size_bytes
        self.read_only = read_only
        self._mem = bytearray(size_bytes)
        self.read_count = 0
        self.write_count = 0
        self.bytes_read = 0
        self.bytes_written = 0
        self.touched_addresses: set[int] = set()

    def _validate_bounds(self, offset: int, size: AccessSize) -> Optional[BusStatus]:
        if size not in (AccessSize.BYTE, AccessSize.HALFWORD, AccessSize.WORD):
            return BusStatus.ERR_SIZE
        if offset % size.value != 0:
            return BusStatus.ERR_UNALIGNED
        if offset < 0 or offset + size.value > self.size_bytes:
            return BusStatus.ERR_ADDR_RANGE
        return None

    def read(self, offset: int, size: AccessSize = AccessSize.WORD) -> Tuple[Optional[int], BusStatus, List[str]]:
        err = self._validate_bounds(offset, size)
        if err is not None:
            return None, err, [f"{self.name}: access rejected ({err.value})"]
        raw = bytes(self._mem[offset : offset + size.value])
        val = int.from_bytes(raw, byteorder="little", signed=False)
        self.read_count += 1
        self.bytes_read += size.value
        for i in range(size.value):
            self.touched_addresses.add(offset + i)
        return val, BusStatus.OK, []

    def write(
        self, offset: int, value: int, size: AccessSize = AccessSize.WORD
    ) -> Tuple[Optional[int], BusStatus, List[str]]:
        err = self._validate_bounds(offset, size)
        if err is not None:
            return None, err, [f"{self.name}: access rejected ({err.value})"]
        if self.read_only:
            return None, BusStatus.ERR_READ_ONLY, [f"{self.name}: write blocked (read-only memory)"]
        masked = value & size.mask
        self._mem[offset : offset + size.value] = masked.to_bytes(size.value, byteorder="little", signed=False)
        self.write_count += 1
        self.bytes_written += size.value
        for i in range(size.value):
            self.touched_addresses.add(offset + i)
        return masked, BusStatus.OK, []

    def dump(self, start_offset: int = 0, length: int = 32) -> List[Dict[str, object]]:
        """Return a structured hex/ASCII dump slice."""
        rows: List[Dict[str, object]] = []
        end = min(self.size_bytes, start_offset + length)
        for off in range(start_offset, end, 16):
            chunk = self._mem[off : min(end, off + 16)]
            hex_bytes = " ".join(f"{b:02X}" for b in chunk)
            ascii_txt = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            rows.append({"offset": f"0x{off:03X}", "hex": hex_bytes, "ascii": ascii_txt})
        return rows

    def utilization_pct(self) -> float:
        return round((len(self.touched_addresses) / self.size_bytes) * 100.0, 2) if self.size_bytes else 0.0

    def stats(self) -> Dict[str, object]:
        return {
            "name": self.name,
            "size_bytes": self.size_bytes,
            "read_only": self.read_only,
            "read_count": self.read_count,
            "write_count": self.write_count,
            "bytes_read": self.bytes_read,
            "bytes_written": self.bytes_written,
            "unique_bytes_touched": len(self.touched_addresses),
            "utilization_pct": self.utilization_pct(),
        }


class ROMBlock(MemoryBlock):
    """4 KB Read-Only Boot ROM preloaded with reset vector, version, and firmware banner."""

    def __init__(self, size_bytes: int = 0x1000, image: Optional[Dict[int, int]] = None) -> None:
        super().__init__(name="ROM", size_bytes=size_bytes, read_only=True)
        self._load_default_firmware()
        if image:
            for offset, value in image.items():
                if 0 <= offset + 4 <= self.size_bytes:
                    self._mem[offset : offset + 4] = (value & 0xFFFFFFFF).to_bytes(4, "little")

    def _load_default_firmware(self) -> None:
        # Reset vector & signature words
        preset_words = {
            0x0000: 0x00000010,  # Initial boot entry pointer
            0x0004: 0xDEADBEEF,  # Boot ROM magic signature
            0x0008: 0x00010200,  # Firmware version v1.2.0
            0x000C: 0x10001FFF,  # RAM base (hi=0x1000) / top (lo=0x1FFF) descriptor
            0x0010: 0x13000001,  # Pseudo-instruction: INIT_BUS
            0x0014: 0x24004000,  # Pseudo-instruction: LOAD_MMIO_BASE 0x4000
            0x0018: 0x350000FF,  # Pseudo-instruction: CFG_GPIO_DIR 0xFF
            0x001C: 0x46000000,  # Pseudo-instruction: HALT_WAIT_IRQ
        }
        for off, word in preset_words.items():
            self._mem[off : off + 4] = word.to_bytes(4, byteorder="little", signed=False)

        banner = b"MMIO-BUS-SIM v1.2 BOOT ROM OK\x00"
        self._mem[0x0020 : 0x0020 + len(banner)] = banner

        # Small sine/CRC lookup constants at 0x0100
        lut = [0x00, 0x19, 0x32, 0x4A, 0x62, 0x78, 0x8E, 0xA2, 0xB4, 0xC5, 0xD4, 0xE1, 0xEC, 0xF4, 0xFB, 0xFF]
        self._mem[0x0100 : 0x0100 + len(lut)] = bytes(lut)

    def reset_stats(self) -> None:
        self.read_count = 0
        self.write_count = 0
        self.bytes_read = 0
        self.bytes_written = 0
        self.touched_addresses.clear()


class RAMBlock(MemoryBlock):
    """4 KB Read/Write System RAM with dirty-page/address tracking."""

    def __init__(self, size_bytes: int = 0x1000) -> None:
        super().__init__(name="RAM", size_bytes=size_bytes, read_only=False)
        self.dirty_addresses: set[int] = set()

    def write(
        self, offset: int, value: int, size: AccessSize = AccessSize.WORD
    ) -> Tuple[Optional[int], BusStatus, List[str]]:
        val, status, notes = super().write(offset, value, size)
        if status == BusStatus.OK:
            for i in range(size.value):
                self.dirty_addresses.add(offset + i)
        return val, status, notes

    def reset(self) -> None:
        self._mem = bytearray(self.size_bytes)
        self.read_count = 0
        self.write_count = 0
        self.bytes_read = 0
        self.bytes_written = 0
        self.touched_addresses.clear()
        self.dirty_addresses.clear()

    def stats(self) -> Dict[str, object]:
        base = super().stats()
        base["dirty_bytes"] = len(self.dirty_addresses)
        return base
