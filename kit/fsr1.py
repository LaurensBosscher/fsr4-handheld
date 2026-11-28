#!/usr/bin/env python3
"""FSR 1.0 (EASU then RCAS) as gamescope runs it for `--filter fsr`, in NumPy.

gamescope's FSR path is two compute passes:

* EASU: cs_easu.comp (FP32) or cs_easu_fp16.comp when the GPU has shaderFloat16
  (rendervulkan.cpp:980-989 selects on m_bSupportsFp16, set from Vulkan 1.2 shaderFloat16 +
  shaderInt16 at rendervulkan.cpp:533).  The shader calls FsrEasuF (ffx_fsr1.h:315) with
  constants from FsrEasuCon (ffx_fsr1.h:156), built in EasuPushData_t (rendervulkan.cpp:4039)
  with viewport == input size and output == the layer's integer size (rendervulkan.cpp:4517).
* RCAS: folded into the composite pass, cs_composite_rcas.comp:67 FsrRcasF (ffx_fsr1.h:684)
  with FsrRcasCon (ffx_fsr1.h:662) fed `nUpscaleSharpness / 10.0f` stops
  (rendervulkan.cpp:4533), i.e. GAMESCOPE_FSR_SHARPNESS/10 (main.cpp:319 sets the built-in
  default 2; the Ayaneo 2 has 1, so 0.1 stops there).

Colour space: both passes run on the sRGB-encoded values as stored.  The samplers are bound to
the raw view (`setTextureSrgb(0, true)`, rendervulkan.cpp:4511/4529, picks `srgbView()` at
rendervulkan.cpp:1814, and that view is created with `DRMFormatToVulkan(format, false)`
= VK_FORMAT_*_UNORM, i.e. no hardware sRGB decode: rendervulkan.cpp:2637-2656 and 2740-2750),
and `FsrRcasInputF` is empty (cs_composite_rcas.comp:44).  So the algorithm sees the 8-bit
sRGB-encoded values, which is also what FSR 1 documents as its input.  This module therefore works
on 0..1 values taken straight from an 8-bit PNG.

The EASU result is stored in an 8-bit ARGB8888 tmp image (rendervulkan.cpp:4503-4512) and read
back by RCAS, so values are quantised to 8 bits between the passes; `fsr1()` does the same.

Precision: arithmetic is float64 here; the shader's bit-trick approximations (APrxLoRcpF1,
APrxLoRsqF1, APrxMedRcpF1: ffx_a.h:1842-1845) are evaluated in float32 as the shader does.
`half=True` runs the FP16 variant (cs_easu_fp16.comp) with float16 arithmetic and ffx_a.h's AH1
tricks (ffx_a.h:1808-1820).

At 1:1 gamescope runs no FSR pass at all: useFSRLayer0 requires needsScaling
(steamcompmgr.cpp:3382-3384), so `fsr1()` returns its input unchanged when the sizes match.

Self-test: `python3 kit/fsr1.py --selftest` (constant, deringing clamp, RCAS 0 vs 2 stops, and a
pixel-by-pixel comparison against a scalar transliteration of the shaders).
"""
from __future__ import annotations

import math
import struct
import sys
import time

import numpy as np

FSR_RCAS_LIMIT = 0.25 - 1.0 / 16.0  # ffx_fsr1.h:654


# ---------------------------------------------------------------------------------------------
# ffx_a.h 32-bit approximations (ffx_a.h:1842-1845), on float32 bit patterns.
# ---------------------------------------------------------------------------------------------
def _aprx_lo_rcp(a):
    """APrxLoRcpF1: AF1_AU1(0x7ef07ebb - AU1_AF1(a))."""
    a = np.asarray(a)
    if a.dtype == np.float16:
        return (np.uint16(0x7784) - np.ascontiguousarray(a).view(np.uint16)).view(np.float16)
    a32 = np.ascontiguousarray(a, dtype=np.float32)
    return (np.uint32(0x7EF07EBB) - a32.view(np.uint32)).view(np.float32).astype(a.dtype, copy=False)


