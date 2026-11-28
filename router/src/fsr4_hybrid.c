// SPDX-License-Identifier: GPL-2.0-or-later
// fsr4_hybrid.c: the hybrid FSR 4 upscaler, a drop-in amd_fidelityfx_upscaler_dx12.dll.
//
// It runs the game's FSR 4 through the backend DLL that wins at the frame's target, chosen from fsr4_hybrid.ini next to this file:
// output size class (a 1200p, 1080p or 800p screen) and preset (Balanced, Performance, Ultra Performance). Each backend is a folder
// that holds an amd_fidelityfx_upscaler_dx12.dll of its own (an override build, HLX FSR 4, ...), or an NGX backend: a folder that
// holds HLX DLSS's helixsr.dll, whose FSR frames are translated to NVIDIA's NGX API (see ngx_backend.c). One backend's context is
// created per router context the first time that backend is needed, and every call goes to it from then on.
//
// This file only forwards; which backend a frame goes to is decided by hybrid_core.c, which is tested on its own (test_core.c).
//
// Build: llvm-mingw x86_64-w64-mingw32-clang -shared -I<FidelityFX SDK headers> -I<FidelityFX SDK headers>/dx12
#include <windows.h>

#include "ffx_api.h"
#include "ffx_api_types.h"
#include "ffx_api_loader.h"
#include "ffx_upscale.h"
#include "dx12/ffx_api_dx12.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hybrid_core.h"
#include "ngx_backend.h"

#define HYBRID_VERSION_ID 0x0000000034485942ull      // "HYB4": what a query of this DLL's versions reports
#define HYBRID_VERSION_NAME "4.1.2-hybrid"
#define HYBRID_LOG_MAX 64

struct backend_mod {
    HMODULE mod;
    ffxFunctions fn;
    struct ngx_dll* ngx;      // an NGX backend's helixsr.dll entry points (mod and fn stay empty for it)
    int state;      // 0: not loaded, 1: loaded, -1: could not be loaded (or not an FSR upscaler / an NGX DLL)
};

struct router_ctx {
    struct ffxCreateContextDescUpscale up;
    struct ffxCreateBackendDX12Desc be;
    struct ffxOverrideVersion ov;      // the version the game (or OptiScaler) chose, when the backend offers it
    struct ffxCreateContextDescUpscale up_ov;      // the create descriptor with it (a backend may keep the chain)
    bool have_ov;
    const ffxAllocationCallbacks* memCb;
    ffxContext inner[HYB_MAX_BACKENDS];
    struct ngx_target* ngx[HYB_MAX_BACKENDS];      // an NGX backend's DLSS feature, made at its first dispatch
    int failed[HYB_MAX_BACKENDS];      // 1: this backend could not make the context here (not tried again)
    int want_noted[HYB_MAX_BACKENDS];  // 1: the log already says this backend cannot run here
    int cfg_noted[HYB_MAX_BACKENDS];   // 1: the log already says an NGX backend has no ffxConfigure
    int aux_noted;                     // 1: the log already says a helper dispatch has no FidelityFX backend
    int last;         // the backend the last dispatch went to: -1 until the first
    int last_want;    // the table's backend for that dispatch: -1 when the table has none
};

static HMODULE g_self;
static CRITICAL_SECTION g_lock;
static INIT_ONCE g_once = INIT_ONCE_STATIC_INIT;
static char g_dir[MAX_PATH];      // this DLL's folder
static struct hyb_table g_table;
static int g_table_ok;            // 1: read; 0: not yet; -1: unreadable (falls back to every backend, the first that works)
static struct backend_mod g_mod[HYB_MAX_BACKENDS];
static char g_log[HYBRID_LOG_MAX][256];
static int g_nlog;

BOOL WINAPI DllMain(HINSTANCE self, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) g_self = self;
    return TRUE;
}

static void Log(const char* fmt, ...) {
    char line[256];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(line, sizeof(line), fmt, ap);
    va_end(ap);
    if (g_nlog < HYBRID_LOG_MAX) {
        char* nl = strpbrk(line, "\r\n");
        if (nl) *nl = 0;
        snprintf(g_log[g_nlog++], sizeof(g_log[0]), "%s", line);
    }
    char path[MAX_PATH];
    snprintf(path, sizeof(path), "%sfsr4_hybrid.log", g_dir);
    FILE* f = fopen(path, "a");
    if (f) { fprintf(f, "%s\n", line); fclose(f); }
}

