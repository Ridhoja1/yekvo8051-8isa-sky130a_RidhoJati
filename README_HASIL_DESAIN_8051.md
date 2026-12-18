# Hasil Desain IC Prosesor 8051 Subset 8-ISA (`yekvo8`) — SKY130A RTL-to-GDSII

**Penyusun:** Ridho Prastyojati  
**Sumber Spesifikasi:**
- `8051_6cell.ipynb` (*YEKVO8051 — Enam Cell Sebelum RTL*)
- `YEKVO8051_8ISA_TO_DATAPATH_COLAB.ipynb.json` (*YEKVO8051 — 8 ISA to Datapath to NPU*)

**Target Teknologi:** SkyWater **SKY130A** (`sky130_fd_sc_hd`, 130 nm CMOS, `1.80 V`)  
**Toolchain Resmi yang Dijalankan:** Python 3 + Matplotlib, **Icarus Verilog** (`iverilog` + `vvp`) + GTKWave preset, **Yosys 0.62** + ABC + `netlistsvg`, **OpenSTA**, dan **LibreLane 3.0.16** (**OpenROAD**, **Magic DRC**, **KLayout 0.30.7 DRC/XOR/Render**, **Netgen LVS**).

---

## 1. Ringkasan Eksekutif & Status Sign-Off

Desain IC **`yekvo8`** (core prosesor 8051 multicycle 4-state untuk program dot product unsigned 8-ISA) telah dibangun dan diverifikasi penuh dari kontrak ISA hingga layout fisik **GDSII** siap fabrikasi (`tapeout-clean`):

| Tahap Verifikasi / Sign-Off | Tool | Hasil | Keterangan Utama |
|---|---|---|---|
| Pre-RTL ISA & Symbolic Datapath | Python (`8051_6cell`) | **PASS** | 65.536 uji ADD, 256 MUL, 256 decoder (8 valid / 248 ditolak), 8 DFF, 72/72 retirement |
| Audit Liberty SKY130A HD | `sky130_fd_sc_hd__tt_025C_1v80.lib` | **`LIBERTY_NAMES_FOUND`** | 9/9 palette cell terverifikasi (area & fungsi Boolean aktual) |
| Simulasi RTL vs Reference Model | Icarus Verilog (`iverilog`/`vvp`) | **PASS (`72/72`)** | 4 workload (`256` cycle aktif) + uji negatif trap opcode `0xA5` (`trap=1`) |
| Sintesis Pre-PnR + OpenSTA | Yosys 0.62 + OpenSTA | **PASS** | `4.242` cell (`53.672,73 µm²`), setup slack `+4,89 ns`, hold `+0,45 ns` @ 40 MHz |
| PnR & Multi-Corner STA (9 PVT) | LibreLane 3.0.16 / OpenROAD | **PASS (0 vio)** | Die `389,01 × 399,73 µm` (`0,1555 mm²`), setup/hold violation **0** di 9 corner |
| Physical DRC (Magic & KLayout) | Magic + KLayout 0.30.7 | **PASS (0 DRC)** | `magic__drc_error__count = 0`, `klayout__drc_error__count = 0`, `route__drc_errors = 0` |
| LVS & GDS XOR & Antenna | Netgen + KLayout + OpenROAD | **PASS (0 err)** | LVS 0 diff, GDS XOR 0 diff, Antenna 0 net/pin, Worst IR drop `0,271 mV` |

---

## 2. Arsitektur 8-ISA & Inventaris Storage

### 2.1 Program & Subset 8 Instruksi (`12 Byte`: `E6 87 F0 A4 25 30 F5 30 08 09 DA F4`)

| Opcode | Mnemonic | Operasi Arsitektural | Jalur Datapath | Panjang |
|---|---|---|---|---|
| `E6` | `MOV A, @R0` | `A ← RAM[R0]` | RAM indirect read → Writeback MUX → A | 1 byte |
| `87 F0` | `MOV B, @R1` | `B ← RAM[R1]` (direct `F0H`) | RAM indirect read → SFR decoder `F0H` → B | 2 byte |
| `A4` | `MUL AB` | `B:A ← A × B` (`CY=0`, `OV=(B!=0)`, `P=^A`) | Unsigned Multiplier 8×8 → 16-bit | 1 byte |
| `25 30` | `ADD A, 30H` | `A ← (A + RAM[30H]) mod 256` (`CY, AC, OV, P`) | Shared 8-bit ALU (`ADD`) | 2 byte |
| `F5 30` | `MOV 30H, A` | `RAM[30H] ← A` | Direct writeback → RAM[`30H`] | 2 byte |
| `08` | `INC R0` | `R0 ← (R0 + 1) mod 256` | Shared 8-bit ALU (`+1`) → RAM[`00H`] | 1 byte |
| `09` | `INC R1` | `R1 ← (R1 + 1) mod 256` | Shared 8-bit ALU (`+1`) → RAM[`01H`] | 1 byte |
| `DA F4` | `DJNZ R2, rel` | `R2 ← (R2 - 1) mod 256`; branch `PC + sext(F4H)` jika `R2 ≠ 0` | Shared ALU (`-1`) + 16-bit PC branch adder | 2 byte |

