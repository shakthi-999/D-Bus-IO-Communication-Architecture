"""Pure-Python SVG diagram generator for architecture, decoder logic, timing, and charts."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List


def _esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def generate_architecture_svg(output_path: str | Path) -> Path:
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1160 660" width="1160" height="660" font-family="Segoe UI, Arial, sans-serif">
  <defs>
    <marker id="arrow" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">
      <polygon points="0 0, 10 3.5, 0 7" fill="#334155"/>
    </marker>
    <marker id="arrowBlue" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">
      <polygon points="0 0, 10 3.5, 0 7" fill="#1d4ed8"/>
    </marker>
    <marker id="arrowRed" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">
      <polygon points="0 0, 10 3.5, 0 7" fill="#dc2626"/>
    </marker>
    <marker id="arrowGreen" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">
      <polygon points="0 0, 10 3.5, 0 7" fill="#059669"/>
    </marker>
    <filter id="shadow" x="-4%" y="-4%" width="108%" height="112%">
      <feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#0f172a" flood-opacity="0.10"/>
    </filter>
  </defs>

  <rect width="1160" height="660" fill="#f8fafc"/>
  <rect x="0" y="0" width="1160" height="64" fill="#0f172a"/>
  <text x="32" y="31" fill="#f8fafc" font-size="20" font-weight="700">System Bus, Address Decoder &amp; Memory-Mapped I/O Architecture</text>
  <text x="32" y="51" fill="#94a3b8" font-size="12">16-bit Address Space (64 KB) · 32-bit Little-Endian Data Bus · Multi-Cycle Wait States · IRQ Aggregation</text>

  <!-- CPU / Bus Master -->
  <g filter="url(#shadow)">
    <rect x="34" y="135" width="190" height="170" rx="10" fill="#1e3a8a" stroke="#1d4ed8" stroke-width="2"/>
    <text x="129" y="168" text-anchor="middle" fill="#ffffff" font-size="16" font-weight="700">CPU / Bus Master</text>
    <text x="129" y="190" text-anchor="middle" fill="#bfdbfe" font-size="11.5">(CLI / Workload / GUI)</text>
    <line x1="56" y1="206" x2="202" y2="206" stroke="#3b82f6" stroke-width="1"/>
    <text x="56" y="229" fill="#e0f2fe" font-size="11">• Issues READ / WRITE</text>
    <text x="56" y="249" fill="#e0f2fe" font-size="11">• Width: 1B / 2B / 4B</text>
    <text x="56" y="269" fill="#e0f2fe" font-size="11">• Handles BUS_ERR</text>
    <text x="56" y="289" fill="#e0f2fe" font-size="11">• Services IRQ line</text>
  </g>

  <!-- Shared Bus Backbone -->
  <rect x="280" y="96" width="840" height="36" rx="6" fill="#dbeafe" stroke="#2563eb" stroke-width="2"/>
  <text x="700" y="119" text-anchor="middle" fill="#1e40af" font-size="13" font-weight="700">ADDRESS BUS  A[15:0]  (64 KB byte-addressable)</text>

  <rect x="280" y="144" width="840" height="36" rx="6" fill="#d1fae5" stroke="#059669" stroke-width="2"/>
  <text x="700" y="167" text-anchor="middle" fill="#065f46" font-size="13" font-weight="700">DATA BUS  D[31:0]  (Byte / Halfword / Word, Little-Endian)</text>

  <rect x="280" y="192" width="840" height="36" rx="6" fill="#fef3c7" stroke="#d97706" stroke-width="2"/>
  <text x="700" y="215" text-anchor="middle" fill="#92400e" font-size="12.5" font-weight="700">CONTROL BUS  (CLK · RD/WR · SIZE[1:0] · WAIT · READY · ACK · BUS_ERR)</text>

  <!-- Master connections to buses -->
  <line x1="224" y1="150" x2="278" y2="114" stroke="#1d4ed8" stroke-width="2.5" marker-end="url(#arrowBlue)"/>
  <line x1="224" y1="185" x2="278" y2="162" stroke="#059669" stroke-width="2.5" marker-end="url(#arrowGreen)"/>
  <line x1="224" y1="225" x2="278" y2="210" stroke="#b45309" stroke-width="2.5" marker-end="url(#arrow)"/>
  <line x1="280" y1="210" x2="226" y2="225" stroke="#b45309" stroke-width="1.2" stroke-dasharray="4,3"/>

  <!-- Address Decoder Block -->
  <g filter="url(#shadow)">
    <rect x="34" y="360" width="210" height="175" rx="10" fill="#ffffff" stroke="#7c3aed" stroke-width="2.5"/>
    <rect x="34" y="360" width="210" height="36" rx="8" fill="#7c3aed"/>
    <text x="139" y="383" text-anchor="middle" fill="#ffffff" font-size="13.5" font-weight="700">Address Decoder</text>
    <text x="50" y="418" fill="#334155" font-size="11" font-family="Consolas, monospace">CS_ROM   : 0x0000–0x0FFF</text>
    <text x="50" y="438" fill="#334155" font-size="11" font-family="Consolas, monospace">CS_RAM   : 0x1000–0x1FFF</text>
    <text x="50" y="458" fill="#334155" font-size="11" font-family="Consolas, monospace">CS_MMIO  : 0x4000–0x40FF</text>
    <text x="50" y="478" fill="#6d28d9" font-size="10.5" font-family="Consolas, monospace">  GPIO  : 0x4000–0x401F</text>
    <text x="50" y="494" fill="#6d28d9" font-size="10.5" font-family="Consolas, monospace">  UART  : 0x4020–0x403F</text>
    <text x="50" y="510" fill="#6d28d9" font-size="10.5" font-family="Consolas, monospace">  TIMER : 0x4040–0x405F</text>
    <text x="50" y="526" fill="#6d28d9" font-size="10.5" font-family="Consolas, monospace">  INTC  : 0x4060–0x407F</text>
  </g>
  <!-- Address Bus tap into Decoder -->
  <path d="M 310 132 L 310 340 L 139 340 L 139 358" fill="none" stroke="#1d4ed8" stroke-width="2" marker-end="url(#arrowBlue)"/>
  <text x="224" y="333" text-anchor="middle" fill="#1d4ed8" font-size="10.5" font-weight="600">A[15:5]</text>

  <!-- Slave: ROM -->
  <g filter="url(#shadow)">
    <rect x="295" y="280" width="132" height="175" rx="8" fill="#ffffff" stroke="#0284c7" stroke-width="2"/>
    <rect x="295" y="280" width="132" height="34" rx="6" fill="#0284c7"/>
    <text x="361" y="302" text-anchor="middle" fill="#fff" font-size="13" font-weight="700">Boot ROM</text>
    <text x="361" y="333" text-anchor="middle" fill="#0f172a" font-size="11" font-family="Consolas, monospace">0x0000–0x0FFF</text>
    <text x="361" y="352" text-anchor="middle" fill="#475569" font-size="11">4 KB · Read-Only</text>
    <text x="361" y="370" text-anchor="middle" fill="#0369a1" font-size="10.5" font-weight="600">0 Wait (1 Cycle)</text>
    <line x1="310" y1="384" x2="412" y2="384" stroke="#cbd5e1"/>
    <text x="361" y="403" text-anchor="middle" fill="#475569" font-size="10">Reset Vector</text>
    <text x="361" y="419" text-anchor="middle" fill="#475569" font-size="10">Magic 0xDEADBEEF</text>
    <text x="361" y="435" text-anchor="middle" fill="#475569" font-size="10">Firmware + LUT</text>
  </g>

  <!-- Slave: RAM -->
  <g filter="url(#shadow)">
    <rect x="444" y="280" width="132" height="175" rx="8" fill="#ffffff" stroke="#059669" stroke-width="2"/>
    <rect x="444" y="280" width="132" height="34" rx="6" fill="#059669"/>
    <text x="510" y="302" text-anchor="middle" fill="#fff" font-size="13" font-weight="700">System RAM</text>
    <text x="510" y="333" text-anchor="middle" fill="#0f172a" font-size="11" font-family="Consolas, monospace">0x1000–0x1FFF</text>
    <text x="510" y="352" text-anchor="middle" fill="#475569" font-size="11">4 KB · R/W</text>
    <text x="510" y="370" text-anchor="middle" fill="#047857" font-size="10.5" font-weight="600">1 Wait (2 Cycles)</text>
    <line x1="459" y1="384" x2="561" y2="384" stroke="#cbd5e1"/>
    <text x="510" y="403" text-anchor="middle" fill="#475569" font-size="10">Byte/Half/Word</text>
    <text x="510" y="419" text-anchor="middle" fill="#475569" font-size="10">Little-Endian</text>
    <text x="510" y="435" text-anchor="middle" fill="#475569" font-size="10">Dirty Tracking</text>
  </g>

  <!-- MMIO Enclosure -->
  <rect x="593" y="262" width="535" height="212" rx="10" fill="#faf5ff" stroke="#9333ea" stroke-width="2" stroke-dasharray="6,4"/>

  <!-- GPIO -->
  <g filter="url(#shadow)">
    <rect x="606" y="290" width="120" height="165" rx="7" fill="#ffffff" stroke="#7c3aed" stroke-width="1.8"/>
    <rect x="606" y="290" width="120" height="30" rx="5" fill="#7c3aed"/>
    <text x="666" y="310" text-anchor="middle" fill="#fff" font-size="12" font-weight="700">GPIO</text>
    <text x="666" y="336" text-anchor="middle" fill="#0f172a" font-size="10" font-family="Consolas, monospace">0x4000–0x401F</text>
    <text x="615" y="357" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+00 DIR     RW</text>
    <text x="615" y="373" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+04 OUT     RW</text>
    <text x="615" y="389" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+08 IN      RO</text>
    <text x="615" y="405" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+0C INT_EN  RW</text>
    <text x="615" y="421" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+10 INT_ST W1C</text>
    <text x="615" y="437" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+14 TOGGLE  WO</text>
  </g>

  <!-- UART -->
  <g filter="url(#shadow)">
    <rect x="736" y="290" width="120" height="165" rx="7" fill="#ffffff" stroke="#c026d3" stroke-width="1.8"/>
    <rect x="736" y="290" width="120" height="30" rx="5" fill="#c026d3"/>
    <text x="796" y="310" text-anchor="middle" fill="#fff" font-size="12" font-weight="700">UART</text>
    <text x="796" y="336" text-anchor="middle" fill="#0f172a" font-size="10" font-family="Consolas, monospace">0x4020–0x403F</text>
    <text x="745" y="357" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+00 TX_DATA WO</text>
    <text x="745" y="373" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+04 RX_DATA RO</text>
    <text x="745" y="389" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+08 STATUS  RO</text>
    <text x="745" y="405" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+0C CTRL    RW</text>
    <text x="745" y="421" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+10 BAUD    RW</text>
    <text x="745" y="437" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+14 ERR_CL W1C</text>
  </g>

  <!-- TIMER -->
  <g filter="url(#shadow)">
    <rect x="866" y="290" width="120" height="165" rx="7" fill="#ffffff" stroke="#ea580c" stroke-width="1.8"/>
    <rect x="866" y="290" width="120" height="30" rx="5" fill="#ea580c"/>
    <text x="926" y="310" text-anchor="middle" fill="#fff" font-size="12" font-weight="700">TIMER</text>
    <text x="926" y="336" text-anchor="middle" fill="#0f172a" font-size="10" font-family="Consolas, monospace">0x4040–0x405F</text>
    <text x="875" y="357" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+00 CTRL    RW</text>
    <text x="875" y="373" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+04 LOAD    RW</text>
    <text x="875" y="389" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+08 COUNT   RO</text>
    <text x="875" y="405" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+0C STATUS W1C</text>
    <text x="875" y="421" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+10 PRESCL  RW</text>
    <text x="875" y="440" fill="#9a3412" font-size="9.5">Auto-reload</text>
  </g>

  <!-- INTC -->
  <g filter="url(#shadow)">
    <rect x="996" y="290" width="120" height="165" rx="7" fill="#ffffff" stroke="#dc2626" stroke-width="1.8"/>
    <rect x="996" y="290" width="120" height="30" rx="5" fill="#dc2626"/>
    <text x="1056" y="310" text-anchor="middle" fill="#fff" font-size="12" font-weight="700">INTC / SYS</text>
    <text x="1056" y="336" text-anchor="middle" fill="#0f172a" font-size="10" font-family="Consolas, monospace">0x4060–0x407F</text>
    <text x="1005" y="357" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+00 PEND    RO</text>
    <text x="1005" y="373" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+04 ENABLE  RW</text>
    <text x="1005" y="389" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+08 CAUSE   RO</text>
    <text x="1005" y="405" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+0C CYCLES  RO</text>
    <text x="1005" y="421" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+10 ERR_CNT RO</text>
    <text x="1005" y="437" fill="#334155" font-size="9.8" font-family="Consolas, monospace">+14 ERR_ADR RO</text>
  </g>

  <!-- Vertical bus drop lines to slaves -->
  <line x1="361" y1="228" x2="361" y2="278" stroke="#334155" stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="510" y1="228" x2="510" y2="278" stroke="#334155" stroke-width="2" marker-end="url(#arrow)"/>
  <line x1="666" y1="228" x2="666" y2="288" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)"/>
  <line x1="796" y1="228" x2="796" y2="288" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)"/>
  <line x1="926" y1="228" x2="926" y2="288" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)"/>
  <line x1="1056" y1="228" x2="1056" y2="288" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)"/>

  <!-- MMIO Header Pill (above drop lines so text is never crossed) -->
  <rect x="650" y="249" width="420" height="22" rx="11" fill="#f3e8ff" stroke="#9333ea" stroke-width="1.4"/>
  <text x="860" y="264" text-anchor="middle" fill="#581c87" font-size="11" font-weight="700">MMIO Peripheral Space (0x4000–0x40FF) · 2 Wait States (3 Cycles)</text>

  <!-- Chip-Select lines from decoder -->
  <path d="M 244 486 L 361 486 L 361 457" fill="none" stroke="#7c3aed" stroke-width="1.6" stroke-dasharray="5,3" marker-end="url(#arrow)"/>
  <path d="M 244 496 L 510 496 L 510 457" fill="none" stroke="#7c3aed" stroke-width="1.6" stroke-dasharray="5,3" marker-end="url(#arrow)"/>
  <path d="M 244 506 L 666 506 L 666 457" fill="none" stroke="#7c3aed" stroke-width="1.6" stroke-dasharray="5,3" marker-end="url(#arrow)"/>
  <path d="M 244 506 L 796 506 L 796 457" fill="none" stroke="#7c3aed" stroke-width="1.6" stroke-dasharray="5,3" marker-end="url(#arrow)"/>
  <path d="M 244 506 L 926 506 L 926 457" fill="none" stroke="#7c3aed" stroke-width="1.6" stroke-dasharray="5,3" marker-end="url(#arrow)"/>
  <path d="M 244 506 L 1056 506 L 1056 457" fill="none" stroke="#7c3aed" stroke-width="1.6" stroke-dasharray="5,3" marker-end="url(#arrow)"/>
  <text x="640" y="523" text-anchor="middle" fill="#6d28d9" font-size="11" font-weight="600">Chip-Select Lines: CS_ROM · CS_RAM · CS_GPIO · CS_UART · CS_TIMER · CS_INTC (one-hot active high)</text>

  <!-- IRQ Feedback line -->
  <path d="M 1056 455 L 1056 555 L 129 555 L 129 307" fill="none" stroke="#dc2626" stroke-width="2" marker-end="url(#arrowRed)"/>
  <rect x="440" y="542" width="320" height="24" rx="12" fill="#fee2e2" stroke="#dc2626"/>
  <text x="600" y="558" text-anchor="middle" fill="#991b1b" font-size="11" font-weight="700">Aggregated IRQ Line (Priority: GPIO &gt; UART &gt; TIMER)</text>

  <!-- Legend / Trace Logger Footer -->
  <rect x="34" y="588" width="1094" height="48" rx="8" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.5"/>
  <text x="54" y="616" fill="#0f172a" font-size="12" font-weight="700">Trace &amp; Telemetry Pipeline:</text>
  <text x="235" y="616" fill="#475569" font-size="11.5">Every transaction records Cycle · Master · Op · Addr · Size · Data · CS · Wait States · Status/BUS_ERR · IRQ · Side Effects  →  CSV / JSON / Interactive Viewer</text>
</svg>"""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")
    return out


