#ifndef EG_LIT_CORE_INCLUDED
#define EG_LIT_CORE_INCLUDED

#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
#include "EGCommon.hlsl"
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/LODCrossFade.hlsl"

TEXTURE2D(_BaseMap);  SAMPLER(sampler_BaseMap);
TEXTURE2D(_BumpMap);  SAMPLER(sampler_BumpMap);
TEXTURE2D(_MaskMap);  SAMPLER(sampler_MaskMap);

CBUFFER_START(UnityPerMaterial)
    float4 _BaseMap_ST;
    half4 _BaseColor;
    half _BumpScale;
    half _Smoothness;
    half _Metallic;
    half _OcclusionStrength;
    half4 _EmissionColor;
    half _Cutoff;
    half _VertexColor;
    half _WindStrength;
    half _Flutter;
    half _Wrap;
    half4 _RimColor;
    half _RimPower;
    half _Translucency;
    half4 _FlashColor;
    half _Dissolve;
    half4 _DissolveEdge;
    half _WorldUV;
    half _CamFade;
CBUFFER_END

struct Attributes
{
    float4 positionOS : POSITION;
    float3 normalOS   : NORMAL;
    float4 tangentOS  : TANGENT;
    float2 uv         : TEXCOORD0;
    half4  color      : COLOR;
    UNITY_VERTEX_INPUT_INSTANCE_ID
};

struct Varyings
{
    float4 positionCS : SV_POSITION;
    float2 uv         : TEXCOORD0;
    float3 positionWS : TEXCOORD1;
    half3  normalWS   : TEXCOORD2;
    half4  tangentWS  : TEXCOORD3;
    half4  color      : TEXCOORD4;
    UNITY_VERTEX_INPUT_INSTANCE_ID
    UNITY_VERTEX_OUTPUT_STEREO
};

float3 EGDisplace(float3 positionWS, half4 color)
{
#if defined(_WIND)
    positionWS += EGWindOffset(positionWS, color.r, color.g, color.b * _Flutter, _WindStrength);
#endif
    return positionWS;
}

Varyings EGVert(Attributes input)
{
    Varyings o = (Varyings)0;
    UNITY_SETUP_INSTANCE_ID(input);
    UNITY_TRANSFER_INSTANCE_ID(input, o);
    UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
    float3 posWS = TransformObjectToWorld(input.positionOS.xyz);
    posWS = EGDisplace(posWS, input.color);
    VertexNormalInputs n = GetVertexNormalInputs(input.normalOS, input.tangentOS);
    o.positionWS = posWS;
    o.positionCS = TransformWorldToHClip(posWS);
    o.normalWS = n.normalWS;
    o.tangentWS = half4(n.tangentWS, input.tangentOS.w * GetOddNegativeScale());
    o.uv = _WorldUV > 0.5 ? posWS.xz * _BaseMap_ST.xy + _BaseMap_ST.zw : input.uv * _BaseMap_ST.xy + _BaseMap_ST.zw;
    o.color = input.color;
    return o;
}

half EGDissolveClip(Varyings i)
{
    half edge = 0;
#if defined(LOD_FADE_CROSSFADE)
    LODFadeCrossFade(i.positionCS);
#endif
#if !defined(EG_SHADOW_PASS)
    // dither away surfaces right in front of the lens (big creatures, foliage) instead of filling the screen
    if (_CamFade > 0.001)
    {
        float d = distance(i.positionWS, _WorldSpaceCameraPos);
        half a = saturate((d - 0.35) / _CamFade);
        float2 sp = i.positionCS.xy;
        half dither = frac(52.9829189 * frac(dot(sp, float2(0.06711056, 0.00583715))));
        clip(a - dither * 0.999 - 0.0005);
    }
#endif
    if (_Dissolve > 0.001)
    {
        half n = EGNoise(i.positionWS.xz * 3.1 + i.positionWS.y * 2.3) * 0.6 + EGNoise(i.positionWS.xy * 7.7) * 0.4;
        clip(n - _Dissolve);
        edge = 1 - saturate((n - _Dissolve) * 12);
    }
    return edge;
}

half4 EGSampleAlbedo(Varyings i)
{
    half4 c = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv) * _BaseColor;
    c.rgb *= lerp(half3(1, 1, 1), i.color.rgb, _VertexColor);
    return c;
}

half3 EGNormalWS(Varyings i, bool frontFace)
{
    half3 nWS = normalize(i.normalWS);
#if defined(_NORMALMAP)
    half3 nTS = UnpackNormalScale(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, i.uv), _BumpScale);
    half3 t = normalize(i.tangentWS.xyz);
    half3 b = i.tangentWS.w * cross(nWS, t);
    nWS = normalize(TransformTangentToWorld(nTS, half3x3(t, b, nWS)));
#endif
    return frontFace ? nWS : -nWS;
}

