# YEKVO8051 (`yekvo8`) — 8-ISA 8051 Dot-Product Processor Core (SKY130A RTL-to-GDSII)

![Process](https://img.shields.io/badge/PDK-SkyWater%20SKY130A%20130nm-blue)
![Flow](https://img.shields.io/badge/ASIC%20Flow-LibreLane%203.0.16-0F766E)
![RTL Verification](https://img.shields.io/badge/Icarus%20Verilog-72%2F72%20Retirements%20PASS-brightgreen)
![DRC](https://img.shields.io/badge/Magic%20%26%20KLayout%20DRC-0%20Errors-brightgreen)
![LVS](https://img.shields.io/badge/Netgen%20LVS-0%20Errors-brightgreen)
![STA](https://img.shields.io/badge/Multi--Corner%20STA%20(9%20PVT)-0%20Violations%20%40%2040%20MHz-brightgreen)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Ridhoja1/yekvo8051-8isa-sky130a_RidhoJati/blob/main/notebooks/YEKVO8051_8ISA_SKY130A_Showcase_RidhoJati.ipynb)

Implementasi **end-to-end RTL-to-GDSII** prosesor 8051 subset 8-ISA (`yekvo8`) untuk eksekusi dot product *unsigned* 8-bit pada teknologi **SkyWater SKY130A (`sky130_fd_sc_hd`, 130 nm CMOS, 1.80 V)**.  
Dirancang oleh **Ridho Prastyojati** (Departemen Teknik Elektro, Universitas Diponegoro) berdasarkan spesifikasi `8051_6cell.ipynb` dan `YEKVO8051_8ISA_TO_DATAPATH_COLAB.ipynb`.

---

## Silicon Layout Preview (SKY130A GDSII — `389.01 × 399.73 µm`)

<p align="center">
  <img src="04_asic_gdsii_librelane/yekvo8_gds_hd.png" alt="SKY130A GDSII Layout of yekvo8" width="680"/>
</p>

> **Tape-out Clean Sign-Off:** `0` Magic DRC · `0` KLayout DRC · `0` Route DRC · `0` Netgen LVS · `0` GDS XOR · `0` Antenna violations · `0` Setup/Hold violations across all **9 PVT corners** (`40 MHz` target; $f_{\max,\text{nom}} \approx 85.3\text{ MHz}$, $f_{\max,\text{worst-SS}} \approx 43.0\text{ MHz}$).

### Interactive 3D Silicon Viewer & Executable Notebook

- **3D WebGL Layout Viewer (SKY130A):** [Tiny Tapeout 3D GDS Viewer](https://gds-viewer.tinytapeout.com/?pdk=sky130A&model=https%3A%2F%2Fridhoja1.github.io%2Fyekvo8051-8isa-sky130a_RidhoJati%2Fyekvo8.oas) · [Tiny Tapeout GDS Explorer](https://gds-explorer.tinytapeout.com/viewer?file=https%3A%2F%2Fridhoja1.github.io%2Fyekvo8051-8isa-sky130a_RidhoJati%2Fyekvo8.oas&pdk=sky130A)  
  Offline / local inspection is supported via [`04_asic_gdsii_librelane/yekvo8.oas`](04_asic_gdsii_librelane/yekvo8.oas) (OASIS, `635 KB`, PDK `sky130A`) or [`04_asic_gdsii_librelane/yekvo8.gds`](04_asic_gdsii_librelane/yekvo8.gds) in KLayout.
- **Interactive Colab Showcase Notebook:** [`notebooks/YEKVO8051_8ISA_SKY130A_Showcase_RidhoJati.ipynb`](notebooks/YEKVO8051_8ISA_SKY130A_Showcase_RidhoJati.ipynb) — self-contained executable notebook covering Pre-RTL verification, live Icarus Verilog simulation & VCD waveform plotting, Yosys elaboration, 9-corner SKY130A sign-off dashboard, GDSII layout inspection, and the 8051-to-NPU MAC precision comparison.

---

## 1. Key ASIC Sign-Off Metrics (`yekvo8`)

| Parameter | Pre-PnR (Yosys 0.62 + OpenSTA) | Post-PnR Sign-Off (LibreLane 3.0.16) |
|---|---|---|
| **Standard Cell Library** | `sky130_fd_sc_hd__tt_025C_1v80` | `sky130_fd_sc_hd` (9 PVT corners) |
| **Die Area (`die_bbox`)** | — | **`389.01 × 399.73 µm` (`155,499 µm²` ≈ `0.1555 mm²`)** |
| **Core Area / Stdcell Util.** | `53,672.73 µm²` (logic only) | `141,758 µm²` / **`62.49%`** (`88,578.7 µm²` active) |
| **Sequential Cells (DFF)** | `1,089` (`1,024` RAM + `65` reg/FSM) | **`1,089`** (`23,163.5 µm²`) |
| **Active Standard Cells** | `4,242` (`1,089` seq + `3,153` comb) | **`9,207`** (+ `16,176` fill = `25,383` total placed) |
| **Total Wirelength / Vias** | — | `263,039 µm` / `52,378` vias (`0` route DRC) |
| **Clock Period Target** | `25.0 ns` (`40 MHz`) | `25.0 ns` (`40 MHz`) |
| **Setup Slack (Nominal TT)** | `+4.89 ns` (MET) | **`+13.28 ns`** ($f_{\max} \approx 85.3\text{ MHz}$) |
| **Setup Slack (Worst SS 100°C 1.60V)** | — | **`+1.77 ns`** ($f_{\max} \approx 43.0\text{ MHz}$) |
| **Hold Slack (Worst Overall)** | `+0.45 ns` (MET) | **`+0.11 ns`** (`0` hold violations in all 9 corners) |
| **Total Power (`nom_tt_025C_1v80`)** | `2.09 mW` (vectorless `0.1`) | **`4.75 mW`** (`3.34 mW` int, `1.41 mW` sw, `0.146 µW` leak) |
| **Worst IR Drop** | — | **`0.271 mV`** (`0.015%` of `1.80 V` VDD) |
| **Magic DRC / KLayout DRC / LVS / XOR** | — | **`0` / `0` / `0` / `0`** |

---

## 2. Architecture & Microarchitecture Gallery

### 2.1 Shared Execution Datapath & 4-State Multicycle FSM
<p align="center">
  <img src="01_pre_rtl_model/figures/02_shared_execution_datapath.png" alt="Shared Execution Datapath" width="820"/>
</p>
<p align="center">
  <img src="01_pre_rtl_model/figures/03_multicycle_control_fsm.png" alt="4-State Multicycle Control FSM" width="820"/>
</p>

### 2.2 Common Fetch/Decode Path & Accumulation Trace / RAM Map
<p align="center">
  <img src="01_pre_rtl_model/figures/01_fetch_decode_common.png" alt="Common Fetch and Decode Hardware" width="820"/>
</p>
<p align="center">
  <img src="01_pre_rtl_model/figures/05_trace_and_ram_map.png" alt="Dot-Product Trace and 128-Byte RAM Map" width="820"/>
</p>

### 2.3 Bridge from Sequential 8051 Loop to Dedicated NPU MAC
<p align="center">
  <img src="01_pre_rtl_model/figures/04_8051_to_npu_mac_bridge.png" alt="8051 to NPU Dedicated MAC Bridge" width="820"/>
</p>

### 2.4 Synthesizable RTL Schematic (Yosys + `netlistsvg`)
<details>
  <summary>Klik untuk membuka gambar skematik RTL penuh (<code>02_rtl_and_sim/yekvo8_rtl.png</code>)</summary>
  <p align="center">
    <img src="02_rtl_and_sim/yekvo8_rtl.png" alt="Yosys RTL Schematic of yekvo8" width="900"/>
  </p>
</details>

---

## 3. 8-ISA Subset & Verification Evidence

**Program Dot Product (`12 byte`):** `E6 87 F0 A4 25 30 F5 30 08 09 DA F4`

| Opcode | Mnemonic | Architectural Semantics | Shared Hardware Used |
|---|---|---|---|
| `E6` | `MOV A, @R0` | `A ← RAM[R0]` | RAM indirect read → Writeback MUX → `A` |
| `87 F0` | `MOV B, @R1` | `B ← RAM[R1]` (`F0H` = SFR `B`) | RAM indirect read → Direct decoder → `B` |
| `A4` | `MUL AB` | `B:A ← A × B`, `CY=0`, `OV=(B!=0)`, `P=^A` | 8×8 Unsigned Multiplier |
| `25 30` | `ADD A, 30H` | `A ← (A + RAM[30H]) mod 256`, `CY/AC/OV/P` | Shared 8-bit ALU (`ADD`) |
| `F5 30` | `MOV 30H, A` | `RAM[30H] ← A` | Direct decoder → RAM writeback |
| `08` | `INC R0` | `R0 ← (R0 + 1) mod 256` | Shared 8-bit ALU (`+1`) → `RAM[00H]` |
| `09` | `INC R1` | `R1 ← (R1 + 1) mod 256` | Shared 8-bit ALU (`+1`) → `RAM[01H]` |
| `DA F4` | `DJNZ R2, rel` | `R2 ← (R2 - 1) mod 256`; branch `PC + sext(F4H)` if `R2 ≠ 0` | Shared ALU (`-1`) + 16-bit PC branch adder |

### Verification Summary (Pre-RTL + Icarus Verilog RTL)
- **Pre-RTL (`01_pre_rtl_model/pre_rtl_verification_report.json`):**
  - `PDK_STATUS = LIBERTY_NAMES_FOUND` (9/9 SKY130 HD palette cells audited against real `sky130_fd_sc_hd__tt_025C_1v80.lib`).
  - Exhaustive 8-bit ADD (`65,536` pairs), MUL (`256` pairs), 8-bit opcode decoder (`256` codes: `8` valid, `248` rejected), DFF hold/load (`8` cases), and `72/72` symbolic-vs-ISA retirements.
- **RTL Simulation (`02_rtl_and_sim/sim_output.log`, `verification_status.json`):**
  - `WORKLOAD_1_PASS`: `[2,3,4]·[5,6,7] = 56` (`24` retirements)
  - `WORKLOAD_2_PASS`: `[200,255]·[3,2] = 1110 → 86 mod 256` (`16` retirements)
  - `WORKLOAD_3_PASS`: `[0]·[255] = 0` (`8` retirements)
  - `WORKLOAD_4_PASS`: `[127,1,255]·[1,1,255] = 65153 → 129 mod 256` (`24` retirements)
  - `NEGATIVE_TRAP_TEST_PASS`: illegal opcode `0xA5` asserts `trap=1`
  - **Total:** `RTL_REFERENCE_PASS checks=72 cycles=256`

---

## 4. Repository Structure

```text
.
├── README.md                                        # Dokumentasi utama & galeri visual GitHub
├── README_HASIL_DESAIN_8051.md                      # Laporan teknis lengkap (Bahasa Indonesia)
├── LICENSE                                          # MIT License
├── notebooks/
│   └── YEKVO8051_8ISA_SKY130A_Showcase_RidhoJati.ipynb  # Interactive Colab end-to-end showcase notebook
├── .github/workflows/
│   ├── rtl_ci.yml                                   # GitHub Actions CI (Icarus Verilog + Yosys)
│   └── gds_3d_viewer.yml                            # GitHub Actions 3D GDS Viewer + Pages deploy
├── 01_pre_rtl_model/
│   ├── run_pre_rtl_and_diagrams.py                  # Model ISA, symbolic datapath, audit Liberty
│   ├── pre_rtl_verification_report.json             # Laporan JSON pre-RTL & audit Liberty SKY130A
│   └── figures/                                     # 5 diagram HD (datapath, FSM, fetch, RAM, NPU)
├── 02_rtl_and_sim/
│   ├── yekvo8.v                                     # RTL Verilog synthesizable (module yekvo8)
│   ├── tb.v                                         # Testbench 72 retirement + trap negative test
│   ├── run_rtl_sim.py                               # Generator testbench & runner Icarus Verilog
│   ├── sim_output.log                               # Log simulasi Icarus Verilog (PASS)
│   ├── verification_status.json                     # Ringkasan status verifikasi RTL
│   ├── yekvo8_sim.vcd                               # Waveform simulasi VCD
│   ├── yekvo8_sim.gtkw                              # Preset sinyal GTKWave siap buka
│   ├── yekvo8_rtl.svg / yekvo8_rtl.png / .json      # Skematik RTL (Yosys + netlistsvg)
├── 03_synthesis_sta_sky130a/
│   ├── run_synth_sta.sh                             # Script sintesis Yosys + OpenSTA
│   ├── synth.ys / sta_25ns.tcl                      # Script Yosys SKY130A & OpenSTA 40 MHz
│   ├── yekvo8_mapped.v / yekvo8_mapped.json         # Gate-level netlist SKY130A HD
│   └── yosys_synthesis.log / opensta_25ns.log       # Laporan statistik gate, area, timing, daya
└── 04_asic_gdsii_librelane/
    ├── config.json / run_librelane_gds.sh           # Konfigurasi & runner LibreLane 3.0.16
    ├── yekvo8.gds / yekvo8.oas                      # Layout fisik GDSII (12.7 MB) & OASIS 3D (635 KB)
    ├── yekvo8_gds_hd.png                            # Render HD 2400×2400 layout GDSII (KLayout)
    ├── yekvo8.def / yekvo8.lef                      # Physical DEF & abstract LEF
    ├── yekvo8.nl.v / yekvo8.pnl.v                   # Post-PnR gate & powered netlists
    ├── yekvo8__nom_tt_025C_1v80.sdf                 # Sign-off SDF timing back-annotation
    └── final_metrics.json / librelane_flow.log      # Metrik 9-corner STA, DRC, LVS, IR drop
```

---

## 5. Quick Reproducibility

```bash
# 1. Simulasi RTL (72 retirements + trap test) dengan Icarus Verilog
cd 02_rtl_and_sim
iverilog -g2012 -s tb -o test.vvp yekvo8.v tb.v
vvp test.vvp

# 2. Lihat timing waveform di GTKWave
gtkwave yekvo8_sim.gtkw

# 3. Verifikasi elaborasi & sintesis generik dengan Yosys
yosys -p "read_verilog yekvo8.v; hierarchy -check -top yekvo8; proc; opt; check -assert; stat"
```
