using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    public partial class PlayerController
    {
        Climbable nearLadder;
        float slingCooldown;
        bool carryingEmber;
        bool emberLit;
        float emberBurn;
        public bool EmberLit => carryingEmber && emberLit;
        public Vector3 EmberTip => Vis.HandPoint + transform.forward * 0.35f + Vector3.up * 0.25f;
        readonly List<int> notes = new();
        float pipeNoteTime;

        string ComputeActionLabel()
        {
            if (state == State.Ladder) return "Let Go";
            if (state == State.Pipe) return null;
            if (state == State.Aim) return "Cancel";
            if (state != State.Normal) return null;
            if (Focused != null) return Focused.Verb(this);
            if (nearLadder && nearLadder.CanGrab(this)) return "Climb";
            if (Target.Locked)
            {
                Vector3 local = transform.InverseTransformDirection(moveWorld);
                if (Mathf.Abs(local.x) > 0.5f || local.z < -0.5f) return "Jump";
                if (Game.Save.Has(ItemId.Wayblade) && moveWorld.sqrMagnitude < 0.1f) return "Attack";
                return "Roll";
            }
            if (moveWorld.sqrMagnitude > 0.1f) return "Roll";
            if (carryingEmber) return "Drop";
            if (SwordDrawn) return "Put Away";
            return null;
        }

        bool DoAction()
        {
            if (Focused != null)
            {
                Focused.Interact(this);
                return true;
            }
            if (nearLadder && nearLadder.CanGrab(this)) { GrabLadder(nearLadder); return true; }
            if (Target.Locked)
            {
                Vector3 local = transform.InverseTransformDirection(moveWorld);
                if (local.z < -0.5f) { StartHop(true, 0); return true; }
                if (Mathf.Abs(local.x) > 0.5f) { StartHop(false, local.x > 0 ? 1 : -1); return true; }
                if (Game.Save.Has(ItemId.Wayblade) && moveWorld.sqrMagnitude < 0.1f) { StartAttack("jump_attack"); return true; }
            }
            if (moveWorld.sqrMagnitude > 0.1f) { StartRoll(); return true; }
            if (carryingEmber) { PutAwayEmber(); return true; }
            if (SwordDrawn) { Sheathe(); return true; }
            return false;
        }

        void OnTriggerEnter(Collider c)
        {
            var l = c.GetComponentInParent<Climbable>();
            if (l) nearLadder = l;
            var w = c.GetComponentInParent<WaterVolume>();
            if (w) w.OnPlayerEnter(this);
            var z = c.GetComponentInParent<LoadingZone>();
            if (z && state != State.Dead) z.Trigger(this);
            var tr = c.GetComponentInParent<StoryTrigger>();
            if (tr) tr.Fire(this);
            if (c.GetComponentInParent<FallReset>()) fallStartY = transform.position.y;
        }

        public float WadeUntil;   // time until which the hero counts as wading
        public float WaterSurface;

        void OnTriggerStay(Collider c)
        {
            var w = c.GetComponentInParent<WaterVolume>();
            if (w)
            {
                w.OnPlayerStay(this);
                if (!w.deadly && transform.position.y < w.surfaceY - 0.05f) { WadeUntil = Time.time + 0.2f; WaterSurface = w.surfaceY; }
            }
        }

        void OnTriggerExit(Collider c)
        {
            var l = c.GetComponentInParent<Climbable>();
            if (l && l == nearLadder) nearLadder = null;
            var w = c.GetComponentInParent<WaterVolume>();
            if (w) ExitWater();
        }

        // ------------------------------------------------------------------ items
        bool HandleItemInput()
        {
            for (int i = 0; i < 3; i++)
            {
                var a = i == 0 ? GameInput.ItemX : i == 1 ? GameInput.ItemY : GameInput.ItemR;
                if (!GameInput.Pressed(a)) continue;
                var item = Game.Save.Slot(i);
                if (item == ItemId.None) { AudioManager.Sfx("ui_back", 0.6f); return false; }
                UseItem(item, a);
                return true;
            }
            return false;
        }

        InputActionRef aimButton;
        struct InputActionRef { public UnityEngine.InputSystem.InputAction a; }

        void UseItem(ItemId item, UnityEngine.InputSystem.InputAction button)
        {
            switch (item)
            {
                case ItemId.SeedSling:
                    if (Game.Save.seeds <= 0) { AudioManager.Sfx("ui_back"); UIRoot.Instance.Hud.Toast("Out of seeds."); return; }
                    if (Target.Locked && Target.Current) { FireSeed((Target.Current.Point - SlingOrigin).normalized); return; }
                    aimButton = new InputActionRef { a = button };
                    SetState(State.Aim);
                    planar = Vector3.zero;
                    aimYaw = transform.eulerAngles.y; aimPitch = 0;
                    Vis.Play("aim", 0.12f);
                    AudioManager.SfxAt("sling_draw", transform.position);
                    Game.Instance.Cam.SetAim(true);
                    UIRoot.Instance.Hud.Reticle(true);
                    break;
                case ItemId.ReedPipe:
                    SetState(State.Pipe);
                    planar = Vector3.zero;
                    notes.Clear();
                    Vis.Play("play_pipe", 0.15f);
                    UIRoot.Instance.Pipe.Open();
                    Game.Instance.Cam.SetPipe(true);
                    break;
                case ItemId.EmberBranch:
                    if (carryingEmber) { PutAwayEmber(); return; }
                    if (Game.Save.emberBranches <= 0) { AudioManager.Sfx("ui_back"); UIRoot.Instance.Hud.Toast("You have no Ember Branches."); return; }
                    carryingEmber = true; emberLit = false;
                    Sheathe();
                    Vis.HoldEmber(true);
                    break;
            }
        }

        // ---- sling
        float aimYaw, aimPitch;
        Vector3 SlingOrigin => transform.position + Vector3.up * 1.25f + transform.right * 0.15f;
        public Vector3 AimDirection => Quaternion.Euler(-aimPitch, aimYaw, 0) * Vector3.forward;

        void UpdateAim(float dt)
        {
            Vector2 s = GameInput.MoveVec + (GameInput.LookIsMouse ? Vector2.zero : GameInput.LookVec * 0.6f);
            aimYaw += s.x * 110f * dt;
            aimPitch = Mathf.Clamp(aimPitch + s.y * 80f * dt, -50f, 60f);
            if (GameInput.LookIsMouse)
            {
                Vector2 m = GameInput.LookVec;
                aimYaw += m.x * 2f;
                aimPitch = Mathf.Clamp(aimPitch + m.y * 1.6f, -50f, 60f);
            }
            transform.rotation = Quaternion.Euler(0, aimYaw, 0);
            ApplyGravityOnly(dt);
            slingCooldown -= dt;
            if (aimButton.a != null && aimButton.a.WasPressedThisFrame() && stateTime > 0.1f || GameInput.Attack.WasPressedThisFrame())
            {
                if (slingCooldown <= 0 && Game.Save.seeds > 0) FireSeed(AimDirection);
            }
            if (GameInput.Action.WasPressedThisFrame() || GameInput.Cancel.WasPressedThisFrame() && !GameInput.Attack.WasPressedThisFrame())
                EndAim();
        }

        // ---- hooks for the automated playthrough
        public void DebugUseItem(ItemId item) => UseItem(item, GameInput.ItemX);
        public void DebugFire(Vector3 target)
        {
            FaceTowards(target);
            FireSeed((target - SlingOrigin).normalized);
        }

        void EndAim()
        {
            SetState(State.Normal);
            Game.Instance.Cam.SetAim(false);
            UIRoot.Instance.Hud.Reticle(false);
        }

        void FireSeed(Vector3 dir)
        {
            Game.Save.seeds--;
            slingCooldown = 0.3f;
            Projectile.Spawn(SlingOrigin + dir * 0.4f, dir * 34f, true, gameObject, 1, "Seed");
            AudioManager.SfxAt("seed_shot", transform.position);
            Vis.Play("aim", 0.02f);
        }

        // ---- pipe
        static readonly Dictionary<string, int[]> Songs = new()
        {
            // notes: 0 = A, 1 = down, 2 = right, 3 = left, 4 = up
            ["song_dawn"] = new[] { 0, 2, 1, 3, 2, 4 },
            ["song_warden_lullaby"] = new[] { 4, 3, 1, 2, 3, 0, 1 },
        };
        public static readonly string[] NoteSounds = { "pipe_note_a", "pipe_note_down", "pipe_note_right", "pipe_note_left", "pipe_note_up" };

        void UpdatePipe(float dt)
        {
            int note = -1;
            if (GameInput.Action.WasPressedThisFrame()) note = 0;
            Vector2 d = GameInput.Dpad.ReadValue<Vector2>();
            if (GameInput.Dpad.WasPressedThisFrame() || (d.sqrMagnitude > 0.5f && Time.time - pipeNoteTime > 0.25f && lastDpad.sqrMagnitude < 0.25f))
            {
                if (d.y < -0.5f) note = 1; else if (d.x > 0.5f) note = 2; else if (d.x < -0.5f) note = 3; else if (d.y > 0.5f) note = 4;
            }
            lastDpad = d;
            // right stick also plays notes (like the C buttons)
            Vector2 rs = GameInput.Look.ReadValue<Vector2>();
            if (rs.sqrMagnitude > 0.6f && lastRs.sqrMagnitude < 0.3f && GameInput.Look.activeControl != null && GameInput.Look.activeControl.device is UnityEngine.InputSystem.Gamepad)
            {
                if (rs.y < -0.6f) note = 1; else if (rs.x > 0.6f) note = 2; else if (rs.x < -0.6f) note = 3; else if (rs.y > 0.6f) note = 4;
            }
            lastRs = rs;
            if (note >= 0)
            {
                pipeNoteTime = Time.time;
                notes.Add(note);
                if (noteSource) AudioManager.Instance.FadeOut(noteSource, 0.08f);
                noteSource = AudioManager.Instance.Play(NoteSounds[note], 1f, 1f, 0f);
                noteButtonHeld = true;
                UIRoot.Instance.Pipe.Note(note);
                foreach (var kv in Songs)
                {
                    var s = kv.Value;
                    if (notes.Count < s.Length) continue;
                    bool match = true;
                    for (int i = 0; i < s.Length; i++) if (notes[notes.Count - s.Length + i] != s[i]) { match = false; break; }
                    if (match) { SongPlayed(kv.Key); return; }
                }
                if (notes.Count > 12) notes.RemoveAt(0);
            }
            // a note sounds while its button is held, and fades when let go
            bool anyHeld = GameInput.Action.IsPressed() || GameInput.Dpad.ReadValue<Vector2>().sqrMagnitude > 0.25f || GameInput.Look.ReadValue<Vector2>().sqrMagnitude > 0.3f;
            if (noteButtonHeld && !anyHeld) { noteButtonHeld = false; AudioManager.Instance.FadeOut(noteSource, 0.15f); }
            if (GameInput.Cancel.WasPressedThisFrame() || GameInput.Attack.WasPressedThisFrame()) EndPipe();
        }
        Vector2 lastDpad, lastRs;
        AudioSource noteSource;
        bool noteButtonHeld;

        void EndPipe()
        {
            SetState(State.Normal);
            UIRoot.Instance.Pipe.Close();
            Game.Instance.Cam.SetPipe(false);
        }

        void SongPlayed(string song)
        {
            notes.Clear();
            bool known = Game.Save.songs.Contains(song);
            UIRoot.Instance.Pipe.Success(song, known);
            Game.Instance.Delay(0.6f, () =>
            {
                EndPipe();
                if (!known) { UIRoot.Instance.Hud.Toast("Those notes feel like they mean something..."); return; }
                Songbook.Perform(song, this);
            });
        }

        // ---- ember branch
        void UpdateEmber(float dt)
        {
            if (!carryingEmber) return;
            if (!emberLit)
            {
                foreach (var t in Torch.All)
                    if (t.Lit && Vector3.Distance(t.FlamePoint, EmberTip) < 1.2f) { emberLit = true; emberBurn = 22f; Vis.EmberFire(true); AudioManager.SfxAt("torch_ignite", EmberTip); break; }
            }
            else
            {
                emberBurn -= dt;
                foreach (var t in Torch.All)
                    if (!t.Lit && Vector3.Distance(t.FlamePoint, EmberTip) < 1.1f) t.Light();
                foreach (var w in Burnable.All.ToArray())
                    if (w && Vector3.Distance(w.transform.position + Vector3.up, EmberTip) < w.radius) w.Burn();
                if (emberBurn <= 0)
                {
                    Game.Save.emberBranches = Mathf.Max(0, Game.Save.emberBranches - 1);
                    Fx.Puff(EmberTip, new Color(0.3f, 0.25f, 0.2f), 0.5f);
                    PutAwayEmber();
                }
            }
            if (state == State.Swim || state == State.Ladder || state == State.Dead) PutAwayEmber();
        }

        void PutAwayEmber()
        {
            carryingEmber = false; emberLit = false;
            Vis.HoldEmber(false);
            Vis.EmberFire(false);
        }
    }
}
