// Fused SMAA 2.8 neighbourhood blending for the 1.5x Cross12 scale pass.
//
// scale.comp declares binding 0 (src, AA-resolution color) before including
// this header; binding 3 (the AA-resolution image the SMAA weights pass
// produced) is declared here.
//
// Layout: one workgroup writes a 24x24 output tile. The scale is exactly 1.5x
// with a 3-phase Cross12 base, so 24 = 8 cells is phase aligned and every 4x4
// tensor tap of an output pixel in the tile lies inside the 20x20 source window
// [outputOrigin/3*2 - 2, +19]. The 64 lanes stage the upstream neighbourhood-
// blend value of all 400 window texels cooperatively, clamping to the image
// exactly as scale.comp's texelFetch clamp would have read the unfused blend
// target. fusedFetch() maps an unclamped virtual source coordinate into that
// window.
//
// LDS representation: one packed uint per texel (packUnorm4x8), i.e. the same
// RGBA8 quantization the unfused blend target applies. The blend is evaluated
// once per texel. Storing per-texel blend operands instead would need several
// times the LDS (each staged texel is fetched by up to four output pixels) and
// would repeat the mix in fusedFetch without gaining anything.

#ifndef SMAA_BLEND_TILE_INCLUDED
#define SMAA_BLEND_TILE_INCLUDED

layout(binding=3) uniform sampler2D blendWeights;

#ifndef SMAA_GLSL_4
#define SMAA_GLSL_4 1
#endif
#if !defined(SMAA_PRESET_LOW) && !defined(SMAA_PRESET_MEDIUM) && \
    !defined(SMAA_PRESET_HIGH) && !defined(SMAA_PRESET_ULTRA)
#define SMAA_PRESET_HIGH 1
#endif
#ifdef SMAA_BLEND_GUIDANCE
float smaaActivity;
#endif
// Neighbourhood blending only needs the metrics of the resolution the weights
// pass ran at, which is the scale pass's input resolution.
vec4 smaaMetrics;
#define SMAA_RT_METRICS smaaMetrics
#include "SMAA.hlsl"

// SMAA.hlsl installs HLSL-style aliases. Keep them from leaking into the rest
// of scale.comp when this header is included mid-file.
#undef float2
#undef float3
#undef float4
#undef int2
#undef int3
#undef int4
#undef bool2
#undef bool3
#undef bool4
#undef mad
#undef saturate
#undef lerp
#undef SMAA_RT_METRICS

// 20x20 blended source texels per 24x24 output tile, one packed RGBA8 per texel.
shared uint blendTile[20*20];
ivec2 blendTileOrigin;

// Call from every invocation of a 64-wide workgroup before any fusedFetch. The
// single barrier at the end publishes the staged window.
void fusedBlendTile(ivec2 outputOrigin, ivec2 inputSize) {
    // 24 is a multiple of 3, so this is exact and the same for every lane.
    blendTileOrigin = outputOrigin / 3 * 2 - 2;
    smaaMetrics = vec4(1.0 / vec2(inputSize), vec2(inputSize));
    ivec2 last = inputSize - 1;
    for (uint n = gl_LocalInvocationIndex; n < 400u; n += gl_WorkGroupSize.x) {
        ivec2 q = ivec2(int(n) % 20, int(n) / 20);
        ivec2 g = clamp(blendTileOrigin + q, ivec2(0), last);
        vec2 uv = (vec2(g) + 0.5) * smaaMetrics.xy;
        vec4 offset;
        SMAANeighborhoodBlendingVS(uv, offset);
        vec3 rgb = SMAANeighborhoodBlendingPS(uv, offset, src, blendWeights).rgb;
        // packUnorm4x8 clamps and rounds like the RGBA8 blend target write.
        blendTile[n] = packUnorm4x8(vec4(rgb, 1.0));
    }
    barrier();
}

vec3 fusedFetch(ivec2 p) {
    // p is a virtual coordinate: the staging loop already clamped the image.
    ivec2 q = p - blendTileOrigin;
    return unpackUnorm4x8(blendTile[q.y * 20 + q.x]).rgb;
}

#endif
