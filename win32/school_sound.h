/* Optional processing of the game's own PCM, just before playback.
 * The original path never touches this code. Keep frame count, loop timing
 * and format intact. All arithmetic is bounded to signed 32-bit integers. */
#ifndef SCHOOL_SOUND_H
#define SCHOOL_SOUND_H
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct SchoolMix {
    int mode, low[2];
    unsigned channels, rate, bits;
} SchoolMix;

static int school_mode(void) {
    const char *mode = getenv("SCHOOL_SOUND");
    if (mode && !strcmp(mode, "speech")) return 1;
    if (mode && !strcmp(mode, "night")) return 2;
    return 0;
}

static int school_pcm(SchoolMix *s, void *buffer, size_t bytes) {
    unsigned step = s->bits / 8;
    if (!buffer || !bytes || (s->mode != 1 && s->mode != 2) ||
        (s->bits != 8 && s->bits != 16) || !s->channels || s->channels > 2 ||
        s->rate < 8000 || s->rate > 96000 || bytes % (s->channels * step))
        return 0;
    uint8_t *b = (uint8_t *)buffer;
    int alpha = (int)(6400u * 4096u / (6400u + s->rate));
    unsigned c = 0;
    int changed = 0;
    for (size_t i = 0; i < bytes; i += step) {
        int x;
        if (step == 1) x = ((int)b[i] - 128) * 256;
        else {
            int16_t sample;
            memcpy(&sample, b + i, 2);
            x = sample;
        }
        int y;
        if (s->mode == 1) {
            /* Mild presence shelf above the low-pass band, then a soft knee. */
            s->low[c] += (x - s->low[c]) * alpha / 4096;
            y = x + (x - s->low[c]) * 3 / 8;
            int peak = abs(y);
            if (peak > 24576) {
                int over = peak - 24576;
                peak = 24576 + over * 8191 / (over + 8191);
                y = y < 0 ? -peak : peak;
            }
        } else {
            /* Reduce loud effects more than soft dialogue. */
            y = x * 16000 / (11500 + abs(x));
        }
        if (step == 1) {
            int v = (y + 32768 + 128) / 256;
            if (v > 255) v = 255;
            changed |= b[i] != v;
            b[i] = (uint8_t)v;
        } else {
            int16_t sample = (int16_t)y;
            changed |= x != y;
            memcpy(b + i, &sample, 2);
        }
        if (++c == s->channels) c = 0;
    }
    return changed;
}

static void school_report(const SchoolMix *s, int changed) {
    static int reported;
    if (changed && !reported) {
        reported = 1;
        fprintf(stderr, "[mix] %s applied to %u Hz %u-bit PCM (%u channels)\n",
                s->mode == 1 ? "speech" : "night", s->rate, s->bits, s->channels);
    }
}

#ifdef SCHOOL_WAVES
static uint32_t school_u32(const uint8_t *p) {
    uint32_t v;
    memcpy(&v, p, sizeof v);
    return v;
}

/* WINMM memory sounds. Run on a private copy and leave all non-PCM formats alone. */
static int school_wave(void *memory, size_t size, int mode) {
    uint8_t *p = (uint8_t *)memory;
    if (!mode || !p || size < 44 || memcmp(p, "RIFF", 4) ||
        memcmp(p + 8, "WAVE", 4) || school_u32(p + 4) != size - 8)
        return 0;
    SchoolMix s = {0};
    s.mode = mode;
    for (size_t at = 12; at + 8 <= size;) {
        uint8_t *chunk = p + at, *data = chunk + 8;
        size_t n = school_u32(chunk + 4);
        if (n > size - at - 8) return 0;
        if (!memcmp(chunk, "fmt ", 4)) {
            if (n < 16 || data[0] != 1 || data[1] || data[3] || data[13] || data[15])
                return 0;
            s.channels = data[2];
            s.rate = school_u32(data + 4);
            s.bits = data[14];
            if (data[12] != s.channels * (s.bits / 8)) return 0;
        } else if (!memcmp(chunk, "data", 4)) {
            int changed = school_pcm(&s, data, n);
            school_report(&s, changed);
            return changed;
        }
        at += 8 + n + (n & 1);
    }
    return 0;
}
#endif
#endif