static void NgxLog(const char* line) { Log("%s", line); }

// the ini's text (FSR4_HYBRID_INI, else fsr4_hybrid.ini next to this DLL); NULL if there is none
static char* ReadIni(void) {
    char path[MAX_PATH];
    const char* env = getenv("FSR4_HYBRID_INI");
    if (env && env[0]) snprintf(path, sizeof(path), "%s", env);
    else snprintf(path, sizeof(path), "%sfsr4_hybrid.ini", g_dir);
    FILE* f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    const long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    char* text = n > 0 && n < 65536 ? malloc((size_t)n + 1) : NULL;
    if (text && fread(text, 1, (size_t)n, f) == (size_t)n) text[n] = 0;
    else { free(text); text = NULL; }
    fclose(f);
    return text;
}

static BOOL CALLBACK InitOnce(PINIT_ONCE once, PVOID param, PVOID* ctx) {
    (void)once; (void)param; (void)ctx;
    InitializeCriticalSection(&g_lock);
    GetModuleFileNameA(g_self, g_dir, MAX_PATH);
    char* sep = strrchr(g_dir, '\\');
    if (sep) sep[1] = 0; else g_dir[0] = 0;
    char* text = ReadIni();
    if (!text) { g_table_ok = -1; Log("no fsr4_hybrid.ini: every backend in fsr4-hybrid\\ is tried, the first that works"); return TRUE; }
    int bad = 0;
    if (hyb_load_text(&g_table, text, &bad) != 0) {
        g_table_ok = -1;
        Log("fsr4_hybrid.ini line %d is not understood: every backend in fsr4-hybrid\\ is tried, the first that works", bad);
        free(text);
        return TRUE;
    }
    g_table_ok = 1;
    free(text);
    return TRUE;
}

static void Startup(void) {
    InitOnceExecuteOnce(&g_once, InitOnce, NULL, NULL);
    if (!g_table_ok) Log("no fsr4_hybrid.ini: routing disabled");      // (InitOnce already ran: this only happens if it failed)
}

static const char* BackendName(int i) { return i >= 0 && i < g_table.nbackends ? g_table.backends[i].name : "?"; }

// the backend's DLL: the ini's folder relative to this DLL's folder, and the leaf its kind loads
static void BackendPath(int i, char* path, size_t n) {
    const char* leaf = g_table.backends[i].kind == HYB_BACKEND_NGX ? "helixsr.dll" : "amd_fidelityfx_upscaler_dx12.dll";
    snprintf(path, n, "%s%s\\%s", g_dir, g_table.backends[i].folder, leaf);
}

// loads a backend's DLL and its entry points; 1 when it can be called
static int LoadBackend(int i) {
    struct backend_mod* b = &g_mod[i];
    if (b->state) return b->state > 0;
    char path[MAX_PATH];
    BackendPath(i, path, sizeof(path));
    if (g_table.backends[i].kind == HYB_BACKEND_NGX) {
        char err[256];
        b->ngx = ngx_load(path, err, sizeof(err));
        if (!b->ngx) { b->state = -1; Log("backend %s: %s", BackendName(i), err); return 0; }
        b->state = 1;
        Log("backend %s: %s (NGX)", BackendName(i), path);
        return 1;
    }
    b->mod = LoadLibraryExA(path, NULL, LOAD_WITH_ALTERED_SEARCH_PATH);
    if (!b->mod) { b->state = -1; Log("backend %s: %s could not be loaded (error %lu)", BackendName(i), path, GetLastError()); return 0; }
    char self[MAX_PATH], loaded[MAX_PATH];
    GetModuleFileNameA(g_self, self, MAX_PATH);
    GetModuleFileNameA(b->mod, loaded, MAX_PATH);
    if (!_stricmp(self, loaded)) { b->state = -1; Log("backend %s: %s is this DLL itself, skipped", BackendName(i), path); return 0; }
    ffxLoadFunctions(&b->fn, b->mod);
    if (!b->fn.CreateContext || !b->fn.DestroyContext || !b->fn.Query || !b->fn.Dispatch) {
        b->state = -1;
        Log("backend %s: %s does not export the FidelityFX upscaler API, skipped", BackendName(i), path);
        return 0;
    }
    b->state = 1;
    Log("backend %s: %s", BackendName(i), path);
    return 1;
}

