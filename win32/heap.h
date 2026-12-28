/* SmartHeap 3 adapter for the 15 ordinal imports of this RBM build.
   The Atlas allocation wrappers use one pool and a fixed callee-clean ABI.
   No vendor runtime is loaded. native32 holds the machine lock during shims. */
#define SLOT(i) MEM32(g_esp + 4u * ((i) + 1))
static HANDLE pool;
static size_t live_bytes;
static void result(uint32_t value, unsigned args) {
    g_eax = value;
    g_esp += (args + 1) * 4;
}
static void pool_enter(void) { result(1, 0); }
static void pool_leave(void) { result(1, 0); }
static void pool_init(void) {
    if (!pool) pool = HeapCreate(0, 0, 0);
    result((uint32_t)(uintptr_t)pool, 1);
}
static void pool_release(void) {
    BOOL ok = pool && HeapDestroy(pool);
    if (ok) pool = NULL, live_bytes = 0;
    result(ok, 1);
}
static void pool_tune(void) { result(1, 2); }
static void pool_check(void) { result(HeapValidate(pool, 0, NULL), 1); }
static void pool_check_ptr(void) { result(HeapValidate(pool, 0, (void*)SLOT(1)), 2); }
static void pool_walk(void) { result(0, 2); }
static void pool_size(void) { result(live_bytes, 1); }
static void pool_shrink(void) { result(HeapCompact(pool, 0), 1); }
static void block_size(void) { result(HeapSize(pool, 0, (void*)SLOT(0)), 1); }
static void block_alloc(void) {
    void *p = HeapAlloc(pool, (SLOT(2) & 1) ? HEAP_ZERO_MEMORY : 0, SLOT(1));
    if (p) live_bytes += HeapSize(pool, 0, p);
    result((uint32_t)p, 3);
}
static void block_realloc(void) {
    void *p = (void*)SLOT(0);
    SIZE_T prior = p ? HeapSize(pool, 0, p) : 0;
    DWORD flags = (SLOT(2) & 1) ? HEAP_ZERO_MEMORY : 0;
    void *q = p ? HeapReAlloc(pool, flags, p, SLOT(1)) : HeapAlloc(pool, flags, SLOT(1));
    if (q) live_bytes += HeapSize(pool, 0, q) - prior;
    result((uint32_t)q, 3);
}
static void block_free(void) {
    void *p = (void*)SLOT(0);
    SIZE_T prior = p ? HeapSize(pool, 0, p) : 0;
    BOOL ok = !p || HeapFree(pool, 0, p);
    if (ok) live_bytes -= prior;
    result(ok, 1);
}
static const native32_shim_t adapters[] = {
    {"SH33W32.DLL#10", pool_init}, {"SH33W32.DLL#15", pool_release},
    {"SH33W32.DLL#20", pool_tune}, {"SH33W32.DLL#22", pool_tune},
    {"SH33W32.DLL#30", pool_shrink}, {"SH33W32.DLL#34", pool_size},
    {"SH33W32.DLL#46", pool_walk}, {"SH33W32.DLL#48", pool_check},
    {"SH33W32.DLL#70", block_alloc}, {"SH33W32.DLL#72", block_free},
    {"SH33W32.DLL#74", block_realloc}, {"SH33W32.DLL#77", block_size},
    {"SH33W32.DLL#79", pool_check_ptr}, {"SH33W32.DLL#298", pool_enter},
    {"SH33W32.DLL#299", pool_leave}
};
#undef SLOT
