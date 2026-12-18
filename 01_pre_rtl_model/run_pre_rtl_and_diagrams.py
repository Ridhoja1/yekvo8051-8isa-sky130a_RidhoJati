# =============================================================================
# YEKVO8051 — Pre-RTL Model, SKY130 Liberty Audit, & All Architecture Diagrams
# Combines 8051_6cell.ipynb (CELL01-CELL06) + YEKVO8051_8ISA_TO_DATAPATH (CELL00-10, 13)
# =============================================================================
import copy
import hashlib
import itertools
import json
import random
import re
from collections import Counter
from copy import deepcopy
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parent
FIG_DIR = OUT / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# 1. ISA Contract (8 encodings, 12 bytes)
# ---------------------------------------------------------------------------
ISA = [
    (0xE6, "MOV A,@R0",      "E6",    "A <- RAM[R0]"),
    (0x87, "MOV B,@R1",      "87 F0", "B <- RAM[R1] (direct F0H)"),
    (0xA4, "MUL AB",         "A4",    "B:A <- A * B"),
    (0x25, "ADD A,30H",      "25 30", "A <- (A + RAM[30H]) mod 256"),
    (0xF5, "MOV 30H,A",      "F5 30", "RAM[30H] <- A"),
    (0x08, "INC R0",         "08",    "R0 <- (R0 + 1) mod 256"),
    (0x09, "INC R1",         "09",    "R1 <- (R1 + 1) mod 256"),
    (0xDA, "DJNZ R2,rel",    "DA F4", "R2 <- R2 - 1; branch if nonzero"),
]
PROGRAM = bytes.fromhex(" ".join(row[2] for row in ISA))
assert len(PROGRAM) == 12
LENGTH = {op: len(bytes.fromhex(enc)) for op, _, enc, _ in ISA}
NAME = {op: name for op, name, _, _ in ISA}

# ---------------------------------------------------------------------------
# 2. Pure Mathematical ISA Reference Model (8051_6cell CELL02)
# ---------------------------------------------------------------------------
def initial(x, w):
    assert len(x) == len(w) and 1 <= len(x) <= 16 and all(0 <= v <= 255 for v in x + w)
    r = [0] * 128
    r[:3] = [0x40, 0x50, len(x)]
    r[0x40:0x40 + len(x)] = x
    r[0x50:0x50 + len(w)] = w
    return {"PC": 0, "A": 0, "B": 0, "PSW": 0, "RAM": r}

def update_flag(s, bit, v):
    s["PSW"] = (s["PSW"] & ~(1 << bit)) | (int(bool(v)) << bit)

def signed8(v):
    return v if v < 128 else v - 256

def isa_step(s):
    p = s["PC"]
    op = PROGRAM[p]
    length = LENGTH[op]
    d = PROGRAM[p + 1] if length == 2 else None
    s["PC"] = (p + length) & 0xFFFF
    r = s["RAM"]
    if op == 0xE6:
        s["A"] = r[r[0]]
    elif op == 0x87:
        assert d == 0xF0
        s["B"] = r[r[1]]
    elif op == 0xA4:
        prod = s["A"] * s["B"]
        s["A"] = prod % 256
        s["B"] = prod // 256
        update_flag(s, 7, 0)
        update_flag(s, 2, prod > 255)
    elif op == 0x25:
        assert d == 48
        a, b = s["A"], r[d]
        s["A"] = (a + b) % 256
        update_flag(s, 7, a + b > 255)
        update_flag(s, 6, a % 16 + b % 16 > 15)
        update_flag(s, 2, not (-128 <= signed8(a) + signed8(b) <= 127))
    elif op == 0xF5:
        assert d == 48
        r[d] = s["A"]
    elif op in (0x08, 0x09):
        r[op - 8] = (r[op - 8] + 1) % 256
    elif op == 0xDA:
        r[2] = (r[2] - 1) % 256
        if r[2] != 0:
            s["PC"] = (s["PC"] + signed8(d)) % 65536
    else:
        raise ValueError("not in subset")
    update_flag(s, 0, s["A"].bit_count() % 2)
    return NAME[op]

