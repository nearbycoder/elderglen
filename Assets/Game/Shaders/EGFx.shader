// Additive / alpha FX: glows, sparkles, light shafts, slash trails. Soft radial falloff when no texture is set.
Shader "Elderglen/Fx"
{
    Properties
    {
        _BaseMap ("Texture", 2D) = "white" {}
        [HDR] _BaseColor ("Colour", Color) = (1,1,1,1)
        _Soft ("Radial softness (0 = use texture)", Float) = 1
        _ShaftFade ("Shaft mode (fade with view and distance)", Float) = 0
        _Scroll ("UV scroll", Vector) = (0,0,0,0)
        [Enum(UnityEngine.Rendering.BlendMode)] _SrcBlend ("Src", Float) = 1
        [Enum(UnityEngine.Rendering.BlendMode)] _DstBlend ("Dst", Float) = 1
        [Enum(UnityEngine.Rendering.CullMode)] _Cull ("Cull", Float) = 0
        _ZTest ("ZTest", Float) = 4
    }
    SubShader
    {
        Tags { "RenderType"="Transparent" "Queue"="Transparent" "RenderPipeline"="UniversalPipeline" "IgnoreProjector"="True" }
        Pass
        {
            Name "Fx"
            Tags { "LightMode"="UniversalForward" }
            Blend [_SrcBlend] [_DstBlend]
            ZWrite Off
            ZTest [_ZTest]
            Cull [_Cull]
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "EGCommon.hlsl"

            TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
            CBUFFER_START(UnityPerMaterial)
                float4 _BaseMap_ST; half4 _BaseColor; half _Soft; half _ShaftFade; float4 _Scroll;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float2 uv : TEXCOORD0; half4 color : COLOR; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; half4 color : TEXCOORD1; float3 positionWS : TEXCOORD2; half3 normalWS : TEXCOORD3; UNITY_VERTEX_INPUT_INSTANCE_ID };

            Varyings Vert(Attributes v)
            {
                Varyings o;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_TRANSFER_INSTANCE_ID(v, o);
                o.positionWS = TransformObjectToWorld(v.positionOS.xyz);
                o.positionCS = TransformWorldToHClip(o.positionWS);
                o.uv = v.uv * _BaseMap_ST.xy + _BaseMap_ST.zw + _Scroll.xy * _Time.y;
                o.color = v.color;
                o.normalWS = TransformObjectToWorldNormal(v.normalOS);
                return o;
            }

            half4 Frag(Varyings i) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i);
                half4 c = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv) * _BaseColor * i.color;
                if (_Soft > 0)
                {
                    float2 q = frac(i.uv) * 2 - 1;
                    float r = saturate(1 - length(q));
                    c.a *= pow(r, _Soft);
                }
                if (_ShaftFade > 0)
                {
                    // light shaft: fade at both ends along v, soft at the u edges, gone when close or seen edge-on
                    float2 q = frac(i.uv);
                    c.a *= smoothstep(0, 0.25, q.y) * smoothstep(1, 0.55, q.y) * pow(sin(q.x * 3.14159), 2);
                    float3 V = normalize(_WorldSpaceCameraPos - i.positionWS);
                    c.a *= saturate(abs(dot(V, normalize(i.normalWS))) * 1.5);
                    c.a *= saturate((distance(_WorldSpaceCameraPos, i.positionWS) - 2) / 6);
                    c.a *= 0.8 + 0.2 * sin(_Time.y * 0.7 + i.positionWS.x);
                }
                c.rgb *= c.a; // premultiplied: works for additive (One One) and alpha (One OneMinusSrcAlpha)
                return c;
            }
            ENDHLSL
        }
    }
}
