using UnityEngine;

namespace Elderglen
{
    /// <summary>Wren. Movement, the context action button, combat and items (see the partial files).</summary>
    public partial class PlayerController : MonoBehaviour, IDamageable
    {
        public enum State { Normal, Roll, Attack, Backflip, Sidehop, Air, Land, Hurt, Mantle, Ladder, Busy, Aim, Pipe, Dead, Swim, Shielding }

        public const float RunSpeed = 6.4f, WalkThreshold = 0.55f, Gravity = 30f, Height = 1.5f, Radius = 0.3f;

        public CharacterController Cc { get; private set; }
        public PlayerVisual Vis { get; private set; }
        public Targeting Target { get; private set; }
        public Fen Fen { get; private set; }
        public State Current => state;
        public bool Grounded { get; private set; }
        public Vector3 PlanarVelocity => planar;
        public float VerticalVelocity => vy;
        public bool SwordDrawn { get; private set; }
        public bool ShieldUp { get; private set; }
        public bool Busy => state == State.Busy || state == State.Dead || GameInput.PlayerLocked;
        public Interactable Focused { get; private set; }
        public string ActionLabel { get; private set; }
        public bool Alive => state != State.Dead;

        State state = State.Normal;
        float stateTime;
        Vector3 planar;             // horizontal velocity
        float vy;
        Vector3 lastSafe;
        Quaternion lastSafeRot;
        float safeTimer;
        float invulnUntil;
        float airStartY;
        float pushTimer;
        PushBlock pushing;
        Climbable ladder;
        Vector3 mantleFrom, mantleTo;
        float fallStartY;
        Vector3 moveWorld;          // stick in world space (camera relative)
        float idleTime, nextFidget = 8f;
        bool sprintTurn;

        void Awake()
        {
            gameObject.layer = Layers.Player;
            Cc = gameObject.AddComponent<CharacterController>();
            Cc.height = Height;
            Cc.radius = Radius;
            Cc.center = new Vector3(0, Height / 2f, 0);
            Cc.stepOffset = 0.38f;
            Cc.slopeLimit = 50f;
            Cc.skinWidth = 0.03f;
            Cc.minMoveDistance = 0f;
            Vis = gameObject.AddComponent<PlayerVisual>();
            Target = gameObject.AddComponent<Targeting>();
            var fenGo = new GameObject("Fen");
            DontDestroyOnLoad(fenGo);
            Fen = fenGo.AddComponent<Fen>();
            Fen.Init(this);
        }

        public void Teleport(Vector3 pos, Quaternion rot)
        {
            Cc.enabled = false;
            transform.SetPositionAndRotation(pos, Quaternion.Euler(0, rot.eulerAngles.y, 0));
            Cc.enabled = true;
            planar = Vector3.zero; vy = 0;
            lastSafe = pos; lastSafeRot = transform.rotation;
            SetState(State.Normal);
            Fen.Snap();
        }

        public void Revive()
        {
            Vis.Play("idle", 0f);
            SetState(State.Normal);
            invulnUntil = Time.time + 2f;
        }

        void SetState(State s)
        {
            if (s == State.Normal && state != State.Normal && Vis) Vis.ClearOneShot();
            state = s;
            stateTime = 0;
        }

        void Update()
        {
            if (Game.Instance == null) return;
            float dt = Time.deltaTime;
            if (dt <= 0) return;
            stateTime += dt;

            ReadStick();
            bool playing = Game.Instance.Mode == GameMode.Playing;

            // focus + A label
            Focused = playing && (state == State.Normal || state == State.Shielding) ? Interactable.Find(this) : null;
            ActionLabel = playing ? ComputeActionLabel() : null;

            switch (state)
            {
                case State.Normal: UpdateNormal(dt, playing); break;
                case State.Shielding: UpdateShielding(dt, playing); break;
                case State.Roll: UpdateRoll(dt); break;
                case State.Attack: UpdateAttack(dt); break;
                case State.Backflip:
                case State.Sidehop: UpdateHop(dt); break;
                case State.Air: UpdateAir(dt); break;
                case State.Land: UpdateLand(dt); break;
                case State.Hurt: UpdateHurt(dt); break;
                case State.Mantle: UpdateMantle(dt); break;
                case State.Ladder: UpdateLadder(dt); break;
                case State.Aim: UpdateAim(dt); break;
                case State.Pipe: UpdatePipe(dt); break;
                case State.Swim: UpdateSwim(dt); break;
                case State.Busy: ApplyGravityOnly(dt); break;
                case State.Dead: ApplyGravityOnly(dt); break;
            }
            UpdateEmber(dt);
            Vis.Tick(dt);
        }

