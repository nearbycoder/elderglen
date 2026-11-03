using UnityEngine;

namespace Elderglen
{
    /// <summary>Particle effects built in code (no prefab assets): sparks, dust, puffs, splashes, glows, fire, sparkles.</summary>
    public static class Fx
    {
        static Material Add => Art.Mat("FxAdditive");
        static Material Alpha => Art.Mat("FxAlpha");

        static ParticleSystem Make(string name, Vector3 pos, Material mat, Transform parent = null)
        {
            var go = new GameObject(name);
            if (parent) go.transform.SetParent(parent, false);
            go.transform.position = pos;
            var ps = go.AddComponent<ParticleSystem>();
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            r.receiveShadows = false;
            var main = ps.main;
            main.playOnAwake = false;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.scalingMode = ParticleSystemScalingMode.Hierarchy;
            var em = ps.emission;
            em.rateOverTime = 0;
            return ps;
        }

        static void Burst(ParticleSystem ps, int count, float life)
        {
            var em = ps.emission;
            em.SetBursts(new[] { new ParticleSystem.Burst(0, (short)count) });
            var main = ps.main;
            main.duration = 0.2f;
            main.loop = false;
            main.stopAction = ParticleSystemStopAction.Destroy;
            ps.Play();
        }

        static ParticleSystem.MinMaxGradient Fade(Color c)
        {
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(c, 0), new GradientColorKey(c, 1) },
                new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(1, 0.1f), new GradientAlphaKey(0, 1) });
            return new ParticleSystem.MinMaxGradient(g);
        }

        public static void Spark(Vector3 p, Color c)
        {
            var ps = Make("Spark", p, Add);
            var m = ps.main;
            m.startLifetime = new ParticleSystem.MinMaxCurve(0.15f, 0.35f);
            m.startSpeed = new ParticleSystem.MinMaxCurve(3f, 8f);
            m.startSize = new ParticleSystem.MinMaxCurve(0.04f, 0.09f);
            m.startColor = c * 3f;
            m.gravityModifier = 1.2f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Sphere; sh.radius = 0.05f;
            var r = ps.GetComponent<ParticleSystemRenderer>();
            r.renderMode = ParticleSystemRenderMode.Stretch; r.velocityScale = 0.04f; r.lengthScale = 1f;
            var col = ps.colorOverLifetime; col.enabled = true; col.color = Fade(c * 3f);
            Burst(ps, 14, 0.35f);
            FlashLight(p, c, 2f, 0.12f);
        }

        public static void Puff(Vector3 p, Color c, float size)
        {
            var ps = Make("Puff", p, Alpha);
            var m = ps.main;
            m.startLifetime = new ParticleSystem.MinMaxCurve(0.4f, 0.8f);
            m.startSpeed = new ParticleSystem.MinMaxCurve(0.5f, 2f * size + 0.5f);
            m.startSize = new ParticleSystem.MinMaxCurve(0.3f * size + 0.2f, 0.7f * size + 0.3f);
            m.startColor = c;
            m.startRotation = new ParticleSystem.MinMaxCurve(0, Mathf.PI * 2);
            m.gravityModifier = -0.05f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Sphere; sh.radius = 0.2f * size;
            var col = ps.colorOverLifetime; col.enabled = true; col.color = Fade(c);
            var sz = ps.sizeOverLifetime; sz.enabled = true; sz.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.EaseInOut(0, 0.6f, 1, 1.6f));
            Burst(ps, Mathf.RoundToInt(8 + size * 10), 0.8f);
        }

        public static void Dust(Vector3 p, float amount)
        {
            if (amount < 0.05f) return;
            var ps = Make("Dust", p + Vector3.up * 0.05f, Alpha);
            var m = ps.main;
            m.startLifetime = new ParticleSystem.MinMaxCurve(0.5f, 1.0f);
            m.startSpeed = new ParticleSystem.MinMaxCurve(0.6f, 2.2f);
            m.startSize = new ParticleSystem.MinMaxCurve(0.25f, 0.6f);
            m.startColor = new Color(0.62f, 0.55f, 0.44f, 0.55f);
            m.gravityModifier = -0.02f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Circle; sh.radius = 0.35f; sh.rotation = new Vector3(-90, 0, 0);
            var col = ps.colorOverLifetime; col.enabled = true; col.color = Fade(new Color(0.62f, 0.55f, 0.44f, 0.55f));
            var sz = ps.sizeOverLifetime; sz.enabled = true; sz.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0, 0.7f, 1, 1.8f));
            Burst(ps, Mathf.RoundToInt(4 + amount * 14), 1f);
        }

        public static void Splash(Vector3 p)
        {
            var ps = Make("Splash", p, Alpha);
            var m = ps.main;
            m.startLifetime = new ParticleSystem.MinMaxCurve(0.4f, 0.9f);
            m.startSpeed = new ParticleSystem.MinMaxCurve(2f, 5f);
            m.startSize = new ParticleSystem.MinMaxCurve(0.1f, 0.3f);
            m.startColor = new Color(0.85f, 0.95f, 1f, 0.8f);
            m.gravityModifier = 1.4f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 25; sh.radius = 0.3f; sh.rotation = new Vector3(-90, 0, 0);
            Burst(ps, 30, 0.9f);
        }

        /// <summary>A small splash and ripple ring for wading footsteps.</summary>
        public static void Ripple(Vector3 p)
        {
            var ps = Make("Ripple", p, Alpha);
            var m = ps.main;
            m.startLifetime = new ParticleSystem.MinMaxCurve(0.25f, 0.5f);
            m.startSpeed = new ParticleSystem.MinMaxCurve(0.6f, 2f);
            m.startSize = new ParticleSystem.MinMaxCurve(0.05f, 0.14f);
            m.startColor = new Color(0.9f, 0.97f, 1f, 0.75f);
            m.gravityModifier = 1.2f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 35; sh.radius = 0.15f; sh.rotation = new Vector3(-90, 0, 0);
            Burst(ps, 10, 0.5f);
        }

        /// <summary>A soft glowing sprite with a point light, parented (Fen, magic items, the charge).</summary>
        public static GameObject Glow(Transform parent, Color c, float size, float lightRange = 0f)
        {
            var go = new GameObject("Glow");
            go.transform.SetParent(parent, false);
            var ps = go.AddComponent<ParticleSystem>();
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = Add;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var m = ps.main;
            m.loop = true; m.startLifetime = 0.35f; m.startSpeed = 0; m.startSize = size; m.startColor = c * 1.2f;
            m.simulationSpace = ParticleSystemSimulationSpace.Local;
            m.maxParticles = 6;
            var em = ps.emission; em.rateOverTime = 14;
            var sh = ps.shape; sh.enabled = false;
            var col = ps.colorOverLifetime; col.enabled = true; col.color = Fade(c * 1.2f);
            ps.Play();
            if (lightRange > 0)
            {
                var l = go.AddComponent<Light>();
                l.type = LightType.Point; l.color = c; l.range = lightRange; l.intensity = 1.5f; l.shadows = LightShadows.None;
            }
            return go;
        }

        public static GameObject Fire(Transform parent, Vector3 local, float size, bool light = true)
        {
            var go = new GameObject("Fire");
            go.transform.SetParent(parent, false);
            go.transform.localPosition = local;
            var ps = go.AddComponent<ParticleSystem>();
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = Add;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var m = ps.main;
            m.loop = true;
            m.startLifetime = new ParticleSystem.MinMaxCurve(0.35f, 0.7f);
            m.startSpeed = new ParticleSystem.MinMaxCurve(0.4f * size, 1.4f * size);
            m.startSize = new ParticleSystem.MinMaxCurve(0.35f * size, 0.75f * size);
            m.startColor = new Color(1f, 0.55f, 0.18f) * 2.2f;
            m.simulationSpace = ParticleSystemSimulationSpace.World;
            m.gravityModifier = -0.3f;
            m.startRotation = new ParticleSystem.MinMaxCurve(0, Mathf.PI * 2);
            var em = ps.emission; em.rateOverTime = 26;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Sphere; sh.radius = 0.08f * size;
            var col = ps.colorOverLifetime; col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(new Color(1f, 0.85f, 0.4f), 0), new GradientColorKey(new Color(1f, 0.4f, 0.1f), 0.5f), new GradientColorKey(new Color(0.4f, 0.1f, 0.05f), 1) },
                new[] { new GradientAlphaKey(0, 0), new GradientAlphaKey(1, 0.15f), new GradientAlphaKey(0, 1) });
            col.color = new ParticleSystem.MinMaxGradient(g);
            var sz = ps.sizeOverLifetime; sz.enabled = true; sz.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0, 1f, 1, 0.3f));
            ps.Play();
            if (light)
            {
                var lgo = new GameObject("FireLight");
                lgo.transform.SetParent(go.transform, false);
                lgo.transform.localPosition = Vector3.up * 0.2f;
                var l = lgo.AddComponent<Light>();
                l.type = LightType.Point; l.color = new Color(1f, 0.62f, 0.32f); l.range = 9f * size + 3f; l.intensity = 3.2f;
                l.shadows = LightShadows.None;
                lgo.AddComponent<Flicker>();
            }
            return go;
        }

        /// <summary>Rising twinkles (item get, secrets, heart container).</summary>
        public static void Sparkle(Vector3 p, Color c, int count = 24, float radius = 0.6f)
        {
            var ps = Make("Sparkle", p, Add);
            var m = ps.main;
            m.startLifetime = new ParticleSystem.MinMaxCurve(0.6f, 1.4f);
            m.startSpeed = new ParticleSystem.MinMaxCurve(0.2f, 1.2f);
            m.startSize = new ParticleSystem.MinMaxCurve(0.03f, 0.08f);
            m.startColor = c * 2.2f;
            m.gravityModifier = -0.15f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Sphere; sh.radius = radius;
            var col = ps.colorOverLifetime; col.enabled = true; col.color = Fade(c * 3f);
            Burst(ps, count, 1.4f);
        }

        /// <summary>Enemy defeat: a burst of embers and smoke.</summary>
        public static void Defeat(Vector3 p, float size = 1f)
        {
            Puff(p, new Color(0.18f, 0.15f, 0.14f, 0.8f), size);
            Sparkle(p, new Color(1f, 0.55f, 0.2f), Mathf.RoundToInt(18 * size), 0.4f * size);
            FlashLight(p, new Color(1f, 0.6f, 0.3f), 4f * size, 0.25f);
        }

        public static void FlashLight(Vector3 p, Color c, float range, float seconds)
        {
            var go = new GameObject("Flash");
            go.transform.position = p;
            var l = go.AddComponent<Light>();
            l.type = LightType.Point; l.color = c; l.range = range; l.intensity = 3f; l.shadows = LightShadows.None;
            go.AddComponent<FadeLight>().seconds = seconds;
        }
    }

    public class FadeLight : MonoBehaviour
    {
        public float seconds = 0.2f;
        Light l; float i0, t;
        void Start() { l = GetComponent<Light>(); i0 = l.intensity; }
        void Update() { t += Time.deltaTime; l.intensity = i0 * (1 - t / seconds); if (t >= seconds) Destroy(gameObject); }
    }

    public class Flicker : MonoBehaviour
    {
        Light l; float baseI; float seed;
        void Start() { l = GetComponent<Light>(); baseI = l.intensity; seed = Random.value * 100; }
        void Update() { l.intensity = baseI * (0.82f + 0.18f * Mathf.PerlinNoise(seed, Time.time * 7f) + 0.06f * Mathf.Sin(Time.time * 23f + seed)); }
    }
}
