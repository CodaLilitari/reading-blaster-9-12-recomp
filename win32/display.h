/* Atlas uses the outer rectangle for a 640 x 480 scene, then subtracts the
   caption, menu and border from its bitmap and mouse origin. Give the full
   scene to the client, keeping Windows' real menu and window decorations. */
static int scene_ready;

static BOOL is_scene(HWND w) {
    char name[64];
    return w && GetClassNameA(w, name, sizeof(name)) && !strcmp(name,"DaSceneWindow");
}

static BOOL WINAPI scene_rect(HWND w, LPRECT r) {
    if (!is_scene(w)) return GetWindowRect(w,r);
    POINT pos = {0};
    if (!GetClientRect(w,r) || !ClientToScreen(w,&pos)) return FALSE;
    return OffsetRect(r,pos.x,pos.y);
}

static BOOL WINAPI scene_position(HWND w, HWND after, int x, int y, int cx, int cy, UINT flags) {
    if (is_scene(w) && !(flags & SWP_NOSIZE) && cx==640 && cy==480) {
        scene_ready = 1;
        LONG style = GetWindowLongA(w, GWL_STYLE);
        RECT r = {0,0,cx,cy};
        if (AdjustWindowRectEx(&r,style,GetMenu(w)!=NULL,GetWindowLongA(w,GWL_EXSTYLE))) {
            cx=r.right-r.left;
            cy=r.bottom-r.top;
            x+=r.left;
            y+=r.top;
            if (x<0) x=0;
            if (y<0) y=0;
        }
    }
    return SetWindowPos(w,after,x,y,cx,cy,flags);
}

static BOOL WINAPI scene_menu(HWND w, HMENU menu) {
    BOOL ok=SetMenu(w,menu);
    if (ok && is_scene(w)) {
        RECT r;
        if (GetClientRect(w,&r) && r.right>=600 && r.bottom>350) {
            scene_position(w,NULL,(GetSystemMetrics(SM_CXSCREEN)-640)/2,
                           (GetSystemMetrics(SM_CYSCREEN)-480)/2,640,480,
                           SWP_NOACTIVATE|SWP_NOZORDER|SWP_FRAMECHANGED);
        }
    }
    return ok;
}

static BOOL WINAPI scene_peek(LPMSG msg, HWND w, UINT lo, UINT hi, UINT flags) {
    static __declspec(thread) unsigned idle;
    BOOL found = PeekMessageA(msg,w,lo,hi,flags);
    if (found) idle=0;
    else if (scene_ready && !w && !lo && !hi && ++idle >= 64) {
        idle=0;
        MsgWaitForMultipleObjectsEx(0,NULL,1,QS_ALLINPUT,MWMO_INPUTAVAILABLE);
    }
    return found;
}

static void display_init(void) {
    native32_redirect("GetWindowRect",scene_rect);
    native32_redirect("SetWindowPos",scene_position);
    native32_redirect("SetMenu",scene_menu);
    native32_redirect("PeekMessageA",scene_peek);
}