        void ReadStick()
        {
            Vector2 s = GameInput.MoveVec;
            var cam = Game.Instance.Cam ? Game.Instance.Cam.transform : null;
            if (cam == null) { moveWorld = new Vector3(s.x, 0, s.y); return; }
            Vector3 f = cam.forward; f.y = 0; f.Normalize();
            Vector3 r = cam.right; r.y = 0; r.Normalize();
            moveWorld = f * s.y + r * s.x;
            if (Capture.FakeWorld.sqrMagnitude > 0.01f) moveWorld = Capture.FakeWorld;
        }

        // ------------------------------------------------------------------ normal locomotion
        void UpdateNormal(float dt, bool playing)
        {
            bool targeting = Target.Locked;
            float mag = moveWorld.magnitude;

            if (playing && !Busy)
            {
                if (HandleCombatInput()) return;
                if (HandleItemInput()) return;
                if (GameInput.Pressed(GameInput.Action) && DoAction()) return;
                if ((GameInput.Held(GameInput.Shield) || Capture.FakeShield) && Game.Save.Has(ItemId.BarkShield)) { SetState(State.Shielding); ShieldUp = true; Vis.ShieldUp(true); AudioManager.SfxAt("shield_raise", transform.position, 0.7f); return; }
            }

            float speed = RunSpeed * (charging ? 0.42f : 1f) * (carryingEmber ? 0.9f : 1f);
            Vector3 desired = moveWorld * speed;
            if (targeting) desired *= 0.82f;
            float accel = mag > 0.05f ? 38f : 34f;
            planar = Vector3.MoveTowards(planar, desired, accel * dt);

            // facing
            if (targeting)
            {
                Vector3 to = Target.FacingDirection(this);
                if (to.sqrMagnitude > 0.001f) transform.rotation = Quaternion.RotateTowards(transform.rotation, Quaternion.LookRotation(to), 900f * dt);
            }
            else if (mag > 0.05f)
            {
                var want = Quaternion.LookRotation(moveWorld);
                float turn = Quaternion.Angle(transform.rotation, want);
                // a quick pivot at a sharp reversal, otherwise a smooth arc
                float rate = turn > 140f && planar.magnitude > 4f ? 2000f : 820f;
                transform.rotation = Quaternion.RotateTowards(transform.rotation, want, rate * dt);
            }

            MoveCharacter(dt, true);
            CheckLedgesAndWalls(dt, mag);

            // animation
            float sp = planar.magnitude;
            if (targeting && sp > 0.3f)
            {
                Vector3 local = transform.InverseTransformDirection(planar);
                if (Mathf.Abs(local.x) > Mathf.Abs(local.z)) Vis.Loco(local.x > 0 ? "strafe_right" : "strafe_left", sp / 4f);
                else if (local.z < 0) Vis.Loco("walk_back", sp / 3f);
                else Vis.Loco(sp > RunSpeed * WalkThreshold ? "run" : "walk", sp / (sp > RunSpeed * WalkThreshold ? RunSpeed : 2.4f));
            }
            else if (sp > 0.25f)
            {
                bool run = sp > RunSpeed * WalkThreshold;
                Vis.Loco(charging ? "walk" : run ? "run" : "walk", run ? sp / RunSpeed : sp / 2.4f);
            }
            else
            {
                idleTime += dt;
                Vis.Loco(charging ? "spin_charge" : (targeting || SwordDrawn) ? "idle_alert" : "idle", 1f);
            }
            if (sp > 0.25f) idleTime = 0;
            if (SwordDrawn && !targeting && idleTime > 6f && !charging) Sheathe();
            // left alone, Wren looks around or stretches
            if (!targeting && !SwordDrawn && !charging && idleTime > nextFidget)
            {
                nextFidget = idleTime + 7f + Random.value * 8f;
                string f = Random.value < 0.65f ? "idle_look" : "idle_stretch";
                if (Vis.HasClip(f)) Vis.Play(f, 0.35f);
            }
            if (idleTime < 0.1f) nextFidget = 6f + Random.value * 6f;
        }

