# Functional mode, ideal clock, no routing parasitics.
read_liberty $::env(CACHE_LIB)
read_verilog $::env(CACHE_NET)
link_design cache_2way
create_clock -name bus -period 10 [get_ports clk]
set_clock_transition 0.10 [get_clocks bus]
set_clock_uncertainty -setup 0.10 [get_clocks bus]
set_clock_uncertainty -hold 0.05 [get_clocks bus]
set_case_analysis 0 [get_ports reset]
set controls [get_ports {way_select tag* index* data_in* write}]
set_input_transition 0.10 $controls
set_input_delay -clock bus -max 1.00 $controls
set_input_delay -clock bus -min 0.25 $controls
set_output_delay -clock bus -max 1.00 [all_outputs]
set_output_delay -clock bus -min -0.10 [all_outputs]
set_load 0.020 [all_outputs]
set starts [all_registers -clock_pins]
set ends [all_registers -data_pins]
puts "PORTS [llength $controls] [llength [all_outputs]] [llength $starts] [llength $ends]"
report_units
check_setup -verbose -no_output_delay -multiple_clock -no_clock -loops -unconstrained_endpoints
foreach mode {max min} {
    foreach {label from to} [list tag_hit $controls [get_ports hit] \
        tag_data $controls [get_ports data_out*] stored $starts [all_outputs] \
        write $controls $ends feedback $starts $ends] {
        puts "BEGIN $label $mode"
        report_checks -from $from -to $to -path_delay $mode -digits 5 -fields {fanout capacitance slew}
        puts "END $label $mode"
    }
    report_worst_slack -$mode -digits 5
}
foreach rule {max_capacitance max_slew} {
    puts "BEGIN $rule"
    report_check_types -$rule -violators -digits 5
    puts "END $rule"
}
puts CACHE_TIMING_COMPLETE
exit
