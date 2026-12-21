"""Generate a self-contained interactive HTML Bus & MMIO Simulator dashboard."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from .bus import SystemBus


def export_interactive_html(
    bus: SystemBus,
    comparison: Dict[str, Any],
    output_path: str | Path,
) -> Path:
    snapshot = bus.snapshot()
    trace = [tx.to_dict() for tx in bus.trace]
    embedded = json.dumps(
        {
            "snapshot": snapshot,
            "trace": trace,
            "benchmark": comparison,
        },
        indent=None,
    )

    html = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>MMIO Bus Simulator — Interactive Architecture Workbench</title>
<style>
  :root {
    --bg: #0b1120;
    --panel: #111827;
    --panel-2: #1e293b;
    --border: #334155;
    --text: #f1f5f9;
    --muted: #94a3b8;
    --blue: #38bdf8;
    --indigo: #818cf8;
    --green: #34d399;
    --amber: #fbbf24;
    --red: #f87171;
    --purple: #c084fc;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: var(--bg);
    color: var(--text);
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    font-size: 13px;
    line-height: 1.45;
  }
  header {
    background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
    border-bottom: 1px solid var(--border);
    padding: 14px 24px;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  header h1 { font-size: 18px; font-weight: 700; letter-spacing: 0.2px; }
  header p { color: var(--muted); font-size: 12px; margin-top: 2px; }
  .badge-row { display: flex; gap: 8px; }
  .badge {
    background: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.4);
    color: var(--blue);
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
  }
  .badge.green { background: rgba(52, 211, 153, 0.14); border-color: rgba(52, 211, 153, 0.4); color: var(--green); }
  .badge.red { background: rgba(248, 113, 113, 0.14); border-color: rgba(248, 113, 113, 0.4); color: var(--red); }

  main { max-width: 1440px; margin: 0 auto; padding: 16px 22px 28px; }

  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 12px;
    margin-bottom: 16px;
  }
  .kpi {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 12px 14px;
  }
  .kpi .label { color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; }
  .kpi .val { font-size: 21px; font-weight: 700; margin-top: 4px; font-family: Consolas, monospace; }
  .kpi .sub { color: var(--muted); font-size: 11px; margin-top: 2px; }

  .layout-2 {
    display: grid;
    grid-template-columns: 1.15fr 0.85fr;
    gap: 16px;
    margin-bottom: 16px;
  }
  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    overflow: hidden;
  }
  .card-h {
    background: var(--panel-2);
    border-bottom: 1px solid var(--border);
    padding: 10px 16px;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .card-h h2 { font-size: 13.5px; font-weight: 700; }
  .card-b { padding: 14px 16px; }

  .ctrl-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-end; margin-bottom: 12px; }
  .field { display: flex; flex-direction: column; gap: 4px; }
  .field label { font-size: 11px; color: var(--muted); }
  input, select {
    background: #0f172a;
    border: 1px solid var(--border);
    color: var(--text);
    border-radius: 6px;
    padding: 6px 9px;
    font-family: Consolas, monospace;
    font-size: 12px;
  }
  button {
    background: #2563eb;
    color: #fff;
    border: none;
    border-radius: 6px;
    padding: 7px 13px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    transition: background 0.15s;
  }
  button:hover { background: #1d4ed8; }
  button.sec { background: #334155; }
  button.sec:hover { background: #475569; }
  button.ok { background: #059669; }
  button.ok:hover { background: #047857; }
  button.warn { background: #b45309; }
  button.danger { background: #b91c1c; }

  .decoder-bits {
    display: grid;
    grid-template-columns: repeat(16, 1fr);
    gap: 3px;
    margin: 10px 0 8px;
  }
  .bit {
    text-align: center;
    padding: 5px 0;
    border-radius: 4px;
    font-family: Consolas, monospace;
    font-size: 11px;
    background: #0f172a;
    border: 1px solid var(--border);
  }
  .bit.hi { background: rgba(56, 189, 248, 0.22); border-color: var(--blue); color: var(--blue); font-weight: 700; }
  .bit span { display: block; font-size: 9px; color: var(--muted); font-weight: 400; }
  .cs-strip { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
  .cs-pill {
    padding: 3px 9px;
    border-radius: 5px;
    font-family: Consolas, monospace;
    font-size: 11px;
    border: 1px solid var(--border);
    color: var(--muted);
    background: #0f172a;
  }
  .cs-pill.active { background: rgba(192, 132, 252, 0.22); border-color: var(--purple); color: #f3e8ff; font-weight: 700; }

  .peri-tabs { display: flex; gap: 6px; }
  .tab {
    padding: 4px 10px;
    border-radius: 6px;
    background: #0f172a;
    border: 1px solid var(--border);
    color: var(--muted);
    cursor: pointer;
    font-size: 11px;
    font-weight: 600;
  }
  .tab.active { background: #3b82f6; border-color: #3b82f6; color: #fff; }

  table { width: 100%; border-collapse: collapse; font-family: Consolas, monospace; font-size: 11.5px; }
  th, td { padding: 6px 8px; border-bottom: 1px solid rgba(51, 65, 85, 0.7); text-align: left; }
  th { color: var(--muted); font-size: 10.5px; text-transform: uppercase; background: rgba(15, 23, 42, 0.6); }
  tr.err-row { background: rgba(248, 113, 113, 0.12); }
  tr.sel-row { background: rgba(56, 189, 248, 0.16); }
  .status-ok { color: var(--green); font-weight: 700; }
  .status-err { color: var(--red); font-weight: 700; }

  .trace-scroll { max-height: 280px; overflow-y: auto; }
  .uart-box {
    background: #020617;
    border: 1px solid #1e293b;
    border-radius: 6px;
    padding: 8px 10px;
    font-family: Consolas, monospace;
    color: #34d399;
    min-height: 36px;
    margin-top: 8px;
    font-size: 12px;
  }
  .bar-row { display: grid; grid-template-columns: 95px 1fr 78px; gap: 8px; align-items: center; margin-bottom: 7px; font-size: 11.5px; }
  .bar-track { background: #0f172a; border-radius: 4px; height: 14px; overflow: hidden; border: 1px solid var(--border); }
  .bar-fill { height: 100%; border-radius: 3px; }
  .quick-btns { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
  .quick-btns button { padding: 4px 8px; font-size: 11px; }
</style>
</head>
<body>
<header>
  <div>
    <h1>MMIO Bus Simulator — Bus, I/O &amp; Communication Architecture</h1>
    <p>16-bit Address Bus (64 KB) · 32-bit Little-Endian Data Bus · Combinational Address Decoder · RAM/ROM · GPIO / UART / Timer / INTC</p>
  </div>
  <div class="badge-row">
    <span class="badge">Python 3 Reference Model</span>
    <span class="badge green" id="irqBadge">IRQ: LOW</span>
    <span class="badge red" id="errBadge">FAULTS: 0</span>
  </div>
</header>

<main>
  <section class="kpi-grid">
    <div class="kpi"><div class="label">Bus Clock Cycle</div><div class="val" id="kpiCycle">0</div><div class="sub">Total elapsed ticks</div></div>
    <div class="kpi"><div class="label">Transactions</div><div class="val" id="kpiTx">0</div><div class="sub" id="kpiTxSub">R: 0 / W: 0</div></div>
    <div class="kpi"><div class="label">Avg Latency</div><div class="val" id="kpiLat">0.00</div><div class="sub">cycles / transaction</div></div>
    <div class="kpi"><div class="label">Throughput</div><div class="val" id="kpiTp">0.00</div><div class="sub">bytes / cycle (bench)</div></div>
    <div class="kpi"><div class="label">Wait-State Share</div><div class="val" id="kpiWs">0%</div><div class="sub">ROM 0 · RAM 1 · MMIO 2</div></div>
    <div class="kpi"><div class="label">RAM Utilization</div><div class="val" id="kpiRam">0%</div><div class="sub" id="kpiErrSub">0 faults logged</div></div>
  </section>

  <section class="layout-2">
    <!-- Left: Interactive Bus Console & Address Decoder -->
    <div class="card">
      <div class="card-h">
        <h2>Interactive Bus Console &amp; Live Address Decoder</h2>
        <span style="color:var(--muted);font-size:11px">Execute real R/W ops in browser</span>
      </div>
      <div class="card-b">
        <div class="quick-btns">
          <button class="sec" onclick="preset('READ','0x0004',4)">ROM Magic</button>
          <button class="sec" onclick="preset('WRITE','0x1000',4,'0xCAFEBABE')">RAM Write</button>
          <button class="sec" onclick="preset('WRITE','0x4004',4,'0x0A')">GPIO LED</button>
          <button class="sec" onclick="preset('WRITE','0x4020',1,'0x41')">UART 'A'</button>
          <button class="warn" onclick="preset('WRITE','0x0000',4,'0x9999')">Fault: ROM WR</button>
          <button class="danger" onclick="preset('READ','0x2500',4)">Fault: Unmapped</button>
          <button class="ok" onclick="tickBus(5)">Tick +5 Cyc</button>
          <button class="sec" onclick="resetSim()">Reset</button>
        </div>
        <div class="ctrl-row">
          <div class="field">
            <label>Operation</label>
            <select id="opSel"><option>READ</option><option>WRITE</option></select>
          </div>
          <div class="field">
            <label>Address (hex)</label>
            <input id="addrIn" value="0x0004" size="10" oninput="renderDecoder()" />
          </div>
          <div class="field">
            <label>Size</label>
            <select id="sizeSel"><option value="4">4B (Word)</option><option value="2">2B (Half)</option><option value="1">1B (Byte)</option></select>
          </div>
          <div class="field">
            <label>Write Value</label>
            <input id="valIn" value="0x12345678" size="12" />
          </div>
          <button onclick="executeOp()">Execute on Bus</button>
        </div>

        <div style="font-size:11px;color:var(--muted);display:flex;justify-content:space-between">
          <span>Address Bus Lines A[15:0]</span>
          <span id="decRule" style="font-family:Consolas,monospace;color:var(--blue)">Rule: -</span>
        </div>
        <div class="decoder-bits" id="bitGrid"></div>
        <div class="cs-strip" id="csStrip"></div>
        <div id="lastResult" style="margin-top:10px;padding:8px 10px;background:#0f172a;border:1px solid var(--border);border-radius:6px;font-family:Consolas,monospace;font-size:11.5px;color:#e2e8f0">
          Loaded Python reference trace. Issue an operation above or click any trace row to inspect.
        </div>
      </div>
    </div>

    <!-- Right: Memory-Mapped Peripheral Registers -->
    <div class="card">
      <div class="card-h">
        <h2>Memory-Mapped Peripheral Registers</h2>
        <div class="peri-tabs">
          <span class="tab active" onclick="selectPeri('GPIO', this)">GPIO</span>
          <span class="tab" onclick="selectPeri('UART', this)">UART</span>
          <span class="tab" onclick="selectPeri('TIMER', this)">TIMER</span>
          <span class="tab" onclick="selectPeri('INTC', this)">INTC</span>
        </div>
      </div>
      <div class="card-b">
        <table>
          <thead><tr><th>Addr</th><th>Register</th><th>Policy</th><th>Value</th><th>Description</th></tr></thead>
          <tbody id="periBody"></tbody>
        </table>
        <div style="margin-top:10px;font-size:11px;color:var(--muted)">UART TX Serial Console Output:</div>
        <div class="uart-box" id="uartConsole">(empty)</div>
      </div>
    </div>
  </section>

  <section class="layout-2">
    <!-- Left: Trace Table -->
    <div class="card">
      <div class="card-h">
        <h2>Bus Transaction Trace Log</h2>
        <span style="color:var(--muted);font-size:11px" id="traceCount">0 entries</span>
      </div>
      <div class="trace-scroll">
        <table>
          <thead><tr><th>#</th><th>Cycles</th><th>Op</th><th>Addr</th><th>Sz</th><th>Target / Reg</th><th>Data</th><th>Status</th><th>IRQ</th></tr></thead>
          <tbody id="traceBody"></tbody>
        </table>
      </div>
    </div>

    <!-- Right: Benchmark & Target Distribution -->
    <div class="card">
      <div class="card-h">
        <h2>Benchmark Performance Summary</h2>
        <span style="color:var(--muted);font-size:11px" id="benchName">Mixed Workload</span>
      </div>
      <div class="card-b">
        <div id="benchBars"></div>
        <div style="margin-top:12px;border-top:1px solid var(--border);padding-top:10px;font-size:11.5px;color:var(--muted)" id="benchSummary"></div>
      </div>
    </div>
  </section>
</main>

<script>
const INITIAL_DATA = __EMBEDDED_JSON__;

let state = {
  cycle: 0,
  errCount: 0,
  lastErrAddr: 0,
  selectedPeri: 'GPIO',
  trace: [],
  peripherals: {},
  uartTx: '',
  rom: new Uint8Array(4096),
  ram: new Uint8Array(4096),
  ramTouched: new Set(),
  gpioExt: 0,
  uartTxFifo: [],
  uartRxFifo: [],
  timerPrescaleAcc: 0,
  regs: {}
};

function initFromEmbedded() {
  const snap = INITIAL_DATA.snapshot;
  state.cycle = snap.cycle;
  state.errCount = snap.err_count;
  state.lastErrAddr = parseInt(snap.last_err_addr, 16) || 0;
  state.trace = INITIAL_DATA.trace.slice();
  state.uartTx = snap.uart_tx_text || '';
  state.peripherals = JSON.parse(JSON.stringify(snap.peripherals));
  state.gpioExt = parseInt(snap.gpio_external_pins, 16) || 0;
  // Seed ROM signature words
  const romDv = new DataView(state.rom.buffer);
  romDv.setUint32(0x0000, 0x00000010, true);
  romDv.setUint32(0x0004, 0xDEADBEEF, true);
  romDv.setUint32(0x0008, 0x00010200, true);
  romDv.setUint32(0x000C, 0x10001FFF, true);
  const lut = [0x00,0x19,0x32,0x4A,0x62,0x78,0x8E,0xA2,0xB4,0xC5,0xD4,0xE1,0xEC,0xF4,0xFB,0xFF];
  lut.forEach((b,i) => state.rom[0x100 + i] = b);
  const ramDv = new DataView(state.ram.buffer);
  ramDv.setUint32(0x0000, 0x12345678, true);
  [0,1,2,3].forEach(i => state.ramTouched.add(i));

  // Mirror register numeric map
  Object.values(state.peripherals).forEach(list => {
    list.forEach(r => { state.regs[parseInt(r.address, 16)] = parseInt(r.value, 16); });
  });
  renderAll();
}

function resetSim() {
  state.cycle = 0;
  state.errCount = 0;
  state.lastErrAddr = 0;
  state.trace = [];
  state.ram.fill(0);
  state.ramTouched.clear();
  state.uartTx = '';
  state.uartRxFifo = [];
  state.uartTxFifo = [];
  state.gpioExt = 0;
  Object.values(state.peripherals).forEach(list => {
    list.forEach(r => {
      const rv = parseInt(r.reset, 16);
      r.value = '0x' + rv.toString(16).toUpperCase().padStart(8, '0');
      state.regs[parseInt(r.address, 16)] = rv;
    });
  });
  document.getElementById('lastResult').textContent = 'Simulation reset to power-on state.';
  renderAll();
}

function decodeAddress(addr) {
  const inRange = addr >= 0 && addr <= 0xFFFF;
  const b = i => (addr >> i) & 1;
  const cs_rom = inRange && !b(15) && !b(14) && !b(13) && !b(12);
  const cs_ram = inRange && !b(15) && !b(14) && !b(13) && b(12);
  const cs_mmio = inRange && !b(15) && b(14) && !b(13) && !b(12) && !b(11) && !b(10) && !b(9) && !b(8);
  const cs_gpio = cs_mmio && !b(7) && !b(6) && !b(5);
  const cs_uart = cs_mmio && !b(7) && !b(6) && b(5);
  const cs_timer = cs_mmio && !b(7) && b(6) && !b(5);
  const cs_intc = cs_mmio && !b(7) && b(6) && b(5);
  let target = 'UNMAPPED', cs = 'NONE', ws = 0, rule = '!(CS_ROM + CS_RAM + CS_MMIO)';
  if (cs_rom) { target='ROM'; cs='CS_ROM'; ws=0; rule='!A15·!A14·!A13·!A12'; }
  else if (cs_ram) { target='RAM'; cs='CS_RAM'; ws=1; rule='!A15·!A14·!A13·A12'; }
  else if (cs_gpio) { target='GPIO'; cs='CS_GPIO'; ws=2; rule='CS_MMIO·!A7·!A6·!A5'; }
  else if (cs_uart) { target='UART'; cs='CS_UART'; ws=2; rule='CS_MMIO·!A7·!A6·A5'; }
  else if (cs_timer) { target='TIMER'; cs='CS_TIMER'; ws=2; rule='CS_MMIO·!A7·A6·!A5'; }
  else if (cs_intc) { target='INTC'; cs='CS_INTC'; ws=2; rule='CS_MMIO·!A7·A6·A5'; }
  return { target, cs, ws, rule, lines: { CS_ROM:cs_rom, CS_RAM:cs_ram, CS_MMIO:cs_mmio, CS_GPIO:cs_gpio, CS_UART:cs_uart, CS_TIMER:cs_timer, CS_INTC:cs_intc } };
}

function renderDecoder() {
  const addr = parseInt(document.getElementById('addrIn').value, 16) || 0;
  const dec = decodeAddress(addr);
  document.getElementById('decRule').textContent = `Target: ${dec.target} | ${dec.rule}`;
  let bitsHtml = '';
  for (let i = 15; i >= 0; i--) {
    const bit = (addr >> i) & 1;
    bitsHtml += `<div class="bit ${bit ? 'hi' : ''}"><span>A${i}</span>${bit}</div>`;
  }
  document.getElementById('bitGrid').innerHTML = bitsHtml;
  document.getElementById('csStrip').innerHTML = Object.entries(dec.lines)
    .map(([k,v]) => `<span class="cs-pill ${v ? 'active' : ''}">${k}=${v?1:0}</span>`).join('');
}

function preset(op, addr, size, val) {
  document.getElementById('opSel').value = op;
  document.getElementById('addrIn').value = addr;
  document.getElementById('sizeSel').value = String(size);
  if (val !== undefined) document.getElementById('valIn').value = val;
  renderDecoder();
}

function setRegDisplay(addr, val) {
  state.regs[addr] = val >>> 0;
  Object.values(state.peripherals).forEach(list => {
    list.forEach(r => {
      if (parseInt(r.address, 16) === addr) {
        r.value = '0x' + (val >>> 0).toString(16).toUpperCase().padStart(8, '0');
      }
    });
  });
}

function tickBus(cycles) {
  state.cycle += cycles;
  const ctrl = state.regs[0x4040] || 0;
  if (ctrl & 1) {
    let cnt = state.regs[0x4048] || 0;
    const load = state.regs[0x4044] || 10;
    for (let i = 0; i < cycles; i++) {
      if (cnt > 0) cnt--;
      if (cnt === 0) {
        setRegDisplay(0x404C, (state.regs[0x404C] || 0) | 1);
        cnt = (ctrl & 2) ? load : 0;
      }
    }
    setRegDisplay(0x4048, cnt);
  }
  setRegDisplay(0x406C, state.cycle);
  renderAll();
}

function executeOp() {
  const op = document.getElementById('opSel').value;
  const addr = parseInt(document.getElementById('addrIn').value, 16);
  const size = parseInt(document.getElementById('sizeSel').value, 10);
  const val = parseInt(document.getElementById('valIn').value, 16) >>> 0;
  if (isNaN(addr)) return;
  const dec = decodeAddress(addr);
  const start = state.cycle;
  const lat = 1 + dec.ws;
  let status = 'OK', data = null, regName = null, busErr = false;

  if (dec.target === 'UNMAPPED') {
    status = 'BUS_ERR_UNMAPPED'; busErr = true;
  } else if (dec.target === 'ROM' || dec.target === 'RAM') {
    const off = addr - (dec.target === 'ROM' ? 0x0000 : 0x1000);
    const arr = dec.target === 'ROM' ? state.rom : state.ram;
    const dv = new DataView(arr.buffer);
    if (off % size !== 0) { status = 'BUS_ERR_UNALIGNED'; busErr = true; }
    else if (op === 'WRITE' && dec.target === 'ROM') { status = 'BUS_ERR_READ_ONLY'; busErr = true; }
    else if (op === 'READ') {
      data = size === 1 ? dv.getUint8(off) : size === 2 ? dv.getUint16(off, true) : dv.getUint32(off, true);
      if (dec.target === 'RAM') for (let i=0;i<size;i++) state.ramTouched.add(off+i);
    } else {
      const mask = size === 1 ? 0xFF : size === 2 ? 0xFFFF : 0xFFFFFFFF;
      data = val & mask;
      if (size === 1) dv.setUint8(off, data);
      else if (size === 2) dv.setUint16(off, data, true);
      else dv.setUint32(off, data, true);
      for (let i=0;i<size;i++) state.ramTouched.add(off+i);
    }
  } else {
    const list = state.peripherals[dec.target];
    const spec = list.find(r => parseInt(r.address, 16) === addr);
    if (!spec) { status = 'BUS_ERR_RESERVED_REG'; busErr = true; }
    else {
      regName = spec.name;
      if (op === 'READ' && spec.policy === 'WO') { status = 'BUS_ERR_WRITE_ONLY'; busErr = true; }
      else if (op === 'WRITE' && spec.policy === 'RO') { status = 'BUS_ERR_READ_ONLY'; busErr = true; }
      else if (op === 'READ') {
        data = state.regs[addr] || 0;
        if (addr === 0x4024 && state.uartRxFifo.length) data = state.uartRxFifo.shift();
      } else {
        if (spec.policy === 'W1C') {
          data = (state.regs[addr] || 0) & ~val;
          setRegDisplay(addr, data);
        } else if (addr === 0x4014) {
          const nxt = ((state.regs[0x4004] || 0) ^ val) & 0xFF;
          setRegDisplay(0x4004, nxt);
          setRegDisplay(addr, val & 0xFF);
          data = nxt;
        } else if (addr === 0x4020) {
          const ch = val & 0xFF;
          state.uartTx += (ch >= 32 && ch < 127) ? String.fromCharCode(ch) : '.';
          if ((state.regs[0x402C] || 0) & 4) state.uartRxFifo.push(ch);
          data = ch;
        } else {
          data = val & (spec.width_bits === 8 ? 0xFF : spec.width_bits === 16 ? 0xFFFF : 0xFFFFFFFF);
          setRegDisplay(addr, data);
        }
      }
    }
  }

  if (busErr) { state.errCount++; state.lastErrAddr = addr; setRegDisplay(0x4070, state.errCount); setRegDisplay(0x4074, addr); }
  tickBus(lat);
  const tx = {
    tx_id: state.trace.length + 1,
    start_cycle: start,
    end_cycle: state.cycle,
    latency_cycles: lat,
    wait_states: dec.ws,
    op, address: '0x' + addr.toString(16).toUpperCase().padStart(4,'0'),
    size, target: dec.target, chip_select: dec.cs,
    register_name: regName,
    data: data === null ? null : '0x' + (data >>> 0).toString(16).toUpperCase().padStart(8,'0'),
    status, bus_err: busErr, irq_asserted: false
  };
  state.trace.push(tx);
  document.getElementById('lastResult').innerHTML =
    `Tx #${tx.tx_id}: <b>${op} ${tx.address}</b> (${size}B) → CS=<b>${dec.cs}</b> · Latency=<b>${lat} cyc</b> · Data=<b>${tx.data ?? '—'}</b> · <span class="${busErr ? 'status-err' : 'status-ok'}">${status}</span>`;
  renderAll();
}

function selectPeri(name, el) {
  state.selectedPeri = name;
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  el.classList.add('active');
  renderPeri();
}

function renderPeri() {
  const list = state.peripherals[state.selectedPeri] || [];
  document.getElementById('periBody').innerHTML = list.map(r => `
    <tr>
      <td>${r.address}</td>
      <td><b>${r.name}</b></td>
      <td>${r.policy}</td>
      <td style="color:var(--blue)">${r.value}</td>
      <td style="font-family:Segoe UI,sans-serif;color:var(--muted);font-size:11px">${r.description}</td>
    </tr>`).join('');
  document.getElementById('uartConsole').textContent = state.uartTx || '(empty)';
}

function renderTrace() {
  const body = document.getElementById('traceBody');
  document.getElementById('traceCount').textContent = `${state.trace.length} entries`;
  body.innerHTML = state.trace.slice().reverse().map(t => `
    <tr class="${t.bus_err ? 'err-row' : ''}" onclick="preset('${t.op}','${t.address}',${t.size})" style="cursor:pointer">
      <td>${t.tx_id}</td>
      <td>${t.start_cycle}→${t.end_cycle}</td>
      <td>${t.op}</td>
      <td>${t.address}</td>
      <td>${t.size}B</td>
      <td>${t.register_name || t.target}</td>
      <td>${t.data || '—'}</td>
      <td class="${t.bus_err ? 'status-err' : 'status-ok'}">${t.status}</td>
      <td>${t.irq_asserted ? 'HIGH' : 'low'}</td>
    </tr>`).join('');
}

function renderBench() {
  const b = INITIAL_DATA.benchmark;
  const r = b.realistic;
  document.getElementById('benchName').textContent = `${r.total_transactions} tx · ${b.assumed_clock_mhz} MHz ref`;
  const colors = { ROM:'#0284c7', RAM:'#059669', GPIO:'#7c3aed', UART:'#c026d3', TIMER:'#ea580c', INTC:'#dc2626', UNMAPPED:'#64748b' };
  const bars = Object.entries(r.by_target).map(([k,v]) => `
    <div class="bar-row">
      <span><b>${k}</b></span>
      <div class="bar-track"><div class="bar-fill" style="width:${v.share_pct}%;background:${colors[k]||'#38bdf8'}"></div></div>
      <span style="text-align:right;font-family:Consolas,monospace">${v.count} (${v.share_pct}%)</span>
    </div>`).join('');
  document.getElementById('benchBars').innerHTML = bars;
  document.getElementById('benchSummary').innerHTML =
    `Realistic (WS): <b>${r.elapsed_cycles} cyc</b> vs Ideal (0-WS): <b>${b.ideal.elapsed_cycles} cyc</b> ` +
    `(<b>${b.comparison.slowdown_factor}×</b> slowdown, <b>${r.wait_overhead_pct}%</b> wait overhead). ` +
    `Est. bandwidth @10 MHz: <b>${b.comparison.realistic_bandwidth_mbs_at_10mhz} MB/s</b>.`;
}

function renderAll() {
  const reads = state.trace.filter(t => t.op === 'READ').length;
  const writes = state.trace.length - reads;
  const avgLat = state.trace.length ? (state.trace.reduce((s,t)=>s+t.latency_cycles,0)/state.trace.length).toFixed(2) : '0.00';
  const b = INITIAL_DATA.benchmark.realistic;
  const anyIrq = state.trace.length ? state.trace[state.trace.length-1].irq_asserted : false;

  document.getElementById('kpiCycle').textContent = state.cycle;
  document.getElementById('kpiTx').textContent = state.trace.length;
  document.getElementById('kpiTxSub').textContent = `R: ${reads} / W: ${writes}`;
  document.getElementById('kpiLat').textContent = avgLat;
  document.getElementById('kpiTp').textContent = b.throughput_bytes_per_cycle;
  document.getElementById('kpiWs').textContent = b.wait_overhead_pct + '%';
  document.getElementById('kpiRam').textContent = ((state.ramTouched.size / 4096) * 100).toFixed(2) + '%';
  document.getElementById('kpiErrSub').textContent = `${state.errCount} fault(s) logged`;
  document.getElementById('irqBadge').textContent = anyIrq ? 'IRQ: HIGH' : 'IRQ: LOW';
  document.getElementById('errBadge').textContent = `FAULTS: ${state.errCount}`;
  renderDecoder();
  renderPeri();
  renderTrace();
  renderBench();
}

initFromEmbedded();
</script>
</body>
</html>
"""
    html = html.replace("__EMBEDDED_JSON__", embedded)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
