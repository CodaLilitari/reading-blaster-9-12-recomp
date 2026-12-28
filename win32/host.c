/* Windows host for the RB912 Reading Blaster 9-12 profile. */
#define WIN32_LEAN_AND_MEAN
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "native32.h"
#include "recomp_trace.h"
#include "modules.h"
#include "heap.h"
#include "display.h"
#include "diagnostics.h"
#include "school_picture.h"
#include "audio.h"

#define COUNT(x) ((int)(sizeof(x) / sizeof(*(x))))
static char game_dir[MAX_PATH], cmd[2*MAX_PATH];
static char *guest_line = cmd;
static int testing;
int atlas_profile(void);

recomp_func_t recomp_lookup_manual(uint32_t va) { (void)va; return NULL; }

static int startup_error(int code, const char *message) {
    fprintf(stderr, "[rave] startup %d: %s\n", code, message);
    if (!testing)
        MessageBoxA(NULL, message, "Reading Blaster Ages 9-12", MB_OK|MB_ICONERROR);
    return code;
}
static char **__cdecl guest_acmdln(void) { return &guest_line; }
static const char *ini_name(LPCSTR file, char out[MAX_PATH]) {
    const char *leaf = file ? file : "";
    for (const char *p=leaf; *p; ++p)
        if (*p=='\\' || *p=='/' || *p==':') leaf=p+1;
    const char *dot = strrchr(leaf,'.');
    if (!dot || (_stricmp(dot,".dat") && _stricmp(dot,".ini")) || strlen(leaf)>32)
        leaf="settings.ini";
    snprintf(out,MAX_PATH,".\\%s",leaf);
    return out;
}
static DWORD WINAPI game_read_ini(LPCSTR app, LPCSTR key, LPCSTR fallback, LPSTR out,
                                  DWORD cap, LPCSTR file) {
    char path[MAX_PATH];
    return GetPrivateProfileStringA(app,key,fallback,out,cap,ini_name(file,path));
}
static BOOL WINAPI game_write_ini(LPCSTR app, LPCSTR key, LPCSTR value, LPCSTR file) {
    char path[MAX_PATH];
    return WritePrivateProfileStringA(app,key,value,ini_name(file,path));
}

static UINT WINAPI guest_exec(LPCSTR app, UINT show) {
    (void)show;
    fprintf(stderr, "[rave] external program request declined: %.96s\n", app ? app : "");
    return ERROR_FILE_NOT_FOUND;
}

static BOOL WINAPI guest_help(HWND w, LPCSTR file, UINT command, ULONG_PTR data) {
    (void)file; (void)data;
    if (command==HELP_QUIT) return TRUE;
    if (!testing)
        MessageBoxA(w, "The original Windows Help viewer is unavailable in this build. "
                       "See MANUAL.PDF on the RB912 disc.",
                    "Reading Blaster Ages 9-12", MB_OK|MB_ICONINFORMATION);
    return FALSE;
}

static void trace_game(uint32_t va) {
    static unsigned char seen[COUNT(modules)];
    for (unsigned i=0; i<COUNT(modules); ++i) {
        if (!seen[i] && va - modules[i].base < 0x100000) {
            seen[i] = 1;
            fprintf(stderr, "[entered] %s %08X\n", modules[i].name, va);
        }
    }

    static int saw_main;
    if (va == 0x100720a0 && !saw_main) {
        saw_main=1;
        fprintf(stderr,"[event] RBM PM_Main %08X\n",va);
    }
}

static LONG WINAPI failed(EXCEPTION_POINTERS *ep) {
    fprintf(stderr, "[fault] %08lX at %p guest %08X\n",
            ep->ExceptionRecord->ExceptionCode, ep->ExceptionRecord->ExceptionAddress, g_cur_func);
    if (ep->ExceptionRecord->ExceptionCode == EXCEPTION_ACCESS_VIOLATION)
        fprintf(stderr, "[fault] access %zu at %08zX\n",
            ep->ExceptionRecord->ExceptionInformation[0], ep->ExceptionRecord->ExceptionInformation[1]);
    native32_dump_icalls(14);
    recomp_dump_trace("unhandled");
    return EXCEPTION_EXECUTE_HANDLER;
}

