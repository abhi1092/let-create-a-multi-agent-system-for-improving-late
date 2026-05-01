# run_hls.tcl — AES-128 HLS project automation
# Usage: vitis_hls -f hls/run_hls.tcl

# --- Project setup ---
open_project -reset aes_hls_prj
set_top aes_encrypt_128
add_files hls/aes128.cpp -cflags "-I./hls"
add_files hls/aes128.h
add_files hls/aes_sbox.h
add_files -tb hls/tb_aes128.cpp -cflags "-I./hls"
add_files -tb hls/tb_test_vectors.h

# --- Solution setup ---
open_solution -reset solution1 -flow_target vivado
set_part {xcu200-fsgd2104-2-e}
create_clock -period 3.33 -name default

# Source external directives
source hls/directives.tcl

# --- Execution control (driven by environment variables) ---
if {[info exists env(HLS_CSIM)] && $env(HLS_CSIM) == 1} {
    csim_design
}
if {[info exists env(HLS_CSYNTH)] && $env(HLS_CSYNTH) == 1} {
    csynth_design
}
if {[info exists env(HLS_COSIM)] && $env(HLS_COSIM) == 1} {
    cosim_design -rtl verilog -tool xsim
}

exit
