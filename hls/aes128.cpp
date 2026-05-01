#include "aes128.h"
#include "aes_sbox.h"
#include <cstdint>

static void ap_uint128_to_bytes(const ap_uint<128>& val, uint8_t bytes[16]) {
    for (int i = 0; i < 16; i++)
        bytes[i] = val.get_byte(15 - i);
}

static void bytes_to_ap_uint128(const uint8_t bytes[16], ap_uint<128>& val) {
    for (int i = 0; i < 16; i++)
        val.set_byte(15 - i, bytes[i]);
}

static void SubBytes(uint8_t state[16]) {
    for (int i = 0; i < 16; i++)
        state[i] = sbox[state[i]];
}

static void ShiftRows(uint8_t state[16]) {
    uint8_t tmp;
    // Row 1: left shift by 1 — indices 1, 5, 9, 13
    tmp = state[1];
    state[1] = state[5];
    state[5] = state[9];
    state[9] = state[13];
    state[13] = tmp;
    // Row 2: left shift by 2 — indices 2, 6, 10, 14
    tmp = state[2]; state[2] = state[10]; state[10] = tmp;
    tmp = state[6]; state[6] = state[14]; state[14] = tmp;
    // Row 3: left shift by 3 — indices 3, 7, 11, 15
    tmp = state[15];
    state[15] = state[11];
    state[11] = state[7];
    state[7] = state[3];
    state[3] = tmp;
}

static uint8_t xtime(uint8_t x) {
    return static_cast<uint8_t>((x << 1) ^ (((x >> 7) & 1) * 0x1b));
}

static void MixColumns(uint8_t state[16]) {
    for (int c = 0; c < 4; c++) {
        int i = c * 4;
        uint8_t a0 = state[i], a1 = state[i + 1], a2 = state[i + 2], a3 = state[i + 3];
        uint8_t t = a0 ^ a1 ^ a2 ^ a3;
        state[i]     = a0 ^ xtime(a0 ^ a1) ^ t;
        state[i + 1] = a1 ^ xtime(a1 ^ a2) ^ t;
        state[i + 2] = a2 ^ xtime(a2 ^ a3) ^ t;
        state[i + 3] = a3 ^ xtime(a3 ^ a0) ^ t;
    }
}

static void AddRoundKey(uint8_t state[16], const uint8_t rk[176], int round) {
    for (int i = 0; i < 16; i++)
        state[i] ^= rk[round * 16 + i];
}

static void KeyExpansion(const uint8_t key[16], uint8_t rk[176]) {
    for (int i = 0; i < 16; i++)
        rk[i] = key[i];

    for (int i = 4; i < 44; i++) {
        uint8_t temp[4];
        temp[0] = rk[(i - 1) * 4 + 0];
        temp[1] = rk[(i - 1) * 4 + 1];
        temp[2] = rk[(i - 1) * 4 + 2];
        temp[3] = rk[(i - 1) * 4 + 3];

        if (i % 4 == 0) {
            uint8_t t = temp[0];
            temp[0] = temp[1];
            temp[1] = temp[2];
            temp[2] = temp[3];
            temp[3] = t;

            for (int j = 0; j < 4; j++)
                temp[j] = sbox[temp[j]];

            temp[0] ^= rcon[i / 4];
        }

        rk[i * 4 + 0] = rk[(i - 4) * 4 + 0] ^ temp[0];
        rk[i * 4 + 1] = rk[(i - 4) * 4 + 1] ^ temp[1];
        rk[i * 4 + 2] = rk[(i - 4) * 4 + 2] ^ temp[2];
        rk[i * 4 + 3] = rk[(i - 4) * 4 + 3] ^ temp[3];
    }
}

void aes_encrypt_128(ap_uint<128> plaintext, ap_uint<128> key, ap_uint<128> &ciphertext) {
#pragma HLS INTERFACE mode=ap_ctrl_hs port=return
#pragma HLS INTERFACE mode=ap_none port=plaintext
#pragma HLS INTERFACE mode=ap_none port=key
#pragma HLS INTERFACE mode=ap_vld port=ciphertext

    uint8_t state[16], key_bytes[16];
    uint8_t rk[176];

    ap_uint128_to_bytes(plaintext, state);
    ap_uint128_to_bytes(key, key_bytes);

    KeyExpansion(key_bytes, rk);

    AddRoundKey(state, rk, 0);

    for (int round = 1; round <= 9; round++) {
        SubBytes(state);
        ShiftRows(state);
        MixColumns(state);
        AddRoundKey(state, rk, round);
    }

    SubBytes(state);
    ShiftRows(state);
    AddRoundKey(state, rk, 10);

    bytes_to_ap_uint128(state, ciphertext);
}
