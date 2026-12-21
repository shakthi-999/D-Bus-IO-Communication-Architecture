"""JSON workload loader and runner for scripted bus & MMIO simulations."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .bus import SystemBus


def parse_int(value: Any) -> int:
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        return int(value, 0)
    raise ValueError(f"Cannot parse integer from {value!r}")


@dataclass
class StepCheck:
    step_index: int
    action: str
    description: str
    status: str
    expected: str
    actual: str
    passed: bool
    tx_id: Optional[int] = None


@dataclass
class WorkloadResult:
    name: str
    description: str
    total_steps: int
    checks: List[StepCheck] = field(default_factory=list)
    events: List[str] = field(default_factory=list)

    @property
    def passed_count(self) -> int:
        return sum(1 for c in self.checks if c.passed)

    @property
    def failed_count(self) -> int:
        return sum(1 for c in self.checks if not c.passed)

    @property
    def all_passed(self) -> bool:
        return self.failed_count == 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "total_steps": self.total_steps,
            "checks_total": len(self.checks),
            "checks_passed": self.passed_count,
            "checks_failed": self.failed_count,
            "all_passed": self.all_passed,
            "checks": [
                {
                    "step": c.step_index,
                    "action": c.action,
                    "description": c.description,
                    "status": c.status,
                    "expected": c.expected,
                    "actual": c.actual,
                    "passed": c.passed,
                    "tx_id": c.tx_id,
                }
                for c in self.checks
            ],
            "events": list(self.events),
        }


def load_workload(path: str | Path) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_workload(bus: SystemBus, workload: Dict[str, Any]) -> WorkloadResult:
    """Execute a parsed workload dictionary against the given SystemBus."""
    result = WorkloadResult(
        name=str(workload.get("name", "Unnamed Workload")),
        description=str(workload.get("description", "")),
        total_steps=len(workload.get("steps", [])),
    )

    for idx, step in enumerate(workload.get("steps", []), start=1):
        action = str(step.get("op", "")).upper()
        desc = str(step.get("note", ""))
        master = str(step.get("master", "CPU"))

        if action == "READ":
            addr = parse_int(step["addr"])
            size = int(step.get("size", 4))
            tx = bus.read(addr, size=size, master=master, note=desc)
            _record_tx_check(result, idx, action, desc, step, tx)
        elif action == "WRITE":
            addr = parse_int(step["addr"])
            val = parse_int(step["value"])
            size = int(step.get("size", 4))
            tx = bus.write(addr, val, size=size, master=master, note=desc)
            _record_tx_check(result, idx, action, desc, step, tx)
        elif action == "TICK":
            cycles = int(step.get("cycles", 1))
            notes = bus.advance_cycles(cycles)
            result.events.append(f"[Step {idx}] TICK +{cycles} cyc (total={bus.cycle})" + (f" | {'; '.join(notes)}" if notes else ""))
        elif action == "GPIO_EXT":
            pins = parse_int(step["value"])
            notes = bus.inject_gpio(pins)
            result.events.append(f"[Step {idx}] GPIO_EXT 0x{pins:02X} | {'; '.join(notes)}")
        elif action == "UART_RX":
            text = str(step["text"])
            notes = bus.inject_uart_rx(text)
            result.events.append(f"[Step {idx}] UART_RX | {'; '.join(notes)}")
        elif action == "UART_WRITE_TEXT":
            addr = parse_int(step.get("addr", "0x4020"))
            text = str(step["text"])
            for ch in text:
                bus.write(addr, ord(ch), size=1, master=master, note=f"{desc} ('{ch}')")
            result.events.append(f"[Step {idx}] UART_WRITE_TEXT {text!r}")
        else:
            raise ValueError(f"Unsupported workload step op {action!r} at step {idx}")

    return result


def _record_tx_check(
    result: WorkloadResult,
    idx: int,
    action: str,
    desc: str,
    step: Dict[str, Any],
    tx: Any,
) -> None:
    expected_parts: List[str] = []
    actual_parts: List[str] = []
    ok = True

    if "expect_status" in step:
        exp_st = str(step["expect_status"])
        act_st = tx.status.value
        expected_parts.append(f"status={exp_st}")
        actual_parts.append(f"status={act_st}")
        if exp_st != act_st:
            ok = False

    if "expect_data" in step:
        exp_val = parse_int(step["expect_data"])
        act_val = tx.data
        expected_parts.append(f"data=0x{exp_val:X}")
        actual_parts.append("data=None" if act_val is None else f"data=0x{act_val:X}")
        if act_val != exp_val:
            ok = False

    if "expect_mask" in step and "expect_masked_value" in step:
        mask = parse_int(step["expect_mask"])
        exp_mv = parse_int(step["expect_masked_value"])
        act_mv = None if tx.data is None else (tx.data & mask)
        expected_parts.append(f"(data & 0x{mask:X})=0x{exp_mv:X}")
        actual_parts.append("None" if act_mv is None else f"0x{act_mv:X}")
        if act_mv != exp_mv:
            ok = False

    if "expect_irq" in step:
        exp_irq = bool(step["expect_irq"])
        expected_parts.append(f"irq={exp_irq}")
        actual_parts.append(f"irq={tx.irq_asserted}")
        if tx.irq_asserted != exp_irq:
            ok = False

    if expected_parts:
        result.checks.append(
            StepCheck(
                step_index=idx,
                action=action,
                description=desc or f"{action} 0x{tx.address:04X}",
                status=tx.status.value,
                expected=", ".join(expected_parts),
                actual=", ".join(actual_parts),
                passed=ok,
                tx_id=tx.tx_id,
            )
        )