def _aprx_lo_rsq(a):
    """APrxLoRsqF1: AF1_AU1(0x5f347d74 - (AU1_AF1(a) >> 1))."""
    a = np.asarray(a)
    if a.dtype == np.float16:
        return (np.uint16(0x59A3) - (np.ascontiguousarray(a).view(np.uint16) >> np.uint16(1))).view(np.float16)
    a32 = np.ascontiguousarray(a, dtype=np.float32)
    return (np.uint32(0x5F347D74) - (a32.view(np.uint32) >> np.uint32(1))).view(np.float32).astype(a.dtype, copy=False)


def _aprx_med_rcp(a):
    """APrxMedRcpF1: b=0x7ef19fff-bits(a); b*(-b*a+2)."""
    a = np.asarray(a)
    if a.dtype == np.float16:
        b = (np.uint16(0x778D) - np.ascontiguousarray(a).view(np.uint16)).view(np.float16)
        return b * (-b * a + np.float16(2.0))
    a32 = np.ascontiguousarray(a, dtype=np.float32)
    b = (np.uint32(0x7EF19FFF) - a32.view(np.uint32)).view(np.float32)
    return (b * (-b * a32 + np.float32(2.0))).astype(a.dtype, copy=False)


def _f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _u32_bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def _u32_float(u):
    return struct.unpack("<f", struct.pack("<I", u & 0xFFFFFFFF))[0]


def _aprx_lo_rcp1(x):
    return _u32_float(0x7EF07EBB - _u32_bits(x))


def _aprx_lo_rsq1(x):
    return _u32_float(0x5F347D74 - (_u32_bits(x) >> 1))


def _aprx_med_rcp1(x):
    b = _u32_float(0x7EF19FFF - _u32_bits(x))
    return _f32(b * _f32(-b * x + 2.0))


# ---------------------------------------------------------------------------------------------
# EASU
# ---------------------------------------------------------------------------------------------
def _easu_con(width, height, out_width, out_height):
    """FsrEasuCon for viewport == input size (ffx_fsr1.h:156-179), constants as float32 as in C++."""
    f = np.float32
    inv_w = f(1.0) / f(out_width)
    inv_h = f(1.0) / f(out_height)
    return (float(f(width) * inv_w),
            float(f(height) * inv_h),
            float(f(f(0.5) * f(width) * inv_w) - f(0.5)),
            float(f(f(0.5) * f(height) * inv_h) - f(0.5)))


