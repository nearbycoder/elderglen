using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Elderglen.EditorTools
{
    /// <summary>Builds Resources/ArtRegistry.asset: every model (+ clips), sound, UI sprite, font and material by id.</summary>
    public static class RegistryBuilder
    {
        const string Path_ = "Assets/Game/Resources/ArtRegistry.asset";

        [MenuItem("Elderglen/Build Registry")]
        public static void Build()
        {
            var reg = AssetDatabase.LoadAssetAtPath<ArtRegistry>(Path_);
            if (!reg) { reg = ScriptableObject.CreateInstance<ArtRegistry>(); AssetDatabase.CreateAsset(reg, Path_); }
            reg.models.Clear(); reg.sounds.Clear(); reg.sprites.Clear(); reg.materials.Clear(); reg.fonts.Clear();

            foreach (var guid in AssetDatabase.FindAssets("t:Model", new[] { "Assets/Game/Art" }))
            {
                string p = AssetDatabase.GUIDToAssetPath(guid);
                if (p.Contains("/_test/") || p.Contains("/_wip/")) continue;
                var go = AssetDatabase.LoadAssetAtPath<GameObject>(p);
                if (!go) continue;
                var clips = AssetDatabase.LoadAllAssetsAtPath(p).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview__")).ToArray();
                reg.models.Add(new ArtRegistry.ModelEntry { id = Path.GetFileNameWithoutExtension(p), prefab = go, clips = clips });
            }
            foreach (var guid in AssetDatabase.FindAssets("t:AudioClip", new[] { "Assets/Game/Audio" }))
            {
                string p = AssetDatabase.GUIDToAssetPath(guid);
                var c = AssetDatabase.LoadAssetAtPath<AudioClip>(p);
                if (c) reg.sounds.Add(new ArtRegistry.SoundEntry { id = Path.GetFileNameWithoutExtension(p), clip = c });
            }
            if (AssetDatabase.IsValidFolder("Assets/Game/Art/UI"))
                foreach (var guid in AssetDatabase.FindAssets("t:Sprite", new[] { "Assets/Game/Art/UI" }))
                {
                    string p = AssetDatabase.GUIDToAssetPath(guid);
                    var s = AssetDatabase.LoadAssetAtPath<Sprite>(p);
                    if (s) reg.sprites.Add(new ArtRegistry.SpriteEntry { id = Path.GetFileNameWithoutExtension(p), sprite = s });
                }
            if (AssetDatabase.IsValidFolder("Assets/Game/Art/Fonts"))
                foreach (var guid in AssetDatabase.FindAssets("t:Font", new[] { "Assets/Game/Art/Fonts" }))
                {
                    string p = AssetDatabase.GUIDToAssetPath(guid);
                    var f = AssetDatabase.LoadAssetAtPath<Font>(p);
                    if (f) reg.fonts.Add(new ArtRegistry.FontEntry { id = Path.GetFileNameWithoutExtension(p), font = f });
                }
            foreach (var guid in AssetDatabase.FindAssets("t:Material", new[] { MaterialBuilder.Dir }))
            {
                string p = AssetDatabase.GUIDToAssetPath(guid);
                var m = AssetDatabase.LoadAssetAtPath<Material>(p);
                if (m) reg.materials.Add(new ArtRegistry.MaterialEntry { id = Path.GetFileNameWithoutExtension(p), material = m });
            }
            EditorUtility.SetDirty(reg);
            AssetDatabase.SaveAssets();
            Debug.Log($"[EG] registry: {reg.models.Count} models, {reg.sounds.Count} sounds, {reg.sprites.Count} sprites, {reg.fonts.Count} fonts, {reg.materials.Count} materials");
        }
    }
}