# ---------------------------------------------------------------------------
# 3. SKY130 HD Liberty Audit (8051_6cell CELL04)
# ---------------------------------------------------------------------------
CELL_PALETTE = {
    "inv_1":   "NOT: invert / decode",
    "and2_1":  "AND: partial product / decoder",
    "or2_1":   "OR: comparator / carry",
    "xor2_1":  "XOR: parity / sum",
    "mux2_1":  "MUX: source select / hold",
    "ha_1":    "Half adder: A + B",
    "fa_1":    "Full adder: A + B + Cin",
    "dfxtp_1": "DFF: store one bit",
    "conb_1":  "Constant 0/1: increment, tie cells",
}
PREFIX = "sky130_fd_sc_hd__"

LIB_CANDIDATES = [
    Path("/home/ridhojati/yekvo_runtime/pdk/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"),
    Path(r"\\wsl.localhost\Ubuntu\home\ridhojati\yekvo_runtime\pdk\sky130A\libs.ref\sky130_fd_sc_hd\lib\sky130_fd_sc_hd__tt_025C_1v80.lib"),
    OUT / "sky130_fd_sc_hd__tt_025C_1v80.lib",
]
lib_file = next((p for p in LIB_CANDIDATES if p.is_file()), None)
pdk_audit = {"status": "CATALOG_ONLY", "liberty_path": None, "liberty_sha256": None, "cells": {}}
if lib_file:
    raw = lib_file.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    pdk_audit["liberty_path"] = str(lib_file)
    pdk_audit["liberty_sha256"] = hashlib.sha256(raw).hexdigest()
    matches = list(re.finditer(r'\bcell\s*\(\s*"?([\w]+)"?\s*\)\s*\{', text))
    target_names = {PREFIX + n for n in CELL_PALETTE}
    for i, m in enumerate(matches):
        cname = m.group(1)
        if cname in target_names:
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            block = text[m.end():end]
            area_m = re.search(r'\barea\s*:\s*([^;]+)', block)
            pins = re.findall(r'\bfunction\s*:\s*"([^"]+)"', block)
            pdk_audit["cells"][cname] = {
                "role": CELL_PALETTE[cname[len(PREFIX):]],
                "area_um2": float(area_m.group(1).strip()) if area_m else None,
                "functions": pins,
            }
    pdk_audit["status"] = "LIBERTY_NAMES_FOUND" if len(pdk_audit["cells"]) == len(CELL_PALETTE) else "LIBERTY_NAMES_INCOMPLETE"

# ---------------------------------------------------------------------------
# 4. Gate-Level Symbolic Datapath & Pre-RTL Verification (8051_6cell CELL04-06)
# ---------------------------------------------------------------------------
INV = lambda a: 1 - a
AND = lambda a, b: a & b
OR  = lambda a, b: a | b
XOR = lambda a, b: a ^ b
MUX = lambda a, b, sel: b if sel else a
HA  = lambda a, b: (XOR(a, b), AND(a, b))
FA  = lambda a, b, c: (XOR(XOR(a, b), c), OR(AND(a, b), AND(XOR(a, b), c)))
DFF = lambda q, d, we: MUX(q, d, we)

def add_bits(a, b, width):
    result = carry = ac = 0
    for i in range(width):
        x, y = (a >> i) & 1, (b >> i) & 1
        bit, carry = HA(x, y) if i == 0 else FA(x, y, carry)
        result |= bit << i
        if i == 3:
            ac = carry
    return result, carry, ac

def mul_bits(a, b):
    rows = [sum(AND((a >> i) & 1, (b >> j) & 1) << (i + j) for i in range(8)) for j in range(8)]
    product = rows[0]
    for row in rows[1:]:
        product = add_bits(product, row, 16)[0]
    return product

CONTROL = {
    0xE6: ("RAM[R0]",    "PASS", "A",        "0"),
    0x87: ("RAM[R1]",    "PASS", "B",        "0"),
    0xA4: ("A,B",        "MUL",  "A+B",      "0"),
    0x25: ("A,RAM[30H]", "ADD",  "A",        "0"),
    0xF5: ("A",          "PASS", "RAM[30H]", "0"),
    0x08: ("R0",         "INC",  "R0",       "0"),
    0x09: ("R1",         "INC",  "R1",       "0"),
    0xDA: ("R2",         "DEC",  "R2",       "R2_next!=0"),
}

def match8(value, pattern):
    hit = 1
    for i in range(8):
        bit = (value >> i) & 1
        expected = (pattern >> i) & 1
        hit = AND(hit, bit if expected else INV(bit))
    return hit

