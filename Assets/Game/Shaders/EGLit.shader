// Elderglen's uber shader for world geometry, foliage and characters (URP forward / Forward+).
Shader "Elderglen/Lit"
{
    Properties
    {
        _BaseMap ("Albedo", 2D) = "white" {}
        [HDR] _BaseColor ("Colour", Color) = (1,1,1,1)
        [Normal] _BumpMap ("Normal", 2D) = "bump" {}
        _BumpScale ("Normal strength", Float) = 1
        _MaskMap ("Mask (R metal, G AO, A smooth)", 2D) = "white" {}
        _Smoothness ("Smoothness", Range(0,1)) = 0.3
        _Metallic ("Metallic", Range(0,1)) = 0
        _OcclusionStrength ("AO strength", Range(0,1)) = 1
        [HDR] _EmissionColor ("Emission", Color) = (0,0,0,1)
        _Cutoff ("Alpha clip", Range(0,1)) = 0.5
        _VertexColor ("Vertex colour strength", Range(0,1)) = 1
        _WindStrength ("Wind", Float) = 0
        _Flutter ("Leaf flutter", Float) = 1
        _Wrap ("Wrap lighting", Range(0,1)) = 0
        _RimColor ("Rim colour (a = strength)", Color) = (1,0.95,0.85,0)
        _RimPower ("Rim power", Float) = 4
        _Translucency ("Translucency", Range(0,2)) = 0
        _FlashColor ("Flash (a = amount)", Color) = (1,1,1,0)
        _Dissolve ("Dissolve", Range(0,1)) = 0
        [HDR] _DissolveEdge ("Dissolve edge", Color) = (1,0.5,0.1,1)
        _WorldUV ("World-space UVs (xz)", Float) = 0
        _CamFade ("Camera-near fade distance", Float) = 0
        [Enum(UnityEngine.Rendering.CullMode)] _Cull ("Cull", Float) = 2
        [Toggle] _AlphaToMask ("Alpha to coverage", Float) = 0
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" "Queue"="Geometry" }
        LOD 300

        HLSLINCLUDE
        #pragma shader_feature_local _NORMALMAP
        #pragma shader_feature_local _MASKMAP
        #pragma shader_feature_local _ALPHATEST_ON
        #pragma shader_feature_local _WIND
        #pragma shader_feature_local_fragment _EMISSION
        #pragma multi_compile _ LOD_FADE_CROSSFADE
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode"="UniversalForward" }
            Cull [_Cull]
            AlphaToMask [_AlphaToMask]
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex EGVert
            #pragma fragment EGFragLit
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BLENDING
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BOX_PROJECTION
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #pragma multi_compile_instancing
            #include "EGLitCore.hlsl"
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode"="ShadowCaster" }
            ZWrite On ZTest LEqual ColorMask 0
            Cull [_Cull]
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex EGVertShadow
            #pragma fragment EGFragDepth
            #define EG_SHADOW_PASS
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #pragma multi_compile_instancing
            #include "EGLitCore.hlsl"
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ZWrite On ColorMask R
            Cull [_Cull]
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex EGVert
            #pragma fragment EGFragDepth
            #pragma multi_compile_instancing
            #include "EGLitCore.hlsl"
            ENDHLSL
        }

        Pass
        {
            Name "DepthNormals"
            Tags { "LightMode"="DepthNormals" }
            ZWrite On
            Cull [_Cull]
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex EGVert
            #pragma fragment EGFragDepthNormals
            #pragma multi_compile_fragment _ _GBUFFER_NORMALS_OCT
            #pragma multi_compile_instancing
            #include "EGLitCore.hlsl"
            ENDHLSL
        }
    }
    FallBack "Hidden/Universal Render Pipeline/FallbackError"
}
