#ifndef EG_COMMON_INCLUDED
#define EG_COMMON_INCLUDED

// Globals driven by Elderglen.Render.WorldLighting / WindField every frame.
float4 _EGWind;          // xy: direction (xz plane), z: strength, w: speed
float4 _EGPlayerPos;     // xyz: hero position, w: bend radius
float4 _EGFogColor;      // rgb: fog colour, a: max opacity
float4 _EGFogParams;     // x: density, y: height falloff, z: base height, w: start distance
float4 _EGSunDir;        // xyz: direction TO the sun, w: sun scatter strength
float4 _EGSunColor;      // rgb: sun colour (inscatter)
float4 _EGClouds;        // x: shadow strength (0 = none), y: scale (1/m), z: scroll speed, w: coverage threshold

float EGHash(float2 p)
{
    p = frac(p * float2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return frac(p.x * p.y);
}

float EGNoise(float2 p)
{
    float2 i = floor(p);
    float2 f = frac(p);
    float2 u = f * f * (3.0 - 2.0 * f);
    float a = EGHash(i);
    float b = EGHash(i + float2(1, 0));
    float c = EGHash(i + float2(0, 1));
    float d = EGHash(i + float2(1, 1));
    return lerp(lerp(a, b, u.x), lerp(c, d, u.x), u.y);
}

// Soft shadows of drifting clouds over the land (1 = sunlit, lower = under a cloud).
half EGCloudShadow(float3 posWS)
{
    if (_EGClouds.x <= 0.001) return 1;
    float2 p = posWS.xz * _EGClouds.y + _EGWind.xy * (_Time.y * _EGClouds.z);
    float n = EGNoise(p) * 0.55 + EGNoise(p * 2.1 + 3.7) * 0.3 + EGNoise(p * 4.3 + 9.1) * 0.15;
    half c = smoothstep(_EGClouds.w - 0.1, _EGClouds.w + 0.2, n);
    return 1 - c * _EGClouds.x;
}

// Sway for foliage. weight: 0 at root, 1 at tips (vertex colour R); phase: vertex colour G; flutter: vertex colour B.
float3 EGWindOffset(float3 posWS, float weight, float phase, float flutter, float strength)
{
    float t = _Time.y * max(_EGWind.w, 0.01);
    float2 dir = _EGWind.xy;
    float s = _EGWind.z * strength;
    float ph = phase * 6.2831 + dot(posWS.xz, float2(0.061, 0.043));
    float gust = EGNoise(posWS.xz * 0.025 - dir * t * 0.35);
    gust = 0.35 + gust * gust * 1.4;
    float sway = (sin(t * 1.1 + ph) * 0.65 + sin(t * 2.7 + ph * 1.9) * 0.2) * gust;
    float3 o = float3(dir.x, 0, dir.y) * (sway + 0.35 * gust) * weight * s;
    o.y -= abs(sway) * weight * s * 0.25;
    float fl = sin(t * 11.0 + ph * 17.0 + posWS.y * 4.0) + sin(t * 7.3 + ph * 5.0);
    o += float3(0.6, 1.0, 0.6) * fl * flutter * s * 0.025 * gust;
    return o;
}

// Analytic exponential height fog with sun inscattering (Quilez). Returns rgb fog colour, a = amount.
half4 EGFog(float3 positionWS, float3 cameraWS)
{
    float3 d = positionWS - cameraWS;
    float dist = length(d);
    float3 dir = d / max(dist, 1e-4);
    float density = _EGFogParams.x;
    float falloff = max(_EGFogParams.y, 1e-4);
    float baseH = _EGFogParams.z;
    float start = _EGFogParams.w;
    float eff = max(dist - start, 0.0);
    float camH = cameraWS.y - baseH;
    float dy = dir.y * falloff * eff;
    float integral = abs(dy) > 1e-4 ? (1.0 - exp(-dy)) / dy : 1.0;
    float amount = 1.0 - exp(-density * exp(-falloff * camH) * eff * integral);
    amount = saturate(amount) * _EGFogColor.a;
    float sun = pow(saturate(dot(dir, _EGSunDir.xyz)), 6.0) * _EGSunDir.w;
    half3 col = lerp(_EGFogColor.rgb, _EGSunColor.rgb, saturate(sun));
    return half4(col, amount);
}

#endif
