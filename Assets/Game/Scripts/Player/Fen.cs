using UnityEngine;

namespace Elderglen
{
    /// <summary>Fen, the lantern-moth sprite: hovers at Wren's shoulder, flies to whatever can be targeted,
    /// glows blue (people), amber (enemies) or green (things), and calls out when she has a hint (LB).</summary>
    public class Fen : MonoBehaviour
    {
        PlayerController pc;
        Light lightC;
        Transform body, wings;
        Vector3 vel;
        Color color = new(1f, 0.95f, 0.8f);
        ParticleSystem glow;
        float callTimer;
        public string PendingHint;   // set by the story; LB reads it
        Material glowMat;

        static readonly Color Neutral = new(1f, 0.95f, 0.8f), Enemy = new(1f, 0.62f, 0.2f), Person = new(0.45f, 0.75f, 1f), Thing = new(0.5f, 1f, 0.55f);

        public void Init(PlayerController p)
        {
            pc = p;
            body = new GameObject("Body").transform;
            body.SetParent(transform, false);
            var moth = Art.Spawn("FenBody", body);
            if (moth)
            {
                foreach (var c in moth.GetComponentsInChildren<Collider>()) Destroy(c);
                foreach (var r in moth.GetComponentsInChildren<Renderer>()) r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            else
            {
                var core = Prim.Sphere(body, Vector3.zero, 0.035f, Art.Mat("FenCore"));
                core.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            glow = Fx.Glow(body, Neutral * 0.4f, 0.22f).GetComponent<ParticleSystem>();
            var w = Art.Spawn("FenWings", body);
            if (w) { wings = w.transform; wings.localScale = Vector3.one; foreach (var c in w.GetComponentsInChildren<Collider>()) Destroy(c); }
            else
            {
                wings = new GameObject("Wings").transform;
                wings.SetParent(body, false);
                for (int i = 0; i < 2; i++)
                {
                    var mb = new MeshBuilder();
                    float s = i == 0 ? 1 : -1;
                    int a = mb.Vert(Vector3.zero, Vector3.up, new Vector2(0.5f, 0.5f));
                    int b = mb.Vert(new Vector3(0.16f * s, 0.02f, 0.06f), Vector3.up, new Vector2(1, 1));
                    int c = mb.Vert(new Vector3(0.14f * s, 0.0f, -0.08f), Vector3.up, new Vector2(1, 0));
                    mb.Tri(a, b, c); mb.Tri(a, c, b);
                    var g = Prim.Mesh(wings, mb, Art.Mat("FenWing"), "wing", false, false);
                }
            }
            var lg = new GameObject("Light");
            lg.transform.SetParent(body, false);
            lightC = lg.AddComponent<Light>();
            lightC.type = LightType.Point;
            lightC.range = 3.5f;
            lightC.intensity = 1.2f;
            lightC.shadows = LightShadows.None;
            Snap();
        }

        public void Snap()
        {
            if (pc) transform.position = pc.transform.position + pc.transform.right * 0.5f + Vector3.up * 1.7f;
            vel = Vector3.zero;
        }

        void Update()
        {
            if (!pc) return;
            float dt = Time.deltaTime;
            float t = Time.time;
            Targetable tgt = pc.Target.Current ? pc.Target.Current : pc.Target.Candidate;
            Vector3 home;
            Color want = Neutral;
            if (tgt && Game.Instance.Mode == GameMode.Playing)
            {
                home = tgt.Point + Vector3.up * (tgt.kind == TargetKind.Enemy ? 0.9f : 0.6f) + new Vector3(Mathf.Sin(t * 3f) * 0.15f, Mathf.Sin(t * 5f) * 0.08f, Mathf.Cos(t * 3f) * 0.15f);
                want = tgt.kind == TargetKind.Enemy ? Enemy : tgt.kind == TargetKind.Person ? Person : Thing;
            }
            else
            {
                Vector3 side = pc.transform.right * (0.55f + Mathf.Sin(t * 0.7f) * 0.15f) - pc.transform.forward * 0.2f;
                home = pc.transform.position + side + Vector3.up * (1.75f + Mathf.Sin(t * 2.3f) * 0.12f);
                home += new Vector3(Mathf.Sin(t * 1.3f), 0, Mathf.Cos(t * 1.7f)) * 0.12f;
            }
            // springy flight
            Vector3 acc = (home - transform.position) * 40f - vel * 9f;
            vel += acc * dt;
            transform.position += vel * dt;
            if (vel.sqrMagnitude > 0.05f) body.rotation = Quaternion.Slerp(body.rotation, Quaternion.LookRotation(vel.normalized), dt * 8f);

            color = Color.Lerp(color, want, dt * 6f);
            lightC.color = color;
            var m = glow.main; m.startColor = color * 0.45f;   // additive and stacked: keep it a soft halo, not a blown-out ball
            if (wings)
            {
                float flap = Mathf.Sin(t * 38f) * 55f;
                for (int i = 0; i < wings.childCount; i++)
                    wings.GetChild(i).localRotation = Quaternion.Euler(0, 0, (i % 2 == 0 ? flap : -flap));
            }

            // Fen calls out when she has something to say
            if (!string.IsNullOrEmpty(PendingHint) && Game.Instance.Mode == GameMode.Playing)
            {
                callTimer -= dt;
                if (callTimer <= 0) { callTimer = 9f; AudioManager.SfxAt("fen_hey", transform.position, 0.8f); }
            }
            if (Game.Instance.Mode == GameMode.Playing && !pc.Busy && GameInput.Fen.WasPressedThisFrame()) Talk();
        }

        public void Talk()
        {
            string hint = PendingHint;
            var tgt = pc.Target.Current ? pc.Target.Current : pc.Target.Candidate;
            if (tgt && !string.IsNullOrEmpty(tgt.fenHint)) hint = tgt.fenHint;
            if (string.IsNullOrEmpty(hint)) hint = Story.FenIdleLine();
            AudioManager.Sfx("fen_hey", 0.9f);
            PendingHint = null;
            UIRoot.Instance.Dialogue.Say("Fen", hint, null);
        }
    }
}