half4 EGFragLit(Varyings i, bool frontFace : SV_IsFrontFace) : SV_Target
{
    UNITY_SETUP_INSTANCE_ID(i);
    half edge = EGDissolveClip(i);
    half4 albedo = EGSampleAlbedo(i);
#if defined(_ALPHATEST_ON)
    clip(albedo.a - _Cutoff);
#endif

    half metallic = _Metallic;
    half smooth = _Smoothness;
    half occ = 1;
#if defined(_MASKMAP)
    half4 m = SAMPLE_TEXTURE2D(_MaskMap, sampler_MaskMap, i.uv);
    metallic *= m.r;
    occ = lerp(1, m.g, _OcclusionStrength);
    smooth *= m.a;
#endif
#if defined(_WIND)
    // root shading for foliage: darker towards the base
    occ *= lerp(0.55, 1.0, saturate(i.color.r * 1.4 + 0.15));
#endif

    InputData inputData = (InputData)0;
    inputData.positionWS = i.positionWS;
    inputData.positionCS = i.positionCS;
    inputData.normalWS = EGNormalWS(i, frontFace);
    inputData.viewDirectionWS = GetWorldSpaceNormalizeViewDir(i.positionWS);
    inputData.shadowCoord = TransformWorldToShadowCoord(i.positionWS);
    inputData.fogCoord = 0;
    inputData.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.positionCS);
    inputData.bakedGI = SampleSH(inputData.normalWS);
    inputData.shadowMask = half4(1, 1, 1, 1);

    SurfaceData s = (SurfaceData)0;
    s.albedo = albedo.rgb;
    s.alpha = 1;
    s.metallic = metallic;
    s.smoothness = smooth;
    s.occlusion = occ;
    s.specular = half3(0, 0, 0);
    s.normalTS = half3(0, 0, 1);
#if defined(_EMISSION)
    s.emission = _EmissionColor.rgb;
#endif

    half4 color = UniversalFragmentPBR(inputData, s);
    half cloud = EGCloudShadow(i.positionWS);
    color.rgb *= lerp(0.62, 1.0, cloud);

    Light mainLight = GetMainLight(inputData.shadowCoord, inputData.positionWS, inputData.shadowMask);
    half atten = mainLight.shadowAttenuation * mainLight.distanceAttenuation * cloud;
    half NdotL = dot(inputData.normalWS, mainLight.direction);

    // wrap lighting: soft light bleeding round the terminator (skin, cloth, leaves)
    half wrapped = saturate((NdotL + _Wrap) / (1 + _Wrap)) - saturate(NdotL);
    color.rgb += albedo.rgb * mainLight.color * wrapped * lerp(0.35, 1.0, atten) * 0.6 * occ;

    // translucency: light shining through leaves and grass seen against the sun
    half back = pow(saturate(dot(inputData.viewDirectionWS, -mainLight.direction)), 4.0);
    color.rgb += albedo.rgb * mainLight.color * back * _Translucency * atten;

    // rim light, stronger on the side facing the sun
    half fres = pow(1.0 - saturate(dot(inputData.normalWS, inputData.viewDirectionWS)), max(_RimPower, 0.5));
    half rimSide = saturate(0.35 + 0.65 * saturate(NdotL + 0.4));
    color.rgb += _RimColor.rgb * _RimColor.a * fres * rimSide * (0.4 + 0.6 * atten);

    color.rgb += _DissolveEdge.rgb * edge * 4.0;
    color.rgb = lerp(color.rgb, _FlashColor.rgb, _FlashColor.a);
    return half4(color.rgb, 1);
}

// ---------------------------------------------------------------- shadow caster
float3 _LightDirection;
float3 _LightPosition;

Varyings EGVertShadow(Attributes input)
{
    Varyings o = EGVert(input);
    float3 nWS = o.normalWS;
#if _CASTING_PUNCTUAL_LIGHT_SHADOW
    float3 lightDir = normalize(_LightPosition - o.positionWS);
#else
    float3 lightDir = _LightDirection;
#endif
    float4 cs = TransformWorldToHClip(ApplyShadowBias(o.positionWS, nWS, lightDir));
#if UNITY_REVERSED_Z
    cs.z = min(cs.z, UNITY_NEAR_CLIP_VALUE);
#else
    cs.z = max(cs.z, UNITY_NEAR_CLIP_VALUE);
#endif
    o.positionCS = cs;
    return o;
}

half4 EGFragDepth(Varyings i) : SV_Target
{
    EGDissolveClip(i);
#if defined(_ALPHATEST_ON)
    clip(EGSampleAlbedo(i).a - _Cutoff);
#endif
    return 0;
}

half4 EGFragDepthNormals(Varyings i, bool frontFace : SV_IsFrontFace) : SV_Target
{
    EGDissolveClip(i);
#if defined(_ALPHATEST_ON)
    clip(EGSampleAlbedo(i).a - _Cutoff);
#endif
    float3 n = EGNormalWS(i, frontFace);
#if defined(_GBUFFER_NORMALS_OCT)
    float2 oct = PackNormalOctQuadEncode(n);
    return half4(PackFloat2To888(saturate(oct * 0.5 + 0.5)), 0);
#else
    return half4(n, 0);
#endif
}

#endif
