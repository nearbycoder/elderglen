using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace Elderglen
{
    /// <summary>Third-person camera: lazy follow behind Wren, manual orbit on the right stick, lock-on framing
    /// with letterbox bars, aim over the shoulder, pipe and dialogue shots, scripted shots, collision, shake.</summary>
    public class GameCamera : MonoBehaviour
    {
        public Camera Cam { get; private set; }
        PlayerController player;
        float yaw, pitch = 14f, dist = 5.4f;
        float yawVel, distVel;
        Vector3 pivot, pivotVel;
        float manualTimer = 99f;
        float recenterTimer;
        bool aim, pipe;
        float shake;
        Vector3 shotPos, shotLook; bool shot; float shotBlend;
        Transform dialogueA, dialogueB;
        float letterbox;
        public float Letterbox => letterbox;
        Vector3 currentPos; Quaternion currentRot;
        float defaultFov = 52f;

        public const float BaseDistance = 5.4f, PivotHeight = 1.45f;

        void Awake()
        {
            var go = new GameObject("MainCamera");
            go.tag = "MainCamera";
            go.transform.SetParent(transform, false);
            Cam = go.AddComponent<Camera>();
            Cam.nearClipPlane = 0.12f;
            Cam.farClipPlane = 2200f;   // the mountain horizon sits 600–1600 m out
            Cam.fieldOfView = defaultFov;
            Cam.clearFlags = CameraClearFlags.Skybox;
            go.AddComponent<AudioListener>();
            var data = go.AddComponent<UniversalAdditionalCameraData>();
            data.renderPostProcessing = true;
            data.antialiasing = Settings.Quality >= 2 ? AntialiasingMode.SubpixelMorphologicalAntiAliasing : AntialiasingMode.FastApproximateAntialiasing;
            data.antialiasingQuality = AntialiasingQuality.High;
            data.renderShadows = true;
            data.requiresDepthOption = CameraOverrideOption.On;
            data.requiresColorOption = CameraOverrideOption.On;
        }

        public void SetTarget(PlayerController p) { player = p; SnapBehind(); }

        public void SnapBehind()
        {
            if (!player) return;
            yaw = player.transform.eulerAngles.y;
            // if something is right behind the hero (a wall, a house), swing round to the clearest side
            Vector3 piv = player.transform.position + Vector3.up * PivotHeight;
            float best = -1, bestYaw = yaw;
            foreach (float off in new[] { 0f, 35f, -35f, 70f, -70f, 110f, -110f, 150f, -150f, 180f })
            {
                float y = yaw + off;
                Vector3 back = Quaternion.Euler(14f, y, 0) * Vector3.back;
                float clear = Physics.SphereCast(piv, 0.3f, back, out var h, BaseDistance, Layers.CameraMask, QueryTriggerInteraction.Ignore) ? h.distance : BaseDistance;
                if (clear >= BaseDistance - 0.01f) { bestYaw = y; best = clear; break; }
                if (clear > best + 0.5f) { best = clear; bestYaw = y; }
            }
            yaw = bestYaw;
            pitch = 14f;
            dist = BaseDistance;
            pivot = player.transform.position + Vector3.up * PivotHeight;
            pivotVel = Vector3.zero;
            shot = false; shotBlend = 0;
            Place(true);
        }

        public void Recenter() => recenterTimer = 0.35f;
        public void Shake(float amount) => shake = Mathf.Max(shake, amount);
        public void SetAim(bool on) => aim = on;
        public void SetPipe(bool on) => pipe = on;

        /// <summary>A scripted shot: camera at pos looking at look. Clear with EndShot.</summary>
        public void Shot(Vector3 pos, Vector3 look) { shot = true; shotPos = pos; shotLook = look; }
        public void EndShot() { shot = false; }
        public void DialogueFocus(Transform speaker, Transform listener) { dialogueA = speaker; dialogueB = listener; }
        public void EndDialogueFocus() { dialogueA = null; dialogueB = null; }

        void LateUpdate()
        {
            if (!player)
            {
                // title backdrop: slow drift
                if (shot) { Place(false); }
                return;
            }
            float dt = Time.unscaledDeltaTime;
            if (Time.timeScale < 0.05f && Game.Instance.Mode == GameMode.Paused) return;
            dt = Mathf.Min(dt, 0.05f);

            var tgt = player.Target;
            bool locked = tgt.Locked && Game.Instance.Mode == GameMode.Playing;

            // pivot follows the hero with a little lag (more vertically, so hops don't jerk the frame)
            Vector3 want = player.transform.position + Vector3.up * PivotHeight;
            pivot.x = Mathf.SmoothDamp(pivot.x, want.x, ref pivotVel.x, 0.06f, Mathf.Infinity, dt);
            pivot.z = Mathf.SmoothDamp(pivot.z, want.z, ref pivotVel.z, 0.06f, Mathf.Infinity, dt);
            pivot.y = Mathf.SmoothDamp(pivot.y, want.y, ref pivotVel.y, player.Grounded ? 0.12f : 0.3f, Mathf.Infinity, dt);

            Vector2 look = GameInput.LookVec;
            if (TouchControls.Active) look += TouchControls.LookDelta;
            if (!locked && !aim && !pipe && look.sqrMagnitude > 0.0004f)
            {
                // sticks are rates (deg/s); the mouse is a per-frame delta
                float k = GameInput.LookIsMouse ? 2.5f : 150f * dt, kp = GameInput.LookIsMouse ? 1.8f : 95f * dt;
                yaw += look.x * k;
                pitch = Mathf.Clamp(pitch - look.y * kp, -25f, 70f);
                manualTimer = 0;
            }
            manualTimer += dt;

            float targetDist = BaseDistance;
            float targetYaw = yaw;
            float targetPitch = pitch;
            letterbox = Mathf.MoveTowards(letterbox, locked || dialogueA ? 1f : 0f, dt * 5f);

            if (recenterTimer > 0)
            {
                recenterTimer -= dt;
                targetYaw = player.transform.eulerAngles.y;
                targetPitch = 12f;
                yaw = Mathf.SmoothDampAngle(yaw, targetYaw, ref yawVel, 0.08f, Mathf.Infinity, dt);
                pitch = Mathf.Lerp(pitch, targetPitch, dt * 10f);
            }
            else if (locked && tgt.Current)
            {
                // behind Wren, looking past him at the target
                Vector3 toT = tgt.Current.transform.position - player.transform.position; toT.y = 0;
                float sep = toT.magnitude;
                float ty = Mathf.Atan2(toT.x, toT.z) * Mathf.Rad2Deg;
                yaw = Mathf.SmoothDampAngle(yaw, ty + 8f, ref yawVel, 0.18f, Mathf.Infinity, dt);
                float boost = tgt.Current.cameraBoost;
                pitch = Mathf.Lerp(pitch, 12f + boost * 2.2f + Mathf.Clamp(tgt.Current.Point.y - player.transform.position.y - 1f, -2f, 6f) * 2.5f, dt * 4f);
                targetDist = Mathf.Clamp(BaseDistance * 0.85f + sep * 0.25f, 4.2f, 8.5f) + boost;
            }
            else if (locked)
            {
                yaw = Mathf.SmoothDampAngle(yaw, player.transform.eulerAngles.y, ref yawVel, 0.12f, Mathf.Infinity, dt);
                pitch = Mathf.Lerp(pitch, 12f, dt * 6f);
            }
            else if (manualTimer > 1.2f && !aim && !pipe)
            {
                // lazy follow: drift round behind the direction of travel (never swing to face the hero)
                Vector3 v = player.PlanarVelocity;
                float speed = v.magnitude;
                if (speed > 1.5f)
                {
                    float heading = Mathf.Atan2(v.x, v.z) * Mathf.Rad2Deg;
                    float delta = Mathf.DeltaAngle(yaw, heading);
                    if (Mathf.Abs(delta) < 135f)
                        yaw = Mathf.MoveTowardsAngle(yaw, heading, Mathf.Abs(delta) * 0.9f * dt * Mathf.Clamp01(speed / PlayerController.RunSpeed));
                }
                // ease pitch back to a comfortable angle, looking down slopes ahead
                pitch = Mathf.Lerp(pitch, 14f, dt * 0.6f);
            }

            // a long drop (the shaft into the lair): look down from above instead of trailing through the floor
            if (!player.Grounded && player.VerticalVelocity < -7f && !aim)
                pitch = Mathf.Lerp(pitch, 72f, dt * 5f);

            if (aim)
            {
                Vector3 ad = player.AimDirection;
                yaw = Mathf.Atan2(ad.x, ad.z) * Mathf.Rad2Deg;
                pitch = -Mathf.Asin(Mathf.Clamp(ad.y, -1, 1)) * Mathf.Rad2Deg;
            }

            dist = Mathf.SmoothDamp(dist, targetDist, ref distVel, 0.25f, Mathf.Infinity, dt);
            Place(false);
            shake = Mathf.MoveTowards(shake, 0, dt * 1.2f);
        }

        void Place(bool snap)
        {
            Vector3 pos; Quaternion rot;
            float dt = Mathf.Min(Time.unscaledDeltaTime, 0.05f);
            if (shot)
            {
                pos = shotPos;
                rot = Quaternion.LookRotation(shotLook - shotPos);
                shotBlend = snap ? 1f : Mathf.MoveTowards(shotBlend, 1f, dt * 1.6f);
            }
            else if (dialogueA && player)
            {
                // two-shot over Wren's shoulder
                Vector3 a = dialogueA.position, b = player.transform.position;
                Vector3 mid = (a + b) * 0.5f + Vector3.up * 1.3f;
                Vector3 ab = a - b; ab.y = 0;
                Vector3 side = Vector3.Cross(Vector3.up, ab.normalized);
                pos = b - ab.normalized * 2.4f + side * 1.6f + Vector3.up * 1.75f;
                Vector3 lookAt = Vector3.Lerp(mid, a + Vector3.up * 1.3f, 0.45f);
                rot = Quaternion.LookRotation(lookAt - pos);
                pos = Collide(mid, pos);
                shotBlend = snap ? 1f : Mathf.MoveTowards(shotBlend, 1f, dt * 2.5f);
            }
            else if (pipe && player)
            {
                Vector3 f = player.transform.forward;
                pos = player.transform.position + f * 2.2f + Vector3.up * 1.5f + player.transform.right * 0.6f;
                rot = Quaternion.LookRotation(player.transform.position + Vector3.up * 1.25f - pos);
                pos = Collide(player.transform.position + Vector3.up * 1.3f, pos);
                shotBlend = snap ? 1f : Mathf.MoveTowards(shotBlend, 1f, dt * 2.5f);
            }
            else
            {
                rot = Quaternion.Euler(pitch, yaw, 0);
                Vector3 offset = rot * new Vector3(aim ? 0.55f : 0f, aim ? 0.15f : 0f, aim ? -1.6f : -dist);
                Vector3 focus = pivot;
                if (player && player.Target.Current && player.Target.Locked)
                    focus = Vector3.Lerp(pivot, player.Target.Current.Point, 0.22f);
                pos = Collide(focus, focus + offset);
                if (player && player.Target.Current && player.Target.Locked)
                    rot = Quaternion.Slerp(rot, Quaternion.LookRotation((Vector3.Lerp(pivot, player.Target.Current.Point, 0.5f)) - pos), 0.6f);
                shotBlend = snap ? 0f : Mathf.MoveTowards(shotBlend, 0f, dt * 2.5f);
                if (shotBlend <= 0f) { currentPos = pos; currentRot = rot; }
            }
            if (snap) { currentPos = pos; currentRot = rot; }
            else
            {
                float k = 1f - Mathf.Exp(-dt * (shot || dialogueA || pipe ? 4f : 30f));
                currentPos = Vector3.Lerp(currentPos, pos, k);
                currentRot = Quaternion.Slerp(currentRot, rot, k);
            }

            Vector3 s = Vector3.zero;
            if (shake > 0)
            {
                float t = Time.unscaledTime * 40f;
                s = new Vector3(Mathf.PerlinNoise(t, 0) - 0.5f, Mathf.PerlinNoise(0, t) - 0.5f, 0) * shake * shake * 1.4f;
            }
            Cam.transform.SetPositionAndRotation(currentPos + currentRot * s, currentRot);
            // indoors there is no sky: any crack would otherwise show daylight
            var wl = WorldLighting.Instance;
            if (wl != null && !wl.Mood.outdoor)
            {
                Cam.clearFlags = CameraClearFlags.SolidColor;
                Cam.backgroundColor = wl.Mood.indoorFog;
            }
            else Cam.clearFlags = CameraClearFlags.Skybox;
            Cam.fieldOfView = Mathf.Lerp(Cam.fieldOfView, aim ? 42f : defaultFov, dt * 6f);
        }

        Vector3 Collide(Vector3 from, Vector3 to)
        {
            Vector3 d = to - from;
            float len = d.magnitude;
            if (len < 0.01f) return to;
            if (Physics.SphereCast(from, 0.25f, d / len, out var hit, len, Layers.CameraMask, QueryTriggerInteraction.Ignore))
                return from + d / len * Mathf.Max(0.35f, hit.distance - 0.05f);
            return to;
        }

        /// <summary>The title screen's slowly drifting camera.</summary>
        public void TitleShot(Vector3 pos, Vector3 look) { Shot(pos, look); Place(true); }
    }
}
