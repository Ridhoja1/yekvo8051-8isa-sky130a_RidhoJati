#!/usr/bin/env bash
set -euo pipefail

APP="/home/ridhojati/yekvo_runtime/extracted/squashfs-root/AppRun"
[ -x "$APP" ] || APP="/home/ridhojati/yekvo_runtime/librelane.AppImage"
LIB="/home/ridhojati/yekvo_runtime/pdk/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
WORK="/home/ridhojati/yekvo8_synth"
SRC="/mnt/d/Undip/Undip Materi Smt 7 + TA/VLSI/Workshop_Build your Own 8051 Processor/Result Ridho (8051)/02_rtl_and_sim/yekvo8.v"
DST="/mnt/d/Undip/Undip Materi Smt 7 + TA/VLSI/Workshop_Build your Own 8051 Processor/Result Ridho (8051)/03_synthesis_sta_sky130a"

rm -rf "$WORK"
mkdir -p "$WORK" "$DST"
cp "$SRC" "$WORK/yekvo8.v"

cat > "$WORK/synth.ys" <<EOF
read_liberty -lib $LIB
read_verilog $WORK/yekvo8.v
hierarchy -check -top yekvo8
synth -top yekvo8 -flatten -noabc
check -assert
stat
write_json $WORK/yekvo8_generic.json
dfflibmap -liberty $LIB
abc -liberty $LIB -D 25000
clean
check -assert
stat -liberty $LIB
write_json $WORK/yekvo8_mapped.json
write_verilog -noattr -noexpr $WORK/yekvo8_mapped.v
EOF

APPIMAGE_EXTRACT_AND_RUN=1 "$APP" yosys -s "$WORK/synth.ys" > "$WORK/yosys_synthesis.log" 2>&1

cat > "$WORK/sta_25ns.tcl" <<EOF
read_liberty $LIB
read_verilog $WORK/yekvo8_mapped.v
link_design yekvo8
create_clock -name clk -period 25.0 [get_ports {clk}]
foreach p [all_inputs] {
  if {[get_full_name \$p] ne "clk"} {
    set_input_delay -clock clk 2.5 \$p
    set_input_transition 0.1 \$p
  }
}
set_output_delay -clock clk 2.5 [all_outputs]
set_load 0.01 [all_outputs]
puts "=== WORST MAX PATH (SETUP, 25ns / 40MHz) ==="
report_checks -path_delay max -fields {slew cap input_pins nets fanout} -digits 3
puts "=== WORST MIN PATH (HOLD) ==="
report_checks -path_delay min -digits 3
puts "=== WORST SLACK ==="
report_worst_slack -max
report_worst_slack -min
report_tns
report_wns
puts "=== VECTORLESS POWER ESTIMATE (activity=0.1) ==="
set_power_activity -input -activity 0.1
report_power
puts "YEKVO8_STA_COMPLETE"
exit
EOF

APPIMAGE_EXTRACT_AND_RUN=1 "$APP" sta -exit "$WORK/sta_25ns.tcl" > "$WORK/opensta_25ns.log" 2>&1

cp "$WORK/yosys_synthesis.log" "$WORK/opensta_25ns.log" "$WORK/yekvo8_mapped.v" "$WORK/yekvo8_mapped.json" "$WORK/synth.ys" "$WORK/sta_25ns.tcl" "$DST/"
echo "SYNTH_AND_STA_DONE"
