#include <stdint.h>

static const uint8_t sbox[256] = {
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5,
    0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0,
    0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc,
    0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a,
    0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0,
    0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b,
    0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85,
    0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5,
    0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17,
    0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88,
    0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c,
    0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9,
    0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6,
    0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e,
    0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94,
    0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68,
    0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16
};

static const uint8_t rcon[11] = {
    0x00,
    0x01, 0x02, 0x04, 0x08, 0x10,
    0x20, 0x40, 0x80, 0x1b, 0x36
};

static uint8_t xtime(uint8_t x) {
    return (uint8_t)((x << 1) ^ (((x >> 7) & 1) * 0x1b));
}

#define RK_BYTE(w, b) ((uint8_t)(((w) >> ((b) * 8)) & 0xFF))

void aes_encrypt_scalar_rk(
    uint8_t plaintext[16],
    uint32_t rk0,  uint32_t rk1,  uint32_t rk2,  uint32_t rk3,
    uint32_t rk4,  uint32_t rk5,  uint32_t rk6,  uint32_t rk7,
    uint32_t rk8,  uint32_t rk9,  uint32_t rk10, uint32_t rk11,
    uint32_t rk12, uint32_t rk13, uint32_t rk14, uint32_t rk15,
    uint32_t rk16, uint32_t rk17, uint32_t rk18, uint32_t rk19,
    uint32_t rk20, uint32_t rk21, uint32_t rk22, uint32_t rk23,
    uint32_t rk24, uint32_t rk25, uint32_t rk26, uint32_t rk27,
    uint32_t rk28, uint32_t rk29, uint32_t rk30, uint32_t rk31,
    uint32_t rk32, uint32_t rk33, uint32_t rk34, uint32_t rk35,
    uint32_t rk36, uint32_t rk37, uint32_t rk38, uint32_t rk39,
    uint32_t rk40, uint32_t rk41, uint32_t rk42, uint32_t rk43,
    uint8_t ciphertext[16])
{
    uint8_t s[16];
    uint8_t tmp;
    uint8_t a0, a1, a2, a3, t;

    s[0]  = plaintext[0];
    s[1]  = plaintext[1];
    s[2]  = plaintext[2];
    s[3]  = plaintext[3];
    s[4]  = plaintext[4];
    s[5]  = plaintext[5];
    s[6]  = plaintext[6];
    s[7]  = plaintext[7];
    s[8]  = plaintext[8];
    s[9]  = plaintext[9];
    s[10] = plaintext[10];
    s[11] = plaintext[11];
    s[12] = plaintext[12];
    s[13] = plaintext[13];
    s[14] = plaintext[14];
    s[15] = plaintext[15];

    /* Initial AddRoundKey (rk0..rk3) */
    s[0]  ^= RK_BYTE(rk0, 0); s[1]  ^= RK_BYTE(rk0, 1); s[2]  ^= RK_BYTE(rk0, 2); s[3]  ^= RK_BYTE(rk0, 3);
    s[4]  ^= RK_BYTE(rk1, 0); s[5]  ^= RK_BYTE(rk1, 1); s[6]  ^= RK_BYTE(rk1, 2); s[7]  ^= RK_BYTE(rk1, 3);
    s[8]  ^= RK_BYTE(rk2, 0); s[9]  ^= RK_BYTE(rk2, 1); s[10] ^= RK_BYTE(rk2, 2); s[11] ^= RK_BYTE(rk2, 3);
    s[12] ^= RK_BYTE(rk3, 0); s[13] ^= RK_BYTE(rk3, 1); s[14] ^= RK_BYTE(rk3, 2); s[15] ^= RK_BYTE(rk3, 3);

    /* ===== Round 1 ===== */
    s[0] = sbox[s[0]]; s[1] = sbox[s[1]]; s[2] = sbox[s[2]]; s[3] = sbox[s[3]];
    s[4] = sbox[s[4]]; s[5] = sbox[s[5]]; s[6] = sbox[s[6]]; s[7] = sbox[s[7]];
    s[8] = sbox[s[8]]; s[9] = sbox[s[9]]; s[10] = sbox[s[10]]; s[11] = sbox[s[11]];
    s[12] = sbox[s[12]]; s[13] = sbox[s[13]]; s[14] = sbox[s[14]]; s[15] = sbox[s[15]];

    tmp = s[1]; s[1] = s[5]; s[5] = s[9]; s[9] = s[13]; s[13] = tmp;
    tmp = s[2]; s[2] = s[10]; s[10] = tmp;
    tmp = s[6]; s[6] = s[14]; s[14] = tmp;
    tmp = s[15]; s[15] = s[11]; s[11] = s[7]; s[7] = s[3]; s[3] = tmp;

    a0 = s[0]; a1 = s[1]; a2 = s[2]; a3 = s[3]; t = a0 ^ a1 ^ a2 ^ a3;
    s[0] = a0 ^ xtime(a0 ^ a1) ^ t; s[1] = a1 ^ xtime(a1 ^ a2) ^ t; s[2] = a2 ^ xtime(a2 ^ a3) ^ t; s[3] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[4]; a1 = s[5]; a2 = s[6]; a3 = s[7]; t = a0 ^ a1 ^ a2 ^ a3;
    s[4] = a0 ^ xtime(a0 ^ a1) ^ t; s[5] = a1 ^ xtime(a1 ^ a2) ^ t; s[6] = a2 ^ xtime(a2 ^ a3) ^ t; s[7] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[8]; a1 = s[9]; a2 = s[10]; a3 = s[11]; t = a0 ^ a1 ^ a2 ^ a3;
    s[8] = a0 ^ xtime(a0 ^ a1) ^ t; s[9] = a1 ^ xtime(a1 ^ a2) ^ t; s[10] = a2 ^ xtime(a2 ^ a3) ^ t; s[11] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[12]; a1 = s[13]; a2 = s[14]; a3 = s[15]; t = a0 ^ a1 ^ a2 ^ a3;
    s[12] = a0 ^ xtime(a0 ^ a1) ^ t; s[13] = a1 ^ xtime(a1 ^ a2) ^ t; s[14] = a2 ^ xtime(a2 ^ a3) ^ t; s[15] = a3 ^ xtime(a3 ^ a0) ^ t;

    s[0]  ^= RK_BYTE(rk4, 0); s[1]  ^= RK_BYTE(rk4, 1); s[2]  ^= RK_BYTE(rk4, 2); s[3]  ^= RK_BYTE(rk4, 3);
    s[4]  ^= RK_BYTE(rk5, 0); s[5]  ^= RK_BYTE(rk5, 1); s[6]  ^= RK_BYTE(rk5, 2); s[7]  ^= RK_BYTE(rk5, 3);
    s[8]  ^= RK_BYTE(rk6, 0); s[9]  ^= RK_BYTE(rk6, 1); s[10] ^= RK_BYTE(rk6, 2); s[11] ^= RK_BYTE(rk6, 3);
    s[12] ^= RK_BYTE(rk7, 0); s[13] ^= RK_BYTE(rk7, 1); s[14] ^= RK_BYTE(rk7, 2); s[15] ^= RK_BYTE(rk7, 3);

    /* ===== Round 2 ===== */
    s[0] = sbox[s[0]]; s[1] = sbox[s[1]]; s[2] = sbox[s[2]]; s[3] = sbox[s[3]];
    s[4] = sbox[s[4]]; s[5] = sbox[s[5]]; s[6] = sbox[s[6]]; s[7] = sbox[s[7]];
    s[8] = sbox[s[8]]; s[9] = sbox[s[9]]; s[10] = sbox[s[10]]; s[11] = sbox[s[11]];
    s[12] = sbox[s[12]]; s[13] = sbox[s[13]]; s[14] = sbox[s[14]]; s[15] = sbox[s[15]];

    tmp = s[1]; s[1] = s[5]; s[5] = s[9]; s[9] = s[13]; s[13] = tmp;
    tmp = s[2]; s[2] = s[10]; s[10] = tmp;
    tmp = s[6]; s[6] = s[14]; s[14] = tmp;
    tmp = s[15]; s[15] = s[11]; s[11] = s[7]; s[7] = s[3]; s[3] = tmp;

    a0 = s[0]; a1 = s[1]; a2 = s[2]; a3 = s[3]; t = a0 ^ a1 ^ a2 ^ a3;
    s[0] = a0 ^ xtime(a0 ^ a1) ^ t; s[1] = a1 ^ xtime(a1 ^ a2) ^ t; s[2] = a2 ^ xtime(a2 ^ a3) ^ t; s[3] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[4]; a1 = s[5]; a2 = s[6]; a3 = s[7]; t = a0 ^ a1 ^ a2 ^ a3;
    s[4] = a0 ^ xtime(a0 ^ a1) ^ t; s[5] = a1 ^ xtime(a1 ^ a2) ^ t; s[6] = a2 ^ xtime(a2 ^ a3) ^ t; s[7] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[8]; a1 = s[9]; a2 = s[10]; a3 = s[11]; t = a0 ^ a1 ^ a2 ^ a3;
    s[8] = a0 ^ xtime(a0 ^ a1) ^ t; s[9] = a1 ^ xtime(a1 ^ a2) ^ t; s[10] = a2 ^ xtime(a2 ^ a3) ^ t; s[11] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[12]; a1 = s[13]; a2 = s[14]; a3 = s[15]; t = a0 ^ a1 ^ a2 ^ a3;
    s[12] = a0 ^ xtime(a0 ^ a1) ^ t; s[13] = a1 ^ xtime(a1 ^ a2) ^ t; s[14] = a2 ^ xtime(a2 ^ a3) ^ t; s[15] = a3 ^ xtime(a3 ^ a0) ^ t;

    s[0]  ^= RK_BYTE(rk8, 0);  s[1]  ^= RK_BYTE(rk8, 1);  s[2]  ^= RK_BYTE(rk8, 2);  s[3]  ^= RK_BYTE(rk8, 3);
    s[4]  ^= RK_BYTE(rk9, 0);  s[5]  ^= RK_BYTE(rk9, 1);  s[6]  ^= RK_BYTE(rk9, 2);  s[7]  ^= RK_BYTE(rk9, 3);
    s[8]  ^= RK_BYTE(rk10, 0); s[9]  ^= RK_BYTE(rk10, 1); s[10] ^= RK_BYTE(rk10, 2); s[11] ^= RK_BYTE(rk10, 3);
    s[12] ^= RK_BYTE(rk11, 0); s[13] ^= RK_BYTE(rk11, 1); s[14] ^= RK_BYTE(rk11, 2); s[15] ^= RK_BYTE(rk11, 3);

    /* ===== Round 3 ===== */
    s[0] = sbox[s[0]]; s[1] = sbox[s[1]]; s[2] = sbox[s[2]]; s[3] = sbox[s[3]];
    s[4] = sbox[s[4]]; s[5] = sbox[s[5]]; s[6] = sbox[s[6]]; s[7] = sbox[s[7]];
    s[8] = sbox[s[8]]; s[9] = sbox[s[9]]; s[10] = sbox[s[10]]; s[11] = sbox[s[11]];
    s[12] = sbox[s[12]]; s[13] = sbox[s[13]]; s[14] = sbox[s[14]]; s[15] = sbox[s[15]];

    tmp = s[1]; s[1] = s[5]; s[5] = s[9]; s[9] = s[13]; s[13] = tmp;
    tmp = s[2]; s[2] = s[10]; s[10] = tmp;
    tmp = s[6]; s[6] = s[14]; s[14] = tmp;
    tmp = s[15]; s[15] = s[11]; s[11] = s[7]; s[7] = s[3]; s[3] = tmp;

    a0 = s[0]; a1 = s[1]; a2 = s[2]; a3 = s[3]; t = a0 ^ a1 ^ a2 ^ a3;
    s[0] = a0 ^ xtime(a0 ^ a1) ^ t; s[1] = a1 ^ xtime(a1 ^ a2) ^ t; s[2] = a2 ^ xtime(a2 ^ a3) ^ t; s[3] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[4]; a1 = s[5]; a2 = s[6]; a3 = s[7]; t = a0 ^ a1 ^ a2 ^ a3;
    s[4] = a0 ^ xtime(a0 ^ a1) ^ t; s[5] = a1 ^ xtime(a1 ^ a2) ^ t; s[6] = a2 ^ xtime(a2 ^ a3) ^ t; s[7] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[8]; a1 = s[9]; a2 = s[10]; a3 = s[11]; t = a0 ^ a1 ^ a2 ^ a3;
    s[8] = a0 ^ xtime(a0 ^ a1) ^ t; s[9] = a1 ^ xtime(a1 ^ a2) ^ t; s[10] = a2 ^ xtime(a2 ^ a3) ^ t; s[11] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[12]; a1 = s[13]; a2 = s[14]; a3 = s[15]; t = a0 ^ a1 ^ a2 ^ a3;
    s[12] = a0 ^ xtime(a0 ^ a1) ^ t; s[13] = a1 ^ xtime(a1 ^ a2) ^ t; s[14] = a2 ^ xtime(a2 ^ a3) ^ t; s[15] = a3 ^ xtime(a3 ^ a0) ^ t;

    s[0]  ^= RK_BYTE(rk12, 0); s[1]  ^= RK_BYTE(rk12, 1); s[2]  ^= RK_BYTE(rk12, 2); s[3]  ^= RK_BYTE(rk12, 3);
    s[4]  ^= RK_BYTE(rk13, 0); s[5]  ^= RK_BYTE(rk13, 1); s[6]  ^= RK_BYTE(rk13, 2); s[7]  ^= RK_BYTE(rk13, 3);
    s[8]  ^= RK_BYTE(rk14, 0); s[9]  ^= RK_BYTE(rk14, 1); s[10] ^= RK_BYTE(rk14, 2); s[11] ^= RK_BYTE(rk14, 3);
    s[12] ^= RK_BYTE(rk15, 0); s[13] ^= RK_BYTE(rk15, 1); s[14] ^= RK_BYTE(rk15, 2); s[15] ^= RK_BYTE(rk15, 3);

    /* ===== Round 4 ===== */
    s[0] = sbox[s[0]]; s[1] = sbox[s[1]]; s[2] = sbox[s[2]]; s[3] = sbox[s[3]];
    s[4] = sbox[s[4]]; s[5] = sbox[s[5]]; s[6] = sbox[s[6]]; s[7] = sbox[s[7]];
    s[8] = sbox[s[8]]; s[9] = sbox[s[9]]; s[10] = sbox[s[10]]; s[11] = sbox[s[11]];
    s[12] = sbox[s[12]]; s[13] = sbox[s[13]]; s[14] = sbox[s[14]]; s[15] = sbox[s[15]];

    tmp = s[1]; s[1] = s[5]; s[5] = s[9]; s[9] = s[13]; s[13] = tmp;
    tmp = s[2]; s[2] = s[10]; s[10] = tmp;
    tmp = s[6]; s[6] = s[14]; s[14] = tmp;
    tmp = s[15]; s[15] = s[11]; s[11] = s[7]; s[7] = s[3]; s[3] = tmp;

    a0 = s[0]; a1 = s[1]; a2 = s[2]; a3 = s[3]; t = a0 ^ a1 ^ a2 ^ a3;
    s[0] = a0 ^ xtime(a0 ^ a1) ^ t; s[1] = a1 ^ xtime(a1 ^ a2) ^ t; s[2] = a2 ^ xtime(a2 ^ a3) ^ t; s[3] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[4]; a1 = s[5]; a2 = s[6]; a3 = s[7]; t = a0 ^ a1 ^ a2 ^ a3;
    s[4] = a0 ^ xtime(a0 ^ a1) ^ t; s[5] = a1 ^ xtime(a1 ^ a2) ^ t; s[6] = a2 ^ xtime(a2 ^ a3) ^ t; s[7] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[8]; a1 = s[9]; a2 = s[10]; a3 = s[11]; t = a0 ^ a1 ^ a2 ^ a3;
    s[8] = a0 ^ xtime(a0 ^ a1) ^ t; s[9] = a1 ^ xtime(a1 ^ a2) ^ t; s[10] = a2 ^ xtime(a2 ^ a3) ^ t; s[11] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[12]; a1 = s[13]; a2 = s[14]; a3 = s[15]; t = a0 ^ a1 ^ a2 ^ a3;
    s[12] = a0 ^ xtime(a0 ^ a1) ^ t; s[13] = a1 ^ xtime(a1 ^ a2) ^ t; s[14] = a2 ^ xtime(a2 ^ a3) ^ t; s[15] = a3 ^ xtime(a3 ^ a0) ^ t;

    s[0]  ^= RK_BYTE(rk16, 0); s[1]  ^= RK_BYTE(rk16, 1); s[2]  ^= RK_BYTE(rk16, 2); s[3]  ^= RK_BYTE(rk16, 3);
    s[4]  ^= RK_BYTE(rk17, 0); s[5]  ^= RK_BYTE(rk17, 1); s[6]  ^= RK_BYTE(rk17, 2); s[7]  ^= RK_BYTE(rk17, 3);
    s[8]  ^= RK_BYTE(rk18, 0); s[9]  ^= RK_BYTE(rk18, 1); s[10] ^= RK_BYTE(rk18, 2); s[11] ^= RK_BYTE(rk18, 3);
    s[12] ^= RK_BYTE(rk19, 0); s[13] ^= RK_BYTE(rk19, 1); s[14] ^= RK_BYTE(rk19, 2); s[15] ^= RK_BYTE(rk19, 3);

    /* ===== Round 5 ===== */
    s[0] = sbox[s[0]]; s[1] = sbox[s[1]]; s[2] = sbox[s[2]]; s[3] = sbox[s[3]];
    s[4] = sbox[s[4]]; s[5] = sbox[s[5]]; s[6] = sbox[s[6]]; s[7] = sbox[s[7]];
    s[8] = sbox[s[8]]; s[9] = sbox[s[9]]; s[10] = sbox[s[10]]; s[11] = sbox[s[11]];
    s[12] = sbox[s[12]]; s[13] = sbox[s[13]]; s[14] = sbox[s[14]]; s[15] = sbox[s[15]];

    tmp = s[1]; s[1] = s[5]; s[5] = s[9]; s[9] = s[13]; s[13] = tmp;
    tmp = s[2]; s[2] = s[10]; s[10] = tmp;
    tmp = s[6]; s[6] = s[14]; s[14] = tmp;
    tmp = s[15]; s[15] = s[11]; s[11] = s[7]; s[7] = s[3]; s[3] = tmp;

    a0 = s[0]; a1 = s[1]; a2 = s[2]; a3 = s[3]; t = a0 ^ a1 ^ a2 ^ a3;
    s[0] = a0 ^ xtime(a0 ^ a1) ^ t; s[1] = a1 ^ xtime(a1 ^ a2) ^ t; s[2] = a2 ^ xtime(a2 ^ a3) ^ t; s[3] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[4]; a1 = s[5]; a2 = s[6]; a3 = s[7]; t = a0 ^ a1 ^ a2 ^ a3;
    s[4] = a0 ^ xtime(a0 ^ a1) ^ t; s[5] = a1 ^ xtime(a1 ^ a2) ^ t; s[6] = a2 ^ xtime(a2 ^ a3) ^ t; s[7] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[8]; a1 = s[9]; a2 = s[10]; a3 = s[11]; t = a0 ^ a1 ^ a2 ^ a3;
    s[8] = a0 ^ xtime(a0 ^ a1) ^ t; s[9] = a1 ^ xtime(a1 ^ a2) ^ t; s[10] = a2 ^ xtime(a2 ^ a3) ^ t; s[11] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[12]; a1 = s[13]; a2 = s[14]; a3 = s[15]; t = a0 ^ a1 ^ a2 ^ a3;
    s[12] = a0 ^ xtime(a0 ^ a1) ^ t; s[13] = a1 ^ xtime(a1 ^ a2) ^ t; s[14] = a2 ^ xtime(a2 ^ a3) ^ t; s[15] = a3 ^ xtime(a3 ^ a0) ^ t;

    s[0]  ^= RK_BYTE(rk20, 0); s[1]  ^= RK_BYTE(rk20, 1); s[2]  ^= RK_BYTE(rk20, 2); s[3]  ^= RK_BYTE(rk20, 3);
    s[4]  ^= RK_BYTE(rk21, 0); s[5]  ^= RK_BYTE(rk21, 1); s[6]  ^= RK_BYTE(rk21, 2); s[7]  ^= RK_BYTE(rk21, 3);
    s[8]  ^= RK_BYTE(rk22, 0); s[9]  ^= RK_BYTE(rk22, 1); s[10] ^= RK_BYTE(rk22, 2); s[11] ^= RK_BYTE(rk22, 3);
    s[12] ^= RK_BYTE(rk23, 0); s[13] ^= RK_BYTE(rk23, 1); s[14] ^= RK_BYTE(rk23, 2); s[15] ^= RK_BYTE(rk23, 3);

    /* ===== Round 6 ===== */
    s[0] = sbox[s[0]]; s[1] = sbox[s[1]]; s[2] = sbox[s[2]]; s[3] = sbox[s[3]];
    s[4] = sbox[s[4]]; s[5] = sbox[s[5]]; s[6] = sbox[s[6]]; s[7] = sbox[s[7]];
    s[8] = sbox[s[8]]; s[9] = sbox[s[9]]; s[10] = sbox[s[10]]; s[11] = sbox[s[11]];
    s[12] = sbox[s[12]]; s[13] = sbox[s[13]]; s[14] = sbox[s[14]]; s[15] = sbox[s[15]];

    tmp = s[1]; s[1] = s[5]; s[5] = s[9]; s[9] = s[13]; s[13] = tmp;
    tmp = s[2]; s[2] = s[10]; s[10] = tmp;
    tmp = s[6]; s[6] = s[14]; s[14] = tmp;
    tmp = s[15]; s[15] = s[11]; s[11] = s[7]; s[7] = s[3]; s[3] = tmp;

    a0 = s[0]; a1 = s[1]; a2 = s[2]; a3 = s[3]; t = a0 ^ a1 ^ a2 ^ a3;
    s[0] = a0 ^ xtime(a0 ^ a1) ^ t; s[1] = a1 ^ xtime(a1 ^ a2) ^ t; s[2] = a2 ^ xtime(a2 ^ a3) ^ t; s[3] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[4]; a1 = s[5]; a2 = s[6]; a3 = s[7]; t = a0 ^ a1 ^ a2 ^ a3;
    s[4] = a0 ^ xtime(a0 ^ a1) ^ t; s[5] = a1 ^ xtime(a1 ^ a2) ^ t; s[6] = a2 ^ xtime(a2 ^ a3) ^ t; s[7] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[8]; a1 = s[9]; a2 = s[10]; a3 = s[11]; t = a0 ^ a1 ^ a2 ^ a3;
    s[8] = a0 ^ xtime(a0 ^ a1) ^ t; s[9] = a1 ^ xtime(a1 ^ a2) ^ t; s[10] = a2 ^ xtime(a2 ^ a3) ^ t; s[11] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[12]; a1 = s[13]; a2 = s[14]; a3 = s[15]; t = a0 ^ a1 ^ a2 ^ a3;
    s[12] = a0 ^ xtime(a0 ^ a1) ^ t; s[13] = a1 ^ xtime(a1 ^ a2) ^ t; s[14] = a2 ^ xtime(a2 ^ a3) ^ t; s[15] = a3 ^ xtime(a3 ^ a0) ^ t;

    s[0]  ^= RK_BYTE(rk24, 0); s[1]  ^= RK_BYTE(rk24, 1); s[2]  ^= RK_BYTE(rk24, 2); s[3]  ^= RK_BYTE(rk24, 3);
    s[4]  ^= RK_BYTE(rk25, 0); s[5]  ^= RK_BYTE(rk25, 1); s[6]  ^= RK_BYTE(rk25, 2); s[7]  ^= RK_BYTE(rk25, 3);
    s[8]  ^= RK_BYTE(rk26, 0); s[9]  ^= RK_BYTE(rk26, 1); s[10] ^= RK_BYTE(rk26, 2); s[11] ^= RK_BYTE(rk26, 3);
    s[12] ^= RK_BYTE(rk27, 0); s[13] ^= RK_BYTE(rk27, 1); s[14] ^= RK_BYTE(rk27, 2); s[15] ^= RK_BYTE(rk27, 3);

    /* ===== Round 7 ===== */
    s[0] = sbox[s[0]]; s[1] = sbox[s[1]]; s[2] = sbox[s[2]]; s[3] = sbox[s[3]];
    s[4] = sbox[s[4]]; s[5] = sbox[s[5]]; s[6] = sbox[s[6]]; s[7] = sbox[s[7]];
    s[8] = sbox[s[8]]; s[9] = sbox[s[9]]; s[10] = sbox[s[10]]; s[11] = sbox[s[11]];
    s[12] = sbox[s[12]]; s[13] = sbox[s[13]]; s[14] = sbox[s[14]]; s[15] = sbox[s[15]];

    tmp = s[1]; s[1] = s[5]; s[5] = s[9]; s[9] = s[13]; s[13] = tmp;
    tmp = s[2]; s[2] = s[10]; s[10] = tmp;
    tmp = s[6]; s[6] = s[14]; s[14] = tmp;
    tmp = s[15]; s[15] = s[11]; s[11] = s[7]; s[7] = s[3]; s[3] = tmp;

    a0 = s[0]; a1 = s[1]; a2 = s[2]; a3 = s[3]; t = a0 ^ a1 ^ a2 ^ a3;
    s[0] = a0 ^ xtime(a0 ^ a1) ^ t; s[1] = a1 ^ xtime(a1 ^ a2) ^ t; s[2] = a2 ^ xtime(a2 ^ a3) ^ t; s[3] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[4]; a1 = s[5]; a2 = s[6]; a3 = s[7]; t = a0 ^ a1 ^ a2 ^ a3;
    s[4] = a0 ^ xtime(a0 ^ a1) ^ t; s[5] = a1 ^ xtime(a1 ^ a2) ^ t; s[6] = a2 ^ xtime(a2 ^ a3) ^ t; s[7] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[8]; a1 = s[9]; a2 = s[10]; a3 = s[11]; t = a0 ^ a1 ^ a2 ^ a3;
    s[8] = a0 ^ xtime(a0 ^ a1) ^ t; s[9] = a1 ^ xtime(a1 ^ a2) ^ t; s[10] = a2 ^ xtime(a2 ^ a3) ^ t; s[11] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[12]; a1 = s[13]; a2 = s[14]; a3 = s[15]; t = a0 ^ a1 ^ a2 ^ a3;
    s[12] = a0 ^ xtime(a0 ^ a1) ^ t; s[13] = a1 ^ xtime(a1 ^ a2) ^ t; s[14] = a2 ^ xtime(a2 ^ a3) ^ t; s[15] = a3 ^ xtime(a3 ^ a0) ^ t;

    s[0]  ^= RK_BYTE(rk28, 0); s[1]  ^= RK_BYTE(rk28, 1); s[2]  ^= RK_BYTE(rk28, 2); s[3]  ^= RK_BYTE(rk28, 3);
    s[4]  ^= RK_BYTE(rk29, 0); s[5]  ^= RK_BYTE(rk29, 1); s[6]  ^= RK_BYTE(rk29, 2); s[7]  ^= RK_BYTE(rk29, 3);
    s[8]  ^= RK_BYTE(rk30, 0); s[9]  ^= RK_BYTE(rk30, 1); s[10] ^= RK_BYTE(rk30, 2); s[11] ^= RK_BYTE(rk30, 3);
    s[12] ^= RK_BYTE(rk31, 0); s[13] ^= RK_BYTE(rk31, 1); s[14] ^= RK_BYTE(rk31, 2); s[15] ^= RK_BYTE(rk31, 3);

    /* ===== Round 8 ===== */
    s[0] = sbox[s[0]]; s[1] = sbox[s[1]]; s[2] = sbox[s[2]]; s[3] = sbox[s[3]];
    s[4] = sbox[s[4]]; s[5] = sbox[s[5]]; s[6] = sbox[s[6]]; s[7] = sbox[s[7]];
    s[8] = sbox[s[8]]; s[9] = sbox[s[9]]; s[10] = sbox[s[10]]; s[11] = sbox[s[11]];
    s[12] = sbox[s[12]]; s[13] = sbox[s[13]]; s[14] = sbox[s[14]]; s[15] = sbox[s[15]];

    tmp = s[1]; s[1] = s[5]; s[5] = s[9]; s[9] = s[13]; s[13] = tmp;
    tmp = s[2]; s[2] = s[10]; s[10] = tmp;
    tmp = s[6]; s[6] = s[14]; s[14] = tmp;
    tmp = s[15]; s[15] = s[11]; s[11] = s[7]; s[7] = s[3]; s[3] = tmp;

    a0 = s[0]; a1 = s[1]; a2 = s[2]; a3 = s[3]; t = a0 ^ a1 ^ a2 ^ a3;
    s[0] = a0 ^ xtime(a0 ^ a1) ^ t; s[1] = a1 ^ xtime(a1 ^ a2) ^ t; s[2] = a2 ^ xtime(a2 ^ a3) ^ t; s[3] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[4]; a1 = s[5]; a2 = s[6]; a3 = s[7]; t = a0 ^ a1 ^ a2 ^ a3;
    s[4] = a0 ^ xtime(a0 ^ a1) ^ t; s[5] = a1 ^ xtime(a1 ^ a2) ^ t; s[6] = a2 ^ xtime(a2 ^ a3) ^ t; s[7] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[8]; a1 = s[9]; a2 = s[10]; a3 = s[11]; t = a0 ^ a1 ^ a2 ^ a3;
    s[8] = a0 ^ xtime(a0 ^ a1) ^ t; s[9] = a1 ^ xtime(a1 ^ a2) ^ t; s[10] = a2 ^ xtime(a2 ^ a3) ^ t; s[11] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[12]; a1 = s[13]; a2 = s[14]; a3 = s[15]; t = a0 ^ a1 ^ a2 ^ a3;
    s[12] = a0 ^ xtime(a0 ^ a1) ^ t; s[13] = a1 ^ xtime(a1 ^ a2) ^ t; s[14] = a2 ^ xtime(a2 ^ a3) ^ t; s[15] = a3 ^ xtime(a3 ^ a0) ^ t;

    s[0]  ^= RK_BYTE(rk32, 0); s[1]  ^= RK_BYTE(rk32, 1); s[2]  ^= RK_BYTE(rk32, 2); s[3]  ^= RK_BYTE(rk32, 3);
    s[4]  ^= RK_BYTE(rk33, 0); s[5]  ^= RK_BYTE(rk33, 1); s[6]  ^= RK_BYTE(rk33, 2); s[7]  ^= RK_BYTE(rk33, 3);
    s[8]  ^= RK_BYTE(rk34, 0); s[9]  ^= RK_BYTE(rk34, 1); s[10] ^= RK_BYTE(rk34, 2); s[11] ^= RK_BYTE(rk34, 3);
    s[12] ^= RK_BYTE(rk35, 0); s[13] ^= RK_BYTE(rk35, 1); s[14] ^= RK_BYTE(rk35, 2); s[15] ^= RK_BYTE(rk35, 3);

    /* ===== Round 9 ===== */
    s[0] = sbox[s[0]]; s[1] = sbox[s[1]]; s[2] = sbox[s[2]]; s[3] = sbox[s[3]];
    s[4] = sbox[s[4]]; s[5] = sbox[s[5]]; s[6] = sbox[s[6]]; s[7] = sbox[s[7]];
    s[8] = sbox[s[8]]; s[9] = sbox[s[9]]; s[10] = sbox[s[10]]; s[11] = sbox[s[11]];
    s[12] = sbox[s[12]]; s[13] = sbox[s[13]]; s[14] = sbox[s[14]]; s[15] = sbox[s[15]];

    tmp = s[1]; s[1] = s[5]; s[5] = s[9]; s[9] = s[13]; s[13] = tmp;
    tmp = s[2]; s[2] = s[10]; s[10] = tmp;
    tmp = s[6]; s[6] = s[14]; s[14] = tmp;
    tmp = s[15]; s[15] = s[11]; s[11] = s[7]; s[7] = s[3]; s[3] = tmp;

    a0 = s[0]; a1 = s[1]; a2 = s[2]; a3 = s[3]; t = a0 ^ a1 ^ a2 ^ a3;
    s[0] = a0 ^ xtime(a0 ^ a1) ^ t; s[1] = a1 ^ xtime(a1 ^ a2) ^ t; s[2] = a2 ^ xtime(a2 ^ a3) ^ t; s[3] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[4]; a1 = s[5]; a2 = s[6]; a3 = s[7]; t = a0 ^ a1 ^ a2 ^ a3;
    s[4] = a0 ^ xtime(a0 ^ a1) ^ t; s[5] = a1 ^ xtime(a1 ^ a2) ^ t; s[6] = a2 ^ xtime(a2 ^ a3) ^ t; s[7] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[8]; a1 = s[9]; a2 = s[10]; a3 = s[11]; t = a0 ^ a1 ^ a2 ^ a3;
    s[8] = a0 ^ xtime(a0 ^ a1) ^ t; s[9] = a1 ^ xtime(a1 ^ a2) ^ t; s[10] = a2 ^ xtime(a2 ^ a3) ^ t; s[11] = a3 ^ xtime(a3 ^ a0) ^ t;
    a0 = s[12]; a1 = s[13]; a2 = s[14]; a3 = s[15]; t = a0 ^ a1 ^ a2 ^ a3;
    s[12] = a0 ^ xtime(a0 ^ a1) ^ t; s[13] = a1 ^ xtime(a1 ^ a2) ^ t; s[14] = a2 ^ xtime(a2 ^ a3) ^ t; s[15] = a3 ^ xtime(a3 ^ a0) ^ t;

    s[0]  ^= RK_BYTE(rk36, 0); s[1]  ^= RK_BYTE(rk36, 1); s[2]  ^= RK_BYTE(rk36, 2); s[3]  ^= RK_BYTE(rk36, 3);
    s[4]  ^= RK_BYTE(rk37, 0); s[5]  ^= RK_BYTE(rk37, 1); s[6]  ^= RK_BYTE(rk37, 2); s[7]  ^= RK_BYTE(rk37, 3);
    s[8]  ^= RK_BYTE(rk38, 0); s[9]  ^= RK_BYTE(rk38, 1); s[10] ^= RK_BYTE(rk38, 2); s[11] ^= RK_BYTE(rk38, 3);
    s[12] ^= RK_BYTE(rk39, 0); s[13] ^= RK_BYTE(rk39, 1); s[14] ^= RK_BYTE(rk39, 2); s[15] ^= RK_BYTE(rk39, 3);

    /* ===== Round 10 (final — no MixColumns) ===== */
    s[0] = sbox[s[0]]; s[1] = sbox[s[1]]; s[2] = sbox[s[2]]; s[3] = sbox[s[3]];
    s[4] = sbox[s[4]]; s[5] = sbox[s[5]]; s[6] = sbox[s[6]]; s[7] = sbox[s[7]];
    s[8] = sbox[s[8]]; s[9] = sbox[s[9]]; s[10] = sbox[s[10]]; s[11] = sbox[s[11]];
    s[12] = sbox[s[12]]; s[13] = sbox[s[13]]; s[14] = sbox[s[14]]; s[15] = sbox[s[15]];

    tmp = s[1]; s[1] = s[5]; s[5] = s[9]; s[9] = s[13]; s[13] = tmp;
    tmp = s[2]; s[2] = s[10]; s[10] = tmp;
    tmp = s[6]; s[6] = s[14]; s[14] = tmp;
    tmp = s[15]; s[15] = s[11]; s[11] = s[7]; s[7] = s[3]; s[3] = tmp;

    ciphertext[0]  = s[0]  ^ RK_BYTE(rk40, 0); ciphertext[1]  = s[1]  ^ RK_BYTE(rk40, 1); ciphertext[2]  = s[2]  ^ RK_BYTE(rk40, 2); ciphertext[3]  = s[3]  ^ RK_BYTE(rk40, 3);
    ciphertext[4]  = s[4]  ^ RK_BYTE(rk41, 0); ciphertext[5]  = s[5]  ^ RK_BYTE(rk41, 1); ciphertext[6]  = s[6]  ^ RK_BYTE(rk41, 2); ciphertext[7]  = s[7]  ^ RK_BYTE(rk41, 3);
    ciphertext[8]  = s[8]  ^ RK_BYTE(rk42, 0); ciphertext[9]  = s[9]  ^ RK_BYTE(rk42, 1); ciphertext[10] = s[10] ^ RK_BYTE(rk42, 2); ciphertext[11] = s[11] ^ RK_BYTE(rk42, 3);
    ciphertext[12] = s[12] ^ RK_BYTE(rk43, 0); ciphertext[13] = s[13] ^ RK_BYTE(rk43, 1); ciphertext[14] = s[14] ^ RK_BYTE(rk43, 2); ciphertext[15] = s[15] ^ RK_BYTE(rk43, 3);
}
