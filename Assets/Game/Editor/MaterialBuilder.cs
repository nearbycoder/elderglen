using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace Elderglen.EditorTools
{
    /// <summary>Builds every material: the built-in looks (fallback geometry, FX, sky, terrain, water) and the
    /// Blender manifests in ArtSource/materials/*.json. All go to Assets/Game/Resources/Materials.</summary>
    public static class MaterialBuilder
    {
        public const string Dir = "Assets/Game/Resources/Materials";
        const string Tex = "Assets/Game/Art/Textures/";

        [MenuItem("Elderglen/Build Materials")]
        public static void BuildAll()
        {
            Directory.CreateDirectory(Dir);
            BuildBuiltIns();
            int n = BuildManifests();
            n += AutoMaterials();
            AssetDatabase.SaveAssets();
            Debug.Log($"[EG] materials built ({n} from manifests)");
        }

        // ------------------------------------------------------------------ helpers
        static Material Get(string name, string shaderName)
        {
            string path = $"{Dir}/{name}.mat";
            var sh = Shader.Find(shaderName);
            if (!sh) { Debug.LogError($"[EG] shader not found: {shaderName}"); sh = Shader.Find("Elderglen/Lit"); }
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (!m) { m = new Material(sh) { name = name }; AssetDatabase.CreateAsset(m, path); }
            else if (m.shader != sh) m.shader = sh;
            m.shaderKeywords = new string[0];
            return m;
        }

        static Texture2D T(string path) => string.IsNullOrEmpty(path) ? null : AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        static Texture2D TexSet(string baseName, string kind) => T($"{Tex}{baseName}_{kind}.png");

        static Color Hex(string h) { ColorUtility.TryParseHtmlString(h.StartsWith("#") ? h : "#" + h, out var c); return c; }

        static Material Lit(string name, string color, float smooth = 0.3f, float metal = 0f, string tex = null, float tiling = 1f)
        {
            var m = Get(name, "Elderglen/Lit");
            m.SetColor("_BaseColor", Hex(color));
            m.SetFloat("_Smoothness", smooth);
            m.SetFloat("_Metallic", metal);
            m.SetFloat("_VertexColor", 1f);
            m.SetFloat("_RimPower", 4f);
            m.SetColor("_RimColor", new Color(1f, 0.95f, 0.85f, 0.08f));
            m.SetFloat("_Cull", 2);
            m.SetFloat("_WorldUV", 0);
            m.SetTextureScale("_BaseMap", Vector2.one * tiling);
            if (tex != null) ApplyTexSet(m, tex);
            EditorUtility.SetDirty(m);
            return m;
        }

        static void ApplyTexSet(Material m, string baseName)
        {
            var a = TexSet(baseName, "albedo");
            var n = TexSet(baseName, "normal");
            var k = TexSet(baseName, "mask");
            if (a) m.SetTexture("_BaseMap", a);
            if (n) { m.SetTexture("_BumpMap", n); m.EnableKeyword("_NORMALMAP"); }
            if (k) { m.SetTexture("_MaskMap", k); m.EnableKeyword("_MASKMAP"); }
        }

        static void Character(Material m)
        {
            m.SetFloat("_Wrap", 0.45f);
            m.SetColor("_RimColor", new Color(1f, 0.93f, 0.8f, 0.35f));
            m.SetFloat("_RimPower", 3.2f);
        }

        static void Foliage(Material m, bool alpha)
        {
            m.EnableKeyword("_WIND");
            m.SetFloat("_WindStrength", 1f);
            m.SetFloat("_Flutter", 1f);
            m.SetFloat("_Wrap", 0.5f);
            m.SetFloat("_Translucency", 0.7f);
            m.SetFloat("_Cull", 0);
            m.SetFloat("_CamFade", 1.4f);   // leaf cards in front of the lens dither away
            if (alpha)
            {
                m.EnableKeyword("_ALPHATEST_ON");
                m.SetFloat("_Cutoff", 0.45f);
                m.SetFloat("_AlphaToMask", 1);
                m.renderQueue = (int)RenderQueue.AlphaTest;
            }
        }

        static void Emissive(Material m, Color c, float strength)
        {
            m.EnableKeyword("_EMISSION");
            m.SetColor("_EmissionColor", c * strength);
            m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.None;
        }

        static Material Fx(string name, bool additive, float soft = 1f, bool shaft = false)
        {
            var m = Get(name, "Elderglen/Fx");
            m.SetFloat("_SrcBlend", (float)BlendMode.One);
            m.SetFloat("_DstBlend", additive ? (float)BlendMode.One : (float)BlendMode.OneMinusSrcAlpha);
            m.SetFloat("_Soft", soft);
            m.SetFloat("_ShaftFade", shaft ? 1 : 0);
            m.SetColor("_BaseColor", Color.white);
            m.renderQueue = (int)RenderQueue.Transparent + (shaft ? 10 : 0);
            EditorUtility.SetDirty(m);
            return m;
        }

        static Material Terrain(string name, string l0, string l1, string l2, string l3, string l4, Vector4 tiling, float t4, string tint)
        {
            var m = Get(name, "Elderglen/Terrain");
            string[] layers = { l0, l1, l2, l3, l4 };
            for (int i = 0; i < 5; i++)
            {
                var a = TexSet("terrain/" + layers[i], "albedo");
                var n = TexSet("terrain/" + layers[i], "normal");
                if (a) m.SetTexture("_L" + i, a);
                if (n) m.SetTexture("_N" + i, n);
            }
            m.SetVector("_Tiling", tiling);
            m.SetFloat("_Tiling4", t4);
            m.SetColor("_Tint0", Hex(tint));
            EditorUtility.SetDirty(m);
            return m;
        }

        // ------------------------------------------------------------------ built-ins
        static void BuildBuiltIns()
        {
            Get("Sky", "Elderglen/Sky");
            Get("FogPass", "Hidden/Elderglen/FogPass");

            Fx("FxAdditive", true);
            Fx("FxAlpha", false);
            Fx("FxShaft", true, 0f, true);
            var fenWing = Fx("FenWing", true, 0f); fenWing.SetColor("_BaseColor", new Color(1f, 0.95f, 0.8f, 0.6f));

            // characters (fallback figure)
            Character(Lit("Skin", "#e9b993", 0.35f)); Character(Lit("Tunic", "#456f2c", 0.2f)); Character(Lit("Leather", "#6e4626", 0.35f));
            Character(Lit("Hair", "#93401f", 0.4f)); Character(Lit("Cloth", "#c6b089", 0.15f)); Character(Lit("Mantle", "#c49a2c", 0.2f));
            Character(Lit("Linen", "#e6dcc3", 0.15f));
            Lit("Eye", "#14110f", 0.9f);
            var fen = Lit("FenCore", "#fff4d8", 0.5f); Emissive(fen, new Color(1f, 0.95f, 0.8f), 3.5f);
            Lit("Steel", "#c9cdd2", 0.78f, 0.95f); Lit("Brass", "#c9a043", 0.62f, 1f); Lit("Iron", "#47464a", 0.4f, 0.85f);

            // world (fallback kit)
            Lit("Wood", "#ffffff", 0.25f, 0f, "env/T_Wood");
            Lit("Planks", "#ffffff", 0.25f, 0f, TexSet("env/T_Planks", "albedo") ? "env/T_Planks" : "env/T_Wood");
            Lit("Bark", "#ffffff", 0.2f, 0f, "env/T_BarkOak", 0.5f);
            var leaves = Lit("Leaves", "#55822e", 0.25f); Foliage(leaves, false); leaves.SetFloat("_WindStrength", 0.35f);
            var bush = Lit("BushLeaves", "#4e7a2c", 0.25f); Foliage(bush, false); bush.SetFloat("_WindStrength", 0.2f);
            var pine = Lit("PineNeedles", "#2f4d27", 0.2f); Foliage(pine, false); pine.SetFloat("_WindStrength", 0.2f);
            Lit("Rock", "#ffffff", 0.25f, 0f, "terrain/T_TerrainRock", 0.25f);
            Lit("Stone", "#ffffff", 0.3f, 0f, "terrain/T_TerrainCobble", 0.4f);
            Lit("StoneDark", "#8a8478", 0.3f, 0f, "terrain/T_TerrainRock", 0.3f);
            Lit("Clay", "#a8653c", 0.35f); Lit("Thatch", "#b38d4c", 0.1f); Lit("Door", "#5d3c22", 0.3f);
            Emissive(Lit("WindowGlow", "#ffcf8a", 0.5f), new Color(1f, 0.7f, 0.35f), 2.5f);
            Emissive(Lit("LanternGlow", "#ffd9a0", 0.5f), new Color(1f, 0.7f, 0.35f), 4f);
            Lit("DoorBoss", "#3b2a2c", 0.35f); Lit("ChestBlue", "#2c4c8c", 0.45f);
            Lit("BlockRune", "#86806f", 0.3f, 0f, "terrain/T_TerrainCobble", 0.5f);
            Emissive(Lit("SwitchBlue", "#3c6eae", 0.5f), new Color(0.3f, 0.6f, 1f), 0.8f);
            Emissive(Lit("EyeGlow", "#ff9a3c", 0.7f), new Color(1f, 0.55f, 0.15f), 3f);
            Lit("Vines", "#3d5e2b", 0.2f);
            Emissive(Lit("GemGreen", "#3fe06a", 0.9f), new Color(0.2f, 1f, 0.4f), 1.2f);
            Emissive(Lit("GemBlue", "#3f86ff", 0.9f), new Color(0.2f, 0.5f, 1f), 1.2f);
            Emissive(Lit("GemRed", "#ff3d3d", 0.9f), new Color(1f, 0.2f, 0.2f), 1.2f);
            Emissive(Lit("GemViolet", "#b05cff", 0.9f), new Color(0.7f, 0.3f, 1f), 1.2f);
            Lit("Seed", "#8a6a3a", 0.4f);
            Emissive(Lit("EnemySpit", "#7a9a2a", 0.6f), new Color(0.6f, 0.9f, 0.2f), 1.5f);
            Lit("DungeonFloor", "#ffffff", 0.3f, 0f, TexSet("env/T_StoneFloor", "albedo") ? "env/T_StoneFloor" : "terrain/T_TerrainCobble", 0.4f);
            Lit("DungeonWall", "#e0d8c8", 0.25f, 0f, TexSet("env/T_StoneBlocks", "albedo") ? "env/T_StoneBlocks" : "terrain/T_TerrainRock", 0.4f);
            Lit("DungeonCeiling", "#47423a", 0.12f, 0f, TexSet("env/T_StoneBlocks", "albedo") ? "env/T_StoneBlocks" : "terrain/T_TerrainRock", 0.4f);
            Lit("Roots", "#ffffff", 0.2f, 0f, "env/T_RootBark", 0.5f);
            var ember = Lit("Ember", "#3a1a0a", 0.4f); Emissive(ember, new Color(1f, 0.4f, 0.1f), 2f);
            var thorn = Lit("Thorns", "#3a3020", 0.25f, 0f, "env/T_RootBark", 0.5f);

            // terrain
            Terrain("TerrainVale", "T_TerrainGrass", "T_TerrainForestFloor", "T_TerrainDirtPath", "T_TerrainRock", "T_TerrainRiverbedSand", new Vector4(6, 5, 4, 9), 3.5f, "#ffffff");
            Terrain("TerrainField", "T_TerrainGrass", "T_TerrainFieldFlowers", "T_TerrainDirtPath", "T_TerrainRock", "T_TerrainCobble", new Vector4(7, 6, 4, 10), 3f, "#ffffff");
            Terrain("TerrainGrove", "T_TerrainForestFloor", "T_TerrainGrass", "T_TerrainDirtPath", "T_TerrainRock", "T_TerrainCobble", new Vector4(5, 6, 4, 9), 3f, "#e8f0e0");

            // water
            var w = Get("Water", "Elderglen/Water");
            w.renderQueue = (int)RenderQueue.Transparent - 50;
            w.SetFloat("_FoamWidth", 0.2f);
            var wm = Get("WaterMurky", "Elderglen/Water");
            wm.SetColor("_ShallowColor", Hex("#3a5a3a")); wm.SetColor("_DeepColor", Hex("#0d1f14")); wm.SetFloat("_DepthRange", 0.8f);
            wm.renderQueue = (int)RenderQueue.Transparent - 50;

            // grass: painted card tufts from the GrassCards atlas, tinted per region
            var cards = T($"{Tex}env/T_GrassCards_albedo.png");
            Material Meadow(string name, Color root, Color tip, Color dry, float cutoff = 0.42f)
            {
                var gm = Get(name, "Elderglen/Grass");
                gm.SetTexture("_MainTex", cards);
                gm.SetColor("_RootTint", root); gm.SetColor("_TipTint", tip); gm.SetColor("_DryTint", dry);
                gm.SetFloat("_Cutoff", cutoff);
                gm.enableInstancing = true;
                EditorUtility.SetDirty(gm);
                return gm;
            }
            Meadow("Grass", new Color(0.56f, 0.64f, 0.46f), new Color(0.96f, 1.0f, 0.9f), new Color(1.0f, 0.96f, 0.72f));
            Meadow("GrassField", new Color(0.56f, 0.64f, 0.44f), new Color(0.95f, 1.0f, 0.88f), new Color(1.0f, 0.95f, 0.7f));
            Meadow("GrassGrove", new Color(0.46f, 0.56f, 0.46f), new Color(0.82f, 0.94f, 0.8f), new Color(0.9f, 0.92f, 0.72f));
            // ambient life: drifting leaves (one atlas cell per particle) and the creature stand-ins
            var leaf = Lit("FxLeaf", "#ffffff", 0.25f, 0f, "env/T_LeafOak", 1f);
            leaf.EnableKeyword("_ALPHATEST_ON"); leaf.SetFloat("_Cutoff", 0.5f); leaf.SetFloat("_Cull", 0); leaf.SetFloat("_Wrap", 0.6f); leaf.SetFloat("_Translucency", 0.6f);
            leaf.renderQueue = (int)RenderQueue.AlphaTest;
            Lit("BirdBody", "#8a6a48", 0.25f);
            Lit("ButterflyWing", "#f0a030", 0.3f).SetFloat("_Cull", 0);
            Lit("DragonflyWing", "#cfe8ff", 0.8f).SetFloat("_Cull", 0);
            Lit("FishBody", "#7a8a70", 0.6f);
            var far = Get("FarMountain", "Elderglen/Horizon");
            far.SetColor("_BaseColor", Color.white); far.SetFloat("_Haze", 0.34f); far.SetFloat("_HazeHeight", 140f);
            EditorUtility.SetDirty(far);
        }

        // ------------------------------------------------------------------ auto materials
        /// <summary>For every material an FBX uses that no manifest describes, guess one from its name and textures
        /// (T_&lt;Name&gt;_albedo/normal/mask anywhere under Art/Textures; foliage by name).</summary>
        static int AutoMaterials()
        {
            var known = new HashSet<string>(ManifestNames());
            int n = 0;
            var texIndex = new Dictionary<string, string>(System.StringComparer.OrdinalIgnoreCase);
            foreach (var guid in AssetDatabase.FindAssets("t:Texture2D", new[] { "Assets/Game/Art/Textures" }))
            {
                string p = AssetDatabase.GUIDToAssetPath(guid);
                texIndex[Path.GetFileNameWithoutExtension(p)] = p;
            }
            foreach (var guid in AssetDatabase.FindAssets("t:Model", new[] { "Assets/Game/Art" }))
            {
                string mp = AssetDatabase.GUIDToAssetPath(guid);
                foreach (var obj in AssetDatabase.LoadAllAssetsAtPath(mp))
                {
                    if (obj is not Material src) continue;
                    string name = src.name;
                    if (known.Contains(name) || !name.StartsWith("M_")) continue;
                    known.Add(name);
                    string b = name.Substring(2);
                    texIndex.TryGetValue($"T_{b}_albedo", out var a);
                    texIndex.TryGetValue($"T_{b}_normal", out var nn);
                    texIndex.TryGetValue($"T_{b}_mask", out var k);
                    string low = b.ToLowerInvariant();
                    bool foliage = low.Contains("leaf") || low.Contains("leaves") || low.Contains("grass") || low.Contains("fern") || low.Contains("needle")
                        || low.Contains("flower") || low.Contains("reed") || low.Contains("bush") || low.Contains("ivy") || low.Contains("moss_card") || low.Contains("petal");
                    var spec = new Dictionary<string, object>
                    {
                        ["shader"] = foliage ? "foliage" : low.Contains("glow") || low.Contains("crystal") || low.Contains("gem") ? "emissive" : "lit",
                        ["color"] = a != null ? "#ffffff" : "#" + ColorUtility.ToHtmlStringRGB(src.HasProperty("_BaseColor") ? src.GetColor("_BaseColor") : src.color),
                        ["smoothness"] = 0.3,
                    };
                    if (a != null) spec["albedo"] = a;
                    if (nn != null) spec["normal"] = nn;
                    if (k != null) spec["mask"] = k;
                    if (foliage) spec["alphaClip"] = 0.45;
                    if ((string)spec["shader"] == "emissive") { spec["emission"] = spec["color"]; spec["emissionStrength"] = 1.5; }
                    BuildOne(name, spec);
                    n++;
                }
            }
            if (n > 0) Debug.Log($"[EG] auto-built {n} materials from FBX names");
            return n;
        }

        // ------------------------------------------------------------------ manifests
        public static IEnumerable<string> ManifestNames()
        {
            foreach (var f in ManifestFiles())
                if (MiniJson.Parse(File.ReadAllText(f)) is Dictionary<string, object> d)
                    foreach (var k in d.Keys) yield return k;
        }

        static IEnumerable<string> ManifestFiles()
        {
            string dir = Path.Combine(Path.GetDirectoryName(Application.dataPath), "ArtSource/materials");
            if (!Directory.Exists(dir)) yield break;
            foreach (var f in Directory.GetFiles(dir, "*.json")) yield return f;
        }

        static int BuildManifests()
        {
            int n = 0;
            foreach (var file in ManifestFiles())
            {
                object parsed;
                try { parsed = MiniJson.Parse(File.ReadAllText(file)); }
                catch (System.Exception e) { Debug.LogWarning($"[EG] can't read {file}: {e.Message}"); continue; }
                if (parsed is not Dictionary<string, object> mats) continue;
                foreach (var kv in mats)
                {
                    if (kv.Value is not Dictionary<string, object> spec) continue;
                    BuildOne(kv.Key, spec);
                    n++;
                }
            }
            return n;
        }

        static string S(Dictionary<string, object> d, string k, string def = null) => d.TryGetValue(k, out var v) && v is string s ? s : def;
        static float F(Dictionary<string, object> d, string k, float def) => d.TryGetValue(k, out var v) && v is double x ? (float)x : def;
        static bool B(Dictionary<string, object> d, string k) => d.TryGetValue(k, out var v) && v is bool b && b;

        static void BuildOne(string name, Dictionary<string, object> spec)
        {
            string shader = (S(spec, "shader", "lit") ?? "lit").ToLowerInvariant();
            Material m;
            if (shader == "water")
            {
                m = Get(name, "Elderglen/Water");
                m.renderQueue = (int)RenderQueue.Transparent - 50;
                EditorUtility.SetDirty(m);
                return;
            }
            if (shader == "unlit")
            {
                m = Fx(name, false, 0);
                var ta = T(S(spec, "albedo"));
                if (ta) m.SetTexture("_BaseMap", ta);
                m.SetColor("_BaseColor", Hex(S(spec, "color", "#ffffff")));
                return;
            }
            m = Get(name, "Elderglen/Lit");
            m.SetColor("_BaseColor", Hex(S(spec, "color", "#ffffff")));
            m.SetFloat("_Smoothness", F(spec, "smoothness", 0.3f));
            m.SetFloat("_Metallic", F(spec, "metallic", 0f));
            m.SetFloat("_VertexColor", 1f);
            m.SetFloat("_Cull", B(spec, "doubleSided") ? 0 : 2);
            m.SetColor("_RimColor", new Color(1f, 0.95f, 0.85f, 0.06f));
            m.SetFloat("_RimPower", 4f);
            m.SetFloat("_Wrap", 0f);
            m.SetFloat("_Translucency", 0f);
            m.SetFloat("_AlphaToMask", 0);
            m.renderQueue = -1;
            m.SetFloat("_CamFade", 0f);
            var a = T(S(spec, "albedo")); var n = T(S(spec, "normal")); var k = T(S(spec, "mask"));
            if (a) m.SetTexture("_BaseMap", a); else m.SetTexture("_BaseMap", null);
            if (n) { m.SetTexture("_BumpMap", n); m.EnableKeyword("_NORMALMAP"); }
            if (k) { m.SetTexture("_MaskMap", k); m.EnableKeyword("_MASKMAP"); }
            if (spec.TryGetValue("tiling", out var tl) && tl is List<object> tll && tll.Count >= 2)
                m.SetTextureScale("_BaseMap", new Vector2((float)(double)tll[0], (float)(double)tll[1]));
            float clip = F(spec, "alphaClip", 0f);
            // enemies read better against busy backgrounds with the character rim light
            if (shader == "lit" && System.Array.Exists(new[] { "M_Snapvine", "M_Podspitter", "M_Duskwing", "M_Twigling", "M_Thornling", "M_Barkknight", "M_Gorrath" }, e => e == name))
                shader = "character";
            switch (shader)
            {
                case "foliage": Foliage(m, true); if (clip > 0) m.SetFloat("_Cutoff", clip); break;
                case "character": Character(m); break;
                case "cutout":
                    m.EnableKeyword("_ALPHATEST_ON"); m.SetFloat("_Cutoff", clip > 0 ? clip : 0.5f); m.SetFloat("_AlphaToMask", 1);
                    m.renderQueue = (int)RenderQueue.AlphaTest; break;
                case "emissive": break;
            }
            if (clip > 0 && shader == "lit") { m.EnableKeyword("_ALPHATEST_ON"); m.SetFloat("_Cutoff", clip); m.SetFloat("_AlphaToMask", 1); m.renderQueue = (int)RenderQueue.AlphaTest; }
            float es = F(spec, "emissionStrength", 0f);
            if (es > 0 || shader == "emissive") Emissive(m, Hex(S(spec, "emission", "#000000")), Mathf.Max(es, shader == "emissive" ? 1f : 0f));
            EditorUtility.SetDirty(m);
        }
    }
}
