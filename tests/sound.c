/* Build with any C11 compiler and -Iwin32 (or -Isrc/win16).
 * No game, device or WAV files are needed. */
#define SCHOOL_WAVES
#include "school_sound.h"

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "failed at %d: %s\n", __LINE__, #x); return 1; } } while (0)

int main(void) {
    int16_t original[] = {0, 0, 4096, 0, 0, 0, -32768, 0, 32767, 0, 0, 0};
    int16_t whole[12], split[12];
    SchoolMix left = {1, {0, 0}, 2, 22050, 16}, right = left;
    memcpy(whole, original, sizeof whole);
    memcpy(split, original, sizeof split);
    CHECK(school_pcm(&left, whole, sizeof whole));
    CHECK(school_pcm(&right, split, 3 * 4));
    CHECK(school_pcm(&right, split + 6, 3 * 4));
    CHECK(!memcmp(split, whole, sizeof whole));
    CHECK(whole[2] > 4096 && whole[6] > -32768 && whole[8] < 32767);
    for (int i = 1; i < 12; i += 2) CHECK(!whole[i]);

    SchoolMix night = {2, {0, 0}, 1, 44100, 16};
    int16_t peaks[] = {-32768, -1000, 0, 1000, 32767};
    CHECK(school_pcm(&night, peaks, sizeof peaks));
    CHECK(peaks[0] > -12000 && peaks[4] < 12000 && peaks[2] == 0);
    CHECK(peaks[3] > 1000 && peaks[1] == -peaks[3]);

    uint8_t wave[50] = {
        'R','I','F','F',42,0,0,0,'W','A','V','E','f','m','t',' ',16,0,0,0,
        1,0,1,0,17,43,0,0,17,43,0,0,1,0,8,0,'d','a','t','a',6,0,0,0,
        128, 16, 255, 82, 0, 128
    };
    uint8_t copy[sizeof wave];
    memcpy(copy, wave, sizeof wave);
    CHECK(!school_wave(copy, sizeof wave, 0));
    CHECK(!memcmp(wave, copy, sizeof wave));
    CHECK(school_wave(copy, sizeof wave, 1));
    CHECK(!memcmp(wave, copy, 44));
    memcpy(copy, wave, sizeof wave);
    CHECK(school_wave(copy, sizeof wave, 2));
    CHECK(!memcmp(wave, copy, 44) && copy[44] == 128 && copy[46] < 200);
    for (int n = 0; n < 50; ++n) CHECK(!school_wave(wave, n, 1));
    wave[40] = 7;
    CHECK(!school_wave(wave, sizeof wave, 1));
    wave[40] = 6;
    wave[20] = 17;
    CHECK(!school_wave(wave, sizeof wave, 1));
    SchoolMix bad = {1, {0, 0}, 1, 22050, 24};
    CHECK(!school_pcm(&bad, wave, 6));
    CHECK(!school_pcm(&night, wave, 5));
    puts("Original, speech and night PCM checks passed");
    return 0;
}
