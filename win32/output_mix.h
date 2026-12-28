/* Atlas and Miles each stream one final PCM mix. Process each freshly mixed
 * output block before it is queued. Leave the driver's completion callback,
 * WAVEHDR addresses and all volume controls alone. */
#include "school_sound.h"
static SchoolMix mix;
static HWAVEOUT selected_output;

static MMRESULT WINAPI mix_open(LPHWAVEOUT out, UINT device, LPCWAVEFORMATEX fmt,
                                DWORD_PTR cb, DWORD_PTR user, DWORD flags) {
    MMRESULT rc = waveOutOpen(out, device, fmt, cb, user, flags);
    if (!rc && !(flags & WAVE_FORMAT_QUERY) && out && fmt) {
        memset(&mix, 0, sizeof(mix));
        selected_output = *out;
        mix.channels = fmt->nChannels;
        mix.rate = fmt->nSamplesPerSec;
        mix.bits = fmt->wBitsPerSample;
        if (fmt->wFormatTag == WAVE_FORMAT_PCM &&
            fmt->nBlockAlign == mix.channels * (mix.bits / 8))
            mix.mode = school_mode();
    }
    return rc;
}

static void mix_block(HWAVEOUT dev, LPWAVEHDR h, UINT size) {
    if (dev == selected_output && h && size >= sizeof(*h) && mix.mode &&
        (h->dwFlags & WHDR_PREPARED) && !(h->dwFlags & WHDR_INQUEUE))
        school_report(&mix, school_pcm(&mix, h->lpData, h->dwBufferLength));
}

static MMRESULT WINAPI mix_write(HWAVEOUT dev, LPWAVEHDR h, UINT size) {
    mix_block(dev, h, size);
    return waveOutWrite(dev, h, size);
}
