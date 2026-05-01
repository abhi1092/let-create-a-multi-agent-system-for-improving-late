#ifndef AES128_H
#define AES128_H

#include "ap_int.h"

#define AES_ROUNDS 10
#define AES_NK 4
#define AES_NB 4

void aes_encrypt_128(ap_uint<128> plaintext, ap_uint<128> key, ap_uint<128> &ciphertext);

#endif
