using System.Linq;
using UnityEditor;
using UnityEngine;
namespace Elderglen.EditorTools
{
    /// <summary>Diagnostics: prop bounds and character socket frames (Logs/bounds.txt, Logs/sockets.txt).</summary>
    public static class Diag5
    {
        public static void Bounds()
        {
            var sb = new System.Text.StringBuilder();
            foreach (var id in new[] { "Sheath", "Wayblade", "BarkShield", "Dng_Wall_Plain", "Dng_Wall_Roots", "Dng_Ceiling", "Stump_Island", "Ruin_Tower", "Footbridge_Long" })
            {
                var go = Load(id);
                if (!go) { sb.AppendLine(id + ": missing"); continue; }
                var inst = (GameObject)Object.Instantiate(go);
                Bounds b = new Bounds(); bool first = true;
                foreach (var r in inst.GetComponentsInChildren<Renderer>()) { if (r.name.StartsWith("collider")) continue; if (first) { b = r.bounds; first = false; } else b.Encapsulate(r.bounds); }
                sb.AppendLine($"{id}: min {b.min} max {b.max}");
                Object.DestroyImmediate(inst);
            }
            System.IO.File.WriteAllText("Logs/bounds.txt", sb.ToString());
            EditorApplication.Exit(0);
        }

        static GameObject Load(string id)
        {
            var guid = AssetDatabase.FindAssets(id + " t:Model").FirstOrDefault(g => System.IO.Path.GetFileNameWithoutExtension(AssetDatabase.GUIDToAssetPath(g)) == id);
            return guid == null ? null : AssetDatabase.LoadAssetAtPath<GameObject>(AssetDatabase.GUIDToAssetPath(guid));
        }

        public static void Sockets()
        {
            var sb = new System.Text.StringBuilder();
            var inst = (GameObject)Object.Instantiate(Load("Wren"));
            var clip = AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GetAssetPath(Load("Wren"))).OfType<AnimationClip>().FirstOrDefault(c => c.name == "idle");
            for (int pass = 0; pass < 2; pass++)
            {
                if (pass == 1 && clip) clip.SampleAnimation(inst, 0f);
                sb.AppendLine(pass == 0 ? "bind pose" : "idle t=0");
                foreach (var n in new[] { "socket_weapon", "socket_shield", "socket_back", "socket_sheath", "chest" })
                {
                    var t = inst.GetComponentsInChildren<Transform>().FirstOrDefault(x => x.name == n);
                    if (!t) { sb.AppendLine($"  {n}: missing"); continue; }
                    sb.AppendLine($"  {n}: pos {t.position:F3} right {t.right:F2} up {t.up:F2} fwd {t.forward:F2} parent {t.parent.name}");
                }
            }
            System.IO.File.WriteAllText("Logs/sockets.txt", sb.ToString());
            EditorApplication.Exit(0);
        }
    }
}
