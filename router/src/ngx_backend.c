// SPDX-License-Identifier: GPL-2.0-or-later
// ngx_backend.c: see ngx_backend.h.
//
// The translation and its reasons are in research/2026-11-28-router-ngx.md. In short:
//   - FFX sizes -> NGX Width/Height/OutWidth/OutHeight (at the first dispatch, which has the command list a feature needs)
//   - FFX create flags -> DLSS.Feature.Create.Flags (HDR, MVLowRes, MVJittered, DepthInverted, AutoExposure)
//   - FFX resources are ID3D12Resource pointers; inputs are given to NGX in NON_PIXEL_SHADER_RESOURCE and the output in
//     UNORDERED_ACCESS, with a transition and its reverse only when the FFX descriptor's state says otherwise
//   - FFX jitter (render pixels) and motionVectorScale go to Jitter.Offset.X/Y and MV.Scale.X/Y unchanged, as OptiScaler's
//     FSR <-> DLSS bridge does
//   - the FFX API's helper queries (jitter steps/offsets, render size, memory) are computed here, from the FSR formulas
#include "ngx_backend.h"

#include <windows.h>
#include <d3d12.h>

#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

#define NGX_SDK_VERSION 0x15u
#define NGX_APP_ID 0x48454C49ull      // "HELI", the id HelixSR's own timing kit initializes it with
#define NGX_FEATURE_SUPER_SAMPLING 1u

// NGX's D3D12 entry points, as the timing kit declares them (Win64: NVSDK_CONV is empty)
typedef int (*ngx_init_ext_fn)(unsigned long long, const wchar_t*, ID3D12Device*, unsigned, const void*);
typedef int (*ngx_init_fn)(unsigned long long, const wchar_t*, ID3D12Device*, const void*);
typedef int (*ngx_alloc_fn)(void**);
typedef int (*ngx_free_fn)(void*);
typedef int (*ngx_create_fn)(ID3D12GraphicsCommandList*, unsigned, void*, void**);
typedef int (*ngx_evaluate_fn)(ID3D12GraphicsCommandList*, const void*, void*, void*);
typedef int (*ngx_release_fn)(void*);

struct ngx_dll {
    HMODULE mod;
    ngx_init_ext_fn init_ext;
    ngx_init_fn init;
    ngx_alloc_fn allocate;
    ngx_free_fn destroy_params;
    ngx_create_fn create;
    ngx_evaluate_fn evaluate;
    ngx_release_fn release;
    int inited;      // 1: Init was called (successfully or not: the host may have initialized HelixSR already)
};

struct ngx_target {
    struct ngx_dll* dll;
    void* params;      // NVSDK_NGX_Parameter
    void* feature;     // NVSDK_NGX_Handle
    int msvc;          // the parameter object's vtable layout
    unsigned rw, rh, ow, oh;      // the sizes the feature was created with
    int failed;        // 1: a create/evaluate failed (not tried again for this context)
};

// NGX's parameter object: 8 Set overloads, 8 Get overloads in the same order, then Reset. The MSVC table has each group
// in reverse order; HelixSR's DLL is MSVC-built, but the layout is probed so a differently built helixsr.dll still works.
struct ngx_params {
    void** vt;
    void* self;
    int msvc;
};

static int set_slot(const struct ngx_params* p, int i) { return p->msvc ? 7 - i : i; }
static int get_slot(const struct ngx_params* p, int i) { return p->msvc ? 15 - i : 8 + i; }

static void pset_u(struct ngx_params* p, const char* k, unsigned v) {
    ((void (*)(void*, const char*, unsigned))p->vt[set_slot(p, 3)])(p->self, k, v);
}
static void pset_i(struct ngx_params* p, const char* k, int v) {
    ((void (*)(void*, const char*, int))p->vt[set_slot(p, 4)])(p->self, k, v);
}
static void pset_f(struct ngx_params* p, const char* k, float v) {
    ((void (*)(void*, const char*, float))p->vt[set_slot(p, 1)])(p->self, k, v);
}
static void pset_res(struct ngx_params* p, const char* k, ID3D12Resource* v) {
    ((void (*)(void*, const char*, ID3D12Resource*))p->vt[set_slot(p, 6)])(p->self, k, v);
}
static int pget_u(struct ngx_params* p, const char* k, unsigned* v) {
    return ((int (*)(void*, const char*, unsigned*))p->vt[get_slot(p, 3)])(p->self, k, v);
}

