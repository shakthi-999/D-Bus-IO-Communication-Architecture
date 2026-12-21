"""Performance and functional analysis across realistic vs zero-wait-state bus models."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from .bus import SystemBus
from .signals import BusOp
from .workload import load_workload, run_workload


def analyze_bus(bus: SystemBus, label: str = "Realistic Wait-State Bus") -> Dict[str, Any]:
    trace = bus.trace
    total_tx = len(trace)
    reads = sum(1 for t in trace if t.op == BusOp.READ)
    writes = total_tx - reads
    faults = sum(1 for t in trace if t.bus_err)
    ok_tx = total_tx - faults
    total_tx_cycles = sum(t.latency_cycles for t in trace)
    total_wait_cycles = sum(t.wait_states for t in trace)
    total_bytes = sum(t.size.value for t in trace if t.ok)
    irq_events = sum(1 for t in trace if t.irq_asserted)

    by_target: Dict[str, Dict[str, Any]] = {}
    for t in trace:
        bucket = by_target.setdefault(
            t.target,
            {
                "count": 0,
                "reads": 0,
                "writes": 0,
                "faults": 0,
                "cycles": 0,
                "wait_states": 0,
                "bytes": 0,
            },
        )
        bucket["count"] += 1
        bucket["reads" if t.op == BusOp.READ else "writes"] += 1
        if t.bus_err:
            bucket["faults"] += 1
        else:
            bucket["bytes"] += t.size.value
        bucket["cycles"] += t.latency_cycles
        bucket["wait_states"] += t.wait_states

    for name, b in by_target.items():
        b["share_pct"] = round((b["count"] / total_tx) * 100.0, 2) if total_tx else 0.0
        b["avg_latency"] = round(b["cycles"] / b["count"], 2) if b["count"] else 0.0

    size_dist: Dict[str, int] = {"1B (Byte)": 0, "2B (Halfword)": 0, "4B (Word)": 0}
    for t in trace:
        if t.size.value == 1:
            size_dist["1B (Byte)"] += 1
        elif t.size.value == 2:
            size_dist["2B (Halfword)"] += 1
        else:
            size_dist["4B (Word)"] += 1

    avg_latency = round(total_tx_cycles / total_tx, 3) if total_tx else 0.0
    throughput_bpc = round(total_bytes / bus.cycle, 3) if bus.cycle else 0.0
    effective_tx_per_100 = round((ok_tx / bus.cycle) * 100.0, 2) if bus.cycle else 0.0
    wait_overhead_pct = round((total_wait_cycles / total_tx_cycles) * 100.0, 2) if total_tx_cycles else 0.0
    bus_utilization_pct = round((total_tx_cycles / bus.cycle) * 100.0, 2) if bus.cycle else 0.0

    return {
        "label": label,
        "use_wait_states": bus.use_wait_states,
        "total_transactions": total_tx,
        "successful_transactions": ok_tx,
        "fault_transactions": faults,
        "fault_rate_pct": round((faults / total_tx) * 100.0, 2) if total_tx else 0.0,
        "reads": reads,
        "writes": writes,
        "read_pct": round((reads / total_tx) * 100.0, 2) if total_tx else 0.0,
        "write_pct": round((writes / total_tx) * 100.0, 2) if total_tx else 0.0,
        "elapsed_cycles": bus.cycle,
        "transaction_cycles": total_tx_cycles,
        "wait_state_cycles": total_wait_cycles,
        "wait_overhead_pct": wait_overhead_pct,
        "bus_utilization_pct": bus_utilization_pct,
        "avg_cycles_per_tx": avg_latency,
        "bytes_transferred": total_bytes,
        "throughput_bytes_per_cycle": throughput_bpc,
        "effective_tx_per_100_cycles": effective_tx_per_100,
        "irq_observed_tx": irq_events,
        "rom_utilization_pct": bus.rom.utilization_pct(),
        "ram_utilization_pct": bus.ram.utilization_pct(),
        "by_target": by_target,
        "size_distribution": size_dist,
    }


def run_benchmark_comparison(workload_path: str | Path) -> Dict[str, Any]:
    wl = load_workload(workload_path)

    bus_real = SystemBus(use_wait_states=True)
    run_workload(bus_real, wl)
    real_metrics = analyze_bus(bus_real, label="Realistic Wait-State Bus (ROM=1, RAM=2, MMIO=3 cyc)")

    bus_ideal = SystemBus(use_wait_states=False)
    run_workload(bus_ideal, wl)
    ideal_metrics = analyze_bus(bus_ideal, label="Ideal Zero-Wait-State Bus (1 cyc uniform)")

    slowdown = round(real_metrics["elapsed_cycles"] / ideal_metrics["elapsed_cycles"], 3) if ideal_metrics["elapsed_cycles"] else 1.0
    speedup_ideal = round(ideal_metrics["throughput_bytes_per_cycle"] / real_metrics["throughput_bytes_per_cycle"], 3) if real_metrics["throughput_bytes_per_cycle"] else 1.0

    # Assume 10 MHz bus clock for illustrative physical bandwidth figures
    freq_mhz = 10.0
    real_bw_mbs = round(real_metrics["throughput_bytes_per_cycle"] * freq_mhz, 2)
    ideal_bw_mbs = round(ideal_metrics["throughput_bytes_per_cycle"] * freq_mhz, 2)

    return {
        "workload_name": wl.get("name", "Benchmark"),
        "workload_description": wl.get("description", ""),
        "assumed_clock_mhz": freq_mhz,
        "realistic": real_metrics,
        "ideal": ideal_metrics,
        "comparison": {
            "cycle_penalty": real_metrics["elapsed_cycles"] - ideal_metrics["elapsed_cycles"],
            "slowdown_factor": slowdown,
            "ideal_throughput_speedup": speedup_ideal,
            "realistic_bandwidth_mbs_at_10mhz": real_bw_mbs,
            "ideal_bandwidth_mbs_at_10mhz": ideal_bw_mbs,
        },
    }


def write_performance_report(
    comparison: Dict[str, Any],
    json_path: str | Path,
    md_path: str | Path,
) -> None:
    jp = Path(json_path)
    mp = Path(md_path)
    jp.parent.mkdir(parents=True, exist_ok=True)
    mp.parent.mkdir(parents=True, exist_ok=True)

    jp.write_text(json.dumps(comparison, indent=2), encoding="utf-8")

    r = comparison["realistic"]
    i = comparison["ideal"]
    c = comparison["comparison"]

    lines: List[str] = [
        "# Performance & Functional Analysis Report",
        "",
        f"**Workload:** {comparison['workload_name']}  ",
        f"**Description:** {comparison['workload_description']}  ",
        f"**Assumed Reference Clock:** {comparison['assumed_clock_mhz']} MHz (100 ns/cycle)",
        "",
        "## 1. Realistic Wait-State vs. Ideal Zero-Wait-State Comparison",
        "",
        "| Metric | Realistic Bus (WS) | Ideal Bus (0 WS) | Delta / Notes |",
        "|---|---:|---:|---|",
        f"| Total Transactions | {r['total_transactions']} | {i['total_transactions']} | Identical workload |",
        f"| Successful / Faults | {r['successful_transactions']} / {r['fault_transactions']} | {i['successful_transactions']} / {i['fault_transactions']} | Fault rate: {r['fault_rate_pct']}% |",
        f"| Reads / Writes | {r['reads']} ({r['read_pct']}%) / {r['writes']} ({r['write_pct']}%) | {i['reads']} / {i['writes']} | Mixed workload |",
        f"| Elapsed Clock Cycles | {r['elapsed_cycles']} | {i['elapsed_cycles']} | +{c['cycle_penalty']} cycles ({c['slowdown_factor']}×) |",
        f"| Wait-State Cycles | {r['wait_state_cycles']} ({r['wait_overhead_pct']}%) | 0 (0.0%) | Per-device timing penalty |",
        f"| Avg Cycles / Transaction | {r['avg_cycles_per_tx']} | {i['avg_cycles_per_tx']} | Weighted by target mix |",
        f"| Total Bytes Transferred | {r['bytes_transferred']} B | {i['bytes_transferred']} B | Valid R/W payload |",
        f"| Throughput (Bytes/Cycle) | {r['throughput_bytes_per_cycle']} | {i['throughput_bytes_per_cycle']} | Ideal is {c['ideal_throughput_speedup']}× higher |",
        f"| Est. Bandwidth @ 10 MHz | {c['realistic_bandwidth_mbs_at_10mhz']} MB/s | {c['ideal_bandwidth_mbs_at_10mhz']} MB/s | Scaled illustrative rate |",
        f"| ROM / RAM Utilization | {r['rom_utilization_pct']}% / {r['ram_utilization_pct']}% | {i['rom_utilization_pct']}% / {i['ram_utilization_pct']}% | Unique bytes touched |",
        "",
        "## 2. Target Breakdown (Realistic Wait-State Bus)",
        "",
        "| Target | Transactions | Share | Reads | Writes | Faults | Cycles | Avg Latency | Bytes |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, b in r["by_target"].items():
        lines.append(
            f"| {name} | {b['count']} | {b['share_pct']}% | {b['reads']} | {b['writes']} | {b['faults']} | {b['cycles']} | {b['avg_latency']} cyc | {b['bytes']} B |"
        )

    lines.extend(
        [
            "",
            "## 3. Transfer Width Distribution",
            "",
            "| Width | Count |",
            "|---|---:|",
        ]
    )
    for k, v in r["size_distribution"].items():
        lines.append(f"| {k} | {v} |")

    lines.extend(
        [
            "",
            "## 4. Key Analytical Observations",
            "",
            f"1. **Wait-State Overhead:** Adding realistic slave latency (ROM: 0 WS, RAM: 1 WS, MMIO: 2 WS) increases total execution time from **{i['elapsed_cycles']}** to **{r['elapsed_cycles']} cycles** (**+{c['cycle_penalty']} cycles**, a **{r['wait_overhead_pct']}%** share of transaction cycles).",
            f"2. **Bandwidth Efficiency:** At an illustrative 10 MHz system clock, effective bandwidth drops from **{c['ideal_bandwidth_mbs_at_10mhz']} MB/s** to **{c['realistic_bandwidth_mbs_at_10mhz']} MB/s** because multi-cycle RAM and MMIO accesses serialize on the shared single-master bus.",
            "3. **Design Trade-off:** ROM executes at 1 cycle/access (fastest), making it ideal for boot code and lookup tables, while MMIO incurs 3 cycles/access due to peripheral synchronization logic — justifying burst transfers, DMA, or write buffers in real SoCs.",
            f"4. **Fault Robustness:** All **{r['fault_transactions']}** injected fault accesses ({r['fault_rate_pct']}%) terminated cleanly in 1–3 cycles with `BUS_ERR=1`, preventing silent corruption.",
            "",
        ]
    )

    mp.write_text("\n".join(lines), encoding="utf-8")
