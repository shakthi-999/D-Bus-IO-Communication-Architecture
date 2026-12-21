"""Standalone Tkinter Desktop GUI for the MMIO Bus Simulator (optional live demo UI)."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from src.bus import SystemBus
from src.workload import load_workload, run_workload

ROOT = Path(__file__).resolve().parent


class BusSimulatorGUI(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("MMIO Bus Simulator — Desktop Workbench")
        self.geometry("1120x680")
        self.bus = SystemBus(use_wait_states=True)
        self._build_ui()
        self._refresh_all()

    def _build_ui(self) -> None:
        top = ttk.LabelFrame(self, text="Bus Transaction Control", padding=10)
        top.pack(fill="x", padx=10, pady=6)

        ttk.Label(top, text="Op:").grid(row=0, column=0, padx=4)
        self.op_var = tk.StringVar(value="READ")
        ttk.Combobox(top, textvariable=self.op_var, values=["READ", "WRITE"], width=8, state="readonly").grid(row=0, column=1, padx=4)

        ttk.Label(top, text="Address:").grid(row=0, column=2, padx=4)
        self.addr_var = tk.StringVar(value="0x0004")
        ttk.Entry(top, textvariable=self.addr_var, width=12).grid(row=0, column=3, padx=4)

        ttk.Label(top, text="Size:").grid(row=0, column=4, padx=4)
        self.size_var = tk.StringVar(value="4")
        ttk.Combobox(top, textvariable=self.size_var, values=["1", "2", "4"], width=4, state="readonly").grid(row=0, column=5, padx=4)

        ttk.Label(top, text="Value:").grid(row=0, column=6, padx=4)
        self.val_var = tk.StringVar(value="0x12345678")
        ttk.Entry(top, textvariable=self.val_var, width=14).grid(row=0, column=7, padx=4)

        ttk.Button(top, text="Execute", command=self._exec_op).grid(row=0, column=8, padx=6)
        ttk.Button(top, text="Run Sample Workload", command=self._run_sample).grid(row=0, column=9, padx=4)
        ttk.Button(top, text="Tick +5", command=lambda: self._tick(5)).grid(row=0, column=10, padx=4)
        ttk.Button(top, text="Reset", command=self._reset).grid(row=0, column=11, padx=4)

        self.status_lbl = ttk.Label(self, text="", font=("Consolas", 10))
        self.status_lbl.pack(fill="x", padx=12, pady=2)

        pane = ttk.PanedWindow(self, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=10, pady=6)

        left = ttk.LabelFrame(pane, text="Bus Transaction Trace", padding=6)
        pane.add(left, weight=3)
        cols = ("tx", "cyc", "op", "addr", "sz", "target", "data", "status")
        self.trace_tree = ttk.Treeview(left, columns=cols, show="headings", height=18)
        for c, w in zip(cols, (42, 72, 55, 74, 34, 120, 96, 150)):
            self.trace_tree.heading(c, text=c.upper())
            self.trace_tree.column(c, width=w, anchor="w")
        sb = ttk.Scrollbar(left, orient="vertical", command=self.trace_tree.yview)
        self.trace_tree.configure(yscrollcommand=sb.set)
        self.trace_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        right = ttk.LabelFrame(pane, text="MMIO Peripheral Registers", padding=6)
        pane.add(right, weight=2)
        pcols = ("addr", "name", "policy", "value")
        self.reg_tree = ttk.Treeview(right, columns=pcols, show="headings", height=18)
        for c, w in zip(pcols, (70, 140, 52, 96)):
            self.reg_tree.heading(c, text=c.upper())
            self.reg_tree.column(c, width=w, anchor="w")
        self.reg_tree.pack(fill="both", expand=True)

        self.uart_lbl = ttk.Label(right, text="UART TX: (empty)", font=("Consolas", 10))
        self.uart_lbl.pack(fill="x", pady=6)

    def _exec_op(self) -> None:
        try:
            addr = int(self.addr_var.get(), 0)
            size = int(self.size_var.get(), 0)
            if self.op_var.get() == "READ":
                self.bus.read(addr, size=size)
            else:
                val = int(self.val_var.get(), 0)
                self.bus.write(addr, val, size=size)
        except Exception as exc:
            messagebox.showerror("Invalid Input", str(exc))
            return
        self._refresh_all()

    def _run_sample(self) -> None:
        wl = load_workload(ROOT / "workloads" / "sample_workload.json")
        res = run_workload(self.bus, wl)
        self._refresh_all()
        messagebox.showinfo("Workload Complete", f"Passed {res.passed_count}/{len(res.checks)} checks.")

    def _tick(self, n: int) -> None:
        self.bus.advance_cycles(n)
        self._refresh_all()

    def _reset(self) -> None:
        self.bus.reset()
        self._refresh_all()

    def _refresh_all(self) -> None:
        snap = self.bus.snapshot()
        self.status_lbl.config(
            text=f"Cycle: {snap['cycle']}   |   Tx: {snap['transactions']}   |   Faults: {snap['err_count']}   |   IRQ: {'HIGH' if snap['irq_active'] else 'LOW'} (cause={snap['irq_cause']})"
        )
        for item in self.trace_tree.get_children():
            self.trace_tree.delete(item)
        for tx in self.bus.trace:
            self.trace_tree.insert(
                "",
                "end",
                values=(
                    tx.tx_id,
                    f"{tx.start_cycle}->{tx.end_cycle}",
                    tx.op.value,
                    f"0x{tx.address:04X}",
                    tx.size.label,
                    tx.register_name or tx.target,
                    "-" if tx.data is None else f"0x{tx.data:08X}",
                    tx.status.value,
                ),
            )
        for item in self.reg_tree.get_children():
            self.reg_tree.delete(item)
        for dev in self.bus.peripherals.values():
            for r in dev.register_map():
                self.reg_tree.insert("", "end", values=(r["address"], r["name"], r["policy"], r["value"]))
        self.uart_lbl.config(text=f"UART TX: {self.bus.uart.tx_text or '(empty)'}")


if __name__ == "__main__":
    app = BusSimulatorGUI()
    app.mainloop()
