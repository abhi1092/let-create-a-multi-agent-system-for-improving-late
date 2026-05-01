# directives.tcl — External HLS directives for AES-128
#
# This file is sourced by run_hls.tcl after solution setup.
# Strategy agents can add Tcl-based directives here instead of
# (or in addition to) in-source #pragma HLS statements.
#
# Examples:
#   set_directive_pipeline "aes_encrypt_128" -II 1
#   set_directive_array_partition -type complete "aes_encrypt_128" roundKeys
#   set_directive_unroll "aes_encrypt_128/round_loop"
#   set_directive_inline "SubBytes"
#   set_directive_bind_storage -type ram_1p -impl bram "aes_encrypt_128" sbox
