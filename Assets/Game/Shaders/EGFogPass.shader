// Full-screen height fog with sun inscattering, applied after opaques (FullScreenPassRendererFeature).
Shader "Hidden/Elderglen/FogPass"
{
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" }
        ZWrite Off ZTest Always Cull Off Blend Off
        Pass
        {
            Name "Fog"
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "EGCommon.hlsl"

            half4 Frag(Varyings i) : SV_Target
            {
                float2 uv = i.texcoord;
                half4 src = SAMPLE_TEXTURE2D_X(_BlitTexture, sampler_LinearClamp, uv);
                float raw = SampleSceneDepth(uv);
                #if UNITY_REVERSED_Z
                if (raw <= 0.000001) return src;
                #else
                if (raw >= 0.999999) return src;
                #endif
                float3 wp = ComputeWorldSpacePosition(uv, raw, UNITY_MATRIX_I_VP);
                half4 fog = EGFog(wp, _WorldSpaceCameraPos);
                return half4(lerp(src.rgb, fog.rgb, fog.a), src.a);
            }
            ENDHLSL
        }
    }
}