// Sets a value and reads it back: 1 when this table layout is the object's.
static int attach(struct ngx_params* p, void* obj) {
    p->self = obj;
    p->vt = *(void***)obj;
    for (int m = 1; m >= 0; --m) {
        unsigned v = 0;
        p->msvc = m;
        pset_u(p, "Width", 0x5eed1234u);      // a standard key: HelixSR keeps any parameter it is given
        if (pget_u(p, "Width", &v) == 1 && v == 0x5eed1234u) return 1;
        pset_u(p, "HelixSR.Kit.Check", 0x5eed1234u);      // the key HelixSR's own timing kit probes with
        if (pget_u(p, "HelixSR.Kit.Check", &v) == 1 && v == 0x5eed1234u) return 1;
    }
    return 0;
}

static void logf_(ngx_log_fn log, const char* fmt, ...) {
    char line[256];
    va_list ap;
    if (!log) return;
    va_start(ap, fmt);
    vsnprintf(line, sizeof(line), fmt, ap);
    va_end(ap);
    log(line);
}

struct ngx_dll* ngx_load(const char* dll_path, char* err, size_t errn) {
    if (!dll_path || !err || !errn) return NULL;
    HMODULE mod = LoadLibraryExA(dll_path, NULL, LOAD_WITH_ALTERED_SEARCH_PATH);
    if (!mod) {
        snprintf(err, errn, "%s could not be loaded (error %lu)", dll_path, GetLastError());
        return NULL;
    }
    struct ngx_dll* d = calloc(1, sizeof(*d));
    if (!d) { FreeLibrary(mod); snprintf(err, errn, "no memory for the NGX backend"); return NULL; }
    d->mod = mod;
    d->init_ext = (ngx_init_ext_fn)(void*)GetProcAddress(mod, "NVSDK_NGX_D3D12_Init_Ext");
    d->init = (ngx_init_fn)(void*)GetProcAddress(mod, "NVSDK_NGX_D3D12_Init");
    d->allocate = (ngx_alloc_fn)(void*)GetProcAddress(mod, "NVSDK_NGX_D3D12_AllocateParameters");
    d->destroy_params = (ngx_free_fn)(void*)GetProcAddress(mod, "NVSDK_NGX_D3D12_DestroyParameters");
    d->create = (ngx_create_fn)(void*)GetProcAddress(mod, "NVSDK_NGX_D3D12_CreateFeature");
    d->evaluate = (ngx_evaluate_fn)(void*)GetProcAddress(mod, "NVSDK_NGX_D3D12_EvaluateFeature");
    d->release = (ngx_release_fn)(void*)GetProcAddress(mod, "NVSDK_NGX_D3D12_ReleaseFeature");
    if ((!d->init_ext && !d->init) || !d->allocate || !d->create || !d->evaluate || !d->release) {
        snprintf(err, errn, "%s does not export the NGX D3D12 feature API", dll_path);
        FreeLibrary(mod);
        free(d);
        return NULL;
    }
    return d;
}

int ngx_init(struct ngx_dll* dll, void* d3d12_device, ngx_log_fn log) {
    if (!dll || !d3d12_device) return 0;
    if (dll->inited) return 1;
    wchar_t dir[MAX_PATH];
    if (!GetTempPathW(MAX_PATH, dir)) dir[0] = 0;
    int rc;
    if (dll->init_ext) rc = dll->init_ext(NGX_APP_ID, dir, (ID3D12Device*)d3d12_device, NGX_SDK_VERSION, NULL);
    else rc = dll->init(NGX_APP_ID, dir, (ID3D12Device*)d3d12_device, NULL);
    if (rc != 1)
        logf_(log, "NGX init returned 0x%08x: continuing (the host, or an earlier context, may have initialized HelixSR already)",
              (unsigned)rc);
    dll->inited = 1;
    return 1;
}

