// Rivers, brooks, pools. Refraction from the opaque texture, depth tint, analytic ripples, fresnel reflection, foam.
Shader "Elderglen/Water"
{
    Properties
    {
        _ShallowColor ("Shallow", Color) = (0.25,0.55,0.5,1)
        _DeepColor ("Deep", Color) = (0.03,0.16,0.2,1)
        _DepthRange ("Depth range (m)", Float) = 2.5
        _Flow ("Flow (xy dir, z speed)", Vector) = (0,1,0.6,0)
        _WaveScale ("Ripple scale", Float) = 1.6
        _WaveStrength ("Ripple strength", Float) = 0.35
        _Refraction ("Refraction", Float) = 0.04
        _FoamColor ("Foam", Color) = (0.9,0.95,0.92,1)
        _FoamWidth ("Foam width (m)", Float) = 0.35
        _Smoothness ("Smoothness", Range(0,1)) = 0.93
    }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent-50" "RenderPipeline"="UniversalPipeline" }
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode"="UniversalForward" }
            ZWrite Off
            Blend One Zero
            Cull Off
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareOpaqueTexture.hlsl"
            #include "EGCommon.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _ShallowColor; half4 _DeepColor; float _DepthRange;
                float4 _Flow; float _WaveScale; float _WaveStrength; float _Refraction;
                half4 _FoamColor; float _FoamWidth; half _Smoothness;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; float2 uv : TEXCOORD0; };
            struct Varyings { float4 positionCS : SV_POSITION; float3 positionWS : TEXCOORD0; float4 screenPos : TEXCOORD1; float2 uv : TEXCOORD2; };

            Varyings Vert(Attributes v)
            {
                Varyings o;
                o.positionWS = TransformObjectToWorld(v.positionOS.xyz);
                o.positionWS.y += sin(_Time.y * 1.3 + o.positionWS.x * 0.4 + o.positionWS.z * 0.3) * 0.02;
                o.positionCS = TransformWorldToHClip(o.positionWS);
                o.screenPos = ComputeScreenPos(o.positionCS);
                o.uv = v.uv;
                return o;
            }

            float2 RippleGrad(float2 p, float t)
            {
                // sum of moving noise octaves -> height gradient
                float e = 0.05;
                float h0 = EGNoise(p + t) * 0.6 + EGNoise(p * 2.3 - t * 1.3) * 0.3 + EGNoise(p * 5.1 + t * 2.1) * 0.1;
                float hx = EGNoise(p + float2(e, 0) + t) * 0.6 + EGNoise((p + float2(e, 0)) * 2.3 - t * 1.3) * 0.3 + EGNoise((p + float2(e, 0)) * 5.1 + t * 2.1) * 0.1;
                float hz = EGNoise(p + float2(0, e) + t) * 0.6 + EGNoise((p + float2(0, e)) * 2.3 - t * 1.3) * 0.3 + EGNoise((p + float2(0, e)) * 5.1 + t * 2.1) * 0.1;
                return float2(hx - h0, hz - h0) / e;
            }

            half4 Frag(Varyings i) : SV_Target
            {
                float t = _Time.y * _Flow.z;
                float2 flow = normalize(_Flow.xy + 1e-4);
                float2 p = i.positionWS.xz * _WaveScale;
                float2 g = RippleGrad(p - flow * t, flow * t * 0.3) + RippleGrad(p * 0.6 + 7.3 - flow * t * 0.7, -flow * t * 0.2) * 0.6;
                half3 n = normalize(half3(-g.x * _WaveStrength, 1, -g.y * _WaveStrength));

                float2 suv = i.screenPos.xy / i.screenPos.w;
                float sceneZ = LinearEyeDepth(SampleSceneDepth(suv), _ZBufferParams);
                float surfZ = LinearEyeDepth(i.positionCS.z, _ZBufferParams);
                float depth = max(sceneZ - surfZ, 0);
                float2 ruv = suv + n.xz * _Refraction * saturate(depth);
                float rSceneZ = LinearEyeDepth(SampleSceneDepth(ruv), _ZBufferParams);
                if (rSceneZ < surfZ) ruv = suv; // don't refract things in front of the water
                else depth = rSceneZ - surfZ;
                half3 refr = SampleSceneColor(ruv);

                half dk = saturate(depth / _DepthRange);
                half3 water = lerp(_ShallowColor.rgb, _DeepColor.rgb, dk);
                half3 body = lerp(refr * _ShallowColor.rgb * 1.6, water, saturate(dk * 1.2 + 0.15));

                half3 V = GetWorldSpaceNormalizeViewDir(i.positionWS);
                half fres = 0.02 + 0.98 * pow(1 - saturate(dot(n, V)), 5);
                half3 R = reflect(-V, n);
                half3 refl = GlossyEnvironmentReflection(R, i.positionWS, 1 - _Smoothness, 1, GetNormalizedScreenSpaceUV(i.positionCS));

                Light L = GetMainLight(TransformWorldToShadowCoord(i.positionWS));
                half3 H = normalize(L.direction + V);
                half spec = pow(saturate(dot(n, H)), 400) * 6 + pow(saturate(dot(n, H)), 60) * 0.3;
                half3 col = lerp(body, refl, fres) + L.color * spec * L.shadowAttenuation;

                // shore foam
                half foamN = EGNoise(i.positionWS.xz * 3 - flow * t * 2) * 0.7 + EGNoise(i.positionWS.xz * 7 + t) * 0.3;
                half foam = saturate(1 - depth / _FoamWidth) * step(0.35, foamN + (1 - depth / _FoamWidth) * 0.5);
                col = lerp(col, _FoamColor.rgb * (SampleSH(half3(0,1,0)) + L.color * 0.8), foam * 0.85);

                half4 fog = EGFog(i.positionWS, _WorldSpaceCameraPos);
                col = lerp(col, fog.rgb, fog.a);
                return half4(col, 1);
            }
            ENDHLSL
        }
    }
}