        void UpdateShielding(float dt, bool playing)
        {
            if ((!GameInput.Held(GameInput.Shield) && !Capture.FakeShield) || !playing)
            {
                ShieldUp = false; Vis.ShieldUp(false);
                SetState(State.Normal);
                return;
            }
            if (GameInput.Pressed(GameInput.Attack) && Game.Save.Has(ItemId.Wayblade))
            {
                ShieldUp = false; Vis.ShieldUp(false);
                StartAttack(Target.Locked ? "thrust" : "slash_1");
                return;
            }
            // shield-walk slowly; face the target or keep facing
            planar = Vector3.MoveTowards(planar, moveWorld * (Target.Locked ? 2.4f : 1.6f), 30f * dt);
            if (Target.Locked)
            {
                Vector3 to = Target.FacingDirection(this);
                if (to.sqrMagnitude > 0.001f) transform.rotation = Quaternion.RotateTowards(transform.rotation, Quaternion.LookRotation(to), 900f * dt);
            }
            else if (moveWorld.sqrMagnitude > 0.01f && !Target.Parallel)
                transform.rotation = Quaternion.RotateTowards(transform.rotation, Quaternion.LookRotation(moveWorld), 300f * dt);
            MoveCharacter(dt, false);
            Vis.Loco(planar.magnitude > 0.3f ? "shield_walk" : "shield_hold", 1f);
        }

        /// <summary>Does the raised shield stop something coming from this point?</summary>
        public bool ShieldBlocks(Vector3 from)
        {
            if (!ShieldUp || state != State.Shielding) return false;
            Vector3 d = from - transform.position; d.y = 0;
            return Vector3.Angle(transform.forward, d) < 75f;
        }

        // ------------------------------------------------------------------ physics
        void MoveCharacter(float dt, bool allowAutoJump)
        {
            bool wasGrounded = Grounded;
            if (Grounded && vy < 0) vy = -4f; else vy -= Gravity * dt;
            vy = Mathf.Max(vy, -32f);
            Vector3 motion = (planar + Vector3.up * vy) * dt;
            var flags = Cc.Move(motion);
            Grounded = (flags & CollisionFlags.Below) != 0 || (vy <= 0 && GroundProbe(0.12f));

            if (Grounded)
            {
                safeTimer += dt;
                if (safeTimer > 0.3f && IsSafeGround())
                {
                    lastSafe = transform.position; lastSafeRot = transform.rotation; safeTimer = 0;
                }
            }

            if (wasGrounded && !Grounded && vy <= 0)
            {
                float drop = DropBelow();
                if (allowAutoJump && planar.magnitude > RunSpeed * 0.6f && drop > 0.9f && !ShieldUp)
                {
                    // run off a ledge: leap like a hero
                    vy = 5.6f;
                    planar = planar.normalized * Mathf.Max(planar.magnitude, RunSpeed * 0.95f);
                    Vis.Play("jump", 0.05f);
                    AudioManager.SfxAt("jump", transform.position, 0.8f);
                    Vis.Voice("hero_attack", 0.35f);
                }
                fallStartY = transform.position.y;
                SetState(State.Air);
            }
        }

        bool GroundProbe(float dist)
        {
            return Physics.SphereCast(transform.position + Vector3.up * (Radius + 0.05f), Radius * 0.9f, Vector3.down, out _, dist + 0.05f, Layers.GroundMask, QueryTriggerInteraction.Ignore);
        }

        float DropBelow()
        {
            if (Physics.Raycast(transform.position + Vector3.up * 0.2f + planar.normalized * 0.3f, Vector3.down, out var hit, 30f, Layers.GroundMask, QueryTriggerInteraction.Ignore))
                return transform.position.y - hit.point.y;
            return 30f;
        }

