// Every angle and every pair of operands through both rotation units, against the arithmetic of Table 1
// written down once more in C++.  Usage: sim [every n-th pair, default 1]
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include "Vrotation_pair.h"
#include "verilated.h"
#ifndef W
#error "-DW=<word length>"
#endif
static inline int64_t rnd(int64_t z, int s) { return (z + (int64_t(1) << (s - 1))) >> s; }                 // half up
static inline int64_t rne(int64_t z, int s) {                                                              // half to even
    const int64_t h = int64_t(1) << (s - 1), q = (z + h) >> s;
    return ((z & ((h << 1) - 1)) == h) ? (q & ~int64_t(1)) : q;
}
static inline int64_t wrap(int64_t z) { return int64_t(uint64_t(z) << (64 - W)) >> (64 - W); }
static const int A[4] = {0, 10, 50, 50}, B[4] = {0, 2, 21, 33};
static inline int64_t scale(int64_t x, int k) {
    switch (k) {
        case 1: return rnd(x, 3) - rnd(x, 5) + rnd(x, 8) + rnd(x, 11);
        case 2: return rnd(x, 6) + rnd(x, 8) - rnd(x, 10) - rnd(x, 13);
        default: return rnd(x, 6) + rnd(x, 10) + rnd(x, 13) - rnd(x, 15);
    }
}
int main(int argc, char **argv) {
    const uint64_t step = argc > 1 ? strtoull(argv[1], nullptr, 10) : 1;
    Vrotation_pair t;
    uint64_t n = 0, bad = 0;
    const uint64_t m = (uint64_t(1) << W) - 1, end = uint64_t(1) << (2 * W);
    auto sx = [](uint64_t z) { return wrap(int64_t(z)); };
    for (int k = 1; k <= 3; ++k)
        for (uint64_t i = 0; i < end; i += step) {
            const int64_t u = sx(i & m), v = sx(i >> W);
            t.k = k; t.u = u & m; t.v = v & m;
            t.clk = 0; t.eval(); t.clk = 1; t.eval();                  // one clock: the results of this pair are at the outputs
            const int64_t x = (A[k] * u - B[k] * v) * 8, y = (B[k] * u + A[k] * v) * 8;
            const int64_t eu = wrap(rne(scale(x, k), 3)), ev = wrap(rne(scale(y, k), 3));
            const bool ok = sx(t.fu) == eu && sx(t.fv) == ev && sx(t.du) == eu && sx(t.dv) == ev;
            if (!ok && bad++ < 5) printf("k=%d u=%ld v=%ld: folded %ld %ld, direct %ld %ld, expected %ld %ld\n", k, long(u), long(v), long(sx(t.fu)), long(sx(t.fv)), long(sx(t.du)), long(sx(t.dv)), long(eu), long(ev));
            ++n;
        }
    printf("pairs %llu wrong %llu\n", (unsigned long long)n, (unsigned long long)bad);
    return bad != 0;
}