// The name of a backend's version id ("" if it does not list it): the game's chosen version runs on the backend only when the backend
// knows the id, so every backend is asked first. (The loader gives out the ids of the DLL it called, this one; a backend is another
// DLL with its own list.)
static int BackendKnowsVersion(int i, void* device, uint64_t id, const char** name) {
    uint64_t ids[16], count = 0;
    const char* names[16];
    struct ffxQueryDescGetVersions v = {0};
    v.header.type = FFX_API_QUERY_DESC_TYPE_GET_VERSIONS;
    v.createDescType = FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE;
    v.device = device;
    v.outputCount = &count;
    if (g_mod[i].fn.Query(NULL, &v.header) != FFX_API_RETURN_OK || count == 0) return 0;
    if (count > 16) count = 16;
    v.versionIds = ids;
    v.versionNames = names;
    if (g_mod[i].fn.Query(NULL, &v.header) != FFX_API_RETURN_OK) return 0;
    for (uint64_t k = 0; k < count; ++k)
        if (ids[k] == id) {
            if (name) *name = names[k] ? names[k] : "";
            return 1;
        }
    return 0;
}

// a backend's version of the game's context; -1 when it cannot be created on this device (not tried again for this context)
static int EnsureInner(struct router_ctx* c, int i) {
    if (i < 0 || i >= g_table.nbackends) return -1;
    if (g_table.backends[i].kind == HYB_BACKEND_NGX) {      // no FFX context: the DLSS feature waits for a command list
        if (!LoadBackend(i)) { c->failed[i] = 1; return -1; }
        return i;
    }
    if (c->inner[i]) return i;
    if (c->failed[i]) return -1;
    if (!LoadBackend(i)) { c->failed[i] = 1; return -1; }
    // The game's version choice goes to a backend that lists it (the picture the DLL was measured with), else the backend's own.
    // c->up, c->up_ov, c->ov and c->be stay live and unchanged until destroy: a backend may keep the chain it was created with.
    const bool knows = c->ov.versionId && BackendKnowsVersion(i, c->be.device, c->ov.versionId, NULL);
    c->have_ov = knows;
    if (knows) Log("backend %s: runs the version the game chose (id %llx)", BackendName(i), (unsigned long long)c->ov.versionId);
    ffxContext ctx = NULL;
    const ffxReturnCode_t rc = g_mod[i].fn.CreateContext(&ctx, knows ? &c->up_ov.header : &c->up.header, c->memCb);
    if (rc != FFX_API_RETURN_OK || !ctx) {
        c->failed[i] = 1;
        Log("backend %s: create failed (%d) at %ux%u: not used for this context", BackendName(i), (int)rc, c->up.maxUpscaleSize.width, c->up.maxUpscaleSize.height);
        return -1;
    }
    c->inner[i] = ctx;
    return i;
}

// the table's backend for a frame: the route's, else the default's; -1 if the table has neither (or could not be read)
static int Desired(unsigned out_w, unsigned out_h, unsigned rw) {
    if (g_table_ok != 1) return -1;
    return hyb_pick(&g_table, hyb_class_from_height(out_h), hyb_mode_from_ratio(rw ? (double)out_w / (double)rw : 1.0));
}

// the backend a frame goes to, made ready: the route's, else the default's, else any backend this device takes (*want_out: the
// table's, -1 if it has none). Call with g_lock held.
static int Choose(struct router_ctx* c, unsigned out_w, unsigned out_h, unsigned rw, int* want_out) {
    const int want = Desired(out_w, out_h, rw);
    if (want_out) *want_out = want;
    if (EnsureInner(c, want) >= 0) return want;
    for (int i = 0; i < g_table.nbackends; ++i)
        if (i != want && EnsureInner(c, i) >= 0) {
            if (want >= 0 && !c->want_noted[want]) {      // once: this is a frame-by-frame decision
                c->want_noted[want] = 1;
                Log("route %ux%u wanted %s: it cannot run here, %s runs instead", out_w, out_h, BackendName(want), BackendName(i));
            }
            return i;
        }
    return -1;
}

