/* This engine was built for a mixer shared by the whole machine. Keep
   mixer settings local. Atlas and Miles handle sample gain separately. */
static DWORD session_volume = 0xffffffffu;
static MMRESULT WINAPI read_volume(HWAVEOUT out, LPDWORD value) {
    (void)out;
    if (!value) return MMSYSERR_INVALPARAM;
    *value = session_volume;
    return MMSYSERR_NOERROR;
}

static MMRESULT WINAPI local_volume(HWAVEOUT out, DWORD value) {
    (void)out;
    session_volume = value;
    return MMSYSERR_NOERROR;
}

static MMRESULT WINAPI skip_aux(UINT device, DWORD volume) {
    (void)device; (void)volume;
    return MMSYSERR_NOTSUPPORTED;
}

static MMRESULT WINAPI skip_mixer(HMIXEROBJ dev, LPMIXERCONTROLDETAILS state, DWORD flags) {
    (void)dev; (void)state; (void)flags;
    return MMSYSERR_NOTSUPPORTED;
}

/* PCRecomp's native32 handles Miles' thread synchronization. */
static void audio_init(void) {
    native32_redirect("waveOutGetVolume",read_volume);
    native32_redirect("waveOutSetVolume",local_volume);
    native32_redirect("auxSetVolume",skip_aux);
    native32_redirect("mixerSetControlDetails",skip_mixer);
}
