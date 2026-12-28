/* Add Atlas' RegEnumKeyA to the pinned file-based registry.
   Include the runtime once here for access to the existing private key table. */
#include "native32.c"

static LONG WINAPI atlas_keys(HKEY key, DWORD index, LPSTR out, DWORD cap) {
    if (!reg_mine(key)) return ERROR_NO_MORE_ITEMS;
    LONG rc = ERROR_NO_MORE_ITEMS;
    EnterCriticalSection(&g_reg_lock);
    const char *prefix = g_reg_keys[(uint32_t)key - REG_HANDLE0];
    size_t n = strlen(prefix);
    for (int i = 0; i < g_reg_nkeys; ++i) {
        const char *s = g_reg_keys[i];
        if (strncmp(s, prefix, n) || s[n] != '\\' || strchr(s+n+1, '\\')) continue;
        if (index--) continue;
        if (cap <= strlen(s+n+1)) rc = ERROR_MORE_DATA;
        else { strcpy_s(out, cap, s+n+1); rc = ERROR_SUCCESS; }
        break;
    }
    LeaveCriticalSection(&g_reg_lock);
    return rc;
}

static LONG WINAPI atlas_open(HKEY h, LPCSTR sub, PHKEY out) {
    LONG rc = reg_open(h,sub,out,0,NULL);
    return rc == -1 ? ERROR_FILE_NOT_FOUND : rc;
}

static void value(int key, const char *name, const char *s) {
    reg_put(reg_value(key,name,1),REG_SZ,(const BYTE *)s,(DWORD)strlen(s)+1);
}

#define TITLE_KEY "hkey_local_machine\\software\\davidson\\rbm"
int atlas_profile(void) {
    native32_redirect("RegOpenKeyA", (void*)atlas_open);
    native32_redirect("RegEnumKeyA", (void*)atlas_keys);
    if (!native32_registry("profile.txt")) return 0;
    /* Atlas enumerates values in 64-byte buffers. Resolve relative
       names from the application's working directory, including in
       long external build folders. */
    const char *folder=".\\";
    int pm = reg_key(TITLE_KEY "\\pmdata",1);
    value(pm,"Path",folder);
    int root = reg_key(TITLE_KEY,1);
    value(root,"Path",folder);
    value(root,"IniPath",".\\");
    reg_key(TITLE_KEY "\\extensions",1);
    int sound = reg_key(TITLE_KEY "\\extensions\\sound",1);
    value(sound,"DLL","atmss32.dll");
    value(sound,"PATH",folder);
    value(sound,"EnableDirectSound","0");
    value(sound,"PlayBits","16");
    value(sound,"BufferSize","5000");
    value(sound,"PlayChannels","1");
    value(sound,"PlayRate","22050");
    int db = reg_key(TITLE_KEY "\\extensions\\database",1);
    value(db,"DLL","atdb32.dll");
    value(db,"PATH",folder);
    value(db,"UseExternal","0");
    int file = reg_key(TITLE_KEY "\\extensions\\fileio",1);
    value(file,"DLL","atfio32.dll");
    value(file,"PATH",folder);
    value(file,"UseJava","0");
    value(file,"ROOT",folder);
    return 1;
}
