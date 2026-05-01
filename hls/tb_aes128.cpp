#include <cstdio>
#include "aes128.h"
#include "tb_test_vectors.h"

static void print_hex_128(const ap_uint<128>& val) {
    for (int i = 15; i >= 0; i--)
        printf("%02x", val.get_byte(i));
}

int main() {
    int pass_count = 0;
    int fail_count = 0;

    printf("AES-128 ECB Encryption Test\n");
    printf("===========================\n\n");

    for (int i = 0; i < NUM_TEST_VECTORS; i++) {
        ap_uint<128> ct;
        aes_encrypt_128(test_pt[i], test_key, ct);

        if (ct == test_ct[i]) {
            printf("Test %d: PASS\n", i + 1);
            pass_count++;
        } else {
            printf("Test %d: FAIL (expected: ", i + 1);
            print_hex_128(test_ct[i]);
            printf(", got: ");
            print_hex_128(ct);
            printf(")\n");
            fail_count++;
        }
    }

    printf("\nResults: %d/%d passed\n", pass_count, NUM_TEST_VECTORS);
    return (fail_count == 0) ? 0 : 1;
}
