#ifndef AP_INT_H
#define AP_INT_H

#include <cstdint>
#include <cstring>

template<int W>
class ap_uint {
public:
    static constexpr int BYTES = (W + 7) / 8;
    uint8_t data[BYTES];

    ap_uint() { std::memset(data, 0, BYTES); }

    ap_uint(unsigned long long val) {
        std::memset(data, 0, BYTES);
        for (int i = 0; i < BYTES && i < 8; i++)
            data[i] = static_cast<uint8_t>((val >> (8 * i)) & 0xFF);
    }

    ap_uint(const char* str, int radix) {
        std::memset(data, 0, BYTES);
        if (radix == 16) {
            int len = static_cast<int>(std::strlen(str));
            for (int i = 0; i < len; i++) {
                char c = str[len - 1 - i];
                uint8_t nibble = 0;
                if (c >= '0' && c <= '9') nibble = c - '0';
                else if (c >= 'a' && c <= 'f') nibble = 10 + (c - 'a');
                else if (c >= 'A' && c <= 'F') nibble = 10 + (c - 'A');
                int byte_idx = i / 2;
                if (byte_idx < BYTES) {
                    if (i % 2 == 0)
                        data[byte_idx] = nibble;
                    else
                        data[byte_idx] |= static_cast<uint8_t>(nibble << 4);
                }
            }
        }
    }

    class BitRef {
        ap_uint<W>& parent;
        int hi, lo;
    public:
        BitRef(ap_uint<W>& p, int h, int l) : parent(p), hi(h), lo(l) {}

        operator unsigned long long() const {
            unsigned long long val = 0;
            for (int bit = lo; bit <= hi && bit < W; bit++) {
                int byte_idx = bit / 8;
                int bit_pos = bit % 8;
                if ((parent.data[byte_idx] >> bit_pos) & 1)
                    val |= (1ULL << (bit - lo));
            }
            return val;
        }

        BitRef& operator=(unsigned long long val) {
            for (int bit = lo; bit <= hi && bit < W; bit++) {
                int byte_idx = bit / 8;
                int bit_pos = bit % 8;
                if ((val >> (bit - lo)) & 1)
                    parent.data[byte_idx] |= static_cast<uint8_t>(1 << bit_pos);
                else
                    parent.data[byte_idx] &= static_cast<uint8_t>(~(1 << bit_pos));
            }
            return *this;
        }

        template<int M>
        BitRef& operator=(const ap_uint<M>& val) {
            for (int bit = lo; bit <= hi && bit < W; bit++) {
                int src_bit = bit - lo;
                int src_byte = src_bit / 8;
                int src_pos = src_bit % 8;
                int dst_byte = bit / 8;
                int dst_pos = bit % 8;
                if (src_byte < ap_uint<M>::BYTES &&
                    ((val.data[src_byte] >> src_pos) & 1))
                    parent.data[dst_byte] |= static_cast<uint8_t>(1 << dst_pos);
                else
                    parent.data[dst_byte] &= static_cast<uint8_t>(~(1 << dst_pos));
            }
            return *this;
        }
    };

    BitRef operator()(int hi, int lo) {
        return BitRef(*this, hi, lo);
    }

    unsigned long long operator()(int hi, int lo) const {
        unsigned long long val = 0;
        for (int bit = lo; bit <= hi && bit < W; bit++) {
            int byte_idx = bit / 8;
            int bit_pos = bit % 8;
            if ((data[byte_idx] >> bit_pos) & 1)
                val |= (1ULL << (bit - lo));
        }
        return val;
    }

    uint8_t get_byte(int idx) const {
        return (idx >= 0 && idx < BYTES) ? data[idx] : 0;
    }

    void set_byte(int idx, uint8_t val) {
        if (idx >= 0 && idx < BYTES)
            data[idx] = val;
    }

    ap_uint<W> operator^(const ap_uint<W>& rhs) const {
        ap_uint<W> result;
        for (int i = 0; i < BYTES; i++)
            result.data[i] = data[i] ^ rhs.data[i];
        return result;
    }

    ap_uint<W>& operator^=(const ap_uint<W>& rhs) {
        for (int i = 0; i < BYTES; i++)
            data[i] ^= rhs.data[i];
        return *this;
    }

    bool operator==(const ap_uint<W>& rhs) const {
        return std::memcmp(data, rhs.data, BYTES) == 0;
    }

    bool operator!=(const ap_uint<W>& rhs) const {
        return !(*this == rhs);
    }

    operator unsigned long long() const {
        unsigned long long val = 0;
        int max_bytes = BYTES < 8 ? BYTES : 8;
        for (int i = max_bytes - 1; i >= 0; i--)
            val = (val << 8) | data[i];
        return val;
    }
};

#endif