        bool IsSafeGround()
        {
            // all four corners must have ground close below (not standing on a ledge lip or a moving thing)
            for (int i = 0; i < 4; i++)
            {
                Vector3 o = transform.position + Quaternion.Euler(0, i * 90, 0) * Vector3.forward * 0.45f + Vector3.up * 0.3f;
                if (!Physics.Raycast(o, Vector3.down, out var h, 0.8f, Layers.GroundMask, QueryTriggerInteraction.Ignore)) return false;
                if (h.collider.GetComponentInParent<Hazard>() || h.collider.GetComponentInParent<PushBlock>()) return false;
            }
            return true;
        }

        void ApplyGravityOnly(float dt)
        {
            planar = Vector3.MoveTowards(planar, Vector3.zero, 30f * dt);
            MoveCharacter(dt, false);
        }

        void UpdateAir(float dt)
        {
            // light air control
            Vector3 desired = moveWorld * RunSpeed;
            planar = Vector3.MoveTowards(planar, planar.magnitude > 0.5f ? Vector3.Lerp(planar, desired, 0.3f) : desired * 0.5f, 6f * dt);
            if (planar.sqrMagnitude > 0.5f && !Target.Locked)
                transform.rotation = Quaternion.RotateTowards(transform.rotation, Quaternion.LookRotation(new Vector3(planar.x, 0, planar.z)), 360f * dt);
            vy -= Gravity * dt;
            vy = Mathf.Max(vy, -32f);
            var flags = Cc.Move((planar + Vector3.up * vy) * dt);
            if (vy < -1f) Vis.Loco("fall", 1f, 0.25f);
            if ((flags & CollisionFlags.Above) != 0 && vy > 0) vy = 0;
            if ((flags & CollisionFlags.Below) != 0 || (vy <= 0 && GroundProbe(0.05f)))
            {
                Grounded = true;
                float fell = fallStartY - transform.position.y;
                vy = -4f;
                if (fell > 8.5f)
                {
                    TakeHit(new HitInfo { damage = 4, kind = HitKind.Fall, from = transform.position - transform.forward, knockback = 0 });
                }
                else if (fell > 3.5f)
                {
                    SetState(State.Land); planar *= 0.2f; Vis.Play("land", 0.05f);
                    AudioManager.SfxAt("land", transform.position);
                    GameInput.Rumble(0.4f, 0.2f, 0.12f);
                }
                else
                {
                    AudioManager.SfxAt("land", transform.position, 0.5f);
                    SetState(State.Normal);
                }
                Fx.Dust(transform.position, Mathf.Clamp01(fell / 4f));
            }
            // fell out of the world
            if (transform.position.y < (Game.Instance.CurrentRegion?.KillY ?? -60f)) FallRespawn();
        }

        void UpdateLand(float dt)
        {
            planar = Vector3.MoveTowards(planar, Vector3.zero, 20f * dt);
            MoveCharacter(dt, false);
            if (stateTime > 0.32f) SetState(State.Normal);
        }

        /// <summary>Fell into a pit or deep water: back to the last safe spot, minus a quarter heart.</summary>
        public void FallRespawn(int damage = 1)
        {
            if (state == State.Dead) return;
            Game.Instance.StartCoroutine(FallRespawnRoutine(damage));
        }

        System.Collections.IEnumerator FallRespawnRoutine(int damage)
        {
            SetState(State.Busy);
            Vis.Voice("hero_fall");
            yield return UIRoot.Instance.Fade(1f, 0.3f);
            Cc.enabled = false;
            transform.SetPositionAndRotation(lastSafe, lastSafeRot);
            Cc.enabled = true;
            planar = Vector3.zero; vy = 0;
            Game.Instance.Cam.SnapBehind();
            SetState(State.Normal);
            yield return UIRoot.Instance.Fade(0f, 0.3f);
            Damage(damage, transform.position - transform.forward, 0f, false);
        }

