/* Portable SHA-256 for the verified libmquic context layout.
 * Freestanding ARMv8-A, with no crypto, SIMD or external runtime calls.
 */
typedef unsigned char u8;
typedef unsigned int u32;
typedef unsigned long long u64;

struct context {
    u32 state[8];
    u8 buffer[64];
    u32 used;
    u32 low;
    u32 high;
};

static const u32 initial[8] = {
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
};

static const u32 constants[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5,
    0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
    0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
    0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
    0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3,
    0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5,
    0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
};

static u32 rotate(u32 value, unsigned count) {
    return (value >> count) | (value << (32 - count));
}

__attribute__((noinline, section(".text.transform")))
static void transform(struct context *ctx) {
    u32 words[64];
    for (unsigned i = 0; i < 16; ++i) {
        const u8 *p = ctx->buffer + i * 4;
        words[i] = (u32)p[0] << 24 | (u32)p[1] << 16 |
                   (u32)p[2] << 8 | (u32)p[3];
    }
    for (unsigned i = 16; i < 64; ++i) {
        u32 x = words[i - 15], y = words[i - 2];
        u32 s0 = rotate(x, 7) ^ rotate(x, 18) ^ (x >> 3);
        u32 s1 = rotate(y, 17) ^ rotate(y, 19) ^ (y >> 10);
        words[i] = words[i - 16] + s0 + words[i - 7] + s1;
    }
    u32 a = ctx->state[0], b = ctx->state[1];
    u32 c = ctx->state[2], d = ctx->state[3];
    u32 e = ctx->state[4], f = ctx->state[5];
    u32 g = ctx->state[6], h = ctx->state[7];
    for (unsigned i = 0; i < 64; ++i) {
        u32 s1 = rotate(e, 6) ^ rotate(e, 11) ^ rotate(e, 25);
        u32 choose = (e & f) ^ (~e & g);
        u32 t1 = h + s1 + choose + constants[i] + words[i];
        u32 s0 = rotate(a, 2) ^ rotate(a, 13) ^ rotate(a, 22);
        u32 majority = (a & b) ^ (a & c) ^ (b & c);
        h = g; g = f; f = e; e = d + t1;
        d = c; c = b; b = a; a = t1 + s0 + majority;
    }
    ctx->state[0] += a; ctx->state[1] += b;
    ctx->state[2] += c; ctx->state[3] += d;
    ctx->state[4] += e; ctx->state[5] += f;
    ctx->state[6] += g; ctx->state[7] += h;
}

__attribute__((section(".text.update")))
int portable_update(struct context *ctx, const u8 *data, u32 length) {
    if (!ctx || (!data && length)) return -173;
    while (length) {
        u32 count = 64 - ctx->used;
        if (count > length) count = length;
        for (u32 i = 0; i < count; ++i)
            ctx->buffer[ctx->used + i] = data[i];
        ctx->used += count;
        data += count;
        length -= count;
        if (ctx->used == 64) {
            transform(ctx);
            ctx->used = 0;
            ctx->low += 64;
            if (ctx->low < 64) ++ctx->high;
        }
    }
    return 0;
}

__attribute__((section(".text.final")))
int portable_final(struct context *ctx, u8 *output) {
    if (!ctx || !output) return -173;
    u64 length = (((u64)ctx->high << 32) | ctx->low) + ctx->used;
    length <<= 3;
    ctx->buffer[ctx->used++] = 0x80;
    if (ctx->used > 56) {
        while (ctx->used < 64) ctx->buffer[ctx->used++] = 0;
        transform(ctx);
        ctx->used = 0;
    }
    while (ctx->used < 56) ctx->buffer[ctx->used++] = 0;
    for (unsigned i = 0; i < 8; ++i)
        ctx->buffer[63 - i] = (u8)(length >> (i * 8));
    transform(ctx);
    for (unsigned i = 0; i < 32; ++i)
        output[i] = (u8)(ctx->state[i / 4] >> (24 - (i % 4) * 8));
    for (unsigned i = 0; i < 8; ++i) ctx->state[i] = initial[i];
    ctx->used = ctx->low = ctx->high = 0;
    return 0;
}