def generate_decoder_svg(output_path: str | Path) -> Path:
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 580" width="1100" height="580" font-family="Segoe UI, Arial, sans-serif">
  <rect width="1100" height="580" fill="#f8fafc"/>
  <rect x="0" y="0" width="1100" height="60" fill="#0f172a"/>
  <text x="30" y="30" fill="#f8fafc" font-size="19" font-weight="700">Address Decoder Logic &amp; 16-Bit Memory Map</text>
  <text x="30" y="48" fill="#94a3b8" font-size="12">Combinational Prefix Decoding (A[15:5]) → One-Hot Chip Select Signals + Unmapped Fault Detector</text>

  <!-- Left: Bit-field decode table -->
  <rect x="28" y="84" width="665" height="290" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.5"/>
  <text x="48" y="112" fill="#0f172a" font-size="14" font-weight="700">Address Bit-Slice Decode Matrix (A15 down to A0)</text>

  <g font-family="Consolas, monospace" font-size="11.5">
    <rect x="44" y="126" width="632" height="28" fill="#e2e8f0" rx="4"/>
    <text y="144" font-weight="700" fill="#0f172a"><tspan x="56">Region</tspan><tspan x="148">Range</tspan><tspan x="278">A[15:12]</tspan><tspan x="358">A[11:8]</tspan><tspan x="430">A[7:5]</tspan><tspan x="496">A[4:0]</tspan><tspan x="572">Signal</tspan></text>

    <rect x="44" y="160" width="632" height="28" fill="#e0f2fe"/>
    <text y="178" fill="#0369a1"><tspan x="56">ROM (4K)</tspan><tspan x="148">0x0000–0x0FFF</tspan><tspan x="278">0000</tspan><tspan x="358">xxxx</tspan><tspan x="430">xxx</tspan><tspan x="496">xxxxx</tspan><tspan x="572" font-weight="700">CS_ROM</tspan></text>

    <rect x="44" y="192" width="632" height="28" fill="#d1fae5"/>
    <text y="210" fill="#047857"><tspan x="56">RAM (4K)</tspan><tspan x="148">0x1000–0x1FFF</tspan><tspan x="278">0001</tspan><tspan x="358">xxxx</tspan><tspan x="430">xxx</tspan><tspan x="496">xxxxx</tspan><tspan x="572" font-weight="700">CS_RAM</tspan></text>

    <rect x="44" y="224" width="632" height="28" fill="#ede9fe"/>
    <text y="242" fill="#6d28d9"><tspan x="56">GPIO (32B)</tspan><tspan x="148">0x4000–0x401F</tspan><tspan x="278">0100</tspan><tspan x="358">0000</tspan><tspan x="430">000</tspan><tspan x="496">xxxxx</tspan><tspan x="572" font-weight="700">CS_GPIO</tspan></text>

    <rect x="44" y="256" width="632" height="28" fill="#fae8ff"/>
    <text y="274" fill="#a21caf"><tspan x="56">UART (32B)</tspan><tspan x="148">0x4020–0x403F</tspan><tspan x="278">0100</tspan><tspan x="358">0000</tspan><tspan x="430">001</tspan><tspan x="496">xxxxx</tspan><tspan x="572" font-weight="700">CS_UART</tspan></text>

    <rect x="44" y="288" width="632" height="28" fill="#ffedd5"/>
    <text y="306" fill="#c2410c"><tspan x="56">TIMER(32B)</tspan><tspan x="148">0x4040–0x405F</tspan><tspan x="278">0100</tspan><tspan x="358">0000</tspan><tspan x="430">010</tspan><tspan x="496">xxxxx</tspan><tspan x="572" font-weight="700">CS_TIMER</tspan></text>

    <rect x="44" y="320" width="632" height="28" fill="#fee2e2"/>
    <text y="338" fill="#b91c1c"><tspan x="56">INTC (32B)</tspan><tspan x="148">0x4060–0x407F</tspan><tspan x="278">0100</tspan><tspan x="358">0000</tspan><tspan x="430">011</tspan><tspan x="496">xxxxx</tspan><tspan x="572" font-weight="700">CS_INTC</tspan></text>
  </g>

  <!-- Right: Gate-level visual -->
  <rect x="716" y="84" width="356" height="468" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.5"/>
  <text x="736" y="112" fill="#0f172a" font-size="14" font-weight="700">Visual 64 KB Address Map</text>

  <rect x="742" y="132" width="160" height="58" rx="4" fill="#0284c7"/>
  <text x="822" y="157" text-anchor="middle" fill="#fff" font-size="12" font-weight="700">ROM (4 KB)</text>
  <text x="822" y="176" text-anchor="middle" fill="#e0f2fe" font-size="10.5" font-family="Consolas, monospace">0x0000 – 0x0FFF</text>
  <text x="916" y="165" fill="#334155" font-size="11">0 WS · RO</text>

  <rect x="742" y="194" width="160" height="58" rx="4" fill="#059669"/>
  <text x="822" y="219" text-anchor="middle" fill="#fff" font-size="12" font-weight="700">RAM (4 KB)</text>
  <text x="822" y="238" text-anchor="middle" fill="#d1fae5" font-size="10.5" font-family="Consolas, monospace">0x1000 – 0x1FFF</text>
  <text x="916" y="227" fill="#334155" font-size="11">1 WS · RW</text>

  <rect x="742" y="256" width="160" height="54" rx="4" fill="#cbd5e1" stroke="#64748b" stroke-dasharray="4,3"/>
  <text x="822" y="280" text-anchor="middle" fill="#334155" font-size="11" font-weight="600">Unmapped (8 KB)</text>
  <text x="822" y="297" text-anchor="middle" fill="#475569" font-size="10" font-family="Consolas, monospace">0x2000 – 0x3FFF</text>
  <text x="916" y="286" fill="#dc2626" font-size="10.5" font-weight="600">BUS_ERR</text>

  <rect x="742" y="314" width="160" height="118" rx="4" fill="#7c3aed"/>
  <text x="822" y="335" text-anchor="middle" fill="#fff" font-size="11.5" font-weight="700">MMIO (256 B)</text>
  <rect x="752" y="344" width="140" height="19" rx="3" fill="#ede9fe"/>
  <text x="822" y="357" text-anchor="middle" fill="#5b21b6" font-size="9.5" font-family="Consolas, monospace">GPIO  0x4000–401F</text>
  <rect x="752" y="366" width="140" height="19" rx="3" fill="#fae8ff"/>
  <text x="822" y="379" text-anchor="middle" fill="#86198f" font-size="9.5" font-family="Consolas, monospace">UART  0x4020–403F</text>
  <rect x="752" y="388" width="140" height="19" rx="3" fill="#ffedd5"/>
  <text x="822" y="401" text-anchor="middle" fill="#9a3412" font-size="9.5" font-family="Consolas, monospace">TIMER 0x4040–405F</text>
  <rect x="752" y="410" width="140" height="19" rx="3" fill="#fee2e2"/>
  <text x="822" y="423" text-anchor="middle" fill="#991b1b" font-size="9.5" font-family="Consolas, monospace">INTC  0x4060–407F</text>
  <text x="916" y="376" fill="#6d28d9" font-size="11">2 WS · I/O</text>

  <rect x="742" y="436" width="160" height="96" rx="4" fill="#cbd5e1" stroke="#64748b" stroke-dasharray="4,3"/>
  <text x="822" y="476" text-anchor="middle" fill="#334155" font-size="11" font-weight="600">Unmapped (~48 KB)</text>
  <text x="822" y="494" text-anchor="middle" fill="#475569" font-size="10" font-family="Consolas, monospace">0x4100 – 0xFFFF</text>
  <text x="916" y="486" fill="#dc2626" font-size="10.5" font-weight="600">BUS_ERR</text>

  <text x="742" y="544" fill="#64748b" font-size="10">Note: Diagram not to linear byte scale for clarity.</text>

  <!-- Bottom Left: Boolean Equations -->
  <rect x="28" y="394" width="665" height="158" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.5"/>
  <text x="48" y="422" fill="#0f172a" font-size="14" font-weight="700">Exact Boolean Chip-Select Equations</text>
  <g font-family="Consolas, monospace" font-size="11.5" fill="#1e293b">
    <text x="48" y="448">CS_ROM   = !A15 · !A14 · !A13 · !A12</text>
    <text x="48" y="468">CS_RAM   = !A15 · !A14 · !A13 ·  A12</text>
    <text x="48" y="488">CS_MMIO  = !A15 ·  A14 · !A13 · !A12 · !A11 · !A10 · !A9 · !A8</text>
    <text x="48" y="508">CS_GPIO  = CS_MMIO · !A7 · !A6 · !A5     |   CS_UART  = CS_MMIO · !A7 · !A6 ·  A5</text>
    <text x="48" y="528">CS_TIMER = CS_MMIO · !A7 ·  A6 · !A5     |   CS_INTC  = CS_MMIO · !A7 ·  A6 ·  A5</text>
  </g>