FFX_API_ENTRY ffxReturnCode_t ffxCreateContext(ffxContext* context, ffxCreateContextDescHeader* desc, const ffxAllocationCallbacks* memCb) {
    Startup();
    if (!context) return FFX_API_RETURN_ERROR_PARAMETER;
    *context = NULL;
    if (!desc) return FFX_API_RETURN_ERROR_PARAMETER;
    struct router_ctx* c = calloc(1, sizeof(*c));
    if (!c) return FFX_API_RETURN_ERROR_MEMORY;
    c->last = -1;
    c->last_want = -1;
    c->memCb = memCb;
    int haveUp = 0, haveDevice = 0;
    for (const ffxApiHeader* h = (const ffxApiHeader*)desc; h; h = h->pNext) {
        if (h->type == FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE) { memcpy(&c->up, h, sizeof(c->up)); haveUp = 1; }
        else if (h->type == FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12) { memcpy(&c->be, h, sizeof(c->be)); haveDevice = 1; }
        else if (h->type == FFX_API_DESC_TYPE_OVERRIDE_VERSION) { c->ov = *(const struct ffxOverrideVersion*)h; c->ov.header.pNext = NULL; }
        else { EnterCriticalSection(&g_lock); Log("create: descriptor type 0x%llx is not passed to a backend", (unsigned long long)h->type); LeaveCriticalSection(&g_lock); }
    }
    if (!haveUp || !haveDevice || !c->be.device) { free(c); return FFX_API_RETURN_ERROR_PARAMETER; }
    c->ov.header.type = FFX_API_DESC_TYPE_OVERRIDE_VERSION;      // kept for a backend that lists the same version id
    c->be.header.pNext = NULL;      // the game's other descriptors stay out (the override version goes to a backend that knows it)
    c->up.header.pNext = &c->be.header;
    c->ov.header.pNext = &c->be.header;
    c->up_ov = c->up;
    c->up_ov.header.pNext = &c->ov.header;
    EnterCriticalSection(&g_lock);
    Log("create %ux%u (render up to %ux%u), flags 0x%x", c->up.maxUpscaleSize.width, c->up.maxUpscaleSize.height,
        c->up.maxRenderSize.width, c->up.maxRenderSize.height, c->up.flags);
    LeaveCriticalSection(&g_lock);
    *context = c;
    return FFX_API_RETURN_OK;
}

FFX_API_ENTRY ffxReturnCode_t ffxDestroyContext(ffxContext* context, const ffxAllocationCallbacks* memCb) {
    if (!context || !*context) return FFX_API_RETURN_ERROR_PARAMETER;
    struct router_ctx* c = *context;
    for (int i = 0; i < HYB_MAX_BACKENDS; ++i) {
        if (c->ngx[i]) { ngx_target_free(c->ngx[i], NgxLog); c->ngx[i] = NULL; }
        if (c->inner[i]) { g_mod[i].fn.DestroyContext(&c->inner[i], memCb); c->inner[i] = NULL; }
    }
    free(c);
    *context = NULL;
    return FFX_API_RETURN_OK;
}

FFX_API_ENTRY ffxReturnCode_t ffxConfigure(ffxContext* context, const ffxConfigureDescHeader* desc) {
    Startup();
    if (!context) {      // a global setting (the debug level): the first FidelityFX backend that works takes it
        for (int i = 0; i < g_table.nbackends; ++i)
            if (g_table.backends[i].kind == HYB_BACKEND_FFX && LoadBackend(i)) return g_mod[i].fn.Configure(NULL, desc);
        return FFX_API_RETURN_OK;
    }
    if (!*context) return FFX_API_RETURN_ERROR_PARAMETER;
    struct router_ctx* c = *context;
    EnterCriticalSection(&g_lock);
    const int b = c->last >= 0 ? c->last : Choose(c, c->up.maxUpscaleSize.width, c->up.maxUpscaleSize.height, c->up.maxRenderSize.width, NULL);
    LeaveCriticalSection(&g_lock);
    if (b < 0) return FFX_API_RETURN_OK;
    if (g_table.backends[b].kind == HYB_BACKEND_NGX) {
        if (!c->cfg_noted[b]) {
            c->cfg_noted[b] = 1;
            Log("%s is an NGX backend: ffxConfigure has no NGX equivalent, the setting is not applied", BackendName(b));
        }
        return FFX_API_RETURN_OK;
    }
    if (!c->inner[b]) return FFX_API_RETURN_OK;
    return g_mod[b].fn.Configure(&c->inner[b], desc);
}

