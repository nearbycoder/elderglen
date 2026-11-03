using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Elderglen.EditorTools
{
    public static class Diag
    {
        [MenuItem("Elderglen/Diagnostics/Dump Art")]
        public static void Dump()
        {
            var sb = new System.Text.StringBuilder();
            foreach (var guid in AssetDatabase.FindAssets("t:Model", new[] { "Assets/Game/Art" }))
            {
                string p = AssetDatabase.GUIDToAssetPath(guid);
                var go = AssetDatabase.LoadAssetAtPath<GameObject>(p);
                var clips = AssetDatabase.LoadAllAssetsAtPath(p).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview__")).ToArray();
                var mats = go.GetComponentsInChildren<Renderer>(true).SelectMany(r => r.sharedMaterials).Where(m => m).Select(m => m.name + (m.GetTexture("_BaseMap") ? "" : "(noTex)")).Distinct();
                var smr = go.GetComponentsInChildren<SkinnedMeshRenderer>(true).Length;
                var anim = go.GetComponentInChildren<Animator>();
                sb.AppendLine($"{System.IO.Path.GetFileNameWithoutExtension(p)} | clips {clips.Length} [{string.Join(",", clips.Take(60).Select(c => c.name + (c.isLooping ? "*" : "")))}] | smr {smr} | animator {(anim ? (anim.avatar ? "avatar" : "noavatar") : "none")} | mats {string.Join(",", mats)}");
            }
            System.IO.File.WriteAllText("Logs/art_dump.txt", sb.ToString());
            Debug.Log("[EG] art dump written");
            if (Application.isBatchMode) EditorApplication.Exit(0);
        }
    }
}
