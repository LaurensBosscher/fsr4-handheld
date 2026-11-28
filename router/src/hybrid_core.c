// SPDX-License-Identifier: GPL-2.0-or-later
// hybrid_core.c: see hybrid_core.h. Plain C, no Windows calls.
#include "hybrid_core.h"

#include <stdlib.h>
#include <string.h>

int hyb_mode_from_ratio(double ratio) {
    if (ratio < 1.85) return HYB_B;      // 1.7 Balanced (and 1.5 Quality)
    if (ratio < 2.5) return HYB_P;       // 2.0 Performance
    return HYB_UP;                       // 3.0 Ultra Performance
}

int hyb_class_from_height(unsigned out_height) {
    if (out_height < 1000) return HYB_CLASS_800;
    if (out_height < 1160) return HYB_CLASS_1080;
    if (out_height <= 1290) return HYB_CLASS_1200;
    return HYB_CLASS_NONE;
}

static int backend_of(const struct hyb_table* t, const char* name) {
    for (int i = 0; i < t->nbackends; ++i)
        if (!strcmp(t->backends[i].name, name)) return i;
    return -1;
}

static void copy_field(char* dst, size_t n, const char* src) {
    size_t k = strlen(src);
    if (k >= n) k = n - 1;
    memcpy(dst, src, k);
    dst[k] = 0;
}

static char* trim(char* s) {
    while (*s == ' ' || *s == '\t') ++s;
    char* e = s + strlen(s);
    while (e > s && (e[-1] == ' ' || e[-1] == '\t' || e[-1] == '\r' || e[-1] == '\n')) --e;
    *e = 0;
    return s;
}

// "800-B", "1080-P", "1200-UP": the class and mode a route line is for
static int parse_route_key(const char* key, int* cls, int* mode) {
    int c;
    if (!strncmp(key, "800-", 4)) c = HYB_CLASS_800;
    else if (!strncmp(key, "1080-", 5)) c = HYB_CLASS_1080;
    else if (!strncmp(key, "1200-", 5)) c = HYB_CLASS_1200;
    else return 0;
    const char* m = strchr(key, '-') + 1;
    int d;
    if (!strcmp(m, "B")) d = HYB_B;
    else if (!strcmp(m, "P")) d = HYB_P;
    else if (!strcmp(m, "UP")) d = HYB_UP;
    else return 0;
    *cls = c;
    *mode = d;
    return 1;
}

int hyb_load_text(struct hyb_table* t, const char* text, int* badline) {
    memset(t, 0, sizeof(*t));
    t->fallback = -1;
    for (int c = 0; c < HYB_CLASSES; ++c)
        for (int m = 0; m < HYB_MODES; ++m) t->route[c][m] = -1;
    enum { SEC_NONE, SEC_BACKENDS, SEC_ROUTES } sec = SEC_NONE;
    int line_no = 0;
    const char* p = text;
    char line[HYB_PATH + HYB_NAME + 16];
    while (*p) {
        ++line_no;
        const char* e = strchr(p, '\n');
        const size_t len = e ? (size_t)(e - p) : strlen(p);
        if (len >= sizeof(line)) { if (badline) *badline = line_no; return -1; }
        memcpy(line, p, len);
        line[len] = 0;
        p = e ? e + 1 : p + len;
        char* s = trim(line);
        if (!*s || *s == '#' || *s == ';') continue;
        if (*s == '[') {
            char* close = strchr(s, ']');
            if (!close) { if (badline) *badline = line_no; return -1; }
            *close = 0;
            const char* name = trim(s + 1);
            sec = !strcmp(name, "backends") ? SEC_BACKENDS : !strcmp(name, "routes") ? SEC_ROUTES : SEC_NONE;
            continue;
        }
        char* eq = strchr(s, '=');
        if (!eq) { if (badline) *badline = line_no; return -1; }
        *eq = 0;
        char* key = trim(s);
        char* val = trim(eq + 1);
        if (!*key || !*val) { if (badline) *badline = line_no; return -1; }
        if (sec == SEC_BACKENDS) {
            int kind = HYB_BACKEND_FFX;
            const char* folder = val;
            if (!strncmp(val, "ngx:", 4)) { kind = HYB_BACKEND_NGX; folder = val + 4; }
            if (!*folder || strpbrk(key, " \\/:") || strpbrk(folder, "\"") || !strcmp(folder, ".") || !strncmp(folder, "..", 2)) {
                if (badline) *badline = line_no;
                return -1;
            }
            int i = backend_of(t, key);
            if (i < 0) {
                if (t->nbackends == HYB_MAX_BACKENDS) { if (badline) *badline = line_no; return -1; }
                i = t->nbackends++;
                copy_field(t->backends[i].name, sizeof(t->backends[i].name), key);
            }
            copy_field(t->backends[i].folder, sizeof(t->backends[i].folder), folder);
            t->backends[i].kind = kind;
        } else if (sec == SEC_ROUTES) {
            const int b = backend_of(t, val);
            if (b < 0) { if (badline) *badline = line_no; return -1; }      // a route to a backend [backends] does not list
            int cls, mode;
            if (!strcmp(key, "default")) t->fallback = b;
            else if (parse_route_key(key, &cls, &mode)) t->route[cls][mode] = b;
            else { if (badline) *badline = line_no; return -1; }
        } else { if (badline) *badline = line_no; return -1; }      // a line before any section
    }
    return 0;
}

int hyb_pick(const struct hyb_table* t, int cls, int mode) {
    if (cls >= 0 && mode >= 0 && t->route[cls][mode] >= 0) return t->route[cls][mode];
    return t->fallback;
}