def easu(img, out_size, half=False):
    """EASU: one output pixel per call of FsrEasuF (ffx_fsr1.h:315-...), vectorised.

    img: (H, W, 3) float in 0..1, sRGB-encoded as sampled.  out_size: (height, width).
    half: run the FP16 variant cs_easu_fp16.comp (float16 arithmetic).
    """
    src = np.asarray(img, dtype=np.float64)
    if src.ndim != 3 or src.shape[2] != 3:
        raise ValueError("easu expects (H, W, 3)")
    height, width = src.shape[:2]
    out_height, out_width = int(out_size[0]), int(out_size[1])
    dt = np.float16 if half else np.float64
    one, zero = dt(1.0), dt(0.0)

    sx, sy, ox, oy = _easu_con(width, height, out_width, out_height)
    pp_x = np.arange(out_width, dtype=np.float64) * sx + ox
    pp_y = np.arange(out_height, dtype=np.float64) * sy + oy
    fp_x, fp_y = np.floor(pp_x), np.floor(pp_y)
    frac_x = (pp_x - fp_x).astype(dt)
    frac_y = (pp_y - fp_y).astype(dt)
    ix = fp_x.astype(np.int64)
    iy = fp_y.astype(np.int64)
    xcol = [np.clip(ix + d, 0, width - 1) for d in (-1, 0, 1, 2)]  # e/f, b/c/n/o, g/j, h/k/l

    src = src.astype(dt, copy=False)
    out = np.empty((out_height, out_width, 3), dtype=np.float64)
    # Row blocks keep the 12 taps x 3 channels of temporaries bounded.
    block = max(1, min(out_height, 131072 // max(out_width, 1)))
    for y0 in range(0, out_height, block):
        y1 = min(out_height, y0 + block)
        rows = [np.clip(iy[y0:y1] + d, 0, height - 1) for d in (-1, 0, 1, 2)]
        # The 12 taps of FsrEasuF, at their labelled positions around f (offset 0,0):
        #    b c
        #  e f g h
        #  i j k l
        #    n o
        b = src[np.ix_(rows[0], xcol[1])]
        c = src[np.ix_(rows[0], xcol[2])]
        e = src[np.ix_(rows[1], xcol[0])]
        f = src[np.ix_(rows[1], xcol[1])]
        g = src[np.ix_(rows[1], xcol[2])]
        h = src[np.ix_(rows[1], xcol[3])]
        i = src[np.ix_(rows[2], xcol[0])]
        j = src[np.ix_(rows[2], xcol[1])]
        k = src[np.ix_(rows[2], xcol[2])]
        l = src[np.ix_(rows[2], xcol[3])]
        n = src[np.ix_(rows[3], xcol[1])]
        o = src[np.ix_(rows[3], xcol[2])]

        def lum(t):  # bczzL = bczzB*0.5 + (bczzR*0.5 + bczzG)
            return t[..., 2] * dt(0.5) + (t[..., 0] * dt(0.5) + t[..., 1])

        px = frac_x[np.newaxis, :]
        py = frac_y[y0:y1, np.newaxis]

        # FsrEasuSetF's four bilinear-weighted gradient estimates.
        dir_x = np.zeros((y1 - y0, out_width), dtype=dt)
        dir_y = np.zeros_like(dir_x)
        length = np.zeros_like(dir_x)
        sets = (( (one - px) * (one - py), lum(b), lum(e), lum(f), lum(g), lum(j)),
                (px * (one - py),          lum(c), lum(f), lum(g), lum(h), lum(k)),
                ((one - px) * py,          lum(f), lum(i), lum(j), lum(k), lum(n)),
                (px * py,                  lum(g), lum(j), lum(k), lum(l), lum(o)))
        for w, la, lb, lc, ld, le in sets:
            dc = ld - lc
            cb = lc - lb
            len_x = _aprx_lo_rcp(np.maximum(np.abs(dc), np.abs(cb)))
            dir_x = dir_x + (ld - lb) * w
            len_x = np.clip(np.abs(ld - lb) * len_x, zero, one)
            length = length + (len_x * len_x) * w
            ec = le - lc
            ca = lc - la
            len_y = _aprx_lo_rcp(np.maximum(np.abs(ec), np.abs(ca)))
            dir_y = dir_y + (le - la) * w
            len_y = np.clip(np.abs(le - la) * len_y, zero, one)
            length = length + (len_y * len_y) * w

        # Normalise with the approximate rsq and clean up near zero (ffx_fsr1.h:...).
        dir_r = dir_x * dir_x + dir_y * dir_y
        zro = dir_r < dt(1.0 / 32768.0)
        dir_r = np.where(zro, one, _aprx_lo_rsq(dir_r))
        dir_x = np.where(zro, one, dir_x) * dir_r
        dir_y = dir_y * dir_r

        length = length * dt(0.5)
        length = length * length
        stretch = (dir_x * dir_x + dir_y * dir_y) * _aprx_lo_rcp(np.maximum(np.abs(dir_x), np.abs(dir_y)))
        len2_x = one + (stretch - one) * length
        len2_y = one + dt(-0.5) * length
        lob = dt(0.5) + (dt(0.21) - dt(0.5)) * length
        clp = _aprx_lo_rcp(lob)

        # FsrEasuTapF for the 12 taps, in the shader's order.
        acc = np.zeros((y1 - y0, out_width, 3), dtype=dt)
        wsum = np.zeros((y1 - y0, out_width), dtype=dt)
        taps = ((0, -1, b), (1, -1, c), (-1, 1, i), (0, 1, j), (0, 0, f), (-1, 0, e),
                (1, 1, k), (2, 1, l), (2, 0, h), (1, 0, g), (1, 2, o), (0, 2, n))
        for tx, ty, color in taps:
            off_x = dt(tx) - px
            off_y = dt(ty) - py
            vx = (off_x * dir_x + off_y * dir_y) * len2_x
            vy = (-off_x * dir_y + off_y * dir_x) * len2_y
            d2 = np.minimum(vx * vx + vy * vy, clp)
            wb = dt(0.4) * d2 - one
            wa = lob * d2 - one
            wb = dt(1.5625) * (wb * wb) - dt(0.5625)
            w = wb * (wa * wa)
            acc = acc + color * w[..., np.newaxis]
            wsum = wsum + w

        pix = acc * (one / wsum)[..., np.newaxis]
        min4 = np.minimum(np.minimum(f, g), np.minimum(j, k))
        max4 = np.maximum(np.maximum(f, g), np.maximum(j, k))
        pix = np.minimum(max4, np.maximum(min4, pix))
        out[y0:y1] = pix.astype(np.float64)
    return out


# ---------------------------------------------------------------------------------------------
# RCAS
# ---------------------------------------------------------------------------------------------
def _rcas_con(sharpness):
    """FsrRcasCon: con[0] = exp2(-sharpness), in float32 (ffx_fsr1.h:662-669)."""
    sharp = np.float32(sharpness)
    return float(np.exp2(np.float32(-sharp)))


def rcas(img, sharpness=0.1):
    """RCAS: FsrRcasF (ffx_fsr1.h:684-...), 32-bit path, noise removal off (no FSR_RCAS_DENOISE)."""
    src = np.asarray(img, dtype=np.float64)
    height, width = src.shape[:2]
    con = _rcas_con(sharpness)
    p = np.pad(src, ((1, 1), (1, 1), (0, 0)), mode="edge")  # texelFetch border: see the doc
    b = p[0:height, 1:width + 1]
    d = p[1:height + 1, 0:width]
    e = p[1:height + 1, 1:width + 1]
    f = p[1:height + 1, 2:width + 2]
    h = p[2:height + 2, 1:width + 1]

    mn4 = np.minimum(np.minimum(b, d), np.minimum(f, h))
    mx4 = np.maximum(np.maximum(b, d), np.maximum(f, h))
    with np.errstate(divide="ignore", invalid="ignore"):
        hit_min = np.minimum(mn4, e) * (1.0 / (4.0 * mx4))
        hit_max = (1.0 - np.maximum(mx4, e)) * (1.0 / (4.0 * mn4 - 4.0))
    lobe_rgb = np.fmax(-hit_min, hit_max)  # max(), NaN-safe like AMD's max on a 0/0
    lobe = np.maximum(lobe_rgb[..., 0], np.maximum(lobe_rgb[..., 1], lobe_rgb[..., 2]))
    lobe = np.maximum(-FSR_RCAS_LIMIT, np.minimum(lobe, 0.0)) * con
    rcp_l = _aprx_med_rcp(4.0 * lobe + 1.0)
    pix = (lobe[..., np.newaxis] * b + lobe[..., np.newaxis] * d
           + lobe[..., np.newaxis] * h + lobe[..., np.newaxis] * f + e) * rcp_l[..., np.newaxis]
    return pix


# ---------------------------------------------------------------------------------------------
# The gamescope FSR pipeline
# ---------------------------------------------------------------------------------------------
def fsr1(img, out_size, sharpness=0.1, half=False, quantise=True):
    """EASU to out_size, 8-bit round trip, RCAS at `sharpness` stops (RcasPushData_t)."""
    src = np.asarray(img, dtype=np.float64)
    if (src.shape[0], src.shape[1]) == (int(out_size[0]), int(out_size[1])):
        # No FSR at 1:1: useFSRLayer0 needs needsScaling (steamcompmgr.cpp:3382-3384).
        return src.copy()
    up = easu(src, out_size, half=half)
    if quantise:
        up = np.rint(np.clip(up, 0.0, 1.0) * 255.0) / 255.0  # 8-bit tmp image between the passes
    out = rcas(up, sharpness)
    if quantise:
        out = np.rint(np.clip(out, 0.0, 1.0) * 255.0) / 255.0  # 8-bit composite target
    return out


def upscale_uint8(rgb, out_size, sharpness=0.1, half=False):
    """fsr1() for an (H, W, 3) uint8 sRGB image; returns uint8 (and leaves 1:1 alone)."""
    a = np.asarray(rgb)
    if a.ndim != 3 or a.shape[2] != 3:
        raise ValueError("upscale_uint8 expects (H, W, 3)")
    out = fsr1(a.astype(np.float64) / 255.0, out_size, sharpness=sharpness, half=half)
    return np.rint(np.clip(out, 0.0, 1.0) * 255.0).astype(np.uint8)


# ---------------------------------------------------------------------------------------------
# Scalar reference: a direct transliteration of FsrEasuF and FsrRcasF, one pixel at a time.
# ---------------------------------------------------------------------------------------------
def _ref_px(src, x, y):
    height, width = src.shape[:2]
    return src[min(max(y, 0), height - 1), min(max(x, 0), width - 1)]


def ref_easu_pixel(src, ox, oy, con):
    sx, sy, offx, offy = con
    pp_x = ox * sx + offx
    pp_y = oy * sy + offy
    fp_x, fp_y = math.floor(pp_x), math.floor(pp_y)
    px, py = pp_x - fp_x, pp_y - fp_y
    taps = {}
    for name, tx, ty in (("b", 0, -1), ("c", 1, -1), ("e", -1, 0), ("f", 0, 0), ("g", 1, 0),
                         ("h", 2, 0), ("i", -1, 1), ("j", 0, 1), ("k", 1, 1), ("l", 2, 1),
                         ("n", 0, 2), ("o", 1, 2)):
        taps[name] = _ref_px(src, fp_x + tx, fp_y + ty)

    def lum(t):
        return t[2] * 0.5 + (t[0] * 0.5 + t[1])

    lv = {name: lum(t) for name, t in taps.items()}
    dir_x = dir_y = length = 0.0
    for w, la, lb, lc, ld, le in (((1.0 - px) * (1.0 - py), lv["b"], lv["e"], lv["f"], lv["g"], lv["j"]),
                                  (px * (1.0 - py), lv["c"], lv["f"], lv["g"], lv["h"], lv["k"]),
                                  ((1.0 - px) * py, lv["f"], lv["i"], lv["j"], lv["k"], lv["n"]),
                                  (px * py, lv["g"], lv["j"], lv["k"], lv["l"], lv["o"])):
        len_x = _aprx_lo_rcp1(max(abs(ld - lc), abs(lc - lb)))
        dir_x += (ld - lb) * w
        len_x = min(max(abs(ld - lb) * len_x, 0.0), 1.0)
        length += len_x * len_x * w
        len_y = _aprx_lo_rcp1(max(abs(le - lc), abs(lc - la)))
        dir_y += (le - la) * w
        len_y = min(max(abs(le - la) * len_y, 0.0), 1.0)
        length += len_y * len_y * w

    dir_r = dir_x * dir_x + dir_y * dir_y
    zro = dir_r < 1.0 / 32768.0
    dir_r = 1.0 if zro else _aprx_lo_rsq1(dir_r)
    dir_x = (1.0 if zro else dir_x) * dir_r
    dir_y = dir_y * dir_r
    length = (length * 0.5) ** 2
    stretch = (dir_x * dir_x + dir_y * dir_y) * _aprx_lo_rcp1(max(abs(dir_x), abs(dir_y)))
    len2_x = 1.0 + (stretch - 1.0) * length
    len2_y = 1.0 - 0.5 * length
    lob = 0.5 + (0.21 - 0.5) * length
    clp = _aprx_lo_rcp1(lob)

    acc = [0.0, 0.0, 0.0]
    wsum = 0.0
    for tx, ty, name in ((0, -1, "b"), (1, -1, "c"), (-1, 1, "i"), (0, 1, "j"), (0, 0, "f"),
                         (-1, 0, "e"), (1, 1, "k"), (2, 1, "l"), (2, 0, "h"), (1, 0, "g"),
                         (1, 2, "o"), (0, 2, "n")):
        off_x, off_y = tx - px, ty - py
        vx = (off_x * dir_x + off_y * dir_y) * len2_x
        vy = (-off_x * dir_y + off_y * dir_x) * len2_y
        d2 = min(vx * vx + vy * vy, clp)
        wb = 0.4 * d2 - 1.0
        wa = lob * d2 - 1.0
        wb = 1.5625 * (wb * wb) - 0.5625
        w = wb * (wa * wa)
        for ch in range(3):
            acc[ch] += taps[name][ch] * w
        wsum += w
    pix = []
    for ch in range(3):
        near = (taps["f"][ch], taps["g"][ch], taps["j"][ch], taps["k"][ch])
        pix.append(min(max(near), max(min(near), acc[ch] / wsum)))
    return pix


def ref_rcas_pixel(src, x, y, con):
    b, d, e, f, h = (_ref_px(src, x, y - 1), _ref_px(src, x - 1, y), _ref_px(src, x, y),
                     _ref_px(src, x + 1, y), _ref_px(src, x, y + 1))
    mn4 = [min(b[ch], d[ch], f[ch], h[ch]) for ch in range(3)]
    mx4 = [max(b[ch], d[ch], f[ch], h[ch]) for ch in range(3)]
    lobe_rgb = []
    for ch in range(3):
        hit_min = min(mn4[ch], e[ch]) * _f32(1.0 / _f32(4.0 * mx4[ch])) if mx4[ch] else math.nan
        hit_max = _f32(1.0 - max(mx4[ch], e[ch])) * _f32(1.0 / _f32(4.0 * mn4[ch] - 4.0))
        lobe_rgb.append(_ref_max(-hit_min, hit_max))
    lobe = max(-FSR_RCAS_LIMIT, min(max(lobe_rgb), 0.0)) * con
    rcp_l = _aprx_med_rcp1(4.0 * lobe + 1.0)
    return [(lobe * b[ch] + lobe * d[ch] + lobe * h[ch] + lobe * f[ch] + e[ch]) * rcp_l
            for ch in range(3)]


def _ref_max(a, b):
    """GLSL max(a, b) as AMD's max.f32 behaves with one NaN operand: return the other operand."""
    if math.isnan(a):
        return b
    if math.isnan(b):
        return a
    return a if a > b else b


def ref_easu(src, out_size):
    con = _easu_con(src.shape[1], src.shape[0], int(out_size[1]), int(out_size[0]))
    out = np.empty((int(out_size[0]), int(out_size[1]), 3))
    for y in range(out.shape[0]):
        for x in range(out.shape[1]):
            out[y, x] = ref_easu_pixel(src, x, y, con)
    return out


def ref_rcas(src, sharpness=0.1):
    con = _rcas_con(sharpness)
    out = np.empty_like(src)
    for y in range(src.shape[0]):
        for x in range(src.shape[1]):
            out[y, x] = ref_rcas_pixel(src, x, y, con)
    return out


# ---------------------------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------------------------
def _selftest():
    rng = np.random.default_rng(7)

    # (a) constant image -> constant, through the whole pipeline.  EASU's deringing clamp makes
    # EASU exact on a constant; RCAS at a few stops is an exact identity in exact arithmetic and
    # keeps every 8-bit level within rounding (the medium-precision rcp is the only deviation).
    worst = 0.0
    for k in range(256):
        flat = np.full((24, 31, 3), k / 255.0)
        if float(np.abs(easu(flat, (37, 47)) - k / 255.0).max()) != 0.0:
            raise AssertionError(f"EASU not exact on constant {k}")
        out = fsr1(flat, (37, 47))
        assert float(np.abs(out - out[0, 0, 0]).max()) == 0.0, f"constant {k} not uniform"
        worst = max(worst, float(np.abs(out - k / 255.0).max()))
    assert worst <= 0.5 / 255.0, worst
    print(f"(a) constant 0..255: EASU exact, RCAS uniform, max level change {worst * 255:.2f}/255")

    # (b) EASU's deringing clamp: inside the min/max of the four nearest input texels f,g,j,k.
    yy, xx = np.mgrid[0:33, 0:41]
    ramp = np.stack([xx / 40.0, yy / 32.0, (xx + yy) / 72.0], axis=-1)
    ramp = 0.1 + 0.8 * ramp  # smooth, non-degenerate
    out = easu(ramp, (57, 71))
    sx, sy, ox, oy = _easu_con(41, 33, 71, 57)
    worst_lo = worst_hi = 0.0
    for oy_i in range(57):
        fy = math.floor(oy_i * sy + oy)
        for ox_i in range(71):
            fx = math.floor(ox_i * sx + ox)
            near = np.stack([ramp[min(max(fy + dy, 0), 32), min(max(fx + dx, 0), 40)]
                             for dy, dx in ((0, 0), (0, 1), (1, 0), (1, 1))])
            worst_lo = max(worst_lo, float((near.min(axis=0) - out[oy_i, ox_i]).max()))
            worst_hi = max(worst_hi, float((out[oy_i, ox_i] - near.max(axis=0)).max()))
    assert worst_lo <= 1e-9 and worst_hi <= 1e-9, (worst_lo, worst_hi)
    print(f"(b) EASU gradient dering: max below local min {worst_lo:.2e}, above local max {worst_hi:.2e}")

    # (c) RCAS 0 stops vs 2 stops on an edge: sharper (more undershoot) vs nearly identity.
    ramp = np.clip((np.arange(24) - 10.5) / 3.0, 0.0, 1.0) * 0.6 + 0.2
    edge = np.repeat(np.repeat(ramp[np.newaxis, :, np.newaxis], 24, axis=0), 3, axis=2)
    out0 = rcas(edge, 0.0)
    out2 = rcas(edge, 2.0)
    d0 = float(np.abs(out0 - edge).max())
    d2 = float(np.abs(out2 - edge).max())
    assert d0 > 3 * d2 and d2 < 0.05, (d0, d2)
    flat = np.full((8, 8, 3), 0.3)
    flat_err = max(float(np.abs(rcas(flat, 0.0) - flat).max()),
                   float(np.abs(rcas(flat, 2.0) - flat).max()))
    # RCAS's resolve uses APrxMedRcpF1 (ffx_fsr1.h:766), so even a flat image is only exact up
    # to that approximation (~0.3% at 0 stops; below one 8-bit level at 0.1 stops).
    assert flat_err < 1.5 / 255.0, flat_err
    print(f"(c) RCAS edge: max |out-in| 0 stops {d0:.4f} vs 2 stops {d2:.4f}; "
          f"flat input moved by {flat_err * 255:.3f}/255")

    # (d) vectorised vs the scalar transliteration of the shaders, on a small random image.
    small = rng.random((13, 17, 3))
    ref = ref_easu(small, (23, 29))
    vec = easu(small, (23, 29))
    err_e = float(np.abs(ref - vec).max())
    ref_r = ref_rcas(small, 0.1)
    vec_r = rcas(small, 0.1)
    err_r = float(np.abs(ref_r - vec_r).max())
    assert err_e < 1e-5 and err_r < 1e-5, (err_e, err_r)
    print(f"(d) vs scalar reference: EASU max |diff| {err_e:.2e}, RCAS {err_r:.2e}")

    # The panel case: 1280x800 -> 1920x1200 (thin lines over a checker, like the kit scene), and
    # the FP16 variant's distance from FP32.
    yy, xx = np.mgrid[0:800, 0:1280]
    base = 0.35 + 0.15 * (((xx // 4 + yy // 4) % 2) == 0)
    img = np.repeat((base + 0.4 * (((xx % 16) < 1) | ((yy % 16) < 1)))[..., np.newaxis], 3, axis=2)
    img = np.clip(img, 0.0, 1.0)
    t0 = time.perf_counter()
    out = fsr1(img, (1200, 1920))
    secs = time.perf_counter() - t0
    assert out.shape == (1200, 1920, 3) and np.isfinite(out).all()
    t1 = time.perf_counter()
    half_out = fsr1(img, (1200, 1920), half=True)
    half_secs = time.perf_counter() - t1
    delta = np.abs(out - half_out) * 255.0
    assert secs < 60.0
    print(f"1280x800 -> 1920x1200: {secs:.2f} s fp32, {half_secs:.2f} s fp16; "
          f"|fp32-fp16| max {delta.max():.1f}/255, mean {delta.mean():.2f}/255")
    assert fsr1(img[:64, :64], (64, 64)).shape == (64, 64, 3)
    print("selftest passed")


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        _selftest()
    else:
        sys.exit(__doc__)
