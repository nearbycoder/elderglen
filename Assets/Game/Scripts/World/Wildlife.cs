using System;
using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    /// <summary>Ambient life: songbirds that perch and flit, butterflies over the flowers, fish in the water,
    /// dragonflies over the pond, squirrels at the trees, and leaves drifting down from the canopy.
    /// Uses the wildlife models when they exist and small stand-ins otherwise.</summary>
    public static class Wildlife
    {
        static int Scale(int n) => Settings.Quality switch { 0 => Mathf.Max(1, n / 3), 1 => Mathf.Max(1, n / 2), _ => n };

        // ------------------------------------------------------------------ birds
        public static void Birds(Transform parent, List<Vector3> perches, int count, int seed)
        {
            if (perches.Count < 2) return;
            var rnd = new System.Random(seed);
            var root = new GameObject("Birds").transform; root.SetParent(parent, false);
            count = Scale(count);
            for (int i = 0; i < count; i++)
            {
                string id = rnd.NextDouble() < 0.25 ? "Bird_Jay" : "Bird_Sparrow";
                var go = new GameObject(id);
                go.transform.SetParent(root, false);
                var b = go.AddComponent<Bird>();
                b.Init(id, perches, rnd.Next());
            }
        }

        /// <summary>Perch points on and around the trees and props of a region.</summary>
        public static List<Vector3> TreePerches(Transform regionRoot, Func<float, float, float> ground, System.Random rnd, int max = 80)
        {
            var list = new List<Vector3>();
            foreach (var t in regionRoot.GetComponentsInChildren<Transform>())
            {
                if (t.parent != regionRoot) continue;
                string n = t.name;
                bool tree = n.StartsWith("Tree") || n.StartsWith("GiantTree");
                bool post = n.StartsWith("LanternPost") || n.StartsWith("Fence") || n.StartsWith("Signpost") || n.StartsWith("Well") || n.StartsWith("Waystone") || n.StartsWith("Birdhouse");
                if (!tree && !post) continue;
                if (tree)
                {
                    float h = n.StartsWith("Giant") ? 9f : 4.5f;
                    int k = n.StartsWith("Giant") ? 3 : 2;
                    for (int j = 0; j < k; j++)
                    {
                        float a = (float)rnd.NextDouble() * Mathf.PI * 2, r = n.StartsWith("Giant") ? 4f + (float)rnd.NextDouble() * 4f : 1.2f + (float)rnd.NextDouble() * 1.6f;
                        list.Add(t.position + new Vector3(Mathf.Cos(a) * r, h + (float)rnd.NextDouble() * 2.5f, Mathf.Sin(a) * r));
                    }
                }
                else list.Add(t.position + Vector3.up * (n.StartsWith("LanternPost") ? 2.75f : n.StartsWith("Fence") ? 1.15f : 1.3f));
                if (list.Count >= max) break;
            }
            return list;
        }

        // ------------------------------------------------------------------ butterflies and dragonflies
        public static void Butterflies(Transform parent, List<Vector3> spots, int count, int seed, bool dragonfly = false)
        {
            if (spots.Count == 0) return;
            var rnd = new System.Random(seed);
            var root = new GameObject(dragonfly ? "Dragonflies" : "Butterflies").transform; root.SetParent(parent, false);
            count = Scale(count);
            for (int i = 0; i < count; i++)
            {
                string id = dragonfly ? "Dragonfly_A" : (rnd.NextDouble() < 0.4 ? "Butterfly_B" : "Butterfly_A");
                var go = new GameObject(id);
                go.transform.SetParent(root, false);
                go.AddComponent<Flutterer>().Init(id, spots, rnd.Next(), dragonfly);
            }
        }

        /// <summary>Spots over the flowers and grass of a region (the Flowers_* and Grass props).</summary>
        public static List<Vector3> FlowerSpots(Transform regionRoot, int max = 60)
        {
            var list = new List<Vector3>();
            foreach (var t in regionRoot.GetComponentsInChildren<Transform>())
            {
                if (t.parent != regionRoot) continue;
                if (t.name.StartsWith("Flowers") || t.name.StartsWith("Bush") || t.name.StartsWith("Grass")) list.Add(t.position);
                if (list.Count >= max) break;
            }
            return list;
        }

        // ------------------------------------------------------------------ fish
        public static void Fish(Transform parent, Vector2[] path, Func<float, float, float> bedHeight, float depth, int count, int seed, float width = 2.5f)
        {
            var rnd = new System.Random(seed);
            var root = new GameObject("Fish").transform; root.SetParent(parent, false);
            count = Scale(count);
            for (int i = 0; i < count; i++)
            {
                var go = new GameObject("Fish_Trout");
                go.transform.SetParent(root, false);
                go.AddComponent<FishSwimmer>().Init(path, bedHeight, depth, width, rnd.Next());
            }
        }

        public static void PondFish(Transform parent, Vector3 center, float radius, float surfaceY, int count, int seed)
        {
            // a ring path round the pond
            var path = new Vector2[9];
            for (int i = 0; i < 9; i++) { float a = i / 8f * Mathf.PI * 2; path[i] = new Vector2(center.x + Mathf.Cos(a) * radius * 0.55f, center.z + Mathf.Sin(a) * radius * 0.55f); }
            Fish(parent, path, (x, z) => surfaceY - 1.2f, 0.8f, count, seed, radius * 0.3f);
        }

        // ------------------------------------------------------------------ squirrels
        public static void Squirrels(Transform parent, List<Vector3> treeBases, int count, int seed)
        {
            if (!Art.HasModel("Squirrel_A") || treeBases.Count < 2) return;
            var rnd = new System.Random(seed);
            var root = new GameObject("Squirrels").transform; root.SetParent(parent, false);
            count = Scale(count);
            for (int i = 0; i < count; i++)
            {
                var go = new GameObject("Squirrel_A");
                go.transform.SetParent(root, false);
                go.AddComponent<Squirrel>().Init(treeBases, rnd.Next());
            }
        }

        public static List<Vector3> TreeBases(Transform regionRoot, int max = 60)
        {
            var list = new List<Vector3>();
            foreach (var t in regionRoot.GetComponentsInChildren<Transform>())
            {
                if (t.parent != regionRoot) continue;
                if (t.name.StartsWith("Tree") || t.name.StartsWith("GiantTree")) list.Add(t.position);
                if (list.Count >= max) break;
            }
            return list;
        }

        // ------------------------------------------------------------------ deer
        /// <summary>A small herd that grazes at the edge of the copses and bolts when the hero comes close.</summary>
        public static void Deer(Transform parent, List<Vector3> grazeSpots, int count, int seed)
        {
            if (!Art.HasModel("Deer_Doe") || grazeSpots.Count < 2) return;
            var rnd = new System.Random(seed);
            var root = new GameObject("Deer").transform; root.SetParent(parent, false);
            Vector3 herd = grazeSpots[rnd.Next(grazeSpots.Count)];
            for (int i = 0; i < Scale(count); i++)
            {
                var go = new GameObject("Deer_Doe");
                go.transform.SetParent(root, false);
                go.AddComponent<DeerBehaviour>().Init(grazeSpots, herd + new Vector3((float)rnd.NextDouble() * 8 - 4, 0, (float)rnd.NextDouble() * 8 - 4), rnd.Next());
            }
        }

        // ------------------------------------------------------------------ falling leaves
        /// <summary>Leaves drifting down out of the canopy over an area.</summary>
        public static ParticleSystem Leaves(Transform parent, Vector3 center, float radius, float height, int max, Color tint)
        {
            var mat = Art.Mat("FxLeaf");
            if (!mat) return null;
            var go = new GameObject("Leaves");
            go.transform.SetParent(parent, false);
            go.transform.position = center + Vector3.up * height;
            var ps = go.AddComponent<ParticleSystem>();
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            r.alignment = ParticleSystemRenderSpace.World;
            r.renderMode = ParticleSystemRenderMode.Billboard;
            var m = ps.main;
            m.loop = true;
            m.startLifetime = new ParticleSystem.MinMaxCurve(9f, 15f);
            m.startSpeed = 0;
            m.startSize = new ParticleSystem.MinMaxCurve(0.22f, 0.36f);
            m.startRotation3D = true;
            m.startRotationX = new ParticleSystem.MinMaxCurve(0, Mathf.PI * 2);
            m.startRotationY = new ParticleSystem.MinMaxCurve(0, Mathf.PI * 2);
            m.startRotationZ = new ParticleSystem.MinMaxCurve(0, Mathf.PI * 2);
            m.startColor = new ParticleSystem.MinMaxGradient(tint, Color.Lerp(tint, new Color(0.95f, 0.6f, 0.25f), 0.6f));
            m.maxParticles = Scale(max);
            m.gravityModifier = 0.045f;
            m.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission; em.rateOverTime = Scale(max) / 11f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(radius * 2, 3f, radius * 2);
            var vel = ps.velocityOverLifetime; vel.enabled = true; vel.space = ParticleSystemSimulationSpace.World;
            vel.x = new ParticleSystem.MinMaxCurve(0.15f, 0.5f); vel.z = new ParticleSystem.MinMaxCurve(-0.1f, 0.3f); vel.y = new ParticleSystem.MinMaxCurve(-0.25f, -0.05f);
            var noise = ps.noise; noise.enabled = true; noise.strength = 0.9f; noise.frequency = 0.35f; noise.scrollSpeed = 0.4f; noise.octaveCount = 2;
            var rot = ps.rotationOverLifetime; rot.enabled = true; rot.separateAxes = true;
            rot.x = new ParticleSystem.MinMaxCurve(-2.5f, 2.5f); rot.y = new ParticleSystem.MinMaxCurve(-1.5f, 1.5f); rot.z = new ParticleSystem.MinMaxCurve(-2f, 2f);
            var col = ps.colorOverLifetime; col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0), new GradientColorKey(Color.white, 1) },
                new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(1, 0.06f), new GradientAlphaKey(1, 0.85f), new GradientAlphaKey(0, 1) });
            col.color = new ParticleSystem.MinMaxGradient(g);
            var ts = ps.textureSheetAnimation; ts.enabled = true; ts.numTilesX = 2; ts.numTilesY = 2; ts.animation = ParticleSystemAnimationType.WholeSheet;
            ts.startFrame = new ParticleSystem.MinMaxCurve(0, 3.99f); ts.frameOverTime = new ParticleSystem.MinMaxCurve(0f); ts.cycleCount = 1;
            ps.Play();
            return ps;
        }
    }

    /// <summary>Base for the small animated creatures: a model with its clips, or a stand-in shape.</summary>
    public abstract class Critter : MonoBehaviour
    {
        protected AnimDriver anim;
        protected Transform model;
        protected bool real;

        protected void Load(string id, Func<Transform, GameObject> standIn)
        {
            var m = Art.Spawn(id, transform);
            if (m)
            {
                real = true;
                model = m.transform;
                foreach (var c in m.GetComponentsInChildren<Collider>()) Destroy(c);
                var animator = m.GetComponentInChildren<Animator>() ?? m.AddComponent<Animator>();
                animator.applyRootMotion = false;
                animator.cullingMode = AnimatorCullingMode.CullUpdateTransforms;
                var clips = Art.Clips(id);
                if (clips != null) anim = new AnimDriver(animator, clips, id);
                foreach (var smr in m.GetComponentsInChildren<SkinnedMeshRenderer>()) smr.updateWhenOffscreen = false;
            }
            else
            {
                var g = standIn(transform);
                model = g ? g.transform : transform;
            }
        }

        protected void Play(string clip, float fade = 0.12f, float speed = 1f)
        {
            if (anim != null && anim.Has(clip)) anim.Play(clip, fade, speed, false);
        }

        protected void Face(Vector3 dir, float dt, float rate = 8f)
        {
            if (dir.sqrMagnitude < 1e-4f) return;
            transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(dir.normalized), 1 - Mathf.Exp(-dt * rate));
        }

        protected static float PlayerDist(Vector3 p)
        {
            var g = Game.Instance;
            return g && g.Player ? Vector3.Distance(g.Player.transform.position, p) : 999f;
        }

        void OnDestroy() => anim?.Destroy();
    }

    /// <summary>A songbird: perches, pecks and hops, flies to another perch now and then, and takes off when approached.</summary>
    public class Bird : Critter
    {
        enum S { Perched, Flying }
        S s;
        List<Vector3> perches;
        Vector3 from, to, ctrl;
        float t, dur, idle, wait;
        System.Random rnd;
        Transform wingL, wingR;   // stand-in flapping
        float flapPhase;

        public void Init(string id, List<Vector3> perchList, int seed)
        {
            perches = perchList;
            rnd = new System.Random(seed);
            Load(id, StandIn);
            transform.position = perches[rnd.Next(perches.Count)];
            transform.rotation = Quaternion.Euler(0, (float)rnd.NextDouble() * 360f, 0);
            s = S.Perched;
            wait = 2f + (float)rnd.NextDouble() * 8f;
            Play("idle");
        }

        GameObject StandIn(Transform t)
        {
            var g = new GameObject("bird");
            g.transform.SetParent(t, false);
            var body = Prim.Mesh(g.transform, new MeshBuilder().Sphere(new Vector3(0, 0.05f, 0), new Vector3(0.05f, 0.045f, 0.075f), 8, 6), Art.Mat("BirdBody") ?? Art.Mat("Leather"), "body", false, false);
            Prim.Mesh(g.transform, new MeshBuilder().Sphere(new Vector3(0, 0.095f, 0.05f), new Vector3(0.032f, 0.03f, 0.032f), 8, 6), Art.Mat("BirdBody") ?? Art.Mat("Leather"), "head", false, false);
            wingL = Prim.Mesh(g.transform, new MeshBuilder().Box(new Vector3(-0.045f, 0.06f, 0), new Vector3(0.08f, 0.006f, 0.06f)), Art.Mat("BirdBody") ?? Art.Mat("Leather"), "wingL", false, false).transform;
            wingR = Prim.Mesh(g.transform, new MeshBuilder().Box(new Vector3(0.045f, 0.06f, 0), new Vector3(0.08f, 0.006f, 0.06f)), Art.Mat("BirdBody") ?? Art.Mat("Leather"), "wingR", false, false).transform;
            return g;
        }

        void Update()
        {
            float dt = Time.deltaTime;
            if (s == S.Perched)
            {
                wait -= dt;
                idle += dt;
                if (idle > 2.5f)
                {
                    idle = 0;
                    Play(rnd.NextDouble() < 0.5 ? "peck" : rnd.NextDouble() < 0.5 ? "hop" : "idle");
                    if (rnd.NextDouble() < 0.35 && PlayerDist(transform.position) < 28f) AudioManager.SfxAt("bird_chirp", transform.position, 0.5f, 0.9f + (float)rnd.NextDouble() * 0.25f);
                }
                bool startled = PlayerDist(transform.position) < 4.5f;
                if (wait <= 0 || startled) TakeOff(startled);
                return;
            }
            t += dt / dur;
            float k = Mathf.Clamp01(t);
            Vector3 p = Bezier(from, ctrl, to, k);
            Vector3 next = Bezier(from, ctrl, to, Mathf.Min(1f, k + 0.02f));
            Face(next - p, dt, 6f);
            transform.position = p;
            if (!real)
            {
                flapPhase += dt * 28f;
                float f = Mathf.Sin(flapPhase) * 45f;
                if (wingL) wingL.localRotation = Quaternion.Euler(0, 0, f);
                if (wingR) wingR.localRotation = Quaternion.Euler(0, 0, -f);
            }
            else if (k > 0.75f) Play("glide", 0.2f);
            if (t >= 1f)
            {
                s = S.Perched;
                transform.position = to;
                wait = 3f + (float)rnd.NextDouble() * 10f;
                Play("idle", 0.2f);
                if (!real) { if (wingL) wingL.localRotation = Quaternion.identity; if (wingR) wingR.localRotation = Quaternion.identity; }
            }
        }

        void TakeOff(bool startled)
        {
            from = transform.position;
            // a perch some way off, not the same one; when startled, the farthest of a few picks
            Vector3 best = from; float bestD = -1;
            for (int i = 0; i < 6; i++)
            {
                var c = perches[rnd.Next(perches.Count)];
                float d = Vector3.Distance(c, from);
                if (d < 3f) continue;
                if (startled ? d > bestD : bestD < 0 || d < bestD) { best = c; bestD = d; }
            }
            if (bestD < 0) { wait = 2f; return; }
            to = best;
            float dist = Vector3.Distance(from, to);
            ctrl = (from + to) * 0.5f + Vector3.up * (4f + dist * 0.25f) + new Vector3((float)rnd.NextDouble() - 0.5f, 0, (float)rnd.NextDouble() - 0.5f) * dist * 0.3f;
            dur = Mathf.Max(1.2f, dist / 7f);
            t = 0;
            s = S.Flying;
            Play("fly", 0.1f);
            if (startled) AudioManager.SfxAt("bird_flap", from, 0.45f, 1f + (float)rnd.NextDouble() * 0.2f);
        }

        static Vector3 Bezier(Vector3 a, Vector3 c, Vector3 b, float k) => (1 - k) * (1 - k) * a + 2 * (1 - k) * k * c + k * k * b;
    }

    /// <summary>Butterflies and dragonflies: wander between spots, bobbing, pausing to rest.</summary>
    public class Flutterer : Critter
    {
        List<Vector3> spots;
        Vector3 target, vel;
        float rest, bob, speed, heightMin, heightMax;
        bool dragonfly;
        System.Random rnd;
        Transform wingL, wingR;
        float flap;

        public void Init(string id, List<Vector3> spotList, int seed, bool isDragonfly)
        {
            spots = spotList; rnd = new System.Random(seed); dragonfly = isDragonfly;
            speed = dragonfly ? 3.2f : 1.1f;
            heightMin = dragonfly ? 0.6f : 0.35f; heightMax = dragonfly ? 2.2f : 1.5f;
            Load(id, StandIn);
            transform.position = spots[rnd.Next(spots.Count)] + Vector3.up * 1f;
            PickTarget();
            Play("fly");
            bob = (float)rnd.NextDouble() * 10f;
        }

        GameObject StandIn(Transform t)
        {
            var g = new GameObject("wings");
            g.transform.SetParent(t, false);
            var mat = Art.Mat(dragonfly ? "DragonflyWing" : "ButterflyWing") ?? Art.Mat("Cloth");
            float w = dragonfly ? 0.05f : 0.035f, l = dragonfly ? 0.02f : 0.03f;
            wingL = Prim.Mesh(g.transform, new MeshBuilder().Box(new Vector3(-w * 0.5f, 0, 0), new Vector3(w, 0.002f, l)), mat, "wingL", false, false).transform;
            wingR = Prim.Mesh(g.transform, new MeshBuilder().Box(new Vector3(w * 0.5f, 0, 0), new Vector3(w, 0.002f, l)), mat, "wingR", false, false).transform;
            return g;
        }

        void PickTarget()
        {
            var sp = spots[rnd.Next(spots.Count)];
            target = sp + new Vector3((float)rnd.NextDouble() * 3f - 1.5f, heightMin + (float)rnd.NextDouble() * (heightMax - heightMin), (float)rnd.NextDouble() * 3f - 1.5f);
            if (Vector3.Distance(target, transform.position) > 30f) target = transform.position + (target - transform.position).normalized * 12f;
        }

        void Update()
        {
            float dt = Time.deltaTime;
            if (rest > 0)
            {
                rest -= dt;
                if (rest <= 0) { PickTarget(); Play("fly", 0.1f); }
                return;
            }
            Vector3 to = target - transform.position;
            if (to.magnitude < 0.35f)
            {
                if (!dragonfly && (float)rnd.NextDouble() < 0.4f) { rest = 1.5f + (float)rnd.NextDouble() * 3f; Play("rest", 0.1f); vel = Vector3.zero; return; }
                PickTarget();
                return;
            }
            Vector3 want = to.normalized * speed;
            if (!dragonfly) want += new Vector3(Mathf.Sin(bob * 1.7f), Mathf.Sin(bob * 2.9f) * 0.8f, Mathf.Cos(bob * 1.3f)) * 0.5f;
            vel = Vector3.Lerp(vel, want, 1 - Mathf.Exp(-dt * (dragonfly ? 6f : 3f)));
            bob += dt * (dragonfly ? 3f : 2.2f);
            transform.position += vel * dt;
            // flee from the hero a little
            var g = Game.Instance;
            if (g && g.Player)
            {
                Vector3 away = transform.position - g.Player.transform.position;
                if (away.magnitude < 1.6f) { transform.position += away.normalized * dt * 2.5f + Vector3.up * dt * 1.2f; }
            }
            Face(new Vector3(vel.x, dragonfly ? vel.y * 0.3f : 0, vel.z), dt, dragonfly ? 10f : 5f);
            if (!real)
            {
                flap += dt * (dragonfly ? 60f : 16f);
                float f = Mathf.Sin(flap) * (dragonfly ? 12f : 60f);
                if (wingL) wingL.localRotation = Quaternion.Euler(0, 0, f);
                if (wingR) wingR.localRotation = Quaternion.Euler(0, 0, -f);
            }
        }
    }

    /// <summary>A fish following a water path below the surface, with lazy turns and the odd dart.</summary>
    public class FishSwimmer : Critter
    {
        Vector2[] path; Func<float, float, float> bed; float depth, width;
        float along, dir = 1f, speed, dart;
        Vector2 side;
        System.Random rnd;
        float total;

        public void Init(Vector2[] p, Func<float, float, float> bedHeight, float waterDepth, float w, int seed)
        {
            path = p; bed = bedHeight; depth = waterDepth; width = w; rnd = new System.Random(seed);
            Load("Fish_Trout", StandIn);
            for (int i = 0; i < path.Length - 1; i++) total += Vector2.Distance(path[i], path[i + 1]);
            along = (float)rnd.NextDouble() * total;
            dir = rnd.NextDouble() < 0.5 ? 1 : -1;
            speed = 0.6f + (float)rnd.NextDouble() * 0.5f;
            side = new Vector2((float)rnd.NextDouble() - 0.5f, (float)rnd.NextDouble() - 0.5f) * width;
            transform.position = Pos(along);
            Play("swim", 0.1f, 1f);
        }

        GameObject StandIn(Transform t)
        {
            var g = Prim.Mesh(t, new MeshBuilder().Sphere(Vector3.zero, new Vector3(0.05f, 0.07f, 0.17f), 8, 6), Art.Mat("FishBody") ?? Art.Mat("Iron"), "fish", false, false);
            return g;
        }

        Vector3 Pos(float a)
        {
            a = Mathf.Repeat(a, total);
            float acc = 0;
            for (int i = 0; i < path.Length - 1; i++)
            {
                float len = Vector2.Distance(path[i], path[i + 1]);
                if (a <= acc + len)
                {
                    float k = (a - acc) / Mathf.Max(len, 1e-3f);
                    Vector2 p = Vector2.Lerp(path[i], path[i + 1], k);
                    Vector2 d = (path[i + 1] - path[i]).normalized;
                    Vector2 n = new(-d.y, d.x);
                    Vector2 q = p + n * side.x * 0.5f + d * 0f;
                    float y = bed(q.x, q.y) + depth - 0.35f - Mathf.Abs(side.y) * 0.2f;
                    return new Vector3(q.x, y, q.y);
                }
                acc += len;
            }
            return new Vector3(path[0].x, bed(path[0].x, path[0].y) + depth - 0.35f, path[0].y);
        }

        void Update()
        {
            float dt = Time.deltaTime;
            dart = Mathf.Max(0, dart - dt);
            float pd = PlayerDist(transform.position);
            if (pd < 2.2f && dart <= 0) { dart = 1.2f; Play("dart", 0.05f); AudioManager.SfxAt("fish_plop", transform.position, 0.5f, 0.9f + (float)rnd.NextDouble() * 0.3f); }
            float sp = speed * (dart > 0 ? 4f : 1f);
            along += dir * sp * dt;
            if (dart <= 0 && (float)rnd.NextDouble() < dt * 0.05f) dir = -dir;
            if (dart <= 0 && (float)rnd.NextDouble() < dt * 0.3f) side = new Vector2((float)rnd.NextDouble() - 0.5f, (float)rnd.NextDouble() - 0.5f) * width;
            Vector3 p = Pos(along);
            Vector3 ahead = Pos(along + dir * 0.5f);
            Vector3 cur = transform.position;
            transform.position = Vector3.Lerp(cur, p, 1 - Mathf.Exp(-dt * 3f));
            Face(ahead - cur, dt, 4f);
            if (dart <= 0 && anim != null) Play("swim", 0.3f, 1f);
        }
    }

    /// <summary>A doe: grazes, lifts her head now and then, walks to the next patch, and bolts from the hero.</summary>
    public class DeerBehaviour : Critter
    {
        enum S { Graze, Walk, Alert, Flee }
        S s;
        List<Vector3> spots;
        Vector3 target;
        float wait, speed;
        System.Random rnd;

        public void Init(List<Vector3> grazeSpots, Vector3 start, int seed)
        {
            spots = grazeSpots; rnd = new System.Random(seed);
            Load("Deer_Doe", t => null);
            transform.position = Ground(start);
            transform.rotation = Quaternion.Euler(0, (float)rnd.NextDouble() * 360f, 0);
            s = S.Graze; wait = 3f + (float)rnd.NextDouble() * 6f;
            Play("graze");
        }

        static Vector3 Ground(Vector3 p)
        {
            if (Physics.Raycast(p + Vector3.up * 30f, Vector3.down, out var h, 80f, Layers.GroundMask, QueryTriggerInteraction.Ignore)) return h.point;
            return p;
        }

        void Update()
        {
            float dt = Time.deltaTime;
            float pd = PlayerDist(transform.position);
            if (s != S.Flee && s != S.Alert && pd < 11f) { s = S.Alert; wait = 0.7f; Play("alert", 0.1f); return; }
            switch (s)
            {
                case S.Graze:
                    wait -= dt;
                    if (wait <= 0)
                    {
                        if ((float)rnd.NextDouble() < 0.35f) { Play("idle", 0.3f); wait = 2f + (float)rnd.NextDouble() * 3f; }
                        else if ((float)rnd.NextDouble() < 0.5f)
                        {
                            target = Ground(transform.position + new Vector3((float)rnd.NextDouble() * 12 - 6, 0, (float)rnd.NextDouble() * 12 - 6));
                            s = S.Walk; speed = 1.3f; Play("walk", 0.25f);
                        }
                        else { Play("graze", 0.3f); wait = 4f + (float)rnd.NextDouble() * 6f; }
                    }
                    break;
                case S.Walk:
                case S.Flee:
                    {
                        Vector3 to = target - transform.position; to.y = 0;
                        if (to.magnitude < 0.6f)
                        {
                            s = S.Graze; wait = 3f + (float)rnd.NextDouble() * 5f; Play("graze", 0.3f);
                            break;
                        }
                        Face(to, dt, s == S.Flee ? 9f : 4f);
                        Vector3 p = transform.position + transform.forward * speed * dt;
                        p = Ground(p);
                        transform.position = p;
                        break;
                    }
                case S.Alert:
                    wait -= dt;
                    if (wait <= 0)
                    {
                        var g = Game.Instance;
                        Vector3 away = g && g.Player ? transform.position - g.Player.transform.position : transform.forward;
                        away.y = 0;
                        Vector3 side = Vector3.Cross(Vector3.up, away.normalized) * ((float)rnd.NextDouble() * 2 - 1) * 0.5f;
                        target = Ground(transform.position + (away.normalized + side).normalized * (35f + (float)rnd.NextDouble() * 20f));
                        s = S.Flee; speed = 9f; Play("run", 0.1f);
                    }
                    break;
            }
        }
    }

    /// <summary>A squirrel that sits and eats at the foot of a tree, then scampers to another.</summary>
    public class Squirrel : Critter
    {
        List<Vector3> trees;
        Vector3 target; float wait; bool running;
        System.Random rnd;

        public void Init(List<Vector3> treeBases, int seed)
        {
            trees = treeBases; rnd = new System.Random(seed);
            Load("Squirrel_A", t => null);
            transform.position = Spot(trees[rnd.Next(trees.Count)]);
            wait = 3f + (float)rnd.NextDouble() * 6f;
            Play("sit_eat");
        }

        Vector3 Spot(Vector3 tree)
        {
            float a = (float)rnd.NextDouble() * Mathf.PI * 2;
            Vector3 p = tree + new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)) * 1.8f;
            if (Physics.Raycast(p + Vector3.up * 6f, Vector3.down, out var h, 12f, Layers.GroundMask, QueryTriggerInteraction.Ignore)) p = h.point;
            return p;
        }

        void Update()
        {
            float dt = Time.deltaTime;
            if (!running)
            {
                wait -= dt;
                if (wait <= 0 || PlayerDist(transform.position) < 3.5f)
                {
                    target = Spot(trees[rnd.Next(trees.Count)]);
                    if (Vector3.Distance(target, transform.position) > 40f) { wait = 1f; return; }
                    running = true; Play("run", 0.08f);
                    if (rnd.NextDouble() < 0.5) AudioManager.SfxAt("squirrel_chitter", transform.position, 0.4f);
                }
                return;
            }
            Vector3 to = target - transform.position; to.y = 0;
            if (to.magnitude < 0.3f) { running = false; wait = 4f + (float)rnd.NextDouble() * 8f; Play((float)rnd.NextDouble() < 0.6f ? "sit_eat" : "idle", 0.1f); return; }
            Face(to, dt, 10f);
            Vector3 step = to.normalized * 4.5f * dt;
            Vector3 p = transform.position + step;
            if (Physics.Raycast(p + Vector3.up * 1.5f, Vector3.down, out var h, 4f, Layers.GroundMask, QueryTriggerInteraction.Ignore)) p.y = h.point.y;
            transform.position = p;
        }
    }
}
