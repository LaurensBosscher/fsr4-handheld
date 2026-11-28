// SPDX-License-Identifier: GPL-2.0-or-later
// hybrid_core.h: the routing decision of the hybrid FSR 4 upscaler, on its own (no Windows calls), so it can be tested natively.
//
// The routing table comes from fsr4_hybrid.ini next to the upscaler:
//   [backends]              one line per backend: <name> = <folder>, or <name> = ngx:<folder>
//                           <folder> (relative to the upscaler's folder) holds amd_fidelityfx_upscaler_dx12.dll, or for
//                           "ngx:" its helixsr.dll and helixsr.ini (an NGX/DLSS backend, driven through NVIDIA's NGX API)
//   [routes]                <output class>-<mode> = <backend name>; classes 800, 1080, 1200; modes B (Balanced), P (Performance), UP
//   [routes] default = <backend name>     every output class and mode without a line of its own
#ifndef HYBRID_CORE_H
#define HYBRID_CORE_H

#define HYB_MAX_BACKENDS 8
#define HYB_NAME 48
#define HYB_PATH 260

enum { HYB_B = 0, HYB_P = 1, HYB_UP = 2, HYB_MODES = 3 };
enum { HYB_CLASS_800 = 0, HYB_CLASS_1080 = 1, HYB_CLASS_1200 = 2, HYB_CLASSES = 3, HYB_CLASS_NONE = -1 };
enum { HYB_BACKEND_FFX = 0, HYB_BACKEND_NGX = 1 };      // the folder holds amd_fidelityfx_upscaler_dx12.dll or helixsr.dll

struct hyb_backend {
    char name[HYB_NAME];
    char folder[HYB_PATH];      // as written in the ini, relative to the upscaler's folder
    int kind;                   // HYB_BACKEND_FFX or HYB_BACKEND_NGX
};

struct hyb_table {
    struct hyb_backend backends[HYB_MAX_BACKENDS];
    int nbackends;
    int route[HYB_CLASSES][HYB_MODES];      // index into backends, -1: no line
    int fallback;                           // -1: no line
};

// The preset a frame is at, from upscale width / render width: Balanced 1.7, Performance 2.0, Ultra Performance 3.0 (Quality 1.5 is
// Balanced's class too: it is not one of the targets). A frame between two presets goes to the nearer one's class by these bounds.
int hyb_mode_from_ratio(double ratio);
// The output size class a frame belongs to, from the output height: 800, 1080 or 1200 (HYB_CLASS_NONE: another output size).
int hyb_class_from_height(unsigned out_height);
// The table's lines from the ini text; 0 = read, -1 = a bad line (with the line number in *badline)
int hyb_load_text(struct hyb_table* t, const char* text, int* badline);
// The backend a frame goes to: the table's line for its class and mode, else the default, else -1
int hyb_pick(const struct hyb_table* t, int cls, int mode);

#endif