FFX_API_ENTRY ffxReturnCode_t ffxQuery(ffxContext* context, ffxQueryDescHeader* desc) {
    Startup();
    if (!desc) return FFX_API_RETURN_ERROR_PARAMETER;
    if (desc->type == FFX_API_QUERY_DESC_TYPE_GET_VERSIONS) {
        struct ffxQueryDescGetVersions* v = (struct ffxQueryDescGetVersions*)desc;
        if (v->createDescType != FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE) { if (v->outputCount) *v->outputCount = 0; return FFX_API_RETURN_OK; }
        const uint64_t want = v->outputCount ? *v->outputCount : 0;      // 0 first: how many there are
        if (v->outputCount) *v->outputCount = 1;
        if (want >= 1) {
            if (v->versionIds) v->versionIds[0] = HYBRID_VERSION_ID;
            if (v->versionNames) v->versionNames[0] = HYBRID_VERSION_NAME;
        }
        return FFX_API_RETURN_OK;
    }
    if (desc->type == FFX_API_QUERY_DESC_TYPE_GET_PROVIDER_VERSION && context && *context) {
        struct router_ctx* c = *context;
        EnterCriticalSection(&g_lock);
        const int b = c->last;
        LeaveCriticalSection(&g_lock);
        if (b >= 0 && g_table.backends[b].kind == HYB_BACKEND_NGX) {
            struct ffxQueryGetProviderVersion* out = (struct ffxQueryGetProviderVersion*)desc;
            out->versionId = NGX_VERSION_ID;
            out->versionName = NGX_VERSION_NAME;
            return FFX_API_RETURN_OK;
        }
        if (b >= 0 && c->inner[b]) {      // once a backend ran: its own name ("4.1.2l-lossy", "HLX FSR 4 ...")
            struct ffxQueryGetProviderVersion pv = {0};
            pv.header.type = FFX_API_QUERY_DESC_TYPE_GET_PROVIDER_VERSION;
            if (g_mod[b].fn.Query(&c->inner[b], &pv.header) == FFX_API_RETURN_OK && pv.versionName) {
                struct ffxQueryGetProviderVersion* out = (struct ffxQueryGetProviderVersion*)desc;
                out->versionId = pv.versionId;
                out->versionName = pv.versionName;
                return FFX_API_RETURN_OK;
            }
        }
        struct ffxQueryGetProviderVersion* out = (struct ffxQueryGetProviderVersion*)desc;
        out->versionId = HYBRID_VERSION_ID;
        out->versionName = HYBRID_VERSION_NAME;
        return FFX_API_RETURN_OK;
    }
    // the rest (render size for a quality mode, jitter steps and offsets, memory use): a backend answers, the active one if there is
    // one, else any that loads (the kit asks before the first frame). An NGX backend answers the FSR helper queries itself.
    int b = -1;
    if (context && *context) {
        struct router_ctx* c = *context;
        EnterCriticalSection(&g_lock);
        b = c->last;
        if (b < 0) b = Choose(c, c->up.maxUpscaleSize.width, c->up.maxUpscaleSize.height, c->up.maxRenderSize.width, NULL);
        LeaveCriticalSection(&g_lock);
        if (b >= 0) {
            if (g_table.backends[b].kind == HYB_BACKEND_NGX) {
                if (ngx_query(desc)) return FFX_API_RETURN_OK;
            } else if (c->inner[b]) {
                return g_mod[b].fn.Query(&c->inner[b], desc);
            }
        }
    }
    for (int i = 0; i < g_table.nbackends; ++i) {
        if (g_table.backends[i].kind == HYB_BACKEND_NGX) {
            if (ngx_query(desc)) return FFX_API_RETURN_OK;
            continue;
        }
        if (LoadBackend(i)) return g_mod[i].fn.Query(NULL, desc);
    }
    return FFX_API_RETURN_ERROR;
}

