/* Start only this project's test binary on a new, non-interactive Windows desktop.
   Never switch the user's input desktop. Enumerate only the child process. */
#define WIN32_LEAN_AND_MEAN
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static DWORD child;
static char seen[32][350];
static int count;
static unsigned frame;
static int capture;
static int click, typed;
static void post_click(HWND w, int x, int y) {
    LPARAM lp=MAKELPARAM(x,y);
    fprintf(stderr,"[input] scene click %d,%d\n",x,y);
    PostMessageA(w,WM_MOUSEMOVE,0,lp);
    PostMessageA(w,WM_LBUTTONDOWN,MK_LBUTTON,lp);
    PostMessageA(w,WM_LBUTTONUP,0,lp);
}
static void snapshot(HWND w) {
    RECT r;
    BITMAPINFO bmi = {0};
    BITMAPFILEHEADER file = {0};
    void *pixels = NULL;
    char path[MAX_PATH];
    const char *dir = getenv("RAVE_CAPTURE_DIR");
    const char *skip = getenv("RAVE_CAPTURE_EVERY");
    if (skip && atoi(skip)>1 && frame>20 && frame%atoi(skip)) return;
    if (!dir || !GetClientRect(w,&r) || !r.right || !r.bottom ||
        r.right>1600 || r.bottom>1200) return;
    HDC dc = GetDC(w);
    if (!dc) return;
    HDC mem = CreateCompatibleDC(dc);
    bmi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bmi.bmiHeader.biWidth = r.right;
    bmi.bmiHeader.biHeight = -r.bottom;
    bmi.bmiHeader.biPlanes = 1;
    bmi.bmiHeader.biBitCount = 32;
    HBITMAP dib = CreateDIBSection(dc, &bmi, DIB_RGB_COLORS, &pixels, NULL, 0);
    if (dib) {
        HGDIOBJ prev = SelectObject(mem,dib);
        if (BitBlt(mem,0,0,r.right,r.bottom,dc,0,0,SRCCOPY)) {
            GdiFlush();
            int n=snprintf(path,sizeof(path),"%s\\%03u-%p.bmp",dir,frame,w);
            FILE *f = n>0 && n<(int)sizeof(path) ? fopen(path, "wbx") : NULL;
            if (f) {
                DWORD bytes = r.right*r.bottom*4;
                file.bfType = 0x4d42;
                file.bfOffBits = sizeof(file) + sizeof(BITMAPINFOHEADER);
                file.bfSize = file.bfOffBits + bytes;
                fwrite(&file,sizeof(file),1,f);
                fwrite(&bmi.bmiHeader,sizeof(BITMAPINFOHEADER),1,f);
                fwrite(pixels,bytes,1,f);
                fclose(f);
            }
        }
        SelectObject(mem,prev);
        DeleteObject(dib);
    }
    DeleteDC(mem);
    ReleaseDC(w,dc);
}
static BOOL CALLBACK inspect(HWND w, LPARAM arg) {
    DWORD pid=0;
    char cls[100] = "", text[160] = "", label[350];
    RECT r;
    GetWindowThreadProcessId(w, &pid);
    if (pid != child || !IsWindowVisible(w)) return TRUE;
    GetClassNameA(w, cls, sizeof(cls));
    if (strncmp(cls,"Da",2) && strcmp(cls,"#32770")) return TRUE;
    if (!arg && capture && !strcmp(cls,"DaSceneWindow")) snapshot(w);
    if (!arg && click && !strcmp(cls,"DaSceneWindow")) {
        RECT rc;
        GetClientRect(w,&rc);
        if (frame==3) post_click(w,rc.right/2,rc.bottom/2);
        if (frame>=5 && !typed && getenv("RAVE_SIGNIN")) {
            HWND edit=FindWindowExA(w,NULL,"AtEDIT",NULL);
            if (edit && IsWindowVisible(edit)) {
                GUITHREADINFO focus={sizeof(focus)};
                BOOL active=GetGUIThreadInfo(GetWindowThreadProcessId(w,NULL),&focus);
                fprintf(stderr,"[input] typing test player, focus=%d\n",active && focus.hwndFocus==edit);
                for (const char *s="Tester";*s;s++) PostMessageA(edit,WM_CHAR,*s,1);
                typed=1;
            }
        }
        const char *cmd=getenv("RAVE_SCRIPT");
        if (cmd) {
            unsigned t, x, y;
            while (sscanf(cmd,"%u,%u,%u",&t,&x,&y)==3) {
                if (frame==t) {
                    if (x==901) {
                        fprintf(stderr,"[input] key %u\n",y);
                        PostMessageA(w,WM_KEYDOWN,y,1);
                        PostMessageA(w,WM_KEYUP,y,0xc0000001);
                    } else post_click(w,x,y);
                }
                if (!(cmd=strchr(cmd,';'))) break;
                ++cmd;
            }
        }
        click=0;
    }
    GetWindowTextA(w, text, sizeof(text));
    if (!GetWindowRect(w, &r)) return TRUE;
    snprintf(label, sizeof(label), "%p %s %ldx%ld %s", w, cls, r.right-r.left, r.bottom-r.top, text);
    if (arg) {
        PostMessageA(w,WM_CLOSE,0,0);
        return TRUE;
    }
    for (int k=0;k<count;k++) if (!strcmp(label,seen[k])) return TRUE;
    if (count < 32) {
        strcpy_s(seen[count++],sizeof(label),label);
        fprintf(stderr,"[window] %s\n",label);
    }
    return TRUE;
}