        // ------------------------------------------------------------------ ledges, walls, blocks
        void CheckLedgesAndWalls(float dt, float stickMag)
        {
            if (stickMag < 0.6f || !Grounded) { pushTimer = 0; pushing = null; return; }
            Vector3 fwd = transform.forward;
            if (Vector3.Angle(fwd, moveWorld) > 35f) { pushTimer = 0; pushing = null; return; }
            Vector3 chest = transform.position + Vector3.up * 0.5f;
            if (!Physics.SphereCast(chest, 0.2f, fwd, out var wall, Radius + 0.35f, Layers.WorldMask, QueryTriggerInteraction.Ignore)) { pushTimer = 0; pushing = null; return; }
            if (Vector3.Angle(-wall.normal, fwd) > 40f) { pushTimer = 0; return; }

            // push blocks: lean into it for a moment
            var block = wall.collider.GetComponentInParent<PushBlock>();
            if (block)
            {
                pushTimer += dt;
                Vis.Loco("push", 0.6f);
                if (pushTimer > 0.45f && block.TryPush(-wall.normal, this))
                {
                    pushing = block;
                    pushTimer = 0;
                    StartBusy(block.PushDuration, "push");
                    Game.Instance.StartCoroutine(FollowBlock(block, -wall.normal));
                }
                return;
            }

            // a ledge we can hop or climb up?
            float ledge = LedgeHeight(fwd, wall.point, out Vector3 top);
            if (ledge > 0.4f && ledge <= 1.15f)
            {
                pushTimer += dt;
                if (pushTimer > 0.12f) StartMantle(top, ledge);
            }
            else pushTimer = 0;
        }

        System.Collections.IEnumerator FollowBlock(PushBlock b, Vector3 dir)
        {
            Vector3 start = transform.position;
            float t = 0;
            while (t < b.PushDuration)
            {
                t += Time.deltaTime;
                Vector3 target = start + dir * b.GridSize * Mathf.SmoothStep(0, 1, t / b.PushDuration);
                Cc.Move(target - transform.position + Vector3.down * 0.1f);
                yield return null;
            }
        }

        /// <summary>Height of the walkable top of the wall in front, or -1.</summary>
        float LedgeHeight(Vector3 fwd, Vector3 wallPoint, out Vector3 top)
        {
            top = Vector3.zero;
            Vector3 probe = new Vector3(wallPoint.x, transform.position.y + 2.6f, wallPoint.z) + fwd * 0.35f;
            if (!Physics.Raycast(probe, Vector3.down, out var hit, 2.6f, Layers.WorldMask, QueryTriggerInteraction.Ignore)) return -1;
            if (hit.normal.y < 0.7f) return -1;
            float h = hit.point.y - transform.position.y;
            // room to stand?
            if (Physics.CheckCapsule(hit.point + Vector3.up * (Radius + 0.08f), hit.point + Vector3.up * (Height - Radius), Radius * 0.9f, Layers.WorldMask, QueryTriggerInteraction.Ignore)) return -1;
            top = hit.point;
            return h;
        }

        bool mantleSnap;

        void StartMantle(Vector3 top, float h)
        {
            mantleFrom = transform.position;
            mantleTo = top + transform.forward * 0.25f;
            SetState(State.Mantle);
            planar = Vector3.zero; vy = 0;
            mantleSnap = h > 0.9f && Vis.HasRealModel;
            if (mantleSnap)
            {
                // the climb animation starts hanging from the ledge with the root already on top
                Cc.enabled = false; transform.position = mantleTo; Cc.enabled = true;
                Vis.Play("climb_up", 0.05f, 1.15f);
            }
            else Vis.Play("jump", 0.05f, 1.4f);
            AudioManager.SfxAt("land", transform.position, 0.4f, 1.2f);
        }

        void UpdateMantle(float dt)
        {
            if (mantleSnap)
            {
                if (stateTime > 0.85f) { Grounded = true; SetState(State.Normal); }
                return;
            }
            float dur = (mantleTo.y - mantleFrom.y) > 1.0f ? 0.85f : 0.45f;
            float k = Mathf.Clamp01(stateTime / dur);
            // up first, then forward
            float up = Mathf.SmoothStep(0, 1, Mathf.Clamp01(k * 1.6f));
            float fw = Mathf.SmoothStep(0, 1, Mathf.Clamp01((k - 0.45f) / 0.55f));
            Vector3 p = new Vector3(Mathf.Lerp(mantleFrom.x, mantleTo.x, fw), Mathf.Lerp(mantleFrom.y, mantleTo.y + 0.02f, up), Mathf.Lerp(mantleFrom.z, mantleTo.z, fw));
            Cc.enabled = false;
            transform.position = p;
            Cc.enabled = true;
            if (k >= 1f) { Grounded = true; SetState(State.Normal); }
        }

