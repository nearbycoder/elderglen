// Instanced grass tufts drawn with Graphics.RenderMeshPrimitives. Per-instance data in _Instances.
// Mesh: vertex colour R = height along the blade (0 root .. 1 tip), G = random per blade, uv.x across the blade.
Shader "Elderglen/Grass"
{
    Properties
    {
        _RootColor ("Root colour", Color) = (0.12,0.22,0.06,1)
        _TipColor ("Tip colour", Color) = (0.55,0.72,0.25,1)
        _DryColor ("Dry tip colour", Color) = (0.78,0.74,0.38,1)
        _Height ("Height scale", Float) = 1
        _Translucency ("Translucency", Float) = 0.6
        _Bend ("Wind bend", Float) = 0.6
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry+10" }
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode"="UniversalForward" }
            Cull Off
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

            struct GrassInstance { float4 posScale; float4 data; }; // data: x yaw, y colour rnd, z width, w dryness
            StructuredBuffer<GrassInstance> _Instances;
            float4 _GrassFade; // x: fade start distance, y: fade end distance

            CBUFFER_START(UnityPerMaterial)
                half4 _RootColor; half4 _TipColor; half4 _DryColor;
                float _Height; half _Translucency; half _Bend;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float2 uv : TEXCOORD0; half4 color : COLOR; };
            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                half3 normalWS : TEXCOORD1;
                half4 data : TEXCOORD2;  // x height, y rnd, z dry, w across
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

                // distance shrink (fade far tufts into the ground)
                float dist = distance(root, _WorldSpaceCameraPos);
                float fade = saturate((_GrassFade.y - dist) / max(_GrassFade.y - _GrassFade.x, 1));
                wp.y = root.y + (wp.y - root.y) * fade;

                // wind
                float3 w = EGWindOffset(root, h * h, g.data.y + v.color.g * 0.3, 0.4, _Bend);
                wp += w;
                // bend away from the hero
                float3 toP = wp - _EGPlayerPos.xyz;
                float pd = length(toP.xz);
                float push = saturate(1 - pd / max(_EGPlayerPos.w, 0.01)) * h;
                wp.xz += normalize(toP.xz + 1e-4) * push * 0.45;
                wp.y -= push * 0.3 * lp.y;

                Varyings o;
                o.positionWS = wp;
                o.positionCS = TransformWorldToHClip(wp);
                float3 n = float3(v.normalOS.x * c - v.normalOS.z * s, v.normalOS.y, v.normalOS.x * s + v.normalOS.z * c);
                o.normalWS = normalize(lerp(n, float3(0, 1, 0), 0.55));
                o.data = half4(h, g.data.y, g.data.w, v.uv.x);
                return o;
            }

            half4 Frag(Varyings i, bool front : SV_IsFrontFace) : SV_Target
            {
                half h = i.data.x;
                half3 tip = lerp(_TipColor.rgb, _DryColor.rgb, i.data.z);
                tip *= lerp(0.82, 1.12, i.data.y);
                half3 albedo = lerp(_RootColor.rgb, tip, smoothstep(0.0, 1.0, h));
                // fake spine highlight across the blade
                albedo *= lerp(0.85, 1.08, 1 - abs(i.data.w - 0.5) * 2);

                half3 n = normalize(i.normalWS);
                float4 sc = TransformWorldToShadowCoord(i.positionWS);
                Light L = GetMainLight(sc);
                half atten = L.shadowAttenuation;
                half ndl = saturate(dot(n, L.direction) * 0.6 + 0.4);
                half3 V = GetWorldSpaceNormalizeViewDir(i.positionWS);
                half back = pow(saturate(dot(V, -L.direction)), 3) * _Translucency * h;
                half3 col = albedo * (SampleSH(n) * lerp(0.45, 1.0, h) + L.color * (ndl + back) * atten);
                // sheen
                half3 H = normalize(L.direction + V);
                col += L.color * pow(saturate(dot(n, H)), 24) * 0.12 * h * atten;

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
