using System;
using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    /// <summary>Index of every imported model, animation clip, sound and sprite, built by the editor
    /// (Elderglen ▸ Build Registry) from Assets/Game/Art and Assets/Game/Audio, so the game can find
    /// assets by id without everything living in Resources.</summary>
    public class ArtRegistry : ScriptableObject
    {
        [Serializable] public class ModelEntry { public string id; public GameObject prefab; public AnimationClip[] clips; }
        [Serializable] public class SoundEntry { public string id; public AudioClip clip; }
        [Serializable] public class SpriteEntry { public string id; public Sprite sprite; }
        [Serializable] public class MaterialEntry { public string id; public Material material; }
        [Serializable] public class FontEntry { public string id; public Font font; }

        public List<ModelEntry> models = new();
        public List<SoundEntry> sounds = new();
        public List<SpriteEntry> sprites = new();
        public List<MaterialEntry> materials = new();
        public List<FontEntry> fonts = new();
    }

    /// <summary>Runtime lookups into the registry.</summary>
    public static class Art
    {
        static ArtRegistry reg;
        static Dictionary<string, ArtRegistry.ModelEntry> models;
        static Dictionary<string, AudioClip> sounds;
        static Dictionary<string, Sprite> sprites;
        static Dictionary<string, Material> materials;
        static Dictionary<string, Font> fonts;
        static Dictionary<string, List<AudioClip>> variations;

        public static ArtRegistry Registry { get { Init(); return reg; } }

        static void Init()
        {
            if (reg != null) return;
            reg = Resources.Load<ArtRegistry>("ArtRegistry");
            if (reg == null) reg = ScriptableObject.CreateInstance<ArtRegistry>();
            models = new(StringComparer.OrdinalIgnoreCase);
            sounds = new(StringComparer.OrdinalIgnoreCase);
            sprites = new(StringComparer.OrdinalIgnoreCase);
            materials = new(StringComparer.OrdinalIgnoreCase);
            fonts = new(StringComparer.OrdinalIgnoreCase);
            variations = new(StringComparer.OrdinalIgnoreCase);
            foreach (var m in reg.models) if (m.prefab) models[m.id] = m;
            foreach (var s in reg.sounds)
            {
                if (!s.clip) continue;
                sounds[s.id] = s.clip;
                // step_grass_3 -> variation group step_grass
                int us = s.id.LastIndexOf('_');
                if (us > 0 && int.TryParse(s.id.Substring(us + 1), out _))
                {
                    string g = s.id.Substring(0, us);
                    if (!variations.TryGetValue(g, out var list)) variations[g] = list = new List<AudioClip>();
                    list.Add(s.clip);
                }
            }
            foreach (var s in reg.sprites) if (s.sprite) sprites[s.id] = s.sprite;
            foreach (var m in reg.materials) if (m.material) materials[m.id] = m.material;
            foreach (var f in reg.fonts) if (f.font) fonts[f.id] = f.font;
        }

        public static bool HasModel(string id) => Entry(id) != null;
        public static GameObject Model(string id) => Entry(id)?.prefab;
        public static AnimationClip[] Clips(string id) => Entry(id)?.clips ?? Array.Empty<AnimationClip>();

        /// <summary>My placement ids → the environment kit's file names (several candidates, first found wins).</summary>
        static readonly Dictionary<string, string[]> Aliases = new(StringComparer.OrdinalIgnoreCase)
        {
            ["TreeOak1"] = new[] { "Tree_Oak_A" }, ["TreeOak2"] = new[] { "Tree_Oak_B" }, ["TreeOak3"] = new[] { "Tree_Oak_C" },
            ["TreePine1"] = new[] { "Tree_Pine_A" }, ["TreePine2"] = new[] { "Tree_Pine_B" }, ["TreeBirch"] = new[] { "Tree_Birch_A" },
            ["TreeField"] = new[] { "Tree_Field_A" }, ["GiantTree1"] = new[] { "Tree_Giant_A" }, ["GiantTree2"] = new[] { "Tree_Giant_B" },
            ["RockSmall1"] = new[] { "Rock_Small_A" }, ["RockMedium1"] = new[] { "Rock_Medium_A" }, ["RockMedium2"] = new[] { "Rock_Medium_B" },
            ["Boulder1"] = new[] { "Boulder_A" }, ["Boulder2"] = new[] { "Boulder_B" },
            ["Cliff1"] = new[] { "Cliff_A" }, ["Cliff2"] = new[] { "Cliff_B" }, ["Cliff3"] = new[] { "Cliff_C" }, ["Cliff4"] = new[] { "Cliff_D", "Cliff_Corner_A" },
            ["Bush1"] = new[] { "Bush_Large_A", "Bush_Large_B" }, ["BushCuttable"] = new[] { "Bush_Cuttable_A" },
            ["Fern1"] = new[] { "Fern_A" }, ["Fern2"] = new[] { "Fern_B" },
            ["Flowers1"] = new[] { "Flowers_Daisy", "Flowers_Poppy" }, ["Flowers2"] = new[] { "Flowers_Bluebell", "Flowers_Lupin" },
            ["MushroomGlow"] = new[] { "Mushroom_Glow" }, ["Stump"] = new[] { "Stump_A" }, ["GrassClump"] = new[] { "Grass_A", "GrassPatch_A" },
            ["Log"] = new[] { "Log_A" },
            ["StumpHouse1"] = new[] { "House_Stump_A" }, ["StumpHouse2"] = new[] { "House_Stump_B" }, ["StumpHouse3"] = new[] { "House_Stump_C" },
            ["StumpHouseGreat"] = new[] { "House_Ysolde" }, ["ShopPell"] = new[] { "Shop_Pell" }, ["StiltHouse1"] = new[] { "House_Stilt_A" },
            ["StiltHouse2"] = new[] { "House_Stilt_B" }, ["Waterwheel"] = new[] { "WaterWheel" }, ["Bunting"] = new[] { "Bunting_6m" },
            ["FenceSection"] = new[] { "Fence_Picket_2m", "Fence_2m" }, ["AntleredWarden"] = new[] { "Warden_Statue" },
            ["LadderWood"] = new[] { "Ladder_5m" }, ["Pot"] = new[] { "Pot_A", "Pot_B" }, ["Hedge"] = new[] { "Bush_Large_B" },
            ["Barrel"] = new[] { "Barrel" }, ["Crate"] = new[] { "Crate" }, ["Bench"] = new[] { "Bench" },
            // dungeon kit
            ["ChestBig"] = new[] { "Dng_Chest_Big" }, ["ChestSmall"] = new[] { "Dng_Chest_Small" },
            ["DoorWood"] = new[] { "Dng_Door_Wood" }, ["DoorLocked"] = new[] { "Dng_Door_Locked" }, ["DoorBoss"] = new[] { "Dng_Door_Boss" },
            ["DoorBarred"] = new[] { "Dng_Door_Bars" }, ["PushBlock"] = new[] { "Dng_PushBlock" }, ["FloorSwitch"] = new[] { "Dng_FloorSwitch" },
            ["EyeSwitch"] = new[] { "Dng_EyeSwitch" }, ["Brazier"] = new[] { "Dng_Brazier" }, ["RootColumn"] = new[] { "Dng_RootColumn_B" },
            ["HangingRoots"] = new[] { "Dng_HangingRoots_A", "Dng_HangingRoots_B" }, ["RootBridge"] = new[] { "Dng_Bridge_Wood" },
            // field kit
            ["StoneBridge"] = new[] { "StoneBridge" }, ["RuinArch"] = new[] { "Ruin_Arch_A" }, ["RuinWall"] = new[] { "Ruin_Wall_A", "Ruin_Wall_C" },
            ["RuinPillar"] = new[] { "Pillar_Broken_A", "Pillar_A" }, ["StandingStone"] = new[] { "StandingStone_B", "StandingStone_A" },
            // pickups
            ["GlimmerGreen"] = new[] { "Glimmer" }, ["GlimmerBlue"] = new[] { "Glimmer" }, ["GlimmerRed"] = new[] { "Glimmer" }, ["GlimmerViolet"] = new[] { "Glimmer" },
        };

        static ArtRegistry.ModelEntry Entry(string id)
        {
            Init();
            if (string.IsNullOrEmpty(id)) return null;
            if (models.TryGetValue(id, out var m)) return m;
            if (Aliases.TryGetValue(id, out var alts))
                foreach (var a in alts) if (models.TryGetValue(a, out m)) { models[id] = m; return m; }
            // fuzzy: "StoneBridge" ~ "Stone_Bridge_A", "Waterwheel" ~ "Water_Wheel"
            string norm = Norm(id);
            foreach (var kv in models)
            {
                string k = Norm(kv.Key);
                if (k == norm || k == norm + "a" || (norm.Length > 4 && k.StartsWith(norm) && k.Length <= norm.Length + 1)) { models[id] = kv.Value; return kv.Value; }
            }
            models[id] = null;
            return null;
        }

        static string Norm(string s)
        {
            var sb = new System.Text.StringBuilder();
            foreach (char c in s.ToLowerInvariant()) if (char.IsLetterOrDigit(c)) sb.Append(c);
            string r = sb.ToString();
            if (r.EndsWith("1")) r = r.Substring(0, r.Length - 1) + "a";
            return r;
        }

        /// <summary>Instantiate a model by id, or null if it hasn't been delivered yet.</summary>
        public static GameObject Spawn(string id, Transform parent = null)
        {
            var p = Model(id);
            if (!p) return null;
            var go = UnityEngine.Object.Instantiate(p, parent, false);
            go.name = id;
            return go;
        }

        /// <summary>A sound by exact id, or a random one of its numbered variations (id "step_grass" -> step_grass_1..4).</summary>
        public static AudioClip Sound(string id)
        {
            Init();
            if (string.IsNullOrEmpty(id)) return null;
            if (variations.TryGetValue(id, out var list) && list.Count > 0) return list[UnityEngine.Random.Range(0, list.Count)];
            return sounds.TryGetValue(id, out var c) ? c : null;
        }

        static readonly Dictionary<string, string> SpriteAliases = new(StringComparer.OrdinalIgnoreCase)
        {
            ["heart_full"] = "UI_Heart_Full", ["heart_3q"] = "UI_Heart_3Q", ["heart_half"] = "UI_Heart_Half", ["heart_1q"] = "UI_Heart_1Q", ["heart_empty"] = "UI_Heart_Empty",
            ["glimmer"] = "UI_Icon_Glimmer", ["icon_key"] = "UI_Icon_Key", ["icon_sword"] = "UI_Item_Sword", ["icon_shield"] = "UI_Item_Shield",
            ["icon_sling"] = "UI_Item_Sling", ["icon_pipe"] = "UI_Item_Pipe", ["icon_ember"] = "UI_Item_EmberBranch", ["icon_map"] = "UI_Item_Map",
            ["icon_compass"] = "UI_Item_Compass", ["icon_bosskey"] = "UI_Item_BossKey", ["icon_seeds"] = "UI_Item_Seeds", ["icon_smallkey"] = "UI_Item_SmallKey",
            ["icon_heartpiece"] = "UI_Item_HeartPiece", ["icon_heartcontainer"] = "UI_Item_HeartContainer",
            ["title_logo"] = "UI_Logo_Elderglen", ["dialogue_panel"] = "UI_Panel_Dialogue", ["small_panel"] = "UI_Panel_Small",
        };

        public static Sprite Sprite(string id)
        {
            Init();
            if (string.IsNullOrEmpty(id)) return null;
            if (sprites.TryGetValue(id, out var s)) return s;
            if (SpriteAliases.TryGetValue(id, out var a) && sprites.TryGetValue(a, out s)) return s;
            return null;
        }

        public static Font Font(string id) { Init(); return fonts.TryGetValue(id, out var f) ? f : null; }

        /// <summary>A material built from the manifests or the built-in library (Resources/Materials), by name.</summary>
        public static Material Mat(string id)
        {
            Init();
            if (materials.TryGetValue(id, out var m)) return m;
            m = Resources.Load<Material>("Materials/" + id);
            if (m) materials[id] = m;
            return m;
        }
    }
}
