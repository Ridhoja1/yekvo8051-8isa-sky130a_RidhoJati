read_liberty /home/ridhojati/yekvo_runtime/pdk/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
read_verilog /home/ridhojati/yekvo8_synth/yekvo8_mapped.v
link_design yekvo8
create_clock -name clk -period 25.0 [get_ports {clk}]
foreach p [all_inputs] {
  if {[get_full_name $p] ne "clk"} {
    set_input_delay -clock clk 2.5 $p
    set_input_transition 0.1 $p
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