### 2.2 State Storage & FSM 4-Fase
- **State Arsitektural:** `PC` (16 bit), `A` (8 bit), `B` (8 bit), `PSW` (8 bit), `RAM` (128 × 8 = 1.024 bit; `R0/R1/R2` adalah alias `RAM[00H..02H]`, `SUM8 = RAM[30H]`).
- **State Internal Mikrarsitektur:** `IR` (8 bit), `operand` latch (8 bit), `state` FSM 2-bit (`FETCH=0`, `DECODE=1`, `OPERAND=2`, `EXECUTE=3`), `retired` (1 bit), `trap` (1 bit).

### 2.3 Audit Palette Standard Cell SKY130A HD (`sky130_fd_sc_hd__tt_025C_1v80.lib`)
SHA-256 Liberty: `8e78e14442062dba34d414fca6490b2f6b96038d4510d1438ca44fee31487135` (`PDK_STATUS = LIBERTY_NAMES_FOUND`).

| Standard Cell SKY130A HD | Peran Arsitektural | Area Liberty (µm²) |
|---|---|---|
| `sky130_fd_sc_hd__inv_1` | NOT / invert / decode | `3.7536` |
| `sky130_fd_sc_hd__and2_1` | Partial product / decoder | `6.2560` |
| `sky130_fd_sc_hd__or2_1` | Nonzero comparator / carry | `6.2560` |
| `sky130_fd_sc_hd__xor2_1` | Parity / sum | `8.7584` |
| `sky130_fd_sc_hd__mux2_1` | Source select / register hold | `11.2608` |
| `sky130_fd_sc_hd__ha_1` | Half adder (`A + B`) | `12.5120` |
| `sky130_fd_sc_hd__fa_1` | Full adder (`A + B + Cin`) | `20.0192` |
| `sky130_fd_sc_hd__dfxtp_1` | D Flip-Flop (1-bit storage) | `20.0192` |
| `sky130_fd_sc_hd__conb_1` | Tie constant `0/1` | `3.7536` |

---

## 3. Hasil Verifikasi Fungsional RTL (Icarus Verilog)

Keempat workload dari `CELL12` + 1 uji negatif trap opcode ilegal (`0xA5`) lolos 100% (`RTL_REFERENCE_PASS checks=72 cycles=256`):

| Workload | Vektor `x` | Bobot `w` | Retirement | Dot Product Eksak | Hasil `SUM8` (`mod 256`) | Status RTL |
|---|---|---|---:|---:|---:|---|
| Workload 1 (normal) | `[2, 3, 4]` | `[5, 6, 7]` | 24 | `56` | `56` | **PASS** |
| Workload 2 (overflow) | `[200, 255]` | `[3, 2]` | 16 | `1.110` | `86` | **PASS** |
| Workload 3 (nol) | `[0]` | `[255]` | 8 | `0` | `0` | **PASS** |
| Workload 4 (campuran) | `[127, 1, 255]` | `[1, 1, 255]` | 24 | `65.153` | `129` | **PASS** |
| Negative Trap Test | Opcode `0xA5` | — | — | — | `trap = 1` | **PASS** |

*Catatan Jembatan menuju NPU (`CELL13`):* Pada Workload 2 (`[200,255] · [3,2]`), hasil matematis adalah `1.110` namun akumulator 8-bit 8051 memotongnya menjadi `86 (mod 256)`. Arsitektur dedicated **MAC/NPU** menggunakan multiplier 8×8→16 bit yang langsung masuk ke adder & akumulator **32-bit** (minimum 24 bit untuk 256 elemen `uint8`).

---

## 4. Metrik Fisik ASIC SKY130A (Yosys + OpenSTA + LibreLane 3.0.16)

### 4.1 Sintesis Pre-PnR (Yosys 0.62 + ABC)
- **Total Mapped Standard Cells:** `4.242` cell (`53.672,73 µm²`)
  - **Sequential Flip-Flops:** `1.089` DFF (`1.024 × edfxtp_1` untuk 128×8 Data RAM + `65 × dfxtp_1` untuk PC/A/B/PSW/IR/operand/FSM) = `32.050,74 µm²` (**59,72%** area logika)
  - **Combinational Logic:** `3.153` gate (ALU 8-bit, multiplier 8×8, decoder, MUX RAM 128-to-1) = `21.621,99 µm²` (**40,28%**)
- **OpenSTA Pre-PnR (`25,0 ns` / 40 MHz, `tt_025C_1v80`):** Setup slack `+4,89 ns (MET)`, Hold slack `+0,45 ns (MET)`, Total Power `2,09 mW`.

