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
            foreach (var id in new[] { "Far_Mountain_A", "Far_Mountain_B", "Far_Mountain_C", "Far_Ridge_A", "Tree_Pine_A", "Tree_Oak_A", "DeadTree_A", "Shrine_Roadside" })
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

        public static void TexCheck()
        {
            var sb = new System.Text.StringBuilder();
            string path = "Assets/Game/Art/Textures/env/T_GrassCards_albedo.png";
            var t = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            sb.AppendLine($"load {path}: {(t ? t.name + " " + t.width : "NULL")} main {AssetDatabase.LoadMainAssetAtPath(path)?.GetType().Name}");
            var m = AssetDatabase.LoadAssetAtPath<Material>("Assets/Game/Resources/Materials/GrassField.mat");
            sb.AppendLine($"mat {(m ? m.shader.name : "NULL")} tex {(m && m.GetTexture("_MainTex") ? m.GetTexture("_MainTex").name : "NULL")} has {m?.HasProperty("_MainTex")}");
            System.IO.File.WriteAllText("Logs/texcheck.txt", sb.ToString());
            EditorApplication.Exit(0);
        }

        public static void TexSet()
        {
            var t = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Game/Art/Textures/env/T_GrassCards_albedo.png");
            var sb = new System.Text.StringBuilder();
            foreach (var n in new[] { "Grass", "GrassField", "GrassGrove" })
            {
                var m = AssetDatabase.LoadAssetAtPath<Material>($"Assets/Game/Resources/Materials/{n}.mat");
                m.SetTexture("_MainTex", t);
                EditorUtility.SetDirty(m);
                sb.AppendLine($"{n}: set, now {(m.GetTexture("_MainTex") ? m.GetTexture("_MainTex").name : "NULL")} keywords [{string.Join(",", m.shaderKeywords)}] props {m.shader.GetPropertyCount()}");
            }
            AssetDatabase.SaveAssets();
            System.IO.File.WriteAllText("Logs/texset.txt", sb.ToString());
            EditorApplication.Exit(0);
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
