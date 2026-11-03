using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Elderglen.EditorTools
{
    /// <summary>Import rules for Blender FBX, textures and audio.</summary>
    public class ArtImport : AssetPostprocessor
    {
        static readonly HashSet<string> LoopNames = new()
        {
            "idle", "idle_2", "idle_alert", "walk", "run", "walk_back", "strafe_left", "strafe_right", "fall", "spin_charge", "shield_hold", "shield_walk",
            "push", "pull", "hang", "ladder_climb", "play_pipe", "aim", "swim", "sit", "talk", "staff_idle", "wipe_counter", "chop", "sweep",
            "swing_practice", "move", "fly", "ceiling_idle", "stunned", "crouch", "flutter", "hover", "sway", "burrowed",
            "glide", "rest", "sit_eat", "climb", "graze", "alert",
        };

        static bool IsCharacter(string path) => path.Replace('\\', '/').Contains("/Art/Characters/") && !path.Contains("/Props/");

        void OnPreprocessModel()
        {
            var mi = (ModelImporter)assetImporter;
            mi.globalScale = 1f;
            mi.useFileScale = true;
            mi.importBlendShapes = true;
            mi.importCameras = false;
            mi.importLights = false;
            mi.isReadable = true;
            mi.meshCompression = ModelImporterMeshCompression.Off;
            mi.importNormals = ModelImporterNormals.Import;
            mi.importTangents = ModelImporterTangents.CalculateMikk;
            mi.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
            mi.materialLocation = ModelImporterMaterialLocation.InPrefab;
            // props are authored for baked axis conversion: grip at the origin, blade along +Y
            mi.bakeAxisConversion = assetPath.Replace('\\', '/').Contains("/Characters/Props/");
            if (IsCharacter(assetPath))
            {
                mi.animationType = ModelImporterAnimationType.Generic;
                mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
                mi.importAnimation = true;
                mi.optimizeGameObjects = false;
                mi.animationCompression = ModelImporterAnimationCompression.Optimal;
                mi.resampleCurves = true;
            }
            else
            {
                mi.animationType = ModelImporterAnimationType.None;
                mi.importAnimation = false;
            }
            // remap Blender materials onto the ones built from the manifests
            foreach (var guid in AssetDatabase.FindAssets("M_ t:Material", new[] { MaterialBuilder.Dir }))
            {
                var m = AssetDatabase.LoadAssetAtPath<Material>(AssetDatabase.GUIDToAssetPath(guid));
                if (m && m.name.StartsWith("M_")) mi.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), m.name), m);
            }
        }

        void OnPreprocessAnimation()
        {
            if (!IsCharacter(assetPath)) return;
            var mi = (ModelImporter)assetImporter;
            var defaults = mi.defaultClipAnimations;
            if (defaults == null || defaults.Length == 0) return;
            var clips = new List<ModelImporterClipAnimation>();
            var seen = new HashSet<string>();
            foreach (var c in defaults)
            {
                string n = c.name;
                int bar = n.LastIndexOf('|');
                if (bar >= 0) n = n.Substring(bar + 1);
                if (n.EndsWith("_loop")) { }
                if (!seen.Add(n)) continue;
                c.name = n;
                bool loop = LoopNames.Contains(n) || n.EndsWith("_loop");
                c.loopTime = loop;
                c.loopPose = false;
                c.lockRootRotation = true;
                c.lockRootHeightY = false;
                c.lockRootPositionXZ = true;
                c.keepOriginalPositionY = true;
                c.keepOriginalPositionXZ = true;
                c.keepOriginalOrientation = true;
                clips.Add(c);
            }
            mi.clipAnimations = clips.ToArray();
        }

        void OnPostprocessModel(GameObject root)
        {
            // collision meshes: hide their renderers (Prim.AddColliders turns them into MeshColliders at runtime)
            foreach (var r in root.GetComponentsInChildren<Renderer>(true))
                if (r.name.StartsWith("collider")) r.enabled = false;
            foreach (var r in root.GetComponentsInChildren<Renderer>(true))
            {
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
                r.lightProbeUsage = UnityEngine.Rendering.LightProbeUsage.BlendProbes;
            }
            // LOD groups (built from the _LOD0/_LOD1/_LOD2 names): keep the full model until it is small on screen.
            // Unity's defaults (60% / 30%) would drop trees to their thin LOD1 a few metres away.
            foreach (var lg in root.GetComponentsInChildren<LODGroup>(true))
            {
                var lods = lg.GetLODs();
                for (int i = 0; i < lods.Length; i++)
                {
                    float h = lods.Length == 1 ? 0.01f : i == 0 ? 0.2f : i == 1 ? (lods.Length > 2 ? 0.045f : 0.012f) : 0.006f;
                    lods[i].screenRelativeTransitionHeight = h;
                    lods[i].fadeTransitionWidth = 0.15f;
                }
                lg.SetLODs(lods);
                lg.fadeMode = LODFadeMode.CrossFade;
                lg.animateCrossFading = true;
                lg.RecalculateBounds();
            }
        }

        void OnPreprocessTexture()
        {
            var ti = (TextureImporter)assetImporter;
            string p = assetPath.Replace('\\', '/');
            string file = Path.GetFileNameWithoutExtension(p).ToLowerInvariant();
            if (!p.StartsWith("Assets/Game/")) return;
            if (p.Contains("/Art/UI/"))
            {
                ti.textureType = TextureImporterType.Sprite;
                ti.spriteImportMode = SpriteImportMode.Single;
                ti.mipmapEnabled = false;
                ti.alphaIsTransparency = true;
                ti.maxTextureSize = 2048;
                ti.textureCompression = TextureImporterCompression.CompressedHQ;
                // 9-slice borders (left, bottom, right, top) per sprite; rings, icons and the minimap frame stay Simple
                ti.spriteBorder = file switch
                {
                    "ui_panel_menu" => new Vector4(96, 96, 96, 96),
                    "ui_panel_toast" => new Vector4(40, 40, 40, 40),
                    "ui_areabanner" => new Vector4(120, 0, 120, 0),
                    "ui_panel_dialogue" => new Vector4(64, 64, 64, 64),
                    "ui_panel_parchment" => new Vector4(48, 48, 48, 48),
                    "ui_panel_small" => new Vector4(24, 24, 24, 24),
                    _ => Vector4.zero,
                };
                return;
            }
            ti.maxTextureSize = 2048;
            ti.mipmapEnabled = true;
            ti.anisoLevel = p.Contains("/terrain/") ? 8 : 4;
            ti.wrapMode = TextureWrapMode.Repeat;
            if (file.EndsWith("_normal") || file.EndsWith("_n"))
            {
                ti.textureType = TextureImporterType.NormalMap;
            }
            else if (file.EndsWith("_mask") || file.EndsWith("_orm"))
            {
                ti.textureType = TextureImporterType.Default;
                ti.sRGBTexture = false;
            }
            else
            {
                ti.textureType = TextureImporterType.Default;
                ti.sRGBTexture = true;
                ti.alphaIsTransparency = true;
            }
            ti.textureCompression = TextureImporterCompression.CompressedHQ;
        }

        void OnPreprocessAudio()
        {
            var ai = (AudioImporter)assetImporter;
            string p = assetPath.Replace('\\', '/');
            var s = ai.defaultSampleSettings;
            if (p.Contains("/Music/") || p.Contains("/Ambience/"))
            {
                s.loadType = p.Contains("jingle_") || p.Contains("song_") ? AudioClipLoadType.CompressedInMemory : AudioClipLoadType.Streaming;
                s.compressionFormat = AudioCompressionFormat.Vorbis;
                s.quality = 0.7f;
                ai.loadInBackground = true;
            }
            else
            {
                s.loadType = AudioClipLoadType.DecompressOnLoad;
                s.compressionFormat = AudioCompressionFormat.Vorbis;
                s.quality = 0.8f;
            }
            s.preloadAudioData = !p.Contains("/Music/");
            ai.defaultSampleSettings = s;
            ai.forceToMono = p.Contains("/SFX/") && !p.Contains("jingle");
        }
    }
}
