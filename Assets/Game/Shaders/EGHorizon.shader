// Far mountains beyond the playable land. Drawn after the fog pass (transparent queue, opaque blend) so the
// distance haze is painted here: vertex-coloured rock and snow, sun-shaded, fading into the sky's fog colour.
Shader "Elderglen/Horizon"
{
    Properties
    {
        _BaseColor ("Tint", Color) = (1,1,1,1)
        _Haze ("Haze amount", Range(0,1)) = 0.62
        _HazeHeight ("Haze clears above (m)", Float) = 90
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Transparent-20" }
        Pass
        {
            Name "Horizon"
            Tags { "LightMode"="UniversalForward" }
            ZWrite On Cull Back Blend Off
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "EGCommon.hlsl"

            CBUFFER_START(UnityPerMaterial)
                half4 _BaseColor; half _Haze; float _HazeHeight;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; half4 color : COLOR; };
            struct Varyings { float4 positionCS : SV_POSITION; float3 positionWS : TEXCOORD0; half3 normalWS : TEXCOORD1; half4 color : TEXCOORD2; };

            Varyings Vert(Attributes v)
            {
                Varyings o;
                o.positionWS = TransformObjectToWorld(v.positionOS.xyz);
                o.positionCS = TransformWorldToHClip(o.positionWS);
                o.normalWS = TransformObjectToWorldNormal(v.normalOS);
                o.color = v.color;
                return o;
            }

            half4 Frag(Varyings i) : SV_Target
            {
                half3 n = normalize(i.normalWS);
                Light L = GetMainLight();
                half ndl = saturate(dot(n, L.direction));
                half3 sky = SampleSH(n);
                half3 albedo = i.color.rgb * _BaseColor.rgb;
                half3 col = albedo * (sky * 0.9 + L.color * (ndl * 0.75 + 0.1));
                // haze: thicker low down and far away, so peaks stand out of a soft blue band
                float h = i.positionWS.y;
                half low = saturate(1 - h / max(_HazeHeight, 1));
                float dist = distance(i.positionWS, _WorldSpaceCameraPos);
                half far = saturate((dist - 500) / 900);
                half haze = saturate(_Haze * (0.55 + low * 0.45) + far * 0.3);
                half3 fog = _EGFogColor.rgb;
                // a hint of sun on the haze when looking toward it
                float3 d = (i.positionWS - _WorldSpaceCameraPos) / max(dist, 1);
                fog = lerp(fog, _EGSunColor.rgb, pow(saturate(dot(d, _EGSunDir.xyz)), 8) * 0.35 * _EGSunDir.w);
                col = lerp(col, fog, haze);
                return half4(col, 1);
            }
            ENDHLSL
        }
    }
}