</svg>"""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")
    return out


def generate_timing_waveform_svg(output_path: str | Path) -> Path:
    """Cycle-accurate waveform diagram for ROM Read, RAM Write, MMIO Write, and Fault."""
    # 10 cycles: T0 (ROM RD), T1-T2 (RAM WR, 1 WS), T3-T5 (MMIO WR, 2 WS), T6 (Unmapped Fault), T7-T9 (MMIO RD, 2 WS)
    x0 = 165
    cw = 84

    def clock_path(n: int = 10) -> str:
        pts = []
        for i in range(n):
            x = x0 + i * cw
            pts.append(f"L {x} 112 L {x + cw * 0.5} 112 L {x + cw * 0.5} 142 L {x + cw} 142")
        return f"M {x0} 142 " + " ".join(pts)

    def box_seg(start_c: int, span: int, y: int, h: int, label: str, fill: str, stroke: str, text_fill: str = "#0f172a") -> str:
        x = x0 + start_c * cw + 2
        w = span * cw - 4
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>'
            f'<text x="{x + w / 2}" y="{y + h / 2 + 4}" text-anchor="middle" font-size="11" font-family="Consolas, monospace" font-weight="600" fill="{text_fill}">{_esc(label)}</text>'
        )

    def pulse_line(levels: List[int], y_hi: int, y_lo: int, color: str) -> str:
        d = [f"M {x0} {y_hi if levels[0] else y_lo}"]
        for i, lv in enumerate(levels):
            y = y_hi if lv else y_lo
            d.append(f"L {x0 + i * cw} {y} L {x0 + (i + 1) * cw} {y}")
        return f'<path d="{" ".join(d)}" fill="none" stroke="{color}" stroke-width="2.4"/>'

    grid_lines = "\n".join(
        f'<line x1="{x0 + i * cw}" y1="90" x2="{x0 + i * cw}" y2="495" stroke="#cbd5e1" stroke-dasharray="3,4"/>'
        f'<text x="{x0 + i * cw + cw / 2}" y="84" text-anchor="middle" font-size="11" font-weight="700" fill="#475569">T{i}</text>'
        for i in range(10)
    )

    wait_levels = [0, 1, 0, 1, 1, 0, 0, 1, 1, 0]
    ready_levels = [1, 0, 1, 0, 0, 1, 1, 0, 0, 1]
    err_levels = [0, 0, 0, 0, 0, 0, 1, 0, 0, 0]
    rd_levels = [1, 0, 0, 0, 0, 0, 1, 1, 1, 1]
    wr_levels = [0, 1, 1, 1, 1, 1, 0, 0, 0, 0]

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1050 560" width="1050" height="560" font-family="Segoe UI, Arial, sans-serif">
  <rect width="1050" height="560" fill="#f8fafc"/>
  <rect x="0" y="0" width="1050" height="58" fill="#0f172a"/>
  <text x="28" y="29" fill="#f8fafc" font-size="18.5" font-weight="700">Cycle-Accurate Bus Read / Write Timing Waveforms</text>
  <text x="28" y="47" fill="#94a3b8" font-size="11.5">Illustrating 0 WS (ROM), 1 WS (RAM), 2 WS (MMIO), and Unmapped BUS_ERR Abort</text>

  <rect x="20" y="68" width="1010" height="445" rx="8" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.4"/>
  {grid_lines}
  <line x1="{x0 + 10 * cw}" y1="90" x2="{x0 + 10 * cw}" y2="495" stroke="#cbd5e1" stroke-dasharray="3,4"/>

  <!-- Transaction bracket labels -->
  <text x="{x0 + cw * 0.5}" y="528" text-anchor="middle" font-size="11" font-weight="700" fill="#0369a1">Tx1: ROM RD (1 cyc)</text>
  <text x="{x0 + cw * 2.0}" y="528" text-anchor="middle" font-size="11" font-weight="700" fill="#047857">Tx2: RAM WR (2 cyc)</text>
  <text x="{x0 + cw * 4.5}" y="528" text-anchor="middle" font-size="11" font-weight="700" fill="#6d28d9">Tx3: GPIO WR (3 cyc)</text>
  <text x="{x0 + cw * 6.5}" y="528" text-anchor="middle" font-size="11" font-weight="700" fill="#dc2626">Tx4: FAULT (1 cyc)</text>
  <text x="{x0 + cw * 8.5}" y="528" text-anchor="middle" font-size="11" font-weight="700" fill="#c2410c">Tx5: UART RD (3 cyc)</text>

  <!-- Signal Labels -->
  <g font-size="12" font-weight="700" fill="#1e293b" text-anchor="end">
    <text x="150" y="132">CLK</text>
    <text x="150" y="182">ADDR[15:0]</text>
    <text x="150" y="232">DATA[31:0]</text>
    <text x="150" y="280">RD (Read)</text>
    <text x="150" y="324">WR (Write)</text>
    <text x="150" y="368">CS (Active)</text>
    <text x="150" y="414">WAIT</text>
    <text x="150" y="454">READY</text>
    <text x="150" y="490">BUS_ERR</text>
  </g>

  <!-- CLK -->
  <path d="{clock_path(10)}" fill="none" stroke="#0f172a" stroke-width="2.2"/>

  <!-- ADDR -->
  {box_seg(0, 1, 162, 30, "0x0004", "#e0f2fe", "#0284c7", "#0369a1")}
  {box_seg(1, 2, 162, 30, "0x1000", "#d1fae5", "#059669", "#065f46")}
  {box_seg(3, 3, 162, 30, "0x4004", "#ede9fe", "#7c3aed", "#5b21b6")}
  {box_seg(6, 1, 162, 30, "0x2500", "#fee2e2", "#dc2626", "#991b1b")}
  {box_seg(7, 3, 162, 30, "0x4028", "#ffedd5", "#ea580c", "#9a3412")}

  <!-- DATA -->
  {box_seg(0, 1, 212, 30, "DEADBEEF", "#e0f2fe", "#0284c7", "#0369a1")}
  {box_seg(1, 2, 212, 30, "12345678", "#d1fae5", "#059669", "#065f46")}
  {box_seg(3, 3, 212, 30, "0x000000A5", "#ede9fe", "#7c3aed", "#5b21b6")}
  {box_seg(6, 1, 212, 30, "Hi-Z / ERR", "#fee2e2", "#dc2626", "#991b1b")}
  {box_seg(7, 3, 212, 30, "0x00000007", "#ffedd5", "#ea580c", "#9a3412")}

  <!-- RD / WR -->
  {pulse_line(rd_levels, 260, 286, "#0284c7")}
  {pulse_line(wr_levels, 304, 330, "#059669")}

  <!-- CS -->
  {box_seg(0, 1, 350, 26, "CS_ROM", "#bae6fd", "#0284c7", "#0c4a6e")}
  {box_seg(1, 2, 350, 26, "CS_RAM", "#a7f3d0", "#059669", "#064e3b")}
  {box_seg(3, 3, 350, 26, "CS_GPIO", "#ddd6fe", "#7c3aed", "#4c1d95")}
  {box_seg(6, 1, 350, 26, "NONE", "#fecaca", "#dc2626", "#7f1d1d")}
  {box_seg(7, 3, 350, 26, "CS_UART", "#fed7aa", "#ea580c", "#7c2d12")}

  <!-- WAIT / READY / BUS_ERR -->
  {pulse_line(wait_levels, 396, 420, "#d97706")}
  {pulse_line(ready_levels, 436, 460, "#16a34a")}
  {pulse_line(err_levels, 474, 496, "#dc2626")}
</svg>"""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")
    return out


