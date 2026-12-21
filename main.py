"""Command-line interface for the Bus, I/O & Communication Architecture Simulator."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List

from src.analyzer import run_benchmark_comparison, write_performance_report
from src.bus import SystemBus
from src.diagrams import (
    generate_architecture_svg,
    generate_decoder_svg,
    generate_performance_charts_svg,
    generate_timing_waveform_svg,
)
from src.visualizer_export import export_interactive_html
from src.workload import load_workload, run_workload

ROOT = Path(__file__).resolve().parent


def format_banner() -> str:
    return (
        "=" * 78 + "\n"
        "  MMIO BUS SIMULATOR  |  D - Bus, I/O & Communication Architecture\n"
        "  16-bit Addr (64 KB) | 32-bit Data (LE) | ROM/RAM/GPIO/UART/TIMER/INTC\n"
        + "=" * 78
    )


def format_trace_table(bus: SystemBus, limit: int = 50) -> str:
    header = f"{'TX':>3} {'CYC':>8} {'OP':<5} {'ADDR':<6} {'SZ':>2} {'TARGET/REG':<18} {'DATA':<10} {'STATUS':<20} {'IRQ':<3}"
    sep = "-" * len(header)
    lines = [header, sep]
    for tx in bus.trace[-limit:]:
        reg = tx.register_name or tx.target
        data_s = "-" if tx.data is None else f"0x{tx.data:08X}"
        cyc_s = f"{tx.start_cycle}->{tx.end_cycle}"
        lines.append(
            f"{tx.tx_id:>3} {cyc_s:>8} {tx.op.value:<5} 0x{tx.address:04X} {tx.size.label:>2} "
            f"{reg:<18} {data_s:<10} {tx.status.value:<20} {'HI' if tx.irq_asserted else 'lo':<3}"
        )
    return "\n".join(lines)


def run_all_exports() -> None:
    outputs = ROOT / "outputs"
    diagrams = ROOT / "docs" / "diagrams"
    outputs.mkdir(parents=True, exist_ok=True)
    diagrams.mkdir(parents=True, exist_ok=True)

    bus = SystemBus(use_wait_states=True)
    sample_wl = load_workload(ROOT / "workloads" / "sample_workload.json")
    sample_res = run_workload(bus, sample_wl)

    fault_wl = load_workload(ROOT / "workloads" / "fault_workload.json")
    fault_res = run_workload(bus, fault_wl)

    bus.export_trace_csv(outputs / "bus_trace.csv")
    bus.export_trace_json(outputs / "bus_trace.json")

    comparison = run_benchmark_comparison(ROOT / "workloads" / "benchmark_workload.json")
    write_performance_report(
        comparison,
        outputs / "performance_metrics.json",
        outputs / "performance_report.md",
    )

    generate_architecture_svg(diagrams / "system_architecture.svg")
    generate_decoder_svg(diagrams / "address_decoder_logic.svg")
    generate_timing_waveform_svg(diagrams / "bus_timing_waveform.svg")
    generate_performance_charts_svg(comparison, diagrams / "performance_charts.svg")

    export_interactive_html(bus, comparison, ROOT / "visualizer" / "index.html")

    console_lines: List[str] = [
        format_banner(),
        f"\n[1] Sample Workload: {sample_res.name}",
        f"    Checks passed: {sample_res.passed_count}/{len(sample_res.checks)} | All passed: {sample_res.all_passed}",
        f"    UART TX Console: {bus.uart.tx_text!r}",
        f"\n[2] Fault Workload: {fault_res.name}",
        f"    Checks passed: {fault_res.passed_count}/{len(fault_res.checks)} | All passed: {fault_res.all_passed}",
        f"\n[3] Bus Summary: cycles={bus.cycle}, tx={len(bus.trace)}, faults={bus.err_count}, last_err={bus.snapshot()['last_err_addr']}",
        "\n[4] Transaction Trace Log:",
        format_trace_table(bus, limit=60),
        "\n[5] Benchmark Summary (Realistic vs Ideal):",
        f"    Realistic (WS): {comparison['realistic']['elapsed_cycles']} cycles | avg={comparison['realistic']['avg_cycles_per_tx']} cyc/tx | wait={comparison['realistic']['wait_overhead_pct']}%",
        f"    Ideal (0-WS)  : {comparison['ideal']['elapsed_cycles']} cycles | avg={comparison['ideal']['avg_cycles_per_tx']} cyc/tx",
        f"    Slowdown      : {comparison['comparison']['slowdown_factor']}x | Est. BW @10MHz: {comparison['comparison']['realistic_bandwidth_mbs_at_10mhz']} MB/s",
        "\n[6] Exported Artifacts:",
        "    - outputs/bus_trace.csv",
        "    - outputs/bus_trace.json",
        "    - outputs/performance_metrics.json",
        "    - outputs/performance_report.md",
        "    - visualizer/index.html",
        "    - docs/diagrams/{system_architecture,address_decoder_logic,bus_timing_waveform,performance_charts}.svg",
    ]
    console_text = "\n".join(console_lines) + "\n"
    (outputs / "console_demo.txt").write_text(console_text, encoding="utf-8")
    print(console_text)


def interactive_shell() -> None:
    bus = SystemBus(use_wait_states=True)
    print(format_banner())
    print("Interactive commands: read <addr> [size] | write <addr> <val> [size] | decode <addr>")
    print("                      gpio_ext <val> | uart_rx <text> | tick <n> | regs | map | trace | reset | quit\n")
    while True:
        try:
            raw = input("bus> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not raw:
            continue
        parts = raw.split()
        cmd = parts[0].lower()
        try:
            if cmd in ("quit", "exit", "q"):
                break
            elif cmd == "read" and len(parts) >= 2:
                addr = int(parts[1], 0)
                sz = int(parts[2], 0) if len(parts) >= 3 else 4
                tx = bus.read(addr, size=sz)
                print(f"  {tx.status.value} | CS={tx.chip_select} | data={None if tx.data is None else hex(tx.data)} | cyc={tx.start_cycle}->{tx.end_cycle}")
            elif cmd == "write" and len(parts) >= 3:
                addr = int(parts[1], 0)
                val = int(parts[2], 0)
                sz = int(parts[3], 0) if len(parts) >= 4 else 4
                tx = bus.write(addr, val, size=sz)
                print(f"  {tx.status.value} | CS={tx.chip_select} | val={None if tx.data is None else hex(tx.data)} | cyc={tx.start_cycle}->{tx.end_cycle}")
            elif cmd == "decode" and len(parts) >= 2:
                d = bus.decoder.decode(int(parts[1], 0), record_hit=False)
                print(f"  addr={hex(d.address)} ({d.address_bin}) -> CS={d.chip_select} | mapped={d.mapped} | rule={d.active_rule}")
            elif cmd == "gpio_ext" and len(parts) >= 2:
                print(" ", "; ".join(bus.inject_gpio(int(parts[1], 0))))
            elif cmd == "uart_rx" and len(parts) >= 2:
                print(" ", "; ".join(bus.inject_uart_rx(" ".join(parts[1:]))))
            elif cmd == "tick":
                n = int(parts[1], 0) if len(parts) >= 2 else 1
                notes = bus.advance_cycles(n)
                print(f"  cycle={bus.cycle}" + (f" | {'; '.join(notes)}" if notes else ""))
            elif cmd == "regs":
                for name, dev in bus.peripherals.items():
                    print(f"  [{name}]")
                    for r in dev.register_map():
                        print(f"    {r['address']} {r['name']:<16} {r['policy']:<3} = {r['value']}  ({r['description']})")
            elif cmd == "map":
                for m in bus.decoder.memory_map_table():
                    print(f"  {m['start_addr']}-{m['end_addr']}  {m['chip_select']:<9} WS={m['wait_states']}  {m['boolean_expr']}")
            elif cmd == "trace":
                print(format_trace_table(bus, limit=25))
            elif cmd == "reset":
                bus.reset()
                print("  System bus reset.")
            else:
                print("  Unknown command or missing arguments.")
        except Exception as exc:
            print(f"  Error: {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="MMIO Bus & Peripheral Register Simulator")
    parser.add_argument("--export-all", action="store_true", help="Run sample, fault & benchmark workloads and export all outputs/diagrams/HTML")
    parser.add_argument("--workload", type=str, help="Execute a specific JSON workload file")
    parser.add_argument("--benchmark", action="store_true", help="Run benchmark comparison and print JSON summary")
    parser.add_argument("--interactive", action="store_true", help="Launch interactive CLI bus console")
    args = parser.parse_args()

    if args.interactive:
        interactive_shell()
    elif args.workload:
        bus = SystemBus(use_wait_states=True)
        wl = load_workload(args.workload)
        res = run_workload(bus, wl)
        print(format_banner())
        print(format_trace_table(bus, limit=100))
        print(f"\nChecks passed: {res.passed_count}/{len(res.checks)} | All passed: {res.all_passed}")
    elif args.benchmark:
        comp = run_benchmark_comparison(ROOT / "workloads" / "benchmark_workload.json")
        print(json.dumps(comp, indent=2))
    else:
        run_all_exports()


if __name__ == "__main__":
    main()