// The FFX API's resource state bits to D3D12 states. 0 (unspecified) is COMMON.
static UINT ffx_state(unsigned s) {
    UINT d = 0;
    if (s & FFX_API_RESOURCE_STATE_UNORDERED_ACCESS) d |= D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    if (s & FFX_API_RESOURCE_STATE_COMPUTE_READ) d |= D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    if (s & FFX_API_RESOURCE_STATE_PIXEL_READ) d |= D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
    if (s & FFX_API_RESOURCE_STATE_COPY_SRC) d |= D3D12_RESOURCE_STATE_COPY_SOURCE;
    if (s & FFX_API_RESOURCE_STATE_COPY_DEST) d |= D3D12_RESOURCE_STATE_COPY_DEST;
    if (s & FFX_API_RESOURCE_STATE_INDIRECT_ARGUMENT) d |= D3D12_RESOURCE_STATE_INDIRECT_ARGUMENT;
    if (s & FFX_API_RESOURCE_STATE_RENDER_TARGET) d |= D3D12_RESOURCE_STATE_RENDER_TARGET;
    // FFX_API_RESOURCE_STATE_COMMON and PRESENT are D3D12's COMMON (0); GENERIC_READ and PIXEL_COMPUTE_READ are in the bits above
    return d;
}

// NGX wants its inputs in NON_PIXEL_SHADER_RESOURCE and its output in UNORDERED_ACCESS. COMMON promotes itself; another
// state gets one transition before Evaluate and its reverse after, so the game's resource is left where it was.
struct transition {
    ID3D12Resource* res;
    UINT before, after;
};

static int needs_transition(UINT cur, UINT need) { return cur != 0 && cur != need; }

static void add_transition(struct transition* t, int* n, ID3D12Resource* res, UINT before, UINT after) {
    if (!res || *n >= 7 || !needs_transition(before, after)) return;
    for (int i = 0; i < *n; ++i)
        if (t[i].res == res) return;
    t[*n].res = res;
    t[*n].before = before;
    t[*n].after = after;
    ++*n;
}

static void record_transitions(ID3D12GraphicsCommandList* list, const struct transition* t, int n, int restore) {
    D3D12_RESOURCE_BARRIER b[7];
    if (n <= 0) return;
    for (int i = 0; i < n; ++i) {
        const int k = restore ? n - 1 - i : i;
        memset(&b[i], 0, sizeof(b[i]));
        b[i].Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b[i].Flags = D3D12_RESOURCE_BARRIER_FLAG_NONE;
        b[i].Transition.pResource = t[k].res;
        b[i].Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
        b[i].Transition.StateBefore = (D3D12_RESOURCE_STATES)(restore ? t[k].after : t[k].before);
        b[i].Transition.StateAfter = (D3D12_RESOURCE_STATES)(restore ? t[k].before : t[k].after);
    }
    list->lpVtbl->ResourceBarrier(list, (UINT)n, b);
}

// The DLSS quality mode that matches an FFX target's ratio, as OptiScaler's FSR -> DLSS bridge picks it.
static int perf_quality(unsigned ow, unsigned rw) {
    const double r = rw ? (double)ow / (double)rw : 1.0;
    if (r > 2.5) return 3;      // NVSDK_NGX_PerfQuality_Value_UltraPerformance
    if (r > 1.85) return 0;     // MaxPerf (FSR Performance, 2.0x)
    if (r > 1.6) return 1;      // Balanced (FSR Balanced, 1.7x)
    if (r > 1.4) return 2;      // MaxQuality (FSR Quality, 1.5x)
    if (r > 1.1) return 4;      // UltraQuality
    return 5;                   // DLAA
}

