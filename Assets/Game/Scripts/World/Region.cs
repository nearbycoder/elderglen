using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    public abstract class Region
    {
        public abstract string Id { get; }
        public abstract string DisplayName { get; }
        public virtual string DungeonId => null;
        public LightingMood Mood = new();
        public float KillY = -40f;
        public string SaveSpawn;      // where a save made here resumes
        public string RespawnSpawn;   // where game-over "continue" puts you
        protected Transform root;
        protected readonly Dictionary<string, Pose> spawns = new();
        protected string musicDay, musicNight, ambDay, ambNight;

        public void Build(Transform r)
        {
            root = r;
            WorldEvents.Clear();
            BuildRegion();
        }

        protected abstract void BuildRegion();
        public virtual void OnEnter() { }
        public virtual void OnDayNightChanged(bool night)
        {
            AudioManager.Instance.PlayMusic(MusicNow(), 3f);
            AudioManager.Instance.PlayAmbience(AmbienceNow());
        }
        public virtual void OnSong(string song, PlayerController p) => UIRoot.Instance.Hud.Toast("The notes drift away on the wind.");
        public virtual void OnStoryFlag(string flag) { }

        public string MusicNow() => WorldLighting.Instance && WorldLighting.Instance.IsNight && Mood.outdoor && musicNight != null ? musicNight : musicDay;
        public string AmbienceNow() => WorldLighting.Instance && WorldLighting.Instance.IsNight && Mood.outdoor && ambNight != null ? ambNight : ambDay;

        protected void Spawn(string id, Vector3 p, float yaw) => spawns[id] = new Pose(p, Quaternion.Euler(0, yaw, 0));

        public Pose GetSpawn(string id)
        {
            if (id != null && spawns.TryGetValue(id, out var p)) return p;
            foreach (var kv in spawns) return kv.Value;
            return new Pose(Vector3.up, Quaternion.identity);
        }

        public virtual List<string> MapLines(SaveData s) => new() { "The vale stretches out around you." };

        /// <summary>The minimap for this region (null = none).</summary>
        public virtual MapData Minimap() => null;
    }

    public static class Regions
    {
        public static Region Create(string id) => id switch
        {
            "greenreach" => new GreenreachRegion(),
            "grove" => new GroveRegion(),
            "rootdeep" => new RootdeepRegion(),
            _ => new MossbrookRegion(),
        };

        static Transform titleRoot;

        /// <summary>The title screen's backdrop: the village at dawn with a drifting camera.</summary>
        public static void LoadTitleBackdrop()
        {
            var g = Game.Instance;
            titleRoot = new GameObject("TitleBackdrop").transform;
            var r = new MossbrookRegion { TitleMode = true };
            r.Build(titleRoot);
            g.save.timeOfDay = 0.29f;
            WorldLighting.Instance.ApplyRegion(r);
            g.StartCoroutine(Drift());
        }

        static System.Collections.IEnumerator Drift()
        {
            var g = Game.Instance;
            float t = 0, lift = 0;
            while (g.Mode == GameMode.Title)
            {
                float dt = Mathf.Min(Time.unscaledDeltaTime, 0.1f);
                t += dt;
                float a = t * 0.025f;
                Vector3 pos = new Vector3(Mathf.Cos(a) * 34f, 9f + Mathf.Sin(t * 0.1f) * 1.5f, Mathf.Sin(a) * 34f - 6f);
                // rise smoothly over roofs and trees on the orbit instead of grazing them
                float want = 0;
                while (want < 10f && Physics.CheckSphere(pos + Vector3.up * want, 3.5f, Layers.WorldMask, QueryTriggerInteraction.Ignore)) want += 1f;
                lift = Mathf.Lerp(lift, want, dt * 0.8f);
                pos.y += lift;
                g.Cam.TitleShot(pos, new Vector3(0, 4f, 8f));
                yield return null;
            }
            if (titleRoot) Object.Destroy(titleRoot.gameObject);
            g.Cam.EndShot();
        }
    }

    /// <summary>Places environment kit models by id with procedural stand-ins.</summary>
    public static class Kit
    {
        static Material M(string n) => Art.Mat(n);

        public static GameObject Tree(Transform p, Vector3 pos, float scale = 1f, int variant = 0, float yaw = -1)
        {
            if (yaw < 0) yaw = Hash(pos) * 360f;
            string[] ids = { "TreeOak1", "TreeOak2", "TreeOak3", "TreePine1", "TreePine2", "TreeBirch" };
            string id = ids[Mathf.Abs(variant) % ids.Length];
            var go = Prim.Place(id, p, pos, yaw, scale, true, Surface.Wood, t => PhTree(t, variant >= 3 && variant <= 4));
            return go;
        }

        public static GameObject GiantTree(Transform p, Vector3 pos, float scale = 1f, int variant = 0)
        {
            string id = variant % 2 == 0 ? "GiantTree1" : "GiantTree2";
            return Prim.Place(id, p, pos, Hash(pos) * 360f, scale, true, Surface.Wood, t =>
            {
                var g = new GameObject("giant"); g.transform.SetParent(t, false);
                Prim.Mesh(g.transform, new MeshBuilder().Cylinder(Vector3.zero, 3.4f, 34f, 18, 2.2f), M("Bark"), "trunk", true);
                Prim.Mesh(g.transform, new MeshBuilder().Cylinder(Vector3.zero, 5.5f, 3f, 18, 3.3f), M("Bark"), "roots", true);
                Prim.Mesh(g.transform, new MeshBuilder().Sphere(new Vector3(0, 34f, 0), new Vector3(15f, 9f, 15f), 14, 8), M("Leaves"), "canopy");
                Prim.Mesh(g.transform, new MeshBuilder().Sphere(new Vector3(5f, 29f, 3f), new Vector3(9f, 6f, 9f), 12, 6), M("Leaves"), "canopy2");
                return g;
            });
        }

        static GameObject PhTree(Transform t, bool pine)
        {
            var g = new GameObject("tree"); g.transform.SetParent(t, false);
            if (pine)
            {
                Prim.Mesh(g.transform, new MeshBuilder().Cylinder(Vector3.zero, 0.35f, 9f, 10, 0.12f), M("Bark"), "trunk", true);
                for (int i = 0; i < 4; i++) Prim.Mesh(g.transform, new MeshBuilder().Cone(new Vector3(0, 2.5f + i * 1.7f, 0), 2.6f - i * 0.5f, 3.2f, 12), M("PineNeedles"), "cone");
            }
            else
            {
                Prim.Mesh(g.transform, new MeshBuilder().Cylinder(Vector3.zero, 0.5f, 6f, 12, 0.3f), M("Bark"), "trunk", true);
                Prim.Mesh(g.transform, new MeshBuilder().Sphere(new Vector3(0, 7f, 0), new Vector3(4f, 3.2f, 4f), 14, 8), M("Leaves"), "canopy");
                Prim.Mesh(g.transform, new MeshBuilder().Sphere(new Vector3(1.8f, 6f, 1f), new Vector3(2.6f, 2.2f, 2.6f), 12, 6), M("Leaves"), "canopy2");
                Prim.Mesh(g.transform, new MeshBuilder().Sphere(new Vector3(-1.6f, 6.4f, -1.2f), new Vector3(2.4f, 2f, 2.4f), 12, 6), M("Leaves"), "canopy3");
            }
            return g;
        }

        public static GameObject Rock(Transform p, Vector3 pos, float scale = 1f, int variant = 0)
        {
            string[] ids = { "RockSmall1", "RockMedium1", "RockMedium2", "Boulder1", "Boulder2" };
            return Prim.Place(ids[Mathf.Abs(variant) % ids.Length], p, pos, Hash(pos) * 360f, scale, true, Surface.Stone, t =>
            {
                var mb = new MeshBuilder().Sphere(new Vector3(0, 0.4f, 0), new Vector3(1.2f, 0.9f, 1f), 9, 6);
                for (int i = 0; i < mb.v.Count; i++) mb.v[i] += mb.n[i] * (Mathf.PerlinNoise(mb.v[i].x * 2 + pos.x, mb.v[i].z * 2 + pos.z) - 0.5f) * 0.5f;
                return Prim.Mesh(t, mb, M("Rock"), "rock", true);
            });
        }

        public static GameObject Cliff(Transform p, Vector3 pos, float yaw, float scale = 1f, int variant = 0)
        {
            string[] ids = { "Cliff1", "Cliff2", "Cliff3", "Cliff4" };
            return Prim.Place(ids[Mathf.Abs(variant) % ids.Length], p, pos, yaw, scale, true, Surface.Stone, t =>
            {
                var mb = new MeshBuilder().Box(new Vector3(0, 7f, 0), new Vector3(10f, 14f, 4f), 0.25f);
                for (int i = 0; i < mb.v.Count; i++) mb.v[i] += new Vector3(Mathf.PerlinNoise(mb.v[i].y * 0.3f, pos.x) - 0.5f, 0, Mathf.PerlinNoise(mb.v[i].x * 0.3f, pos.z) - 0.5f) * 2f;
                return Prim.Mesh(t, mb, M("Rock"), "cliff", true);
            });
        }

        public static GameObject Prop(Transform p, string id, Vector3 pos, float yaw = 0, float scale = 1f, bool collide = true, Surface s = Surface.Wood, System.Func<Transform, GameObject> ph = null)
            => Prim.Place(id, p, pos, yaw, scale, collide, s, ph ?? (t => Prim.Box(t, new Vector3(0, 0.5f, 0), Vector3.one, M("Wood"), true)));

        public static GameObject Bush(Transform p, Vector3 pos, float scale = 1f)
            => Prim.Place("Bush1", p, pos, Hash(pos) * 360f, scale, false, Surface.Grass, t => Prim.Mesh(t, new MeshBuilder().Sphere(new Vector3(0, 0.5f, 0), new Vector3(1f, 0.7f, 1f), 10, 6), M("BushLeaves"), "bush"));

        public static GameObject Fern(Transform p, Vector3 pos, float scale = 1f)
            => Prim.Place(Hash(pos) > 0.5f ? "Fern1" : "Fern2", p, pos, Hash(pos) * 360f, scale, false, Surface.Grass, t => Prim.Mesh(t, new MeshBuilder().Sphere(new Vector3(0, 0.25f, 0), new Vector3(0.6f, 0.3f, 0.6f), 8, 4), M("BushLeaves"), "fern"));

        public static GameObject Flowers(Transform p, Vector3 pos, float scale = 1f)
            => Prim.Place(Hash(pos) > 0.5f ? "Flowers1" : "Flowers2", p, pos, Hash(pos) * 360f, scale, false, Surface.Grass, null);

        public static GameObject Lantern(Transform p, Vector3 pos, float yaw = 0, bool lit = true)
        {
            var go = Prim.Place("LanternPost", p, pos, yaw, 1f, true, Surface.Wood, t =>
            {
                Prim.Cylinder(t, Vector3.zero, 0.07f, 2.4f, M("Wood"), true);
                var l = Prim.Box(t, new Vector3(0, 2.5f, 0), new Vector3(0.3f, 0.4f, 0.3f), M("LanternGlow"), false);
                var s = new GameObject("socket_light"); s.transform.SetParent(t, false); s.transform.localPosition = new Vector3(0, 2.5f, 0);
                return l;
            });
            if (lit)
            {
                var sock = Find(go.transform, "socket_light");
                var lg = new GameObject("LanternLight");
                lg.transform.SetParent(sock ? sock : go.transform, false);
                if (!sock) lg.transform.localPosition = new Vector3(0, 2.5f, 0);
                var l = lg.AddComponent<Light>();
                l.type = LightType.Point; l.color = new Color(1f, 0.72f, 0.4f); l.range = 9f; l.intensity = 1.6f; l.shadows = LightShadows.None;
                lg.AddComponent<NightLight>();
            }
            return go;
        }

        public static Transform Find(Transform root, string name)
        {
            foreach (var t in root.GetComponentsInChildren<Transform>(true)) if (t.name == name) return t;
            return null;
        }

        public static float Hash(Vector3 p) => Mathf.Repeat(Mathf.Sin(p.x * 12.9898f + p.z * 78.233f) * 43758.5453f, 1f);

        /// <summary>A god-ray light shaft card.</summary>
        public static GameObject Shaft(Transform p, Vector3 top, Vector3 dir, float length, float width, Color c)
        {
            var mb = new MeshBuilder();
            Vector3 d = dir.normalized;
            for (int k = 0; k < 2; k++)
            {
                Vector3 side = Quaternion.AngleAxis(k * 90f, d) * Vector3.Cross(d, Vector3.right).normalized * width * 0.5f;
                Vector3 n = Vector3.Cross(side, d).normalized;
                int a = mb.Vert(top - side, n, new Vector2(0, 1));
                int b = mb.Vert(top + side, n, new Vector2(1, 1));
                int e = mb.Vert(top + d * length + side * 1.6f, n, new Vector2(1, 0));
                int f = mb.Vert(top + d * length - side * 1.6f, n, new Vector2(0, 0));
                mb.Quad(a, b, e, f);
            }
            var go = Prim.Mesh(p, mb, M("FxShaft"), "shaft", false, false);
            var mpb = new MaterialPropertyBlock();
            mpb.SetColor("_BaseColor", c);
            go.GetComponent<Renderer>().SetPropertyBlock(mpb);
            return go;
        }
    }

    /// <summary>Lights that brighten at night and dim by day.</summary>
    public class NightLight : MonoBehaviour
    {
        Light l; float baseI;
        void Start() { l = GetComponent<Light>(); baseI = l.intensity; }
        void Update()
        {
            if (!WorldLighting.Instance) return;
            var m = WorldLighting.Instance.Mood;
            if (!m.outdoor) { l.intensity = baseI; return; }
            float t = WorldLighting.Instance.TimeOfDay;
            float night = t < 0.25f || t > 0.75f ? 1f : (t < 0.3f ? Mathf.InverseLerp(0.3f, 0.25f, t) : t > 0.7f ? Mathf.InverseLerp(0.7f, 0.75f, t) : 0f);
            l.intensity = baseI * Mathf.Lerp(0.25f, 1.3f, night);
        }
    }
}
