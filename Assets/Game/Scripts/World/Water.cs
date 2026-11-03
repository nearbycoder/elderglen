using System;
using UnityEngine;

namespace Elderglen
{
    public static class Water
    {
        /// <summary>A ribbon of water along a path. Surface height = bed height at the centre line + depth.</summary>
        public static GameObject River(Transform parent, Vector2[] path, Func<float, float, float> bedHeight, float width, float depth, Vector2 flow, bool collider = false)
        {
            var mb = new MeshBuilder();
            float along = 0;
            int prevL = -1, prevR = -1;
            for (int i = 0; i < path.Length - 1; i++)
            {
                Vector2 a = path[i], b = path[i + 1];
                float len = Vector2.Distance(a, b);
                int steps = Mathf.Max(1, Mathf.CeilToInt(len / 2f));
                for (int s = (i == 0 ? 0 : 1); s <= steps; s++)
                {
                    float k = s / (float)steps;
                    Vector2 p = Vector2.Lerp(a, b, k);
                    Vector2 dir = (b - a).normalized;
                    Vector2 side = new Vector2(-dir.y, dir.x) * (width * 0.5f + 1.2f);
                    float y = bedHeight(p.x, p.y) + depth;
                    float u = along + k * len;
                    int l = mb.Vert(new Vector3(p.x - side.x, y, p.y - side.y), Vector3.up, new Vector2(0, u));
                    int r = mb.Vert(new Vector3(p.x + side.x, y, p.y + side.y), Vector3.up, new Vector2(1, u));
                    if (prevL >= 0) mb.Quad(prevL, l, r, prevR);
                    prevL = l; prevR = r;
                }
                along += len;
            }
            var go = Prim.Mesh(parent, mb, Art.Mat("Water"), "River", false, false);
            go.layer = Layers.Water;
            var mpb = new MaterialPropertyBlock();
            mpb.SetVector("_Flow", new Vector4(flow.x, flow.y, 0.8f, 0));
            go.GetComponent<Renderer>().SetPropertyBlock(mpb);
            return go;
        }

        public static GameObject Pool(Transform parent, Vector3 center, float radius, bool murky = false)
        {
            var mb = new MeshBuilder().Disc(Vector3.zero, radius, Vector3.up, 40);
            var go = Prim.Mesh(parent, mb, Art.Mat(murky ? "WaterMurky" : "Water"), "Pool", false, false);
            go.transform.position = center;
            go.layer = Layers.Water;
            return go;
        }
    }

    public static class Ambient
    {
        /// <summary>Floating dust motes by day that become fireflies at night.</summary>
        public static ParticleSystem Motes(Transform parent, Vector3 center, float radius, int max)
        {
            var go = new GameObject("Motes");
            go.transform.SetParent(parent, false);
            go.transform.position = center;
            var ps = go.AddComponent<ParticleSystem>();
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = Art.Mat("FxAdditive");
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var m = ps.main;
            m.loop = true;
            m.startLifetime = new ParticleSystem.MinMaxCurve(6f, 12f);
            m.startSpeed = new ParticleSystem.MinMaxCurve(0.05f, 0.25f);
            m.startSize = new ParticleSystem.MinMaxCurve(0.03f, 0.07f);
            m.maxParticles = max;
            m.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission; em.rateOverTime = max / 9f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(radius * 2, 5f, radius * 2);
            var noise = ps.noise; noise.enabled = true; noise.strength = 0.4f; noise.frequency = 0.3f; noise.scrollSpeed = 0.2f;
            var col = ps.colorOverLifetime; col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0), new GradientColorKey(Color.white, 1) },
                new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(1, 0.2f), new GradientAlphaKey(1, 0.8f), new GradientAlphaKey(0, 1) });
            col.color = new ParticleSystem.MinMaxGradient(g);
            go.AddComponent<MoteColor>();
            ps.Play();
            return ps;
        }
    }

    public static class AmbientDust
    {
        /// <summary>Slow warm dust turning in a shaft of light (indoors).</summary>
        public static ParticleSystem Dust(Transform parent, Vector3 center, float radius, int max)
        {
            var go = new GameObject("Dust");
            go.transform.SetParent(parent, false);
            go.transform.position = center;
            var ps = go.AddComponent<ParticleSystem>();
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = Art.Mat("FxAdditive");
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var m = ps.main;
            m.loop = true;
            m.startLifetime = new ParticleSystem.MinMaxCurve(5f, 9f);
            m.startSpeed = new ParticleSystem.MinMaxCurve(0.02f, 0.12f);
            m.startSize = new ParticleSystem.MinMaxCurve(0.015f, 0.04f);
            m.startColor = new Color(1f, 0.92f, 0.7f) * 0.7f;
            m.maxParticles = max;
            m.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission; em.rateOverTime = max / 7f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(radius * 2, 5.5f, radius * 2);
            var noise = ps.noise; noise.enabled = true; noise.strength = 0.25f; noise.frequency = 0.4f; noise.scrollSpeed = 0.15f;
            var col = ps.colorOverLifetime; col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0), new GradientColorKey(Color.white, 1) },
                new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(1, 0.25f), new GradientAlphaKey(1, 0.75f), new GradientAlphaKey(0, 1) });
            col.color = new ParticleSystem.MinMaxGradient(g);
            ps.Play();
            return ps;
        }

        /// <summary>Water dripping from a ceiling: thin drops falling to the floor.</summary>
        public static ParticleSystem Drips(Transform parent, Vector3 top, float spread)
        {
            var go = new GameObject("Drips");
            go.transform.SetParent(parent, false);
            go.transform.position = top;
            var ps = go.AddComponent<ParticleSystem>();
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = Art.Mat("FxAlpha");
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            r.renderMode = ParticleSystemRenderMode.Stretch; r.velocityScale = 0.03f; r.lengthScale = 2f;
            var m = ps.main;
            m.loop = true;
            m.startLifetime = 1.12f;
            m.startSpeed = 0.2f;
            m.startSize = new ParticleSystem.MinMaxCurve(0.02f, 0.035f);
            m.startColor = new Color(0.8f, 0.9f, 1f, 0.7f);
            m.maxParticles = 12;
            m.gravityModifier = 0.9f;
            m.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission; em.rateOverTime = 0.9f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(spread, 0.05f, spread);
            ps.Play();
            return ps;
        }
    }

    public class MoteColor : MonoBehaviour
    {
        ParticleSystem ps;
        void Start() => ps = GetComponent<ParticleSystem>();
        void Update()
        {
            if (!WorldLighting.Instance) return;
            bool night = WorldLighting.Instance.IsNight;
            var m = ps.main;
            m.startColor = night ? new Color(0.75f, 1f, 0.35f) * 3f : new Color(1f, 0.92f, 0.7f) * 0.9f;
            m.startSize = night ? new ParticleSystem.MinMaxCurve(0.05f, 0.1f) : new ParticleSystem.MinMaxCurve(0.025f, 0.05f);
        }
    }
}
