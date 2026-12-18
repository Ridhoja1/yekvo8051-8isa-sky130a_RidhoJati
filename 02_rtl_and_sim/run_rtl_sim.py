# =============================================================================
# YEKVO8051 — RTL Testbench Generator, Icarus Verilog Simulation & VCD + GTKW
# Derived from YEKVO8051_8ISA_TO_DATAPATH_COLAB (CELL12) + trap negative tests
# =============================================================================
import copy
import json
import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parent

ISA = [
    (0xE6, "MOV A,@R0",      "E6"),
    (0x87, "MOV direct,@R1", "87 F0"),
    (0xA4, "MUL AB",         "A4"),
    (0x25, "ADD A,direct",   "25 30"),
    (0xF5, "MOV direct,A",   "F5 30"),
    (0x08, "INC R0",         "08"),
    (0x09, "INC R1",         "09"),
    (0xDA, "DJNZ R2,rel",    "DA F4"),
]
PROGRAM = bytes.fromhex(" ".join(r[2] for r in ISA))
LENGTH = {op: len(bytes.fromhex(enc)) for op, _, enc in ISA}

def state():
    return dict(PC=0, A=0, B=0, PSW=0, RAM=[0] * 128)

def flag(s, k, v):
    s["PSW"] = (s["PSW"] & ~(1 << k)) | (int(bool(v)) << k)

def compact(s):
    r = s["RAM"]
    return {k: s[k] for k in ("PC", "A", "B", "PSW")} | dict(R0=r[0], R1=r[1], R2=r[2], SUM=r[0x30])

def step(s, code):
    pc = s["PC"]
    op = code[pc]
    n = LENGTH[op]
    raw = code[pc:pc + n]
    s["PC"] = (pc + n) & 0xFFFF
    if op == 0xE6:
        s["A"] = s["RAM"][s["RAM"][0]]
    elif op == 0x87:
        d = raw[1]
        v = s["RAM"][s["RAM"][1]]
        if d == 0xF0:
            s["B"] = v
        else:
            s["RAM"][d] = v
    elif op == 0xA4:
        prod = s["A"] * s["B"]
        s["A"] = prod & 0xFF
        s["B"] = (prod >> 8) & 0xFF
        flag(s, 7, 0)
        flag(s, 2, prod > 255)
    elif op == 0x25:
        d = raw[1]
        a = s["A"]
        b = s["B"] if d == 0xF0 else s["RAM"][d]
        tot = a + b
        res = tot & 255
        flag(s, 7, tot > 255)
        flag(s, 6, (a & 15) + (b & 15) > 15)
        flag(s, 2, bool((~(a ^ b) & (a ^ res)) & 0x80))
        s["A"] = res
    elif op == 0xF5:
        d = raw[1]
        if d == 0xF0:
            s["B"] = s["A"]
        else:
            s["RAM"][d] = s["A"]
    elif op == 0x08:
        s["RAM"][0] = (s["RAM"][0] + 1) & 255
    elif op == 0x09:
        s["RAM"][1] = (s["RAM"][1] + 1) & 255
    elif op == 0xDA:
        s["RAM"][2] = (s["RAM"][2] - 1) & 255
        rel = raw[1] - 256 if raw[1] & 128 else raw[1]
        if s["RAM"][2] != 0:
            s["PC"] = (s["PC"] + rel) & 0xFFFF
    flag(s, 0, s["A"].bit_count() % 2)
    return dict(after=compact(s))

def run_dot(x, w):
    s = state()
    r = s["RAM"]
    r[0], r[1], r[2], r[0x30] = 0x40, 0x50, len(x), 0
    r[0x40:0x40 + len(x)] = x
    r[0x50:0x50 + len(w)] = w
    init = copy.deepcopy(s)
    trace = []
    while s["PC"] < len(PROGRAM):
        trace.append(step(s, PROGRAM))
    expected = sum(a * b for a, b in zip(x, w))
    assert r[0x30] == expected % 256
    return init, s, trace, expected

vectors = [
    ([2, 3, 4], [5, 6, 7]),
    ([200, 255], [3, 2]),
    ([0], [255]),
    ([127, 1, 255], [1, 1, 255]),
]

lines = [r'''`timescale 1ns/1ps
module tb;
 reg clk=0; always #5 clk=~clk;
 reg rst=0, run=0, host_we=0;
 reg [6:0] host_addr=0;
 reg [7:0] host_data=0;
 wire [15:0] code_addr, pc;
 wire [7:0] code_data, a, b, psw, r0, r1, r2, sum8;
 wire retired, trap;
 reg [7:0] rom[0:15];
 reg use_bad_rom=0;
 assign code_data = use_bad_rom ? 8'hA5 : ((code_addr < 12) ? rom[code_addr[3:0]] : 8'h00);
 yekvo8 dut(clk,rst,run,host_we,host_addr,host_data,code_addr,code_data,pc,a,b,psw,r0,r1,r2,sum8,retired,trap);
 integer k, checks=0, total_cycles=0;
 always @(posedge clk) if (run && !rst) total_cycles = total_cycles + 1;
 task load_byte(input [6:0] addr, input [7:0] value);
   begin @(negedge clk); host_we=1; host_addr=addr; host_data=value; @(posedge clk); #1; end
 endtask
 task check_step(input [15:0] e_pc, input [7:0] e_a, e_b, e_psw, e_r0, e_r1, e_r2, e_sum);
   begin
     k=0;
     @(posedge clk); #1;
     while(!retired && !trap && k<20) begin @(posedge clk); #1; k=k+1; end
     if(retired!==1'b1 || trap!==1'b0) $fatal(1, "No retirement/trap");
     if({pc,a,b,psw,r0,r1,r2,sum8} !== {e_pc,e_a,e_b,e_psw,e_r0,e_r1,e_r2,e_sum}) begin
       $display("Expected PC=%h A=%h B=%h PSW=%h R=%h %h %h SUM=%h", e_pc,e_a,e_b,e_psw,e_r0,e_r1,e_r2,e_sum);
       $display("Actual   PC=%h A=%h B=%h PSW=%h R=%h %h %h SUM=%h", pc,a,b,psw,r0,r1,r2,sum8);
       $fatal(1, "Architectural mismatch at retirement %0d", checks);
     end
     checks = checks + 1;
   end
 endtask
 initial begin
  $dumpfile("yekvo8_sim.vcd");
  $dumpvars(0, tb);
''']
for i, v in enumerate(PROGRAM):
    lines.append(f"  rom[{i}] = 8'h{v:02X};")
