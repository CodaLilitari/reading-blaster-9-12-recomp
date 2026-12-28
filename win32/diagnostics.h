/* Only active in the private desktop tests. Do not touch the Windows mixer
   or the app's persistent session volume. Preserve real waveOut timing. */
#include <mmsystem.h>
#include "output_mix.h"
static UINT sample_bits = 8;
static unsigned wrote_audio;

static MMRESULT WINAPI test_open(LPHWAVEOUT out, UINT device, LPCWAVEFORMATEX fmt,
                                 DWORD_PTR cb, DWORD_PTR user, DWORD flags) {
    MMRESULT rc = mix_open(out,device,fmt,cb,user,flags);
    if (!rc && !(flags & WAVE_FORMAT_QUERY)) {
        sample_bits = fmt->wBitsPerSample;
        fprintf(stderr,"[pcm] %u channels %lu Hz %u bits\n",
                fmt->nChannels,fmt->nSamplesPerSec,sample_bits);
    }
    return rc;
}

static MMRESULT WINAPI test_wave(HWAVEOUT dev, LPWAVEHDR h, UINT size) {
    mix_block(dev, h, size);
    DWORD bytes = h->dwBufferLength;
    int varies = 0;
    if (!wrote_audio) {
        for (DWORD i=1; i<bytes; ++i) {
            if (h->lpData[i] != h->lpData[0]) { varies=1; break; }
        }
    }
    memset(h->lpData,sample_bits==8 ? 0x80 : 0,bytes);
    MMRESULT rc = waveOutWrite(dev,h,size);
    if (rc) fprintf(stderr,"[wave] write failed %u\n",rc);
    else if (varies) {
        wrote_audio = 1;
        fprintf(stderr,"[wave] accepted %lu bytes, varied before silencing\n",bytes);
    }
    return rc;
}

/* Check the sections that held x86 instructions in the disc images.
   Execution should enter the compiled C via the dispatch table instead. */
static int check_guest_pages(uint32_t base, const char *name) {
    unsigned char *image = (unsigned char *)(uintptr_t)base;
    IMAGE_NT_HEADERS32 *nt = (IMAGE_NT_HEADERS32 *)(image + ((IMAGE_DOS_HEADER *)image)->e_lfanew);
    IMAGE_SECTION_HEADER *section = IMAGE_FIRST_SECTION(nt);
    unsigned checked=0;
    for (int i=0; i<nt->FileHeader.NumberOfSections; ++i, ++section) {
        if (!(section->Characteristics & IMAGE_SCN_MEM_EXECUTE)) continue;
        unsigned char *pos = image + section->VirtualAddress;
        unsigned char *end = pos + section->Misc.VirtualSize;
        while (pos < end) {
            MEMORY_BASIC_INFORMATION page;
            if (!VirtualQuery(pos,&page,sizeof(page)) || page.State!=MEM_COMMIT ||
                (page.Protect & (PAGE_EXECUTE|PAGE_EXECUTE_READ|PAGE_EXECUTE_READWRITE|
                                 PAGE_EXECUTE_WRITECOPY))) return 0;
            pos = (unsigned char *)page.BaseAddress + page.RegionSize;
        }
        ++checked;
    }
    fprintf(stderr,"[data] %s %u code sections mapped without execute permission\n",name,checked);
    return checked>0;
}
