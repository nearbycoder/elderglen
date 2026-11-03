// Instanced meadow grass: painted card tufts (the GrassCards atlas) drawn with Graphics.RenderMeshPrimitives.
// Mesh: three crossed cards; vertex colour R = height (0 root .. 1 tip), G = per-card random; uv 0..1 within a cell.
// Per-instance data in _Instances: posScale (xyz root, w height mult), data (x yaw, y colour rnd, z width, w dryness),
// extra (x atlas cell 0..3, y tint variation, z unused, w flower 0/1).
Shader "Elderglen/Grass"
{
    Properties
    {
        _MainTex ("Card atlas (RGBA)", 2D) = "white" {}
        _RootTint ("Root tint", Color) = (0.6,0.66,0.48,1)
        _TipTint ("Tip tint", Color) = (1.02,1.02,0.92,1)
        _DryTint ("Dry tint", Color) = (1.08,0.98,0.68,1)
        _Height ("Height scale", Float) = 1
        _Translucency ("Translucency", Float) = 0.6
        _Bend ("Wind bend", Float) = 0.6
        _Cutoff ("Alpha clip", Range(0,1)) = 0.42
    }
    SubShader
    {
        Tags { "RenderType"="TransparentCutout" "RenderPipeline"="UniversalPipeline" "Queue"="AlphaTest+10" }
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode"="UniversalForward" }
            Cull Off
            AlphaToMask On
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "EGCommon.hlsl"

            struct GrassInstance { float4 posScale; float4 data; float4 extra; };
            StructuredBuffer<GrassInstance> _Instances;
            float4 _GrassFade; // x: fade start distance, y: fade end distance

            TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);
            CBUFFER_START(UnityPerMaterial)
                half4 _RootTint; half4 _TipTint; half4 _DryTint;
                float _Height; half _Translucency; half _Bend; half _Cutoff;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float2 uv : TEXCOORD0; half4 color : COLOR; };
            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                half3 normalWS : TEXCOORD1;
                half4 data : TEXCOORD2;  // x height, y colour rnd, z dry, w tint variation
                float2 uv : TEXCOORD3;
            };

            Varyings Vert(Attributes v, uint id : SV_InstanceID)
            {
                GrassInstance g = _Instances[id];
                float s, c; sincos(g.data.x, s, c);
                float3 lp = v.positionOS.xyz;
                lp.xz *= g.data.z;
                lp.y *= g.posScale.w * _Height;
                float3 p = float3(lp.x * c - lp.z * s, lp.y, lp.x * s + lp.z * c);
                float3 root = g.posScale.xyz;
                float3 wp = root + p;
                float h = v.color.r;

                // distance shrink (far tufts sink into the ground instead of popping)
                float dist = distance(root, _WorldSpaceCameraPos);
                float fade = saturate((_GrassFade.y - dist) / max(_GrassFade.y - _GrassFade.x, 1));
                wp.y = root.y + (wp.y - root.y) * fade;

                // wind, with a touch of per-card flutter
                float3 w = EGWindOffset(root, h * h, g.data.y + v.color.g * 0.3, 0.3, _Bend);
                wp += w;
                // bend away from the hero
                float3 toP = wp - _EGPlayerPos.xyz;
                float pd = length(toP.xz);
                float push = saturate(1 - pd / max(_EGPlayerPos.w, 0.01)) * h;
                wp.xz += normalize(toP.xz + 1e-4) * push * 0.5;
                wp.y -= push * 0.35 * lp.y;

                Varyings o;
                o.positionWS = wp;
                o.positionCS = TransformWorldToHClip(wp);
                float3 n = float3(v.normalOS.x * c - v.normalOS.z * s, v.normalOS.y, v.normalOS.x * s + v.normalOS.z * c);
                o.normalWS = normalize(lerp(n, float3(0, 1, 0), 0.8));
                o.data = half4(h, g.data.y, g.data.w, g.extra.y);
                // atlas cell: 0 top-left, 1 top-right, 2 bottom-left, 3 bottom-right
                float cell = g.extra.x;
                float2 cellOff = float2(fmod(cell, 2.0) * 0.5, cell < 1.5 ? 0.5 : 0.0);
                o.uv = v.uv * 0.5 + cellOff;
                return o;
            }

            half4 Frag(Varyings i, bool front : SV_IsFrontFace) : SV_Target
            {
                half4 tex = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, i.uv);
                clip(tex.a - _Cutoff);
                // dither away cards right in front of the lens
                float camD = distance(i.positionWS, _WorldSpaceCameraPos);
                half near = saturate((camD - 0.3) / 1.1);
                half dither = frac(52.9829189 * frac(dot(i.positionCS.xy, float2(0.06711056, 0.00583715))));
                clip(near - dither * 0.999 - 0.0005);

                half h = i.data.x;
                half3 tint = lerp(_RootTint.rgb, lerp(_TipTint.rgb, _DryTint.rgb, i.data.z), smoothstep(0.0, 1.0, h));
                tint *= lerp(0.88, 1.1, i.data.y);
                // large soft colour patches so a meadow is never one flat green
                half patch = EGNoise(i.positionWS.xz * 0.045) * 0.6 + EGNoise(i.positionWS.xz * 0.012 + 7.0) * 0.4;
                tint *= lerp(half3(0.9, 0.96, 0.84), half3(1.06, 1.02, 0.9), patch);
                half3 albedo = tex.rgb * tint;

                half3 n = normalize(i.normalWS);
                float4 sc = TransformWorldToShadowCoord(i.positionWS);
                Light L = GetMainLight(sc);
                half atten = L.shadowAttenuation * EGCloudShadow(i.positionWS);
                half ndl = saturate(dot(n, L.direction) * 0.5 + 0.5);
                half3 V = GetWorldSpaceNormalizeViewDir(i.positionWS);
                half back = pow(saturate(dot(V, -L.direction)), 3) * _Translucency * h;
                half3 col = albedo * (SampleSH(n) * lerp(0.5, 1.0, h) + L.color * (ndl + back) * atten);
                half3 H = normalize(L.direction + V);
                col += L.color * pow(saturate(dot(n, H)), 20) * 0.08 * h * atten;

                #if defined(_ADDITIONAL_LIGHTS)
                uint count = GetAdditionalLightsCount();
                InputData inputData = (InputData)0;
                inputData.positionWS = i.positionWS;
                inputData.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.positionCS);
                LIGHT_LOOP_BEGIN(count)
                    Light a = GetAdditionalLight(lightIndex, i.positionWS);
                    col += albedo * a.color * a.distanceAttenuation * saturate(dot(n, a.direction) * 0.5 + 0.5);
                LIGHT_LOOP_END
                #endif
                return half4(col, 1);
            }
            ENDHLSL
        }
    }
}
