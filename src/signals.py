"""Core bus signals, enumerations, register metadata, and transaction records."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import Any, Dict, List, Optional


class BusOp(str, Enum):
    READ = "READ"
    WRITE = "WRITE"


class AccessSize(IntEnum):
    BYTE = 1
    HALFWORD = 2
    WORD = 4

    @property
    def mask(self) -> int:
        return (1 << (self.value * 8)) - 1

    @property
    def label(self) -> str:
        return {1: "B", 2: "H", 4: "W"}[self.value]


class AccessPolicy(str, Enum):
    RW = "RW"    # Read / Write
    RO = "RO"    # Read Only (writes fault)
    WO = "WO"    # Write Only (reads fault)
    W1C = "W1C"  # Read returns flags; writing 1 clears the corresponding bit


class BusStatus(str, Enum):
    OK = "OK"
    ERR_UNMAPPED = "BUS_ERR_UNMAPPED"
    ERR_READ_ONLY = "BUS_ERR_READ_ONLY"
    ERR_WRITE_ONLY = "BUS_ERR_WRITE_ONLY"
    ERR_UNALIGNED = "BUS_ERR_UNALIGNED"
    ERR_RESERVED_REG = "BUS_ERR_RESERVED_REG"
    ERR_ADDR_RANGE = "BUS_ERR_ADDR_RANGE"
    ERR_SIZE = "BUS_ERR_INVALID_SIZE"


@dataclass(frozen=True)
class RegisterSpec:
    """Metadata describing a memory-mapped peripheral register."""

    name: str
    offset: int
    policy: AccessPolicy
    reset_value: int
    width_bits: int = 32
    description: str = ""
    bit_fields: Dict[str, str] = field(default_factory=dict)


@dataclass
class BusSignals:
    """Snapshot of the simulated system bus lines during a transaction."""

    address: int
    data: int
    op: BusOp
    size: AccessSize
    chip_select: str
    wait_states: int
    ready: bool
    ack: bool
    bus_err: bool
    irq: bool
    irq_vector: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "address": f"0x{self.address:04X}",
            "data": f"0x{self.data:08X}",
            "op": self.op.value,
            "size": self.size.value,
            "chip_select": self.chip_select,
            "wait_states": self.wait_states,
            "ready": self.ready,
            "ack": self.ack,
            "bus_err": self.bus_err,
            "irq": self.irq,
            "irq_vector": self.irq_vector,
        }


@dataclass
class BusTransaction:
    """Complete trace record for a single bus read or write transaction."""

    tx_id: int
    start_cycle: int
    end_cycle: int
    latency_cycles: int
    wait_states: int
    master: str
    op: BusOp
    address: int
    size: AccessSize
    requested_value: Optional[int]
    data: Optional[int]
    target: str
    chip_select: str
    offset: Optional[int]
    register_name: Optional[str]
    status: BusStatus
    bus_err: bool
    irq_asserted: bool
    irq_cause: int
    note: str = ""
    side_effects: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status == BusStatus.OK

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tx_id": self.tx_id,
            "start_cycle": self.start_cycle,
            "end_cycle": self.end_cycle,
            "latency_cycles": self.latency_cycles,
            "wait_states": self.wait_states,
            "master": self.master,
            "op": self.op.value,
            "address": f"0x{self.address:04X}",
            "address_bin": f"{self.address:016b}",
            "size": self.size.value,
            "size_label": self.size.label,
            "requested_value": None if self.requested_value is None else f"0x{self.requested_value:08X}",
            "data": None if self.data is None else f"0x{self.data:08X}",
            "target": self.target,
            "chip_select": self.chip_select,
            "offset": None if self.offset is None else f"0x{self.offset:03X}",
            "register_name": self.register_name,
            "status": self.status.value,
            "bus_err": self.bus_err,
            "irq_asserted": self.irq_asserted,
            "irq_cause": self.irq_cause,
            "note": self.note,
            "side_effects": list(self.side_effects),
        }

    def to_csv_row(self) -> Dict[str, Any]:
        return {
            "tx_id": self.tx_id,
            "start_cycle": self.start_cycle,
            "end_cycle": self.end_cycle,
            "latency_cycles": self.latency_cycles,
            "wait_states": self.wait_states,
            "master": self.master,
            "op": self.op.value,
            "address": f"0x{self.address:04X}",
            "size_bytes": self.size.value,
            "data": "" if self.data is None else f"0x{self.data:08X}",
            "target": self.target,
            "chip_select": self.chip_select,
            "register_name": self.register_name or "",
            "status": self.status.value,
            "bus_err": int(self.bus_err),
            "irq": int(self.irq_asserted),
            "irq_cause": self.irq_cause,
            "note": self.note,
            "side_effects": "; ".join(self.side_effects),
        }