static unsigned dlss_flags(unsigned ffx_flags) {
    unsigned f = 0;
    if (ffx_flags & FFX_UPSCALE_ENABLE_HIGH_DYNAMIC_RANGE) f |= 1u << 0;
    if (!(ffx_flags & FFX_UPSCALE_ENABLE_DISPLAY_RESOLUTION_MOTION_VECTORS)) f |= 1u << 1;   // 0x2: motion vectors at render size
    if (ffx_flags & FFX_UPSCALE_ENABLE_MOTION_VECTORS_JITTER_CANCELLATION) f |= 1u << 2;
    if (ffx_flags & FFX_UPSCALE_ENABLE_DEPTH_INVERTED) f |= 1u << 3;
    if (ffx_flags & FFX_UPSCALE_ENABLE_AUTO_EXPOSURE) f |= 1u << 6;
    // FFX_UPSCALE_ENABLE_DEPTH_INFINITE, NON_LINEAR_COLORSPACE, DYNAMIC_RESOLUTION and DEBUG_CHECKING have no DLSS flag
    return f;
}

static struct ngx_params params_of(const struct ngx_target* t) {
    struct ngx_params p;
    p.vt = *(void***)t->params;
    p.self = t->params;
    p.msvc = t->msvc;
    return p;
}

static int create_feature(struct ngx_target* t, ID3D12GraphicsCommandList* list, unsigned rw, unsigned rh, unsigned ow,
                          unsigned oh, unsigned ffx_flags, ngx_log_fn log) {
    struct ngx_params p = params_of(t);
    const unsigned flags = dlss_flags(ffx_flags);
    pset_u(&p, "Width", rw);
    pset_u(&p, "Height", rh);
    pset_u(&p, "OutWidth", ow);
    pset_u(&p, "OutHeight", oh);
    pset_i(&p, "PerfQualityValue", perf_quality(ow, rw));
    pset_i(&p, "DLSS.Feature.Create.Flags", (int)flags);
    pset_u(&p, "CreationNodeMask", 1);
    pset_u(&p, "VisibilityNodeMask", 1);
    pset_u(&p, "DLSS.Render.Subrect.Dimensions.Width", rw);
    pset_u(&p, "DLSS.Render.Subrect.Dimensions.Height", rh);
    void* feature = NULL;
    const int rc = t->dll->create(list, NGX_FEATURE_SUPER_SAMPLING, t->params, &feature);
    if (rc != 1 || !feature) {
        logf_(log, "NGX create feature 0x%08x at %ux%u -> %ux%u", (unsigned)rc, rw, rh, ow, oh);
        return -1;
    }
    t->feature = feature;
    t->rw = rw;
    t->rh = rh;
    t->ow = ow;
    t->oh = oh;
    logf_(log, "NGX feature %ux%u -> %ux%u, DLSS flags 0x%x", rw, rh, ow, oh, flags);
    return 0;
}

static void set_evaluate(struct ngx_params* p, const struct ffxDispatchDescUpscale* d, int reset) {
    pset_res(p, "Color", (ID3D12Resource*)d->color.resource);
    pset_res(p, "Depth", (ID3D12Resource*)d->depth.resource);
    pset_res(p, "MotionVectors", (ID3D12Resource*)d->motionVectors.resource);
    pset_res(p, "Output", (ID3D12Resource*)d->output.resource);
    if (d->exposure.resource) pset_res(p, "ExposureTexture", (ID3D12Resource*)d->exposure.resource);
    if (d->reactive.resource) pset_res(p, "DLSS.Input.Bias.Current.Color.Mask", (ID3D12Resource*)d->reactive.resource);
    if (d->transparencyAndComposition.resource)      // HelixSR's key (its FSR path names it so; NGX itself has no T&C input)
        pset_res(p, "FSR.transparencyAndComposition", (ID3D12Resource*)d->transparencyAndComposition.resource);
    pset_f(p, "Jitter.Offset.X", d->jitterOffset.x);
    pset_f(p, "Jitter.Offset.Y", d->jitterOffset.y);
    pset_f(p, "MV.Scale.X", d->motionVectorScale.x != 0.0f ? d->motionVectorScale.x : 1.0f);
    pset_f(p, "MV.Scale.Y", d->motionVectorScale.y != 0.0f ? d->motionVectorScale.y : 1.0f);
    pset_i(p, "Reset", reset ? 1 : 0);
    pset_f(p, "Sharpness", d->enableSharpening ? (d->sharpness < 0.0f ? 0.0f : d->sharpness > 1.0f ? 1.0f : d->sharpness) : 0.0f);
    pset_f(p, "DLSS.Pre.Exposure", d->preExposure > 0.0f ? d->preExposure : 1.0f);
    pset_f(p, "DLSS.Exposure.Scale", 1.0f);
    pset_f(p, "FrameTimeDeltaInMsec", d->frameTimeDelta > 0.0f ? d->frameTimeDelta : 16.7f);
}