        // ------------------------------------------------------------------ ladders and vines
        public void GrabLadder(Climbable c)
        {
            ladder = c;
            SetState(State.Ladder);
            planar = Vector3.zero; vy = 0;
            transform.rotation = Quaternion.LookRotation(-c.transform.forward);
            Vector3 p = c.SnapPoint(transform.position);
            Cc.enabled = false; transform.position = p; Cc.enabled = true;
        }

        void UpdateLadder(float dt)
        {
            float v = GameInput.MoveVec.y;
            if (GameInput.Pressed(GameInput.Action) || ladder == null) { ladder = null; SetState(State.Air); fallStartY = transform.position.y; return; }
            Vector3 p = transform.position + Vector3.up * v * 1.5f * dt;
            float bottom = ladder.Bottom, topY = ladder.Top;
            if (p.y >= topY - 0.05f && v > 0)
            {
                // climb off the top
                mantleFrom = transform.position;
                mantleTo = ladder.TopExit;
                ladder = null;
                SetState(State.Mantle);
                Vis.Play("climb_up", 0.1f);
                return;
            }
            if (p.y <= bottom && v < 0) { ladder = null; SetState(State.Normal); return; }
            Cc.enabled = false; transform.position = ladder.SnapPoint(p); Cc.enabled = true;
            Vis.Loco("ladder_climb", Mathf.Abs(v) > 0.1f ? Mathf.Abs(v) * 2.5f : 0f);
        }

        // ------------------------------------------------------------------ water
        public void EnterWater(float surfaceY)
        {
            if (state == State.Swim || state == State.Dead || state == State.Busy) return;
            if (transform.position.y < surfaceY - 1.0f)
            {
                waterY = surfaceY;
                SetState(State.Swim);
                vy = 0; planar *= 0.4f;
                AudioManager.SfxAt("water_splash", transform.position);
                Fx.Splash(new Vector3(transform.position.x, surfaceY, transform.position.z));
            }
        }
        float waterY;
        public void ExitWater() { if (state == State.Swim) SetState(State.Normal); }

        void UpdateSwim(float dt)
        {
            planar = Vector3.MoveTowards(planar, moveWorld * 2.8f, 8f * dt);
            if (moveWorld.sqrMagnitude > 0.01f) transform.rotation = Quaternion.RotateTowards(transform.rotation, Quaternion.LookRotation(moveWorld), 360f * dt);
            float targetY = waterY - 1.15f;
            vy = (targetY - transform.position.y) * 4f;
            Cc.Move((planar + Vector3.up * vy) * dt);
            Vis.Loco("swim", 0.6f + planar.magnitude * 0.3f);
            if (GroundProbe(0.15f) && transform.position.y > waterY - 1.0f) SetState(State.Normal);
        }

        // ------------------------------------------------------------------ busy (scripted) states
        /// <summary>Hold the hero in place for a scripted moment, playing one animation.</summary>
        public void StartBusy(float seconds, string anim = null, float fade = 0.12f)
        {
            SetState(State.Busy);
            busyUntil = Time.time + seconds;
            if (anim != null) Vis.Play(anim, fade);
            Game.Instance.Delay(seconds, () => { if (state == State.Busy && Time.time >= busyUntil - 0.02f) SetState(State.Normal); });
        }
        float busyUntil;

        public void EndBusy() { if (state == State.Busy) SetState(State.Normal); }

        public void FaceTowards(Vector3 p)
        {
            Vector3 d = p - transform.position; d.y = 0;
            if (d.sqrMagnitude > 0.001f) transform.rotation = Quaternion.LookRotation(d);
        }
    }
}