def decode(value):
    hits = [op for op in CONTROL if match8(value, op)]
    assert len(hits) <= 1
    return hits[0] if hits else None

def parity_gate(v):
    p = 0
    for i in range(8):
        p = XOR(p, (v >> i) & 1)
    return p

def nonzero_gate(v):
    y = 0
    for i in range(8):
        y = OR(y, (v >> i) & 1)
    return y

def mapped_step(s):
    op = decode(PROGRAM[s["PC"]])
    assert op is not None
    s["PC"] = add_bits(s["PC"], 1, 16)[0]
    d = None
    if LENGTH[op] == 2:
        d = PROGRAM[s["PC"]]
        s["PC"] = add_bits(s["PC"], 1, 16)[0]
    r = s["RAM"]
    src, mode, dest, branch = CONTROL[op]
    values = {"RAM[R0]": r[r[0]], "RAM[R1]": r[r[1]], "A": s["A"], "R0": r[0], "R1": r[1], "R2": r[2]}
    if mode == "MUL":
        p = mul_bits(s["A"], s["B"])
        s["A"] = p & 255
        s["B"] = p >> 8
        update_flag(s, 7, 0)
        update_flag(s, 2, nonzero_gate(s["B"]))
    elif mode == "ADD":
        a, b = s["A"], r[d]
        v, cy, ac = add_bits(a, b, 8)
        s["A"] = v
        ov = AND(INV(XOR(a >> 7, b >> 7)), XOR(a >> 7, v >> 7))
        update_flag(s, 7, cy)
        update_flag(s, 6, ac)
        update_flag(s, 2, ov)
    else:
        v = values[src]
        if mode in ("INC", "DEC"):
            v = add_bits(v, 1 if mode == "INC" else 255, 8)[0]
        if dest in ("A", "B"):
            s[dest] = v
        else:
            r[{"R0": 0, "R1": 1, "R2": 2, "RAM[30H]": 48}[dest]] = v
    if branch != "0":
        extended = d | (0xFF00 if d & 128 else 0)
        target = add_bits(s["PC"], extended, 16)[0]
        sel = nonzero_gate(r[2])
        s["PC"] = sum(MUX((s["PC"] >> i) & 1, (target >> i) & 1, sel) << i for i in range(16))
    update_flag(s, 0, parity_gate(s["A"]))

# Run all pre-RTL checks
for val in range(256):
    assert decode(val) == (val if val in CONTROL else None)
for a, b in itertools.product(range(256), repeat=2):
    v, c, ac = add_bits(a, b, 8)
    assert v == (a + b) % 256 and c == (a + b) // 256 and ac == ((a % 16 + b % 16) // 16)
rng = random.Random(8051)
mul_pairs = [(a, b) for a in (0, 1, 2, 15, 127, 128, 254, 255) for b in (0, 1, 2, 15, 127, 128, 254, 255)] + [
    (rng.randrange(256), rng.randrange(256)) for _ in range(192)
]
for a, b in mul_pairs:
    assert mul_bits(a, b) == a * b
for q, d_in, we in itertools.product(range(2), repeat=3):
    assert DFF(q, d_in, we) == (d_in if we else q)

WORKLOADS = [
    ([2, 3, 4], [5, 6, 7]),
    ([200, 255], [3, 2]),
    ([0], [255]),
    ([127, 1, 255], [1, 1, 255]),
]
workload_results = []
total_checks = 0
trace_demo = None
for idx, (x, w) in enumerate(WORKLOADS):
    ref = initial(x, w)
    mapped = deepcopy(ref)
    t_list = [deepcopy(ref)]
    while ref["PC"] < len(PROGRAM):
        isa_step(ref)
        mapped_step(mapped)
        assert ref == mapped
        t_list.append(deepcopy(ref))
        total_checks += 1
    expected = sum(a * b for a, b in zip(x, w))
    assert ref["RAM"][48] == expected % 256
    if idx == 0:
        trace_demo = t_list
    workload_results.append({
        "x": x, "w": w, "retirements": len(t_list) - 1,
        "exact_dot_product": expected, "result_mod256": ref["RAM"][48],
        "final_PC": ref["PC"], "final_PSW": ref["PSW"],
    })