total = 0
for w_idx, (x, w) in enumerate(vectors):
    init, final_state, ts, ref = run_dot(x, w)
    lines.append(f"  // Workload {w_idx+1}: x={x}, w={w}, exact={ref}, mod256={ref%256}")
    lines.append("  @(negedge clk); run=0; host_we=0; rst=1; @(negedge clk); rst=0;")
    for i, v in enumerate(init["RAM"]):
        lines.append(f"  load_byte(7'd{i}, 8'h{v:02X});")
    lines.append("  @(negedge clk); host_we=0; run=1;")
    for t in ts:
        q = t["after"]
        params = [f"16'h{q['PC']:04X}"] + [f"8'h{q[k]:02X}" for k in ("A", "B", "PSW", "R0", "R1", "R2", "SUM")]
        lines.append("  check_step(" + ",".join(params) + ");")
        total += 1
    lines.append("  @(negedge clk); run=0;")
    lines.append(f'  $display("WORKLOAD_{w_idx+1}_PASS sum8=%0d (expected_mod256=%0d)", sum8, {ref%256});')

# Negative test: invalid opcode 0xA5 must assert trap=1
lines.append("  // Negative test: unsupported opcode 0xA5 must raise trap=1")
lines.append("  @(negedge clk); run=0; rst=1; use_bad_rom=1; @(negedge clk); rst=0; run=1;")
lines.append("  repeat(4) @(posedge clk); #1;")
lines.append('  if (trap !== 1\'b1) $fatal(1, "Negative trap test failed: expected trap=1 on opcode A5");')
lines.append('  $display("NEGATIVE_TRAP_TEST_PASS opcode=A5 trap=%0d", trap);')
lines.append(f'  if (checks != {total}) $fatal(1, "Check count mismatch");')
lines.append('  $display("RTL_REFERENCE_PASS checks=%0d cycles=%0d", checks, total_cycles);')
lines.append("  $finish;")
lines.append(" end")
lines.append("endmodule")

(OUT / "tb.v").write_text("\n".join(lines) + "\n", encoding="utf-8")

# Write GTKWave preset for 1-click waveform inspection
gtkw = """[*] GTKWave Save File — yekvo8 (8-ISA 8051 Dot-Product Processor)
[dumpfile] "yekvo8_sim.vcd"
[timestart] 0
@28
tb.clk
tb.rst
tb.run
tb.retired
tb.trap
tb.dut.state[1:0]
@22
tb.pc[15:0]
tb.dut.ir[7:0]
tb.dut.operand[7:0]
tb.a[7:0]
tb.b[7:0]
tb.psw[7:0]
tb.r0[7:0]
tb.r1[7:0]
tb.r2[7:0]
tb.sum8[7:0]
"""
(OUT / "yekvo8_sim.gtkw").write_text(gtkw, encoding="utf-8")

# Run Icarus Verilog + vvp
env = dict(os.environ)
oss_bin = r"C:\oss-cad-suite\oss-cad-suite\bin"
oss_lib = r"C:\oss-cad-suite\oss-cad-suite\lib"
if os.path.isdir(oss_bin):
    env["PATH"] = oss_bin + os.pathsep + oss_lib + os.pathsep + env.get("PATH", "")

iv = shutil.which("iverilog", path=env["PATH"])
vvp = shutil.which("vvp", path=env["PATH"])
assert iv and vvp, "iverilog/vvp not found!"

r1 = subprocess.run([iv, "-g2012", "-s", "tb", "-o", "test.vvp", "yekvo8.v", "tb.v"],
                    cwd=OUT, env=env, capture_output=True, text=True, check=True)
r2 = subprocess.run([vvp, "test.vvp"], cwd=OUT, env=env, capture_output=True, text=True, check=True, timeout=90)
(OUT / "sim_output.log").write_text(r2.stdout + "\n" + r2.stderr, encoding="utf-8")
print(r2.stdout)
assert f"RTL_REFERENCE_PASS checks={total}" in r2.stdout
assert "NEGATIVE_TRAP_TEST_PASS" in r2.stdout

status = {
    "python_instruction_checks": "PASS",
    "rtl_reference_status": "PASS",
    "negative_trap_test": "PASS",
    "expected_retirement_checks": total,
    "simulator": f"Icarus Verilog ({iv})",
    "vcd_waveform": "yekvo8_sim.vcd",
    "gtkw_preset": "yekvo8_sim.gtkw",
    "scope": "8-ISA 8051 dot-product subset; 4 workloads (72 retirements) + unsupported opcode trap test",
}
(OUT / "verification_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
print("RTL SIMULATION VERIFIED: PASS (72/72 retirements + trap negative test)")