### 4.2 Sign-Off Pasca-PnR (`yekvo8.gds`, LibreLane 3.0.16)
- **Ukuran Die (`die_bbox`):** `389,01 × 399,73 µm` (**`155.499 µm²` ≈ `0,1555 mm²`**)
- **Area Core (`core_bbox`):** `377,66 × 375,36 µm` (**`141.758 µm²`**)
- **Utilisasi Standard Cell:** **`62,49%`** (`88.578,7 µm²` active stdcell area)
- **Total Instance Ditempatkan:** **`25.383`** (`9.207` active stdcells: `1.089` sequential, `3.818` multi-input comb, `2.014` timing-repair buffers, `2.030` tap cells, `192` clock buffers, `11` clock inverters, `26` inverters, `16` buffers, `11` antenna diodes + `16.176` fill cells)
- **Routing:** `263.039 µm` total wirelength, `52.378` vias, **`0` route DRC errors**
- **Timing Multi-Corner (Target `25,0 ns` / 40 MHz — 0 violation di semua 9 PVT corner):**
  - Nominal (`nom_tt_025C_1v80`): Setup slack **`+13,28 ns`** ($f_{\max} \approx 85,3\text{ MHz}$), Hold slack **`+0,33 ns`**
  - Worst-Case Slow (`max_ss_100C_1v60`): Setup slack **`+1,77 ns`** ($f_{\max} \approx 43,0\text{ MHz}$), Hold slack **`+0,94 ns`**
  - Fast Corner (`min_ff_n40C_1v95`): Hold slack **`+0,11 ns` (worst overall, MET)**
- **Sign-Off Power (`nom_tt_025C_1v80`):** **`4,75 mW`** (`3,34 mW` internal, `1,41 mW` switching, `0,146 µW` leakage)
- **Power Grid IR Drop:** Rata-rata `0,063 mV`, terburuk **`0,271 mV`** (`0,015%` dari `1,80 V`)
- **Physical Sign-Off Checks:** Magic DRC = **`0`**, KLayout DRC = **`0`**, GDS XOR = **`0`**, Netgen LVS = **`0`**, Antenna = **`0`**.

---

## 5. Struktur File Output (`Result Ridho (8051)`)

- `01_pre_rtl_model/`
  - `run_pre_rtl_and_diagrams.py` — skrip gabungan model ISA, symbolic datapath, audit Liberty SKY130A, dan generator diagram.
  - `pre_rtl_verification_report.json` — bukti JSON seluruh uji pre-RTL & audit Liberty (`LIBERTY_NAMES_FOUND`).
  - `figures/01_fetch_decode_common.png` — diagram jalur Fetch & Decode bersama.
  - `figures/02_shared_execution_datapath.png` — diagram datapath eksekusi terintegrasi.
  - `figures/03_multicycle_control_fsm.png` — diagram Control FSM 4-state.
  - `figures/04_8051_to_npu_mac_bridge.png` — diagram jembatan 8051 menuju dedicated MAC/NPU.
  - `figures/05_trace_and_ram_map.png` — grafik akumulasi 24 retirement & peta 128-byte Data RAM.
- `02_rtl_and_sim/`
  - `yekvo8.v` — source RTL Verilog synthesizable (`module yekvo8`).
  - `tb.v` & `run_rtl_sim.py` — testbench verifikasi 72 retirement (4 workload) + uji negatif trap `0xA5`.
  - `sim_output.log` & `verification_status.json` — log & status resmi Icarus Verilog (`PASS`).
  - `yekvo8_sim.vcd` & `yekvo8_sim.gtkw` — waveform simulasi siap buka di GTKWave (`C:\oss-cad-suite\oss-cad-suite\bin\gtkwave.exe`).
  - `yekvo8_rtl.svg` & `yekvo8_rtl.png` — skematik RTL hasil Yosys + `netlistsvg`.
- `03_synthesis_sta_sky130a/`
  - `run_synth_sta.sh`, `synth.ys`, `sta_25ns.tcl` — skrip sintesis Yosys + OpenSTA.
  - `yekvo8_mapped.v` & `yekvo8_mapped.json` — gate-level netlist SKY130A HD.
  - `yosys_synthesis.log` & `opensta_25ns.log` — laporan statistik gate/area & timing/daya pre-PnR.
- `04_asic_gdsii_librelane/`
  - `config.json` & `run_librelane_gds.sh` — konfigurasi & skrip flow penuh LibreLane 3.0.16.
  - `yekvo8.gds` (`12,7 MB`) — file layout IC CMOS SKY130A siap fabrikasi (bisa dibuka di KLayout).
  - `yekvo8_gds_hd.png` (`2400×2400`) — render HD layout GDSII SKY130A.
  - `yekvo8.def`, `yekvo8.lef`, `yekvo8.nl.v`, `yekvo8.pnl.v`, `yekvo8__nom_tt_025C_1v80.sdf` — artefak fisik, netlist post-PnR, dan back-annotation timing SDF.
  - `final_metrics.json` & `librelane_flow.log` — seluruh metrik sign-off 9-corner, DRC, LVS, dan IR drop.