report = {
    "program_hex": PROGRAM.hex(" ").upper(),
    "program_bytes": len(PROGRAM),
    "isa_count": len(ISA),
    "decoder_256_check": "PASS (8 valid, 248 rejected)",
    "add_exhaustive_check": "PASS (65536 pairs)",
    "mul_directed_seeded_check": f"PASS ({len(mul_pairs)} pairs)",
    "dff_hold_load_check": "PASS (8 cases)",
    "symbolic_vs_isa_retirements": total_checks,
    "workloads": workload_results,
    "pdk_liberty_audit": pdk_audit,
}
(OUT / "pre_rtl_verification_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

# ---------------------------------------------------------------------------
# 5. Generate Clean High-DPI Architecture / Datapath / FSM / NPU Diagrams
# ---------------------------------------------------------------------------
COLORS = {"storage": "#E5EFFC", "logic": "#DDF3ED", "control": "#FDF0D6", "memory": "#EAE6F8"}

def draw_arch(filename, title, nodes, edges, note="", size=(11, 4.3)):
    fig, ax = plt.subplots(figsize=size, dpi=220)
    fig.patch.set_facecolor("white")
    ax.set(xlim=(0, 10), ylim=(0, 5))
    ax.axis("off")
    for key, (x, y, label, kind) in nodes.items():
        w, h = 1.72, 0.85
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.06",
                                    fc=COLORS[kind], ec="#334155", lw=1.3, zorder=3))
        ax.text(x, y, label, ha="center", va="center", fontsize=9.5, color="#0f172a", weight="medium", zorder=4)
    for item in edges:
        src, dst, label, *extra = item
        ctrl = bool(extra and extra[0])
        x1, y1 = nodes[src][:2]
        x2, y2 = nodes[dst][:2]
        dx, dy = x2 - x1, y2 - y1
        t = min(0.91 / abs(dx) if dx else 1e6, 0.48 / abs(dy) if dy else 1e6)
        p = (x1 + dx * t, y1 + dy * t)
        q = (x2 - dx * t, y2 - dy * t)
        color = "#B45309" if ctrl else "#334155"
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=13, lw=1.5,
                                     color=color, linestyle="--" if ctrl else "-", zorder=2))
        if label:
            ax.text((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + 0.15, label, ha="center", va="bottom",
                    fontsize=8, color=color, bbox=dict(fc="white", ec="none", pad=0.5), zorder=5)
    ax.set_title(title, loc="left", fontsize=14, weight="bold", color="#0f172a", pad=12)
    fig.text(0.04, 0.025, note, fontsize=8.8, color="#475569", wrap=True)
    plt.tight_layout(rect=(0, 0.085, 1, 0.97))
    fig.savefig(FIG_DIR / filename, dpi=220)
    plt.close(fig)

def n(x, y, label, kind="storage"):
    return (x, y, label, kind)

draw_arch(
    "01_fetch_decode_common.png",
    "01 | Common Hardware: Fetch & Decode (yekvo8)",
    {
        "pc": n(1.1, 3.6, "PC\n16 bit"), "rom": n(3.6, 3.6, "Program ROM\n12 B (8-bit out)", "memory"),
        "ir": n(6.1, 3.6, "IR\n8 bit"), "dec": n(8.7, 3.6, "Decoder\n+ FSM", "control"),
        "inc": n(1.1, 1.4, "PC + 1\n16-bit adder", "logic"), "operand": n(6.1, 1.4, "Operand Latch\n8 bit"),
        "control": n(8.7, 1.4, "Control Signals", "control"),
    },
    [("pc", "rom", "addr"), ("rom", "ir", "opcode"), ("ir", "dec", "8 bit"),
     ("rom", "operand", "operand"), ("pc", "inc", "PC"), ("dec", "control", "", True)],
    "Shared fetch/decode path reused across all 8 instructions.",
)

draw_arch(
    "02_shared_execution_datapath.png",
    "02 | Integrated 8-ISA 8051 Shared Execution Datapath (yekvo8)",
    {
        "src": n(1.0, 2.5, "Read Sources\nA, B, RAM", "storage"),
        "mux": n(3.0, 2.5, "Operand / Addr\nSelection MUX", "logic"),
        "alu": n(5.0, 4.0, "Shared ALU\nADD / INC / DEC", "logic"),
        "mul": n(5.0, 2.5, "Multiplier\n8 x 8 -> 16 bit", "logic"),
        "pass": n(5.0, 1.0, "Data Transfer\nPASS", "logic"),
        "wb": n(7.0, 2.5, "Writeback MUX\n+ Write Enables", "logic"),
        "dest": n(9.0, 2.5, "State Storage\nA, B, RAM, PSW", "storage"),
    },
    [("src", "mux", ""), ("mux", "alu", ""), ("mux", "mul", ""), ("mux", "pass", ""),
     ("alu", "wb", ""), ("mul", "wb", ""), ("pass", "wb", ""), ("wb", "dest", "")],
    "Shared ALU handles ADD A,30H, INC R0, INC R1, and DJNZ R2. Separate 8x8 multiplier executes MUL AB.",
    size=(12, 4.5),
)

draw_arch(
    "03_multicycle_control_fsm.png",
    "03 | 4-State Multicycle Control FSM (yekvo8)",
    {
        "fetch": n(1.3, 3.0, "FETCH\nIR <- ROM[PC]", "control"),
        "decode": n(3.75, 3.0, "DECODE\n1B vs 2B / trap", "control"),
        "operand": n(6.1, 4.1, "OPERAND\nop <- ROM[PC]", "control"),
        "exec": n(8.8, 3.0, "EXECUTE\nwrite enables", "control"),
        "ret": n(5.0, 1.0, "Retire Pulse\n(commit action)", "storage"),
    },
    [("fetch", "decode", "PC+1"), ("decode", "operand", "2-byte"), ("operand", "exec", "PC+1"),
     ("decode", "exec", "1-byte"), ("exec", "ret", "commit"), ("ret", "fetch", "next")],
    "1-byte instructions take 3 cycles (FETCH->DECODE->EXECUTE); 2-byte instructions take 4 cycles.",
)

draw_arch(
    "04_8051_to_npu_mac_bridge.png",
    "04 | Bridge from Sequential 8051 Loop to Dedicated NPU MAC",
    {
        "x": n(1.1, 3.6, "Input x\n8 bit"), "w": n(1.1, 1.4, "Weight w\n8 bit"),
        "mul": n(3.7, 2.5, "Multiplier\n16-bit product", "logic"),
        "adder": n(6.4, 2.5, "Wide Adder\n32 bit", "logic"),
        "acc": n(8.8, 2.5, "Accumulator\n32 bit"),
        "old": n(6.4, 4.2, "Prior Sum\nFeedback"),
    },
    [("x", "mul", "8 bit"), ("w", "mul", "8 bit"), ("mul", "adder", "16 bit"),
     ("old", "adder", "32 bit"), ("adder", "acc", "32 bit")],
    "Wide 32-bit MAC eliminates 8-bit modulo-256 truncation (e.g. [200,255].[3,2] = 1110 vs 86 mod 256).",
)

# Dot-product accumulation trace + RAM map figure
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6.2), dpi=220)
ax1.step(range(len(trace_demo)), [t["RAM"][48] for t in trace_demo], where="post", color="#0F766E", lw=2.5)
ax1.scatter([5, 13, 21], [10, 28, 56], color="#0F766E", zorder=5)
ax1.set(xlabel="Retired Instruction Index", ylabel="RAM[30H] (SUM8)",
        title="05 | State Accumulation Trace: [2,3,4] . [5,6,7] = 56 (24 Retirements)")
ax1.grid(alpha=0.25)

ax2.barh(["R0-R2 (00-02H)", "SUM8 (30H)", "x vector (40-42H)", "w vector (50-52H)"],
         [3, 1, 3, 3], left=[0, 48, 64, 80], height=0.5,
         color=["#475569", "#0F766E", "#2563EB", "#B45309"])
ax2.set_xlim(0, 128)
ax2.set_xticks([0, 16, 32, 48, 64, 80, 96, 112, 128])
ax2.grid(axis="x", alpha=0.25)
ax2.set(xlabel="128-Byte Data RAM Address (decimal)", title="06 | Internal 128x8 Data RAM Memory Map (Bank 0)")
plt.tight_layout()
fig.savefig(FIG_DIR / "05_trace_and_ram_map.png", dpi=220)
plt.close(fig)

print("PRE-RTL VERIFICATION COMPLETE:")
print("  PDK Liberty status :", pdk_audit["status"])
print("  Total retirements  :", total_checks)
print("  Figures saved      :", sorted(p.name for p in FIG_DIR.glob("*.png")))
