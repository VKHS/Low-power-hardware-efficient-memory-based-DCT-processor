// Random blocks, gaps, pauses and resets through both architectures; every coefficient is compared with the
// transform written down once more in C++ (Table 1 mode) or with the other architecture (CORDIC-II mode).
// Usage: sim <clocks> <seed>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include "Vcore_pair.h"
#include "verilated.h"
static uint64_t s;
static inline uint64_t rnd64() { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }
static inline int64_t rnd(int64_t z, int k) { return (z + (int64_t(1) << (k - 1))) >> k; }
static inline int64_t rne(int64_t z, int k) { const int64_t h = int64_t(1) << (k - 1), q = (z + h) >> k; return ((z & (2 * h - 1)) == h) ? (q & ~int64_t(1)) : q; }
static inline int64_t wrap(int64_t z) { return int64_t(uint64_t(z) << (64 - W)) >> (64 - W); }
static inline int64_t half(int64_t z) { return SS ? wrap((z >> 1) | (z & 1)) : wrap(z); }                  // safe scaling, half to odd
static void turn(int64_t u, int64_t v, int k, int64_t &a, int64_t &b) {
    static const int A[4] = {0, 10, 50, 50}, B[4] = {0, 2, 21, 33};
    auto scale = [k](int64_t x) {
        return k == 1 ? rnd(x, 3) - rnd(x, 5) + rnd(x, 8) + rnd(x, 11) : k == 2 ? rnd(x, 6) + rnd(x, 8) - rnd(x, 10) - rnd(x, 13) : rnd(x, 6) + rnd(x, 10) + rnd(x, 13) - rnd(x, 15); };
    a = wrap(rne(scale((A[k] * u - B[k] * v) * 8), 3)); b = wrap(rne(scale((B[k] * u + A[k] * v) * 8), 3));
}
static void dct(const int *in, int64_t *Y) {
    int64_t x[8], L[4], H[4], a, b;
    for (int i = 0; i < 8; ++i) x[i] = int64_t(in[i]) << (W - 8 - (SS ? 0 : 3));
    for (int i = 0; i < 4; ++i) { L[i] = half(x[2 * i] + x[2 * i + 1]); H[i] = half(x[2 * i] - x[2 * i + 1]); }
    const int64_t LL0 = half(L[0] + L[1]), LH0 = half(L[0] - L[1]), LL1 = half(L[2] + L[3]), LH1 = half(L[2] - L[3]);
    const int64_t HH0 = half(H[0] + H[1]), HL0 = half(H[0] - H[1]), HH1 = half(H[2] + H[3]), HL1 = half(H[2] - H[3]);
    Y[0] = half(LL0 + LL1); Y[4] = half(HL0 + HL1);
    int64_t A3, A1, B3, B1;
    turn(half(LH0 + LH1), half(LL0 - LL1), 2, A3, A1); turn(half(HH0 + HH1), half(HL0 - HL1), 2, B3, B1);
    turn(B3, A1, 1, a, b); Y[7] = a; Y[1] = b;
    turn(half(HH0 - HH1), half(LH0 - LH1), 2, a, b); Y[6] = a; Y[2] = b;
    turn(B1, A3, 3, a, b); Y[5] = a; Y[3] = b;
}
int main(int argc, char **argv) {
    const uint64_t clocks = argc > 1 ? strtoull(argv[1], nullptr, 10) : 1000000;
    s = argc > 2 ? strtoull(argv[2], nullptr, 10) * 0x9E3779B97F4A7C15ull | 1 : 88172645463325252ull;
    Vcore_pair t;
    std::deque<int64_t> want;
    uint64_t words = 0, bad = 0, blocks = 0, pauses = 0, resets = 0;
    int phase = 0, valid = 0, x[8] = {0}, kind = 0;
    auto tick = [&]() { t.clk = 0; t.eval(); t.clk = 1; t.eval(); };
    auto reset = [&]() { t.rst = 1; t.ce = 1; t.in_valid = 0; t.in_data = 0; tick(); tick(); t.rst = 0; phase = 0; want.clear(); };
    reset();
    for (uint64_t c = 0; c < clocks; ++c) {
        if ((rnd64() & 0xFFFFF) == 0) { reset(); ++resets; continue; }
        if ((rnd64() & 15) == 0) { t.ce = 0; t.in_data = rnd64(); tick(); ++pauses; if (!t.same) ++bad; continue; }   // nothing may change
        if (phase == 0) { valid = (rnd64() & 7) != 0; kind = rnd64() & 7; }
        const uint64_t r = rnd64();
        x[phase] = kind == 0 ? ((r & 1) ? 127 : -128) : kind == 1 ? int(r & 3) - 2 : int(r & 255) - 128;
        t.ce = 1; t.in_valid = valid; t.in_data = x[phase];
        tick();
        if (++phase == 8) {
            phase = 0;
            if (valid) { int64_t Y[8]; dct(x, Y); for (int i = 0; i < 8; ++i) want.push_back(Y[i]); ++blocks; }
        }
        if (!t.same) ++bad;
        if (t.out_valid) {
            ++words;
            const int64_t y = wrap(int64_t(t.out_data));
            if (want.empty()) { ++bad; continue; }
            const int64_t e = want.front(); want.pop_front();
            if (MR_MODE == 0 && y != e && bad++ < 5) printf("clock %llu: Y%d = %ld, expected %ld\n", (unsigned long long)c, int(t.out_index), long(y), long(e));
        }
    }
    printf("words %llu blocks %llu pauses %llu resets %llu wrong %llu\n", (unsigned long long)words, (unsigned long long)blocks, (unsigned long long)pauses, (unsigned long long)resets, (unsigned long long)bad);
    return bad != 0;
}
