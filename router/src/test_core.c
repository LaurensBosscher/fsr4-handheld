// SPDX-License-Identifier: GPL-2.0-or-later
// test_core.c: the routing decision of the hybrid upscaler, checked natively (cc -o test_core test_core.c hybrid_core.c && ./test_core)
// The cases are the kit's targets and the presets' real render sizes, plus the ini lines that must be refused.
#include "hybrid_core.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

static int fails;
#define CHECK(cond) do { if (!(cond)) { printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); ++fails; } } while (0)

static const char* ini =
    "# hybrid FSR 4: which backend runs which target\n"
    "[backends]\n"
    "lite      = lite\n"
    "lite-lossy = 4.1.2l-lossy\n"
    "full      = full\n"
    "hlx       = hlx-fsr4\n"
    "hlxd-r14  = ngx:fsr4-hybrid\\hlxd-r14\n"
    "\n"
    "[routes]\n"
    " 800-B  = lite-lossy\n"
    "800-P = lite-lossy\n"
    "800-UP = hlx\n"
    "1080-B = lite-lossy\n"
    "1080-P = lite-lossy\n"
    "1080-UP = hlx\n"
    "1200-B = lite-lossy\n"
    "1200-P = lite-lossy\n"
    "1200-UP = hlx\n"
    "default = full\n";

// the kit's --handheld sizes: output, render (the macro in fsr4time.c holds the same nine)
static const struct { unsigned ow, oh, rw, rh; int mode; int cls; const char* want; } targets[] = {
    {1920, 1200, 1130, 706, HYB_B, HYB_CLASS_1200, "lite-lossy"},
    {1920, 1200, 960, 600, HYB_P, HYB_CLASS_1200, "lite-lossy"},
    {1920, 1200, 640, 400, HYB_UP, HYB_CLASS_1200, "hlx"},
    {1920, 1080, 1130, 636, HYB_B, HYB_CLASS_1080, "lite-lossy"},
    {1920, 1080, 960, 540, HYB_P, HYB_CLASS_1080, "lite-lossy"},
    {1920, 1080, 640, 360, HYB_UP, HYB_CLASS_1080, "hlx"},
    {1280, 800, 754, 472, HYB_B, HYB_CLASS_800, "lite-lossy"},
    {1280, 800, 640, 400, HYB_P, HYB_CLASS_800, "lite-lossy"},
    {1280, 800, 428, 268, HYB_UP, HYB_CLASS_800, "hlx"}};

