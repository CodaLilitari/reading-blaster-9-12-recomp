/* Shadow lift for indexed pictures. Work on a copy of the display palette.
 * Keep black, bright highlights and fully saturated keys fixed. */
#ifndef SCHOOL_PICTURE_H
#define SCHOOL_PICTURE_H
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct SchoolTable {
    BITMAPINFOHEADER header;
    RGBQUAD colors[256];
} SchoolTable;

static int school_light(void) {
    const char *s = getenv("SCHOOL_COLOR");
    return s && !strcmp(s, "light");
}

static void school_colors(RGBQUAD *out, const RGBQUAD *in, UINT count) {
    static int reported;
    int changed = 0;
    for (UINT i = 0; i < count; ++i) {
        unsigned r = in[i].rgbRed, g = in[i].rgbGreen, b = in[i].rgbBlue;
        unsigned peak = r > g ? r : g;
        if (b > peak) peak = b;
        unsigned gain = 512 + (255 - peak);
        out[i].rgbRed = (BYTE)((r * gain + 256) / 512);
        out[i].rgbGreen = (BYTE)((g * gain + 256) / 512);
        out[i].rgbBlue = (BYTE)((b * gain + 256) / 512);
        out[i].rgbReserved = in[i].rgbReserved;
        changed |= (out[i].rgbRed != r || out[i].rgbGreen != g || out[i].rgbBlue != b);
    }
    if (changed && !reported) {
        reported = 1;
        fprintf(stderr, "[picture] shadow lift on %u palette entries\n", count);
    }
}

static const BITMAPINFO *school_table(SchoolTable *tmp, const BITMAPINFO *bi, UINT usage) {
    if (!bi || usage != DIB_RGB_COLORS || bi->bmiHeader.biSize != sizeof(BITMAPINFOHEADER))
        return bi;
    unsigned depth = bi->bmiHeader.biBitCount;
    if (depth != 4 && depth != 8) return bi;
    UINT count = bi->bmiHeader.biClrUsed ? bi->bmiHeader.biClrUsed : 1u << depth;
    if (count > 1u << depth) return bi;
    tmp->header = bi->bmiHeader;
    school_colors(tmp->colors, bi->bmiColors, count);
    return (const BITMAPINFO *)tmp;
}

static int WINAPI school_stretch(HDC dc, int x, int y, int w, int h,
        int sx, int sy, int sw, int sh, const void *bits, const BITMAPINFO *bi,
        UINT usage, DWORD rop) {
    SchoolTable copy;
    if (school_light()) bi = school_table(&copy, bi, usage);
    return StretchDIBits(dc, x, y, w, h, sx, sy, sw, sh, bits, bi, usage, rop);
}

#ifdef SCHOOL_NE
static HBITMAP school_bitmap(HDC dc, const BITMAPINFOHEADER *header, DWORD flags,
        const void *bits, const BITMAPINFO *bi, UINT usage) {
    SchoolTable copy;
    if (school_light() && bits && (flags & CBM_INIT)) bi = school_table(&copy, bi, usage);
    return CreateDIBitmap(dc, header, flags, bits, bi, usage);
}

static int school_set_bits(HDC dc, HBITMAP bitmap, UINT first, UINT count, const void *bits,
                           const BITMAPINFO *bi, UINT usage) {
    SchoolTable copy;
    if (school_light()) bi = school_table(&copy, bi, usage);
    return SetDIBits(dc, bitmap, first, count, bits, bi, usage);
}
#else
static UINT WINAPI school_color_table(HDC dc, UINT start, UINT n, const RGBQUAD *colors) {
    RGBQUAD entries[256];
    if (colors && n && start < 256 && n <= 256 - start) {
        school_colors(entries, colors, n);
        colors = entries;
    }
    return SetDIBColorTable(dc, start, n, colors);
}

static HBITMAP WINAPI school_section(HDC dc, const BITMAPINFO *bi, UINT usage,
                                     void **bits, HANDLE map, DWORD off) {
    SchoolTable copy;
    return CreateDIBSection(dc, school_table(&copy, bi, usage), usage, bits, map, off);
}

static void school_picture_init(void) {
    if (!school_light()) return;
    native32_redirect("StretchDIBits", school_stretch);
    native32_redirect("SetDIBColorTable", school_color_table);
    native32_redirect("CreateDIBSection", school_section);
}
#endif
#endif
