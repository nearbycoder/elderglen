using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Elderglen.EditorTools
{
    /// <summary>One-shot project configuration: player settings, quality tiers + URP assets, renderer features,
    /// layers, the boot scene, materials, model reimport and the registry.</summary>
    public static class ProjectSetup
    {
        const string Settings = "Assets/Settings";
        public const string MainScene = "Assets/Scenes/Main.unity";

        [MenuItem("Elderglen/Apply Project Setup (all)")]
        public static void ApplyAll()
        {
            ApplySettings();
            MaterialBuilder.BuildAll();
            ReimportModels();
            RegistryBuilder.Build();
            AssetDatabase.SaveAssets();
            Debug.Log("[EG] project setup complete");
            if (Application.isBatchMode && System.Environment.GetCommandLineArgs().Contains("-executeMethod")) EditorApplication.Exit(0);
        }

        /// <summary>Refresh art only (materials, model remaps, registry): after the Blender scripts deliver new files.</summary>
        [MenuItem("Elderglen/Refresh Art")]
        public static void RefreshArt()
        {
            AssetDatabase.Refresh();
            MaterialBuilder.BuildAll();
            ReimportModels();
            RegistryBuilder.Build();
            if (Application.isBatchMode && System.Environment.GetCommandLineArgs().Contains("-executeMethod")) EditorApplication.Exit(0);
        }

        static void ReimportModels()
        {
            var paths = AssetDatabase.FindAssets("t:Model", new[] { "Assets/Game/Art" }).Select(AssetDatabase.GUIDToAssetPath).ToArray();
            AssetDatabase.StartAssetEditing();
            try { foreach (var p in paths) AssetDatabase.ImportAsset(p, ImportAssetOptions.ForceUpdate); }
            finally { AssetDatabase.StopAssetEditing(); }
            Debug.Log($"[EG] reimported {paths.Length} models");
        }

        public static void ApplySettings()
        {
            PlayerSettings.companyName = "Nearby Games";
            PlayerSettings.productName = "Elderglen";
            PlayerSettings.bundleVersion = "0.1.0";
            PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.Standalone, "com.nearbygames.elderglen");
            PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.Android, "com.nearbygames.elderglen");
            PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.iOS, "com.nearbygames.elderglen");
            PlayerSettings.colorSpace = ColorSpace.Linear;
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.AutoRotation;
            PlayerSettings.allowedAutorotateToLandscapeLeft = true;
            PlayerSettings.allowedAutorotateToLandscapeRight = true;
            PlayerSettings.allowedAutorotateToPortrait = false;
            PlayerSettings.allowedAutorotateToPortraitUpsideDown = false;
            PlayerSettings.runInBackground = true;
            PlayerSettings.fullScreenMode = FullScreenMode.FullScreenWindow;
            PlayerSettings.defaultScreenWidth = 1920;
            PlayerSettings.defaultScreenHeight = 1080;
            PlayerSettings.resizableWindow = true;
            PlayerSettings.visibleInBackground = true;
            PlayerSettings.SplashScreen.show = false;
            var icon = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Game/Art/Icon/app_icon.png");
            if (icon) PlayerSettings.SetIcons(NamedBuildTarget.Unknown, new[] { icon }, IconKind.Any);
            PlayerSettings.gpuSkinning = true;
            PlayerSettings.SetScriptingBackend(NamedBuildTarget.Android, ScriptingImplementation.IL2CPP);
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
            PlayerSettings.Android.minSdkVersion = AndroidSdkVersions.AndroidApiLevel26;
            PlayerSettings.SetScriptingBackend(NamedBuildTarget.iOS, ScriptingImplementation.IL2CPP);
            PlayerSettings.iOS.targetOSVersionString = "15.0";
            PlayerSettings.iOS.requiresFullScreen = true;
            PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.Android, false);
            PlayerSettings.SetGraphicsAPIs(BuildTarget.Android, new[] { GraphicsDeviceType.Vulkan, GraphicsDeviceType.OpenGLES3 });
            PlayerSettings.SetGraphicsAPIs(BuildTarget.StandaloneLinux64, new[] { GraphicsDeviceType.Vulkan, GraphicsDeviceType.OpenGLCore });

            // Input System only
            var ps = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/ProjectSettings.asset")[0]);
            var aih = ps.FindProperty("activeInputHandler");
            if (aih != null) { aih.intValue = 1; ps.ApplyModifiedProperties(); }

            SetupLayers();
            SetupQuality();
            SetupScene();
            AssetDatabase.SaveAssets();
        }

        static void SetupLayers()
        {
            var tm = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/TagManager.asset")[0]);
            var layers = tm.FindProperty("layers");
            string[] names = { null, null, null, null, "Water", null, null, null, "Player", "Enemy", "Hitbox", "Interact", "Pickup", "Projectile", "Climb", "NoCam" };
            for (int i = 8; i < names.Length; i++) if (names[i] != null) layers.GetArrayElementAtIndex(i).stringValue = names[i];
            tm.ApplyModifiedProperties();
        }

        // ------------------------------------------------------------------ quality
        static UniversalRenderPipelineAsset Asset(string name, string copyFrom)
        {
            string p = $"{Settings}/{name}.asset";
            var a = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(p);
            if (!a) { AssetDatabase.CopyAsset($"{Settings}/{copyFrom}.asset", p); a = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(p); }
            return a;
        }

        static void Tune(UniversalRenderPipelineAsset a, int msaa, float scale, int shadowRes, float shadowDist, int cascades, int softQuality, int addLights, bool hdr = true)
        {
            var so = new SerializedObject(a);
            void I(string n, int v) { var p = so.FindProperty(n); if (p != null) p.intValue = v; else Debug.LogWarning("[EG] no field " + n); }
            void F(string n, float v) { var p = so.FindProperty(n); if (p != null) p.floatValue = v; else Debug.LogWarning("[EG] no field " + n); }
            void B(string n, bool v) { var p = so.FindProperty(n); if (p != null) p.boolValue = v; else Debug.LogWarning("[EG] no field " + n); }
            B("m_RequireDepthTexture", true);
            B("m_RequireOpaqueTexture", true);
            B("m_SupportsHDR", hdr);
            I("m_MSAA", msaa);
            F("m_RenderScale", scale);
            B("m_MainLightShadowsSupported", true);
            I("m_MainLightShadowmapResolution", shadowRes);
            I("m_AdditionalLightsRenderingMode", 1);
            I("m_AdditionalLightsPerObjectLimit", addLights);
            B("m_AdditionalLightShadowsSupported", false);
            F("m_ShadowDistance", shadowDist);
            I("m_ShadowCascadeCount", cascades);
            if (cascades == 4) { var c4 = so.FindProperty("m_Cascade4Split"); if (c4 != null) c4.vector3Value = new Vector3(0.06f, 0.18f, 0.42f); }
            if (cascades == 2) F("m_Cascade2Split", 0.25f);
            B("m_SoftShadowsSupported", softQuality > 0);
            I("m_SoftShadowQuality", Mathf.Max(1, softQuality));
            F("m_ShadowDepthBias", 0.6f);
            F("m_ShadowNormalBias", 0.6f);
            B("m_UseSRPBatcher", true);
            I("m_ColorGradingMode", hdr ? 1 : 0);
            so.ApplyModifiedProperties();
            EditorUtility.SetDirty(a);
        }

        static void SetupQuality()
        {
            var ultra = Asset("PC_RPAsset", "PC_RPAsset");
            var high = Asset("High_RPAsset", "PC_RPAsset");
            var medium = Asset("Mobile_RPAsset", "Mobile_RPAsset");
            var low = Asset("Low_RPAsset", "Mobile_RPAsset");
            Tune(ultra, 4, 1f, 4096, 150f, 4, 3, 8);
            Tune(high, 2, 1f, 2048, 110f, 4, 2, 6);
            Tune(medium, 2, 0.9f, 2048, 70f, 2, 1, 4);
            Tune(low, 1, 0.75f, 1024, 45f, 1, 0, 2);
            AddFog("PC_Renderer");
            AddFog("Mobile_Renderer");

            var qs = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/QualitySettings.asset")[0]);
            var arr = qs.FindProperty("m_QualitySettings");
            // keep the template's first entry as a template and rebuild four levels
            while (arr.arraySize < 4) arr.InsertArrayElementAtIndex(arr.arraySize - 1);
            while (arr.arraySize > 4) arr.DeleteArrayElementAtIndex(arr.arraySize - 1);
            string[] names = { "Low", "Medium", "High", "Ultra" };
            UniversalRenderPipelineAsset[] assets = { low, medium, high, ultra };
            for (int i = 0; i < 4; i++)
            {
                var e = arr.GetArrayElementAtIndex(i);
                e.FindPropertyRelative("name").stringValue = names[i];
                e.FindPropertyRelative("customRenderPipeline").objectReferenceValue = assets[i];
                Set(e, "vSyncCount", 1);
                Set(e, "antiAliasing", 0);
                Set(e, "anisotropicTextures", i >= 2 ? 2 : 1);
                Set(e, "globalTextureMipmapLimit", i == 0 ? 1 : 0);
                Set(e, "lodBias", i switch { 0 => 0.6f, 1 => 0.9f, 2 => 1.5f, _ => 2.2f });
                Set(e, "skinWeights", i >= 2 ? 4 : 2);
                Set(e, "particleRaycastBudget", i >= 2 ? 1024 : 256);
                Set(e, "realtimeReflectionProbes", 1);
                Set(e, "softParticles", 0);
            }
            qs.FindProperty("m_CurrentQuality").intValue = 3;
            var per = qs.FindProperty("m_PerPlatformDefaultQuality");
            if (per != null)
                for (int i = 0; i < per.arraySize; i++)
                {
                    var el = per.GetArrayElementAtIndex(i);
                    string plat = el.FindPropertyRelative("first").stringValue;
                    el.FindPropertyRelative("second").intValue = plat is "Android" or "iPhone" or "Nintendo Switch" or "WebGL" ? 1 : 3;
                }
            qs.ApplyModifiedProperties();
            GraphicsSettings.defaultRenderPipeline = ultra;
            EditorUtility.SetDirty(GraphicsSettings.GetGraphicsSettings());
        }

        static void Set(SerializedProperty e, string n, int v) { var p = e.FindPropertyRelative(n); if (p != null) p.intValue = v; }
        static void Set(SerializedProperty e, string n, float v) { var p = e.FindPropertyRelative(n); if (p != null) p.floatValue = v; }

        static void AddFog(string rendererName)
        {
            var data = AssetDatabase.LoadAssetAtPath<UniversalRendererData>($"{Settings}/{rendererName}.asset");
            if (!data) { Debug.LogWarning("[EG] renderer not found " + rendererName); return; }
            var mat = AssetDatabase.LoadAssetAtPath<Material>($"{MaterialBuilder.Dir}/FogPass.mat");
            if (!mat) { MaterialBuilder.BuildAll(); mat = AssetDatabase.LoadAssetAtPath<Material>($"{MaterialBuilder.Dir}/FogPass.mat"); }
            var existing = data.rendererFeatures.OfType<FullScreenPassRendererFeature>().FirstOrDefault(f => f.name == "EGFog");
            if (!existing)
            {
                existing = ScriptableObject.CreateInstance<FullScreenPassRendererFeature>();
                existing.name = "EGFog";
                AssetDatabase.AddObjectToAsset(existing, data);
                data.rendererFeatures.Add(existing);
                AssetDatabase.TryGetGUIDAndLocalFileIdentifier(existing, out _, out long localId);
                var so = new SerializedObject(data);
                var map = so.FindProperty("m_RendererFeatureMap");
                map.arraySize++;
                map.GetArrayElementAtIndex(map.arraySize - 1).longValue = localId;
                so.ApplyModifiedProperties();
            }
            existing.injectionPoint = FullScreenPassRendererFeature.InjectionPoint.BeforeRenderingTransparents;
            existing.fetchColorBuffer = true;
            existing.requirements = ScriptableRenderPassInput.Depth;
            existing.passMaterial = mat;
            existing.passIndex = 0;
            existing.SetActive(true);
            EditorUtility.SetDirty(existing);
            EditorUtility.SetDirty(data);
        }

        static void SetupScene()
        {
            Directory.CreateDirectory("Assets/Scenes");
            if (!File.Exists(MainScene))
            {
                var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
                EditorSceneManager.SaveScene(scene, MainScene);
            }
            if (File.Exists("Assets/Scenes/SampleScene.unity")) AssetDatabase.DeleteAsset("Assets/Scenes/SampleScene.unity");
            if (File.Exists("Assets/InputSystem_Actions.inputactions")) AssetDatabase.DeleteAsset("Assets/InputSystem_Actions.inputactions");
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(MainScene, true) };
        }
    }
}