FFX_API_ENTRY ffxReturnCode_t ffxDispatch(ffxContext* context, const ffxDispatchDescHeader* desc) {
    Startup();
    if (!context || !*context || !desc) return FFX_API_RETURN_ERROR_PARAMETER;
    struct router_ctx* c = *context;
    if (desc->type != FFX_API_DISPATCH_DESC_TYPE_UPSCALE) {      // the reactive mask: a FidelityFX backend makes it
        EnterCriticalSection(&g_lock);
        int b = c->last >= 0 ? c->last : Choose(c, c->up.maxUpscaleSize.width, c->up.maxUpscaleSize.height, c->up.maxRenderSize.width, NULL);
        if (b >= 0 && g_table.backends[b].kind == HYB_BACKEND_NGX) {      // NGX has no reactive-mask pass: any FSR backend
            b = -1;
            for (int i = 0; i < g_table.nbackends; ++i)
                if (g_table.backends[i].kind == HYB_BACKEND_FFX && EnsureInner(c, i) >= 0) { b = i; break; }
            if (b < 0 && !c->aux_noted) {
                c->aux_noted = 1;
                Log("a dispatch of type 0x%llx needs a FidelityFX backend: none could run here", (unsigned long long)desc->type);
            }
        }
        LeaveCriticalSection(&g_lock);
        if (b < 0) return FFX_API_RETURN_ERROR;
        return g_mod[b].fn.Dispatch(&c->inner[b], desc);
    }
    struct ffxDispatchDescUpscale* d = (struct ffxDispatchDescUpscale*)desc;
    int b = c->last;
    bool switched = false;
    // the usual frame is the last one's target: the route is looked up only when it could have changed
    const bool no_ctx = b < 0 || (b >= 0 && (g_table.backends[b].kind == HYB_BACKEND_NGX ? c->ngx[b] == NULL : c->inner[b] == NULL));
    if (no_ctx || (g_table_ok == 1 && Desired(d->upscaleSize.width, d->upscaleSize.height, d->renderSize.width) != c->last_want)) {
        int want = -1;
        EnterCriticalSection(&g_lock);
        b = Choose(c, d->upscaleSize.width, d->upscaleSize.height, d->renderSize.width, &want);
        if (b >= 0 && b != c->last) {
            switched = true;
            Log("route %ux%u <- %ux%u (class %d, mode %d): %s", d->upscaleSize.width, d->upscaleSize.height, d->renderSize.width, d->renderSize.height,
                hyb_class_from_height(d->upscaleSize.height), hyb_mode_from_ratio(d->renderSize.width ? (double)d->upscaleSize.width / d->renderSize.width : 1.0),
                BackendName(b));
        }
        LeaveCriticalSection(&g_lock);
        if (b < 0) { Log("dispatch %ux%u: no backend could run here", d->upscaleSize.width, d->upscaleSize.height); return FFX_API_RETURN_ERROR; }
        c->last_want = want;
        if (!switched) c->last = b;
    }
    if (switched) {
        c->last = b;      // another backend's history is not this one's
        d->reset = true;
    }
    if (g_table.backends[b].kind == HYB_BACKEND_NGX) {
        unsigned ow = d->upscaleSize.width, oh = d->upscaleSize.height;
        if (!ow || !oh) { ow = c->up.maxUpscaleSize.width; oh = c->up.maxUpscaleSize.height; }
        EnterCriticalSection(&g_lock);
        const int rc = ngx_dispatch(g_mod[b].ngx, &c->ngx[b], d, ow, oh, c->up.maxRenderSize.width, c->up.maxRenderSize.height,
                                    c->up.flags, c->be.device, NgxLog);
        if (rc != 0) c->failed[b] = 1;
        LeaveCriticalSection(&g_lock);
        if (rc == 0) return FFX_API_RETURN_OK;
        d->reset = true;
        Log("route %ux%u <- %ux%u: %s could not run the frame here", d->upscaleSize.width, d->upscaleSize.height,
            d->renderSize.width, d->renderSize.height, BackendName(b));
        int fb = -1;
        EnterCriticalSection(&g_lock);
        for (int i = 0; i < g_table.nbackends; ++i)
            if (i != b && g_table.backends[i].kind == HYB_BACKEND_FFX && EnsureInner(c, i) >= 0) { fb = i; break; }
        LeaveCriticalSection(&g_lock);
        if (fb < 0) return FFX_API_RETURN_ERROR;
        c->last = fb;
        c->last_want = -1;      // the next frame looks the route up again
        return g_mod[fb].fn.Dispatch(&c->inner[fb], desc);
    }
    return g_mod[b].fn.Dispatch(&c->inner[b], desc);
}
