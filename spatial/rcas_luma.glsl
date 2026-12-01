// Five-tap luma-only detail boost in display-encoded SDR.
vec3 spatialLumaSharpen(sampler2D image, ivec2 p, ivec2 last, float gain) {
    const vec3 y709 = vec3(0.2126, 0.7152, 0.0722);
    vec3 center = texelFetch(image, p, 0).rgb;
    float y = dot(center, y709);
    float b = dot(texelFetch(image, ivec2(p.x, max(p.y - 1, 0)), 0).rgb, y709);
    float d = dot(texelFetch(image, ivec2(max(p.x - 1, 0), p.y), 0).rgb, y709);
    float f = dot(texelFetch(image, ivec2(min(p.x + 1, last.x), p.y), 0).rgb, y709);
    float h = dot(texelFetch(image, ivec2(p.x, min(p.y + 1, last.y)), 0).rgb, y709);
    float below = min(0.0, min(min(b, d), min(f, h)) - y);
    float above = max(0.0, max(max(b, d), max(f, h)) - y);
    float margin = min(0.025, (above - below) * 0.0625);
    float dx = y - (d+f)*0.5, dy = y - (b+h)*0.5;
    float band = (dx+dy)*0.5;
#ifdef RCAS_DIRECTIONAL
    float gx = abs(f-d), gy = abs(h-b);
    float total = gx+gy;
    float confidence = smoothstep(0.15, 0.80, abs(gx-gy)/max(total, 1e-6))
                     * smoothstep(0.008, 0.045, total);
    // Apply the high-pass across the edge, not along it. Ambiguous fine patterns
    // get a gentler boost without a hard direction switch between frames.
    band = mix(band*0.60, mix(dy, dx, gx/max(total, 1e-6)), confidence);
#endif
    float detail = band * gain;
    // Clip the common RGB delta rather than channels independently to preserve chroma.
    float low = max(below - margin, -min(min(center.r, center.g), center.b));
    float high = min(above + margin, 1.0 - max(max(center.r, center.g), center.b));
    return center + clamp(detail, low, high);
}