int main(int argc, char **argv) {
    HDESK desk;
    STARTUPINFOA si = {sizeof(si)};
    PROCESS_INFORMATION pi = {0};
    char name[100];
    DWORD rc=0;
    DWORD limit=argc>1 ? (DWORD)atoi(argv[1]) : 5500;
    if (limit<100 || limit>900000) return 30;
    setvbuf(stderr,NULL,_IONBF,0);
    if (GetFileAttributesA(".disposable-test") == INVALID_FILE_ATTRIBUTES) {
        fprintf(stderr,"[test] use tools/smoke.py to make a disposable game folder\n");
        return 33;
    }
    snprintf(name,sizeof(name),"RaveTest-%08lX-%016llX",GetCurrentProcessId(),GetTickCount64());
    desk=CreateDesktopA(name,NULL,NULL,0,GENERIC_ALL,NULL);
    if (!desk || !SetThreadDesktop(desk)) {
        fprintf(stderr,"[test] private desktop failed (%lu)\n",GetLastError());
        return 31;
    }
    if (getenv("RAVE_NATIVE_PIXELS")) SetProcessDPIAware();
    si.lpDesktop=name;
    si.dwFlags=STARTF_USESTDHANDLES;
    si.hStdInput=GetStdHandle(STD_INPUT_HANDLE);
    si.hStdOutput=GetStdHandle(STD_OUTPUT_HANDLE);
    si.hStdError=GetStdHandle(STD_ERROR_HANDLE);
    SetHandleInformation(si.hStdError,HANDLE_FLAG_INHERIT,HANDLE_FLAG_INHERIT);
    SetHandleInformation(si.hStdOutput,HANDLE_FLAG_INHERIT,HANDLE_FLAG_INHERIT);
    SetEnvironmentVariableA("RAVE_TEST","1");
    SetEnvironmentVariableA("PCRECOMP_MUTE",NULL);

    char parents[] = "RaveReading.exe --parents";
    if (!CreateProcessA(".\\RaveReading.exe",getenv("RAVE_PARENTS") ? parents : NULL,
                        NULL,NULL,TRUE,CREATE_NO_WINDOW,
                        NULL,NULL,&si,&pi)) {
        fprintf(stderr,"[test] could not start game (%lu)\n",GetLastError()); return 32;
    }
    child=pi.dwProcessId;
    ULONGLONG start=GetTickCount64(), next=start+350;
    while (WaitForSingleObject(pi.hProcess,100)==WAIT_TIMEOUT) {
        capture = GetTickCount64() >= next;
        if (capture) {
            ++frame; next+=1000;
            if (getenv("RAVE_CLICK")) click=1;
        }
        EnumDesktopWindows(desk,inspect,0);
        if (GetTickCount64()-start>limit) {
            fprintf(stderr,"[test] timed interval complete\n");
            EnumDesktopWindows(desk,inspect,1);
            if (WaitForSingleObject(pi.hProcess,950)==WAIT_TIMEOUT) {
                fprintf(stderr,"[test] closing timed test process\n");
                TerminateProcess(pi.hProcess,124);
                WaitForSingleObject(pi.hProcess,2000);
            }
            break;
        }
    }
    GetExitCodeProcess(pi.hProcess,&rc);
    fprintf(stderr,"[test] exit %08lX at %llu ms\n",rc,GetTickCount64()-start);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return (int)rc;
}
