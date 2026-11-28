// SPDX-License-Identifier: GPL-2.0-or-later
// ngx_backend.h: the hybrid upscaler's NGX backend, HLX DLSS (helixsr.dll) driven through NVIDIA's NGX API.
//
// A [backends] line whose value starts with "ngx:" names a folder that holds helixsr.dll and its helixsr.ini instead of an
// amd_fidelityfx_upscaler_dx12.dll. For such a backend the router translates its FFX create/dispatch descriptors to NGX
// parameters (documented in research/2026-11-28-router-ngx.md); the game still talks the FidelityFX API to the router.
#ifndef NGX_BACKEND_H
#define NGX_BACKEND_H

#include <stddef.h>

#include "ffx_api.h"
#include "ffx_api_types.h"
#include "ffx_upscale.h"

struct ngx_dll;      // one backend's helixsr.dll and its NGX entry points (one per [backends] line)
struct ngx_target;   // one router context's DLSS feature on that DLL (made at its first dispatch)

// A log line from the translation (no newline); the router writes it to fsr4_hybrid.log.
typedef void (*ngx_log_fn)(const char* line);

// Loads dll_path (helixsr.dll, full path) and its NGX entry points; NULL and a message in err on failure.
struct ngx_dll* ngx_load(const char* dll_path, char* err, size_t errn);
// Initializes NGX once for the device named by the router's ffxCreateBackendDX12Desc. 1 when the NGX calls can be tried.
int ngx_init(struct ngx_dll* dll, void* d3d12_device, ngx_log_fn log);
// Creates (or re-creates, when the sizes changed) the DLSS feature and evaluates the frame, all on the FFX dispatch's
// command list. *target is allocated on the first call. 0 on success, -1 on failure (logged).
int ngx_dispatch(struct ngx_dll* dll, struct ngx_target** target, const struct ffxDispatchDescUpscale* d,
                 unsigned out_w, unsigned out_h, unsigned max_render_w, unsigned max_render_h,
                 unsigned ffx_create_flags, void* d3d12_device, ngx_log_fn log);
// Releases the NGX feature and its parameter object.
void ngx_target_free(struct ngx_target* target, ngx_log_fn log);
// Answers the FFX API's own helper queries (render size, jitter phase/offset, GPU memory) for an NGX backend: 1 when the
// descriptor is one of them and it was filled in, 0 otherwise.
int ngx_query(ffxQueryDescHeader* desc);

// The version a get-provider-version query reports for an NGX backend.
#define NGX_VERSION_ID 0x00000000474E5848ull      // "HXNG"
#define NGX_VERSION_NAME "HLX DLSS (ngx)"

#endif
