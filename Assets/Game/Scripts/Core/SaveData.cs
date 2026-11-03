using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace Elderglen
{
    public enum ItemId { None, Wayblade, BarkShield, SeedSling, ReedPipe, EmberBranch, Map, Compass, BossKey }

    [Serializable]
    public class SaveData
    {
        public int version = 1;
        public string region = "mossbrook";
        public string spawn = "wren_house";
        public int maxHealth = 12;      // quarter hearts (12 = 3 hearts)
        public int health = 12;
        public int glimmers = 0;
        public int walletMax = 99;
        public int seeds = 0;
        public int emberBranches = 0;
        public int heartPieces = 0;
        public float timeOfDay = 0.35f; // 0..1, 0.25 = sunrise, 0.5 = noon, 0.75 = sunset
        public float playSeconds;
        public List<string> items = new();      // ItemId names owned
        public List<string> flags = new();      // story / world flags, opened chests, broken walls...
        public List<string> songs = new();
        public string slotX = "None", slotY = "None", slotR = "None";
        public List<KeyCount> keys = new();

        [Serializable] public class KeyCount { public string dungeon; public int count; }

        public bool Has(ItemId i) => items.Contains(i.ToString());
        public void Give(ItemId i) { if (!Has(i)) items.Add(i.ToString()); }
        public bool Flag(string f) => flags.Contains(f);
        public void SetFlag(string f) { if (!flags.Contains(f)) flags.Add(f); }

        public int Keys(string dungeon) { foreach (var k in keys) if (k.dungeon == dungeon) return k.count; return 0; }
        public void AddKeys(string dungeon, int n)
        {
            foreach (var k in keys) if (k.dungeon == dungeon) { k.count = Mathf.Max(0, k.count + n); return; }
            keys.Add(new KeyCount { dungeon = dungeon, count = Mathf.Max(0, n) });
        }

        public ItemId Slot(int i) => Enum.TryParse(i == 0 ? slotX : i == 1 ? slotY : slotR, out ItemId id) ? id : ItemId.None;
        public void SetSlot(int i, ItemId id)
        {
            // an item lives in one slot only
            for (int k = 0; k < 3; k++) if (Slot(k) == id && id != ItemId.None) SetSlotRaw(k, ItemId.None);
            SetSlotRaw(i, id);
        }
        void SetSlotRaw(int i, ItemId id) { if (i == 0) slotX = id.ToString(); else if (i == 1) slotY = id.ToString(); else slotR = id.ToString(); }

        // ---- persistence
        public static string PathFor(int slot) => Path.Combine(Application.persistentDataPath, $"save{slot}.json");
        public static bool Exists(int slot = 0) => File.Exists(PathFor(slot));

        public void Write(int slot = 0)
        {
            try
            {
                string p = PathFor(slot), tmp = p + ".tmp";
                File.WriteAllText(tmp, JsonUtility.ToJson(this, true));
                if (File.Exists(p)) File.Delete(p);
                File.Move(tmp, p);
            }
            catch (Exception e) { Debug.LogWarning("[EG] save failed: " + e.Message); }
        }

        public static SaveData Read(int slot = 0)
        {
            try
            {
                if (!Exists(slot)) return null;
                var d = JsonUtility.FromJson<SaveData>(File.ReadAllText(PathFor(slot)));
                return d;
            }
            catch (Exception e) { Debug.LogWarning("[EG] save unreadable: " + e.Message); return null; }
        }
    }

    /// <summary>Player preferences, stored in PlayerPrefs.</summary>
    public static class Settings
    {
        public static int Quality { get => PlayerPrefs.GetInt("eg.quality", DefaultQuality()); set { PlayerPrefs.SetInt("eg.quality", value); Apply(); } }
        public static float MusicVolume { get => PlayerPrefs.GetFloat("eg.music", 0.8f); set => PlayerPrefs.SetFloat("eg.music", value); }
        public static float SfxVolume { get => PlayerPrefs.GetFloat("eg.sfx", 1f); set => PlayerPrefs.SetFloat("eg.sfx", value); }
        public static bool Rumble { get => PlayerPrefs.GetInt("eg.rumble", 1) == 1; set => PlayerPrefs.SetInt("eg.rumble", value ? 1 : 0); }
        public static bool InvertY { get => PlayerPrefs.GetInt("eg.inverty", 0) == 1; set { PlayerPrefs.SetInt("eg.inverty", value ? 1 : 0); GameInput.InvertY = value; } }
        public static float CameraSpeed { get => PlayerPrefs.GetFloat("eg.camspeed", 1f); set { PlayerPrefs.SetFloat("eg.camspeed", value); GameInput.LookSensitivity = value; } }
        public static bool HoldTarget { get => PlayerPrefs.GetInt("eg.holdtarget", 1) == 1; set => PlayerPrefs.SetInt("eg.holdtarget", value ? 1 : 0); }

        public static readonly string[] QualityNames = { "Low", "Medium", "High", "Ultra" };

        public static int DefaultQuality()
        {
            if (Application.isMobilePlatform) return SystemInfo.systemMemorySize > 6000 ? 1 : 0;
            if (Application.platform == RuntimePlatform.WebGLPlayer) return 1;   // browsers: Medium
            return SystemInfo.graphicsMemorySize >= 4000 ? 3 : 2;
        }

        public static void Apply()
        {
            int q = Mathf.Clamp(Quality, 0, 3);
            if (QualitySettings.names.Length >= 4) QualitySettings.SetQualityLevel(q, true);
            GameInput.InvertY = InvertY;
            GameInput.LookSensitivity = CameraSpeed;
            Application.targetFrameRate = Application.isMobilePlatform ? 30 + (q >= 1 ? 30 : 0) : -1;
        }

        /// <summary>Grass density / draw distance multipliers by tier.</summary>
        public static float GrassDensity => Quality switch { 0 => 0.25f, 1 => 0.45f, 2 => 0.8f, _ => 1f };
        public static float GrassDistance => Quality switch { 0 => 28f, 1 => 40f, 2 => 60f, _ => 80f };
    }
}
