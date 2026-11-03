// Procedural day/night sky: gradient, sun disc + halo, moon, stars, two cloud layers, horizon haze matching the fog.
Shader "Elderglen/Sky"
{
    Properties { }
    SubShader
    {
        Tags { "Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox" "RenderPipeline"="UniversalPipeline" }
        Cull Off ZWrite Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "EGCommon.hlsl"

            float4 _SkyZenith;     // rgb
            float4 _SkyHorizon;    // rgb
            float4 _SkyGround;     // rgb
            float4 _SkyMoonDir;    // xyz dir to moon, w: night amount 0..1
            float4 _SkyClouds;     // x coverage, y brightness, z speed, w sharpness
            float4 _SkyCloudColor; // rgb lit colour
            float4 _SkyCloudShade; // rgb shade colour

            struct Attributes { float4 positionOS : POSITION; };
            struct Varyings { float4 positionCS : SV_POSITION; float3 dir : TEXCOORD0; };

            Varyings Vert(Attributes v)
            {
                Varyings o;
                o.positionCS = TransformObjectToHClip(v.positionOS.xyz);
                o.dir = v.positionOS.xyz;
                return o;
            }

            float Fbm(float2 p)
            {
                float a = 0.5, s = 0;
                for (int k = 0; k < 5; k++) { s += a * EGNoise(p); p = p * 2.03 + 17.1; a *= 0.5; }
                return s;
            }

            half4 Frag(Varyings i) : SV_Target
            {
                float3 d = normalize(i.dir);
                float3 sun = normalize(_EGSunDir.xyz);
                float night = _SkyMoonDir.w;
                float up = d.y;

                // base gradient
                float hz = pow(1 - saturate(abs(up)), 6);
                half3 col = up >= 0 ? lerp(_SkyZenith.rgb, _SkyHorizon.rgb, pow(1 - saturate(up), 3)) : lerp(_SkyHorizon.rgb, _SkyGround.rgb, saturate(-up * 4));

                // sun halo and disc
                float sd = dot(d, sun);
                half3 sunCol = _EGSunColor.rgb;
                col += sunCol * (pow(saturate(sd), 8) * 0.35 + pow(saturate(sd), 64) * 0.6) * (1 - night);
                col += sunCol * smoothstep(0.9993, 0.9997, sd) * 30 * (1 - night) * saturate(up * 20 + 1);
                // horizon glow on the sun's side (dawn/dusk)
                col += sunCol * hz * pow(saturate(dot(normalize(d.xz + 1e-4), normalize(sun.xz + 1e-4)) * 0.5 + 0.5), 4) * 0.35 * saturate(1 - abs(sun.y) * 3);

                // stars and moon
                if (night > 0.01 && up > 0)
                {
                    float3 sp = d * 280;
                    float2 cell = floor(sp.xz / (sp.y + 140) * 140);
                    float st = EGHash(cell);
                    float tw = 0.6 + 0.4 * sin(_Time.y * (2 + st * 5) + st * 40);
                    col += step(0.9965, st) * tw * night * saturate(up * 3) * 1.4;
                    float md = dot(d, normalize(_SkyMoonDir.xyz));
                    col += half3(0.75, 0.82, 1.0) * (smoothstep(0.9990, 0.9994, md) * 3 + pow(saturate(md), 200) * 0.4) * night;
                }

                // clouds on a dome
                if (up > 0.0)
                {
                    float2 cp = d.xz / (up + 0.12) * 1.6;
                    float t = _Time.y * _SkyClouds.z;
                    float c1 = Fbm(cp * 1.1 + float2(t, t * 0.3));
                    float c2 = Fbm(cp * 2.7 - float2(t * 1.6, 0));
                    float cov = saturate((c1 * 0.75 + c2 * 0.35 - (1 - _SkyClouds.x)) * _SkyClouds.w);
                    cov *= saturate(up * 6);
                    float lit = saturate(Fbm(cp * 1.1 + float2(t, t * 0.3) + sun.xz * 0.15) - c1 + 0.55);
                    half3 cc = lerp(_SkyCloudShade.rgb, _SkyCloudColor.rgb, lit);
                    cc += sunCol * pow(saturate(sd), 6) * 0.6 * (1 - cov) * (1 - night);
                    col = lerp(col, cc * _SkyClouds.y, cov * 0.92);
                }

                // horizon haze into the fog colour
                col = lerp(col, _EGFogColor.rgb, saturate(hz * 0.85) * _EGFogColor.a);
                return half4(col, 1);
            }
            ENDHLSL
        }
    }
}