def generate_performance_charts_svg(comparison: Dict[str, Any], output_path: str | Path) -> Path:
    r = comparison["realistic"]
    i = comparison["ideal"]
    by_target: Dict[str, Dict[str, Any]] = r["by_target"]
    colors = {
        "ROM": "#0284c7",
        "RAM": "#059669",
        "GPIO": "#7c3aed",
        "UART": "#c026d3",
        "TIMER": "#ea580c",
        "INTC": "#dc2626",
        "UNMAPPED": "#64748b",
    }

    # Left chart: Elapsed cycles comparison
    max_cyc = max(r["elapsed_cycles"], i["elapsed_cycles"], 1)
    r_h = int((r["elapsed_cycles"] / max_cyc) * 200)
    i_h = int((i["elapsed_cycles"] / max_cyc) * 200)

    # Middle chart: Transaction share by target
    target_items = list(by_target.items())
    max_cnt = max((v["count"] for _, v in target_items), default=1)
    bars_svg = []
    for idx, (name, info) in enumerate(target_items):
        y = 148 + idx * 38
        w = int((info["count"] / max_cnt) * 210)
        col = colors.get(name, "#334155")
        bars_svg.append(
            f'<text x="415" y="{y + 16}" font-size="11.5" font-weight="600" fill="#1e293b" text-anchor="end">{_esc(name)}</text>'
            f'<rect x="424" y="{y + 2}" width="{w}" height="20" rx="4" fill="{col}"/>'
            f'<text x="{432 + w}" y="{y + 16}" font-size="11" fill="#334155">{info["count"]} ({info["share_pct"]}%)</text>'
        )

    # Right chart: Average latency per target
    max_lat = max((v["avg_latency"] for _, v in target_items), default=3.0)
    lat_svg = []
    for idx, (name, info) in enumerate(target_items):
        y = 148 + idx * 38
        w = int((info["avg_latency"] / max(max_lat, 1.0)) * 170)
        col = colors.get(name, "#334155")
        lat_svg.append(
            f'<text x="795" y="{y + 16}" font-size="11.5" font-weight="600" fill="#1e293b" text-anchor="end">{_esc(name)}</text>'
            f'<rect x="804" y="{y + 2}" width="{w}" height="20" rx="4" fill="{col}"/>'
            f'<text x="{812 + w}" y="{y + 16}" font-size="11" fill="#334155">{info["avg_latency"]} cyc</text>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 480" width="1080" height="480" font-family="Segoe UI, Arial, sans-serif">
  <rect width="1080" height="480" fill="#f8fafc"/>
  <rect x="0" y="0" width="1080" height="58" fill="#0f172a"/>
  <text x="28" y="29" fill="#f8fafc" font-size="18.5" font-weight="700">Bus Performance Analysis — Benchmark Results</text>
  <text x="28" y="47" fill="#94a3b8" font-size="11.5">{_esc(comparison["workload_name"])} · {r["total_transactions"]} transactions · Read/Write: {r["read_pct"]}% / {r["write_pct"]}%</text>

  <!-- Panel 1 -->
  <rect x="24" y="80" width="300" height="325" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.4"/>
  <text x="44" y="108" fill="#0f172a" font-size="13.5" font-weight="700">Total Elapsed Cycles</text>
  <line x1="60" y1="340" x2="292" y2="340" stroke="#94a3b8" stroke-width="1.5"/>
  <rect x="88" y="{340 - r_h}" width="68" height="{r_h}" rx="4" fill="#1d4ed8"/>
  <text x="122" y="{332 - r_h}" text-anchor="middle" font-size="12" font-weight="700" fill="#1e3a8a">{r["elapsed_cycles"]}</text>
  <text x="122" y="360" text-anchor="middle" font-size="11" fill="#334155">Realistic (WS)</text>
  <rect x="196" y="{340 - i_h}" width="68" height="{i_h}" rx="4" fill="#059669"/>
  <text x="230" y="{332 - i_h}" text-anchor="middle" font-size="12" font-weight="700" fill="#065f46">{i["elapsed_cycles"]}</text>
  <text x="230" y="360" text-anchor="middle" font-size="11" fill="#334155">Ideal (0 WS)</text>
  <text x="174" y="388" text-anchor="middle" font-size="10.5" fill="#64748b">Wait-state overhead: {r["wait_overhead_pct"]}%</text>

  <!-- Panel 2 -->
  <rect x="344" y="80" width="360" height="325" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.4"/>
  <text x="364" y="108" fill="#0f172a" font-size="13.5" font-weight="700">Transactions by Target</text>
  {"".join(bars_svg)}

  <!-- Panel 3 -->
  <rect x="724" y="80" width="332" height="325" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.4"/>
  <text x="744" y="108" fill="#0f172a" font-size="13.5" font-weight="700">Average Latency / Target</text>
  {"".join(lat_svg)}

  <!-- KPI strip -->
  <rect x="24" y="422" width="1032" height="42" rx="8" fill="#0f172a"/>
  <text x="540" y="448" text-anchor="middle" fill="#e2e8f0" font-size="12" font-family="Consolas, monospace">
    Throughput: {r["throughput_bytes_per_cycle"]} B/cyc ({comparison["comparison"]["realistic_bandwidth_mbs_at_10mhz"]} MB/s @10MHz)  |  Avg Latency: {r["avg_cycles_per_tx"]} cyc/tx  |  Fault Rate: {r["fault_rate_pct"]}%  |  Slowdown vs 0-WS: {comparison["comparison"]["slowdown_factor"]}×
  </text>
</svg>"""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")
    return out
