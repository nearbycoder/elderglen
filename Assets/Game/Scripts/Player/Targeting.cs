using UnityEngine;

namespace Elderglen
{
    /// <summary>Lock-on. Hold LT: lock the best target in front (or, with none, stay facing forward and strafe).
    /// Flick the right stick to switch targets.</summary>
    public class Targeting : MonoBehaviour
    {
        PlayerController pc;
        public Targetable Current { get; private set; }
        public Targetable Candidate { get; private set; }
        public bool Held { get; private set; }
        public static bool ForceTarget;   // capture tour
        public bool Locked => Held;
        public bool Parallel => Held && Current == null;
        Vector3 parallelForward;
        float losLost;
        bool flickReady = true;
        bool toggled;

        void Awake() => pc = GetComponent<PlayerController>();

        void Update()
        {
            if (Game.Instance == null || Game.Instance.Mode != GameMode.Playing || pc.Busy) { if (Game.Instance && Game.Instance.Mode != GameMode.Playing) Release(); return; }
            Candidate = Current ? null : FindBest(null);

            bool press = GameInput.Target.WasPressedThisFrame() || (ForceTarget && !Held);
            bool held = GameInput.Target.IsPressed() || ForceTarget;
            if (!Settings.HoldTarget)
            {
                if (press) toggled = !toggled;
                held = toggled;
                if (toggled && Current == null && !press && Candidate == null) { } // stay in parallel mode
            }

            if (press)
            {
                if (Current != null && Settings.HoldTarget)
                {
                    // re-press while locked cycles
                    var next = FindBest(Current);
                    if (next) SetCurrent(next);
                }
                else
                {
                    var t = FindBest(null);
                    if (t) SetCurrent(t);
                    else { parallelForward = transform.forward; Game.Instance.Cam.Recenter(); }
                }
                Held = true;
            }
            if (!held && Held) Release();
            if (!Held) return;

            // switch targets with a right-stick flick
            Vector2 rs = GameInput.Look.ReadValue<Vector2>();
            if (Current && GameInput.Look.activeControl != null && GameInput.Look.activeControl.device is UnityEngine.InputSystem.Gamepad)
            {
                if (flickReady && Mathf.Abs(rs.x) > 0.8f)
                {
                    var next = FindSide(Mathf.Sign(rs.x));
                    if (next) SetCurrent(next);
                    flickReady = false;
                }
                if (Mathf.Abs(rs.x) < 0.3f) flickReady = true;
            }

            if (Current)
            {
                bool gone = !Current.isActiveAndEnabled || !Current.canTarget;
                float d = Vector3.Distance(transform.position, Current.transform.position);
                if (d > Current.range * 1.35f) gone = true;
                var dmg = Current.GetComponentInParent<IDamageable>();
                if (dmg != null && !dmg.Alive) gone = true;
                if (!gone && Physics.Linecast(transform.position + Vector3.up * 1.3f, Current.Point, Layers.WorldMask, QueryTriggerInteraction.Ignore))
                {
                    losLost += Time.deltaTime;
                    if (losLost > 1.2f) gone = true;
                }
                else losLost = 0;
                if (gone)
                {
                    Current = null;
                    parallelForward = transform.forward;
                    // auto-pick the next enemy if one is nearby (keeps fights flowing)
                    var next = FindBest(null);
                    if (next && next.kind == TargetKind.Enemy) SetCurrent(next);
                }
            }
        }

        void SetCurrent(Targetable t)
        {
            Current = t;
            losLost = 0;
            AudioManager.Sfx("fen_listen", 0.6f, t.kind == TargetKind.Enemy ? 1f : 1.2f);
            if (t.kind == TargetKind.Enemy) pc.Draw();
        }

        public void Release()
        {
            Held = false;
            Current = null;
            toggled = false;
        }

        public Vector3 FacingDirection(PlayerController p)
        {
            if (Current)
            {
                Vector3 d = Current.transform.position - p.transform.position; d.y = 0;
                return d.sqrMagnitude > 0.01f ? d.normalized : p.transform.forward;
            }
            return parallelForward;
        }

        Targetable FindBest(Targetable exclude)
        {
            Targetable best = null;
            float bestScore = float.MaxValue;
            Vector3 pos = transform.position;
            Vector3 camFwd = Game.Instance.Cam.transform.forward; camFwd.y = 0; camFwd.Normalize();
            foreach (var t in Targetable.All)
            {
                if (t == exclude || !t.canTarget || !t.isActiveAndEnabled) continue;
                var dmg = t.GetComponentInParent<IDamageable>();
                if (dmg != null && !dmg.Alive) continue;
                Vector3 d = t.transform.position - pos;
                float dist = d.magnitude;
                if (dist > t.range) continue;
                d.y = 0;
                float ang = Vector3.Angle(transform.forward, d);
                float camAng = Vector3.Angle(camFwd, d);
                if (Mathf.Min(ang, camAng) > 80f && dist > 3f) continue;
                if (Physics.Linecast(pos + Vector3.up * 1.3f, t.Point, Layers.WorldMask, QueryTriggerInteraction.Ignore)) continue;
                float score = dist + Mathf.Min(ang, camAng) * 0.06f - (t.kind == TargetKind.Enemy ? 4f : 0f);
                if (score < bestScore) { bestScore = score; best = t; }
            }
            return best;
        }

        Targetable FindSide(float side)
        {
            Targetable best = null;
            float bestAng = float.MaxValue;
            Vector3 fwd = Current ? (Current.transform.position - transform.position) : transform.forward;
            fwd.y = 0;
            foreach (var t in Targetable.All)
            {
                if (t == Current || !t.canTarget || !t.isActiveAndEnabled) continue;
                Vector3 d = t.transform.position - transform.position;
                if (d.magnitude > t.range) continue;
                d.y = 0;
                float a = Vector3.SignedAngle(fwd, d, Vector3.up);
                if (Mathf.Sign(a) != side) continue;
                if (Mathf.Abs(a) < bestAng) { bestAng = Mathf.Abs(a); best = t; }
            }
            return best;
        }
    }
}