int main(void) {
    struct hyb_table t;
    int badline = 0;
    CHECK(hyb_load_text(&t, ini, &badline) == 0);
    CHECK(t.nbackends == 5);
    CHECK(t.backends[4].kind == HYB_BACKEND_NGX);
    CHECK(!strcmp(t.backends[4].folder, "fsr4-hybrid\\hlxd-r14"));
    CHECK(t.backends[0].kind == HYB_BACKEND_FFX);
    printf("%-10s %-5s %-6s -> %s\n", "output", "class", "mode", "backend");
    for (size_t i = 0; i < sizeof(targets) / sizeof(*targets); ++i) {
        const double ratio = (double)targets[i].ow / (double)targets[i].rw;      // upscale width / render width, as the game passes them
        const int mode = hyb_mode_from_ratio(ratio);
        const int cls = hyb_class_from_height(targets[i].oh);
        const int b = hyb_pick(&t, cls, mode);
        printf("%ux%-5u %-5d %-6d -> %s (ratio %.2f)\n", targets[i].ow, targets[i].oh, cls, mode, b >= 0 ? t.backends[b].name : "-", ratio);
        CHECK(mode == targets[i].mode);
        CHECK(cls == targets[i].cls);
        CHECK(b >= 0 && !strcmp(t.backends[b].name, targets[i].want));
    }

    // a 768p or 900p screen is the 800p class's, and every other output size goes to the default
    {
        const unsigned others[][2] = {{2560, 1440}, {3840, 2160}, {2560, 1600}};
        for (size_t i = 0; i < 3; ++i) {
            const int cls = hyb_class_from_height(others[i][1]);
            CHECK(cls == HYB_CLASS_NONE);
            for (int m = 0; m < HYB_MODES; ++m) {
                const int b = hyb_pick(&t, cls, m);
                CHECK(b >= 0 && !strcmp(t.backends[b].name, "full"));
            }
        }
    }
    // the presets' real ratios stay on their side of the bounds the mode is read with
    {
        CHECK(hyb_mode_from_ratio(1920.0 / 1130.0) == HYB_B);      // Balanced 1.70
        CHECK(hyb_mode_from_ratio(1.5) == HYB_B);                  // Quality 1.50
        CHECK(hyb_mode_from_ratio(2.0) == HYB_P);                  // Performance
        CHECK(hyb_mode_from_ratio(2560.0 / 1280.0) == HYB_P);
        CHECK(hyb_mode_from_ratio(3.0) == HYB_UP);                 // Ultra Performance
        CHECK(hyb_mode_from_ratio(1280.0 / 428.0) == HYB_UP);
    }
    // an "ngx:" backend line selects the NGX kind and keeps the folder after the prefix; a route can name it
    {
        struct hyb_table g;
        CHECK(hyb_load_text(&g, "[backends]\nhlxd-r14 = ngx:fsr4-hybrid\\hlxd-r14\nlite = lite\n[routes]\n1080-B = hlxd-r14\ndefault = lite\n", &badline) == 0);
        CHECK(g.nbackends == 2);
        CHECK(g.backends[0].kind == HYB_BACKEND_NGX);
        CHECK(!strcmp(g.backends[0].folder, "fsr4-hybrid\\hlxd-r14"));
        CHECK(g.backends[1].kind == HYB_BACKEND_FFX);
        CHECK(hyb_pick(&g, HYB_CLASS_1080, HYB_B) == 0);
        CHECK(hyb_pick(&g, HYB_CLASS_800, HYB_P) == 1);
        CHECK(hyb_load_text(&g, "[backends]\nx = ngx:\n", &badline) != 0);          // an empty folder
        CHECK(hyb_load_text(&g, "[backends]\nx = ngx:..\\y\n", &badline) != 0);     // a folder that leaves the upscaler's
        CHECK(hyb_load_text(&g, "[backends]\nx = ngx:\"a\"\n", &badline) != 0);     // a quoted folder
    }
    // a class with no line falls back; no line and no default: nothing
    {
        struct hyb_table u;
        CHECK(hyb_load_text(&u, "[backends]\na = a\n[an unknown section]\n", &badline) == 0);      // an empty unknown section is ignored
        CHECK(hyb_load_text(&u, "[backends]\na = a\n[an unknown section]\n1080-B = a\n", &badline) != 0);      // its lines are not
        CHECK(hyb_load_text(&u, "[backends]\na = a\n[routes]\n1080-B = missing\n", &badline) != 0);
        CHECK(hyb_load_text(&u, "[backends]\na = a\n[routes]\ndefault = a\n", &badline) == 0);
        CHECK(hyb_pick(&u, HYB_CLASS_800, HYB_UP) == 0);
        CHECK(hyb_load_text(&u, "[backends]\na = a\n[routes]\n800-B = a\n", &badline) == 0);
        CHECK(hyb_pick(&u, HYB_CLASS_800, HYB_UP) == -1);      // no line for 800-UP and no default
        CHECK(hyb_load_text(&u, "1080-B = a\n", &badline) != 0);      // a line before any section
        CHECK(hyb_load_text(&u, "[backends]\na = ..\\x\n", &badline) != 0);      // a folder that leaves the upscaler's folder
    }
    printf(fails ? "%d check(s) failed\n" : "all checks passed\n", fails);
    return fails ? 1 : 0;
}
