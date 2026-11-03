// Mesh terrain: 5 layers. Base = L0 (grass); vertex colour R/G/B/A = weights of L1 (forest floor), L2 (dirt path),
// L3 (rock, also forced on steep slopes, triplanar), L4 (cobble / riverbed). Height-aware blending.
Shader "Elderglen/Terrain"
{
    Properties
    {
        _L0 ("Grass", 2D) = "white" {}
        _L1 ("Forest floor", 2D) = "white" {}
        _L2 ("Dirt", 2D) = "white" {}
        _L3 ("Rock", 2D) = "white" {}
        _L4 ("Stone/Sand", 2D) = "white" {}
        [Normal] _N0 ("N Grass", 2D) = "bump" {}
        [Normal] _N1 ("N Forest", 2D) = "bump" {}
        [Normal] _N2 ("N Dirt", 2D) = "bump" {}
        [Normal] _N3 ("N Rock", 2D) = "bump" {}
        [Normal] _N4 ("N Stone", 2D) = "bump" {}
        _Tiling ("Tiling per layer (m per repeat) 0-3", Vector) = (6,5,4,8)
        _Tiling4 ("Tiling layer 4", Float) = 3
        _Smooth ("Smoothness per layer 0-3", Vector) = (0.15,0.12,0.1,0.22)
        _Smooth4 ("Smoothness layer 4", Float) = 0.25
        _Tint0 ("Grass tint", Color) = (1,1,1,1)
        _SlopeRock ("Slope rock start (cos)", Range(0,1)) = 0.72
        _MacroScale ("Macro variation scale", Float) = 0.015
        _MacroStrength ("Macro variation", Range(0,1)) = 0.25
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry-10" }

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
        #include "EGCommon.hlsl"

        TEXTURE2D(_L0); TEXTURE2D(_L1); TEXTURE2D(_L2); TEXTURE2D(_L3); TEXTURE2D(_L4);
        TEXTURE2D(_N0); TEXTURE2D(_N1); TEXTURE2D(_N2); TEXTURE2D(_N3); TEXTURE2D(_N4);
        SAMPLER(sampler_L0);

        CBUFFER_START(UnityPerMaterial)
            float4 _Tiling; float _Tiling4;
            float4 _Smooth; float _Smooth4;
            half4 _Tint0;
            half _SlopeRock;
            float _MacroScale; half _MacroStrength;
        CBUFFER_END

        struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; half4 color : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
        struct Varyings { float4 positionCS : SV_POSITION; float3 positionWS : TEXCOORD0; half3 normalWS : TEXCOORD1; half4 color : TEXCOORD2; };

        Varyings Vert(Attributes v)
        {
            Varyings o;
            UNITY_SETUP_INSTANCE_ID(v);
            o.positionWS = TransformObjectToWorld(v.positionOS.xyz);
            o.positionCS = TransformWorldToHClip(o.positionWS);
            o.normalWS = TransformObjectToWorldNormal(v.normalOS);
            o.color = v.color;
            return o;
        }
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode"="UniversalForward" }
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP

            half3 BlendNormalRNM(half3 n1, half3 n2) { n1.z += 1; n2.xy = -n2.xy; return n1 * dot(n1, n2) / n1.z - n2; }

            half4 Frag(Varyings i) : SV_Target
            {
                float3 p = i.positionWS;
                half3 nGeo = normalize(i.normalWS);
                float2 uv = p.xz;

                half4 c0 = SAMPLE_TEXTURE2D(_L0, sampler_L0, uv / _Tiling.x) * _Tint0;
                half4 c1 = SAMPLE_TEXTURE2D(_L1, sampler_L0, uv / _Tiling.y);
                half4 c2 = SAMPLE_TEXTURE2D(_L2, sampler_L0, uv / _Tiling.z);
                half4 c4 = SAMPLE_TEXTURE2D(_L4, sampler_L0, uv / _Tiling4);
                // second scale of grass breaks the repetition
                half4 c0b = SAMPLE_TEXTURE2D(_L0, sampler_L0, uv / (_Tiling.x * 3.7) + 0.37) * _Tint0;
                c0 = lerp(c0, c0b, 0.35);

                // triplanar rock
                half3 bw = pow(abs(nGeo), 4); bw /= (bw.x + bw.y + bw.z);
                half4 c3 = SAMPLE_TEXTURE2D(_L3, sampler_L0, p.zy / _Tiling.w) * bw.x
                         + SAMPLE_TEXTURE2D(_L3, sampler_L0, p.xz / _Tiling.w) * bw.y
                         + SAMPLE_TEXTURE2D(_L3, sampler_L0, p.xy / _Tiling.w) * bw.z;

                half slopeRock = saturate((_SlopeRock - nGeo.y) * 8);
                half4 w = half4(i.color.r, i.color.g, saturate(i.color.b + slopeRock), i.color.a);
                half w0 = saturate(1 - (w.r + w.g + w.b + w.a));
                // height-aware: luminance acts as height
                half h0 = Luminance(c0.rgb) + w0, h1 = Luminance(c1.rgb) + w.r, h2 = Luminance(c2.rgb) + w.g,
                     h3 = Luminance(c3.rgb) + w.b, h4 = Luminance(c4.rgb) + w.a;
                half hm = max(max(max(h0, h1), max(h2, h3)), h4) - 0.25;
                half b0 = max(h0 - hm, 0) * (w0 > 0.001), b1 = max(h1 - hm, 0) * (w.r > 0.001), b2 = max(h2 - hm, 0) * (w.g > 0.001),
                     b3 = max(h3 - hm, 0) * (w.b > 0.001), b4 = max(h4 - hm, 0) * (w.a > 0.001);
                half bs = max(b0 + b1 + b2 + b3 + b4, 1e-3);
                b0 /= bs; b1 /= bs; b2 /= bs; b3 /= bs; b4 /= bs;

                half3 albedo = c0.rgb * b0 + c1.rgb * b1 + c2.rgb * b2 + c3.rgb * b3 + c4.rgb * b4;
                half smooth = _Smooth.x * b0 + _Smooth.y * b1 + _Smooth.z * b2 + _Smooth.w * b3 + _Smooth4 * b4;

                // macro variation (large soft colour patches)
                half macro = EGNoise(uv * _MacroScale) * 0.6 + EGNoise(uv * _MacroScale * 3.3) * 0.4;
                albedo *= lerp(1 - _MacroStrength, 1 + _MacroStrength * 0.6, macro);

                half3 n0 = UnpackNormal(SAMPLE_TEXTURE2D(_N0, sampler_L0, uv / _Tiling.x));
                half3 n1 = UnpackNormal(SAMPLE_TEXTURE2D(_N1, sampler_L0, uv / _Tiling.y));
                half3 n2 = UnpackNormal(SAMPLE_TEXTURE2D(_N2, sampler_L0, uv / _Tiling.z));
                half3 n3 = UnpackNormal(SAMPLE_TEXTURE2D(_N3, sampler_L0, p.xz / _Tiling.w));
                half3 n4 = UnpackNormal(SAMPLE_TEXTURE2D(_N4, sampler_L0, uv / _Tiling4));
                half3 nTS = normalize(n0 * b0 + n1 * b1 + n2 * b2 + n3 * b3 + n4 * b4);
                // terrain tangent frame from world axes
                half3 t = normalize(cross(nGeo, half3(0, 0, 1)));
                half3 bt = cross(t, nGeo);
                half3 nWS = normalize(nTS.x * -t + nTS.y * -bt + nTS.z * nGeo);
                nWS = normalize(lerp(nWS, nGeo, b3 * 0.5));

                InputData d = (InputData)0;
                d.positionWS = p;
                d.positionCS = i.positionCS;
                d.normalWS = nWS;
                d.viewDirectionWS = GetWorldSpaceNormalizeViewDir(p);
                d.shadowCoord = TransformWorldToShadowCoord(p);
                d.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.positionCS);
                d.bakedGI = SampleSH(nWS);
                d.shadowMask = half4(1, 1, 1, 1);

                SurfaceData s = (SurfaceData)0;
                s.albedo = albedo;
                s.alpha = 1;
                s.smoothness = smooth;
                s.occlusion = 1;
                s.normalTS = half3(0, 0, 1);
                half4 col = UniversalFragmentPBR(d, s);
                return half4(col.rgb, 1);
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode"="ShadowCaster" }
            ZWrite On ColorMask 0
            HLSLPROGRAM
            #pragma vertex VertShadow
            #pragma fragment FragNull
            float3 _LightDirection;
            Varyings VertShadow(Attributes v)
            {
                Varyings o = Vert(v);
                float4 cs = TransformWorldToHClip(ApplyShadowBias(o.positionWS, o.normalWS, _LightDirection));
                #if UNITY_REVERSED_Z
                cs.z = min(cs.z, UNITY_NEAR_CLIP_VALUE);
                #else
                cs.z = max(cs.z, UNITY_NEAR_CLIP_VALUE);
                #endif
                o.positionCS = cs;
                return o;
            }
            half4 FragNull(Varyings i) : SV_Target { return 0; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ZWrite On ColorMask R
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment FragNull
            half4 FragNull(Varyings i) : SV_Target { return 0; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthNormals"
            Tags { "LightMode"="DepthNormals" }
            ZWrite On
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment FragN
            #pragma multi_compile_fragment _ _GBUFFER_NORMALS_OCT
            half4 FragN(Varyings i) : SV_Target
            {
                float3 n = normalize(i.normalWS);
                #if defined(_GBUFFER_NORMALS_OCT)
                return half4(PackFloat2To888(saturate(PackNormalOctQuadEncode(n) * 0.5 + 0.5)), 0);
                #else
                return half4(n, 0);
                #endif
            }
            ENDHLSL
        }
    }
}
