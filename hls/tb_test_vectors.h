#ifndef TB_TEST_VECTORS_H
#define TB_TEST_VECTORS_H

#include "ap_int.h"

#define NUM_TEST_VECTORS 5

static const ap_uint<128> test_key("2b7e151628aed2a6abf7158809cf4f3c", 16);

static const ap_uint<128> test_pt[NUM_TEST_VECTORS] = {
    ap_uint<128>("6bc1bee22e409f96e93d7e117393172a", 16),
    ap_uint<128>("ae2d8a571e03ac9c9eb76fac45af8e51", 16),
    ap_uint<128>("30c81c46a35ce411e5fbc1191a0a52ef", 16),
    ap_uint<128>("f69f2445df4f9b17ad2b417be66c3710", 16),
    ap_uint<128>("3243f6a8885a308d313198a2e0370734", 16),
};

static const ap_uint<128> test_ct[NUM_TEST_VECTORS] = {
    ap_uint<128>("3ad77bb40d7a3660a89ecaf32466ef97", 16),
    ap_uint<128>("f5d3d58503b9699de785895a96fdbaaf", 16),
    ap_uint<128>("43b1cd7f598ece23881b00e3ed030688", 16),
    ap_uint<128>("7b0c785e27e8ad3f8223207104725dd4", 16),
    ap_uint<128>("3925841d02dc09fbdc118597196a0b32", 16),
};

#endif