int ngx_dispatch(struct ngx_dll* dll, struct ngx_target** target, const struct ffxDispatchDescUpscale* d, unsigned out_w,
                 unsigned out_h, unsigned max_render_w, unsigned max_render_h, unsigned ffx_create_flags, void* d3d12_device,
                 ngx_log_fn log) {
    if (!dll || !target || !d || !d->commandList) return -1;
    struct ngx_target* t = *target;
    if (!t) {
        t = calloc(1, sizeof(*t));
        if (!t) return -1;
        t->dll = dll;
        *target = t;
    }
    if (t->failed) return -1;
    const unsigned rw = d->renderSize.width ? d->renderSize.width : max_render_w;
    const unsigned rh = d->renderSize.height ? d->renderSize.height : max_render_h;
    if (!rw || !rh || !out_w || !out_h) {
        logf_(log, "NGX: no sizes (render %ux%u, output %ux%u)", rw, rh, out_w, out_h);
        t->failed = 1;
        return -1;
    }
    if (!d->color.resource || !d->depth.resource || !d->motionVectors.resource || !d->output.resource) {
        logf_(log, "NGX: a frame is missing an input (color, depth, motion vectors or output)");
        t->failed = 1;
        return -1;
    }
    if (!ngx_init(dll, d3d12_device, log)) {
        t->failed = 1;
        return -1;
    }
    ID3D12GraphicsCommandList* list = (ID3D12GraphicsCommandList*)d->commandList;
    if (!t->params) {
        void* obj = NULL;
        struct ngx_params p;
        if (dll->allocate(&obj) != 1 || !obj || !attach(&p, obj)) {
            logf_(log, "NGX could not make a parameter object");
            if (obj && dll->destroy_params) dll->destroy_params(obj);
            t->failed = 1;
            return -1;
        }
        t->params = obj;
        t->msvc = p.msvc;
    }
    int reset = d->reset ? 1 : 0;
    if (!t->feature || t->rw != rw || t->rh != rh || t->ow != out_w || t->oh != out_h) {
        if (t->feature) {      // a new size: the old feature's history is not the new one's
            if (dll->release) dll->release(t->feature);
            t->feature = NULL;
            reset = 1;
        }
        if (create_feature(t, list, rw, rh, out_w, out_h, ffx_create_flags, log) != 0) {
            t->failed = 1;
            return -1;
        }
    }
    struct ngx_params p = params_of(t);
    set_evaluate(&p, d, reset);
    struct transition tr[7];
    int ntr = 0;
    add_transition(tr, &ntr, (ID3D12Resource*)d->color.resource, ffx_state(d->color.state), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    add_transition(tr, &ntr, (ID3D12Resource*)d->depth.resource, ffx_state(d->depth.state), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    add_transition(tr, &ntr, (ID3D12Resource*)d->motionVectors.resource, ffx_state(d->motionVectors.state), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    if (d->exposure.resource)
        add_transition(tr, &ntr, (ID3D12Resource*)d->exposure.resource, ffx_state(d->exposure.state), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    if (d->reactive.resource)
        add_transition(tr, &ntr, (ID3D12Resource*)d->reactive.resource, ffx_state(d->reactive.state), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    if (d->transparencyAndComposition.resource)
        add_transition(tr, &ntr, (ID3D12Resource*)d->transparencyAndComposition.resource, ffx_state(d->transparencyAndComposition.state), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    add_transition(tr, &ntr, (ID3D12Resource*)d->output.resource, ffx_state(d->output.state), D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
    record_transitions(list, tr, ntr, 0);
    const int rc = dll->evaluate(list, t->feature, t->params, NULL);
    record_transitions(list, tr, ntr, 1);
    if (rc != 1) {
        logf_(log, "NGX evaluate 0x%08x at %ux%u -> %ux%u", (unsigned)rc, rw, rh, out_w, out_h);
        t->failed = 1;
        return -1;
    }
    return 0;
}

void ngx_target_free(struct ngx_target* t, ngx_log_fn log) {
    (void)log;
    if (!t) return;
    if (t->feature && t->dll && t->dll->release) t->dll->release(t->feature);
    if (t->params && t->dll && t->dll->destroy_params) t->dll->destroy_params(t->params);
    free(t);
}

// FSR's Halton(2,3) jitter sequence, in unit pixel space (the same values the FFX query returns)
static float halton(int index, int base) {
    float f = 1.0f, r = 0.0f;
    while (index > 0) {
        f /= (float)base;
        r += f * (float)(index % base);
        index /= base;
    }
    return r;
}

int ngx_query(ffxQueryDescHeader* desc) {
    static const float ratio[5] = {1.0f, 1.5f, 1.7f, 2.0f, 3.0f};      // FSR NativeAA, Quality, Balanced, Performance, UP
    if (!desc) return 0;
    switch (desc->type) {
    case FFX_API_QUERY_DESC_TYPE_UPSCALE_GETUPSCALERATIOFROMQUALITYMODE: {
        struct ffxQueryDescUpscaleGetUpscaleRatioFromQualityMode* q = (struct ffxQueryDescUpscaleGetUpscaleRatioFromQualityMode*)desc;
        if (!q->pOutUpscaleRatio || q->qualityMode >= 5) return 0;
        *q->pOutUpscaleRatio = ratio[q->qualityMode];
        return 1;
    }
    case FFX_API_QUERY_DESC_TYPE_UPSCALE_GETRENDERRESOLUTIONFROMQUALITYMODE: {
        struct ffxQueryDescUpscaleGetRenderResolutionFromQualityMode* q =
            (struct ffxQueryDescUpscaleGetRenderResolutionFromQualityMode*)desc;
        if (q->qualityMode >= 5 || !q->displayWidth || !q->displayHeight) return 0;
        if (q->pOutRenderWidth) *q->pOutRenderWidth = (uint32_t)ceil((double)q->displayWidth / ratio[q->qualityMode]);
        if (q->pOutRenderHeight) *q->pOutRenderHeight = (uint32_t)ceil((double)q->displayHeight / ratio[q->qualityMode]);
        return 1;
    }
    case FFX_API_QUERY_DESC_TYPE_UPSCALE_GETJITTERPHASECOUNT: {
        struct ffxQueryDescUpscaleGetJitterPhaseCount* q = (struct ffxQueryDescUpscaleGetJitterPhaseCount*)desc;
        if (!q->pOutPhaseCount || !q->renderWidth) return 0;
        const double r = (double)q->displayWidth / (double)q->renderWidth;
        *q->pOutPhaseCount = (int32_t)(8.0 * r * r);      // FSR's count: 18 at 1.5x, 23 at 1.7x, 32 at 2x, 72 at 3x
        return 1;
    }
    case FFX_API_QUERY_DESC_TYPE_UPSCALE_GETJITTEROFFSET: {
        struct ffxQueryDescUpscaleGetJitterOffset* q = (struct ffxQueryDescUpscaleGetJitterOffset*)desc;
        if (!q->pOutX || !q->pOutY || q->index < 0 || q->phaseCount <= 0) return 0;
        *q->pOutX = halton(q->index + 1, 2) - 0.5f;
        *q->pOutY = halton(q->index + 1, 3) - 0.5f;
        return 1;
    }
    case FFX_API_QUERY_DESC_TYPE_UPSCALE_GPU_MEMORY_USAGE: {
        struct ffxQueryDescUpscaleGetGPUMemoryUsage* q = (struct ffxQueryDescUpscaleGetGPUMemoryUsage*)desc;
        if (!q->gpuMemoryUsageUpscaler) return 0;
        q->gpuMemoryUsageUpscaler->totalUsageInBytes = 0;      // HelixSR's own allocations are not the FSR context's
        q->gpuMemoryUsageUpscaler->aliasableUsageInBytes = 0;
        return 1;
    }
    default:
        return 0;
    }
}