static DWORD WINAPI run_game(void *unused) {
    (void)unused;
    SetUnhandledExceptionFilter(failed);
    native32_init();
    school_picture_init();
    audio_init();
    if (testing) {
        native32_redirect("waveOutOpen",test_open);
        native32_redirect("waveOutWrite",test_wave);
    } else if (school_mode()) {
        native32_redirect("waveOutOpen", mix_open);
        native32_redirect("waveOutWrite", mix_write);
    }
    display_init();
    if (!native32_modules_map("mapped", game_dir, modules, COUNT(modules))) return 2;
    if (testing) {
        for (int i=0; i<COUNT(modules); ++i)
            if (!check_guest_pages(modules[i].base,modules[i].name)) return 6;
    }
    native32_set_command_line(cmd);
    native32_redirect("GetPrivateProfileStringA",(void*)game_read_ini);
    native32_redirect("WritePrivateProfileStringA",(void*)game_write_ini);
    native32_redirect("__p__acmdln", (void*)guest_acmdln);
    native32_redirect("WinExec", (void*)guest_exec);
    native32_redirect("WinHelpA", (void*)guest_help);
    if (!getenv("RAVE_TRUECOLOR")) native32_palette_device();
    if (!atlas_profile()) return 3;
    if (getenv("RAVE_TRACE")) native32_trace_native = 1;
    if (testing) recomp_trace_extra = trace_game;
    if (native32_modules_bind(adapters, COUNT(adapters))) return 4;
    fprintf(stderr, "[rave] dispatch entries %u\n", recomp_dispatch_count);
    if (!native32_attach_imports(modules[0].base)) return 5;
    fprintf(stderr, "[rave] launching %s\n", cmd);
    native32_call_guest(EXE_ENTRY, 0, NULL);
    fprintf(stderr, "[rave] exit %u\n", g_eax);
    return g_eax;
}

int main(int argc, char **argv) {
    HANDLE thread;
    DWORD code;
    char *slash;
    testing = getenv("RAVE_TEST") != NULL;
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX);
    if (getenv("RAVE_NATIVE_PIXELS")) SetProcessDPIAware();
    DWORD len = GetModuleFileNameA(NULL, game_dir, MAX_PATH);
    if (!len || len >= MAX_PATH || !(slash = strrchr(game_dir, '\\')))
        return startup_error(10,"Please keep the game under a short local path.");
    *slash = 0;
    if (!SetCurrentDirectoryA(game_dir))
        return startup_error(11,"Cannot open the game directory.");
    if (!testing && !freopen("RaveReading.log","w",stderr))
        return startup_error(12,"Please keep the whole game in a writable folder.");
    setvbuf(stderr, NULL, _IONBF, 0);
    const char *required[] = {"RBM.RES","RBM.BAP","PARENT.BAP","PARENT.RES"};
    for (int i=0; i<COUNT(required); ++i)
        if (GetFileAttributesA(required[i])==INVALID_FILE_ATTRIBUTES)
            return startup_error(14,"Game data missing. Keep the executable and the other play files together.");
    if (GetFileAttributesA("profile.txt") == INVALID_FILE_ATTRIBUTES) {
        FILE *f = fopen("profile.txt", "wx");
        if (!f) return startup_error(12,"Cannot create the local game profile.");
        fputs("[HKEY_LOCAL_MACHINE\\Software]\n[HKEY_CURRENT_USER\\Software]\n", f);
        fclose(f);
    }
    const int parents = argc == 2 && !_stricmp(argv[1],"--parents");
    if (argc != 1 && !parents)
        return startup_error(15,"Use RaveReading.exe for the game or RaveReading.exe --parents for Parent Tips.");
    strcpy_s(cmd,sizeof(cmd),parents ? "RBM.EXE PARENT.BAP" : "RBM.EXE RBM.BAP");
    thread = CreateThread(NULL, 16*1024*1024, run_game, NULL, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL);
    if (!thread) return startup_error(13,"Could not start the game thread.");

    WaitForSingleObject(thread, INFINITE);
    GetExitCodeThread(thread, &code);
    CloseHandle(thread);
    if (code) return startup_error(code, "The game stopped unexpectedly. See RaveReading.log in the game folder.");
    return (int)code;
}
