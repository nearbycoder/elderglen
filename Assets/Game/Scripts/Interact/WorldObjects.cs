using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    /// <summary>Things that respond to switches, torches and puzzle completion.</summary>
    public interface IActivatable { void Activate(bool on); }

    /// <summary>Simple world event bus keyed by string (switch groups, story beats).</summary>
    public static class WorldEvents
    {
        static readonly Dictionary<string, List<Action>> map = new();
        public static void On(string id, Action a) { if (!map.TryGetValue(id, out var l)) map[id] = l = new List<Action>(); l.Add(a); }
        public static void Raise(string id) { if (map.TryGetValue(id, out var l)) foreach (var a in l.ToArray()) a(); }
        public static void Clear() => map.Clear();
    }

    // ====================================================================== Chest
    public class Chest : Interactable
    {
        public string id;
        public Reward reward;
        public bool big;
        public bool hidden;  // appears on an event
        Transform lid;
        bool opened;

        public static Chest Create(Transform parent, string id, Vector3 pos, float yaw, Reward r, bool big)
        {
            var go = Prim.Place(big ? "ChestBig" : "ChestSmall", parent, pos, yaw, 1f, true, Surface.Wood, t => BuildPh(t, big));
            var c = go.AddComponent<Chest>();
            c.id = id; c.reward = r; c.big = big;
            c.range = big ? 2.0f : 1.6f;
            c.focusOffset = new Vector3(0, 0.6f, 0);
            foreach (var tr in go.GetComponentsInChildren<Transform>(true)) if (tr.name.StartsWith("lid")) { c.lid = tr; break; }
            if (Game.Save.Flag("chest:" + id)) { c.opened = true; if (c.lid) c.lid.localRotation = Quaternion.Euler(-105, 0, 0) * c.lid.localRotation; }
            var tg = go.AddComponent<Targetable>(); tg.kind = TargetKind.Thing; tg.offset = new Vector3(0, 0.6f, 0); tg.range = 8f;
            tg.canTarget = !c.opened;
            return c;
        }

        static GameObject BuildPh(Transform t, bool big)
        {
            float w = big ? 1.4f : 0.9f, h = big ? 0.8f : 0.55f, d = big ? 0.9f : 0.6f;
            var body = Prim.Box(t, new Vector3(0, h * 0.35f, 0), new Vector3(w, h * 0.7f, d), Art.Mat(big ? "ChestBlue" : "Wood"), true);
            var lidPivot = new GameObject("lid").transform;
            lidPivot.SetParent(t, false);
            lidPivot.localPosition = new Vector3(0, h * 0.7f, -d / 2);
            var mb = new MeshBuilder();
            mb.matrix = Matrix4x4.TRS(new Vector3(0, 0, d / 2), Quaternion.Euler(0, 0, 90), Vector3.one);
            mb.Cylinder(new Vector3(0, -w / 2, 0), d / 2, w, 16, -1, true);
            Prim.Mesh(lidPivot, mb, Art.Mat(big ? "ChestBlue" : "Wood"));
            Prim.Box(t, new Vector3(0, h * 0.62f, d / 2 + 0.02f), new Vector3(0.14f, 0.18f, 0.04f), Art.Mat("Brass"), false);
            return body;
        }

        public override string Verb(PlayerController p)
        {
            if (opened || hidden) return null;
            // must stand in front of it
            Vector3 d = p.transform.position - transform.position; d.y = 0;
            return Vector3.Angle(transform.forward, d) < 60f ? "Open" : null;
        }

        public override void Interact(PlayerController p) { if (!opened) Game.Instance.StartCoroutine(Open(p)); }

        IEnumerator Open(PlayerController p)
        {
            opened = true;
            GetComponent<Targetable>().canTarget = false;
            Game.Save.SetFlag("chest:" + id);
            var g = Game.Instance;
            g.SetMode(GameMode.Cutscene);
            p.Teleport(transform.position + transform.forward * (big ? 1.25f : 0.95f), Quaternion.LookRotation(-transform.forward));
            p.StartBusy(99f, "open_chest", 0.1f);
            Vector3 side = transform.position + transform.right * 3.2f + transform.forward * 2.4f + Vector3.up * 1.9f;
            g.Cam.Shot(side, transform.position + Vector3.up * 0.7f);
            if (big) AudioManager.Instance.Jingle("jingle_chest_open");
            yield return new WaitForSeconds(big ? 0.8f : 0.35f);
            AudioManager.SfxAt(big ? "chest_big_open" : "chest_small_open", transform.position);
            float t = 0;
            Quaternion r0 = lid ? lid.localRotation : Quaternion.identity;
            var light = new GameObject("ChestLight").AddComponent<Light>();
            light.transform.position = transform.position + Vector3.up * 0.9f;
            light.type = LightType.Point; light.color = new Color(1f, 0.85f, 0.55f); light.range = 5f; light.shadows = LightShadows.None;
            float dur = big ? 1.4f : 0.5f;
            while (t < dur)
            {
                t += Time.deltaTime;
                float k = Mathf.SmoothStep(0, 1, t / dur);
                if (lid) lid.localRotation = Quaternion.Euler(-105 * k, 0, 0) * r0;
                light.intensity = k * 4f;
                yield return null;
            }
            Fx.Sparkle(transform.position + Vector3.up * 0.8f, new Color(1f, 0.9f, 0.6f), big ? 40 : 14);
            yield return ItemGet.Present(p, reward);
            UnityEngine.Object.Destroy(light.gameObject);
        }
    }

    // ====================================================================== Pickups
    public class Pickup : MonoBehaviour
    {
        public Reward reward;
        public float life = -1;
        Vector3 vel;
        bool grounded;
        float t;
        float bobBase;
        public string flag;    // set when collected (heart pieces, fixed keys)

        public static Pickup Drop(Vector3 pos, Reward r, bool pop = true, float life = 12f)
        {
            GameObject go = Art.Spawn(r.Model);
            if (go) Skin(go, r); else go = FallbackModel(r);
            foreach (var c in go.GetComponentsInChildren<Collider>()) Destroy(c);
            // pickups belong to the area they were dropped in
            if (Game.Instance && Game.Instance.RegionRoot) go.transform.SetParent(Game.Instance.RegionRoot, true);
            go.transform.position = pos + Vector3.up * 0.3f;
            var p = go.AddComponent<Pickup>();
            p.reward = r;
            p.life = life;
            if (pop) p.vel = new Vector3(UnityEngine.Random.Range(-1.5f, 1.5f), 5f, UnityEngine.Random.Range(-1.5f, 1.5f));
            else p.grounded = true;
            p.bobBase = go.transform.position.y;
            if (r.kind == RewardKind.Glimmers) Fx.Glow(go.transform, GemColor(r.amount), 0.5f);
            return p;
        }

        /// <summary>Glimmers share one mesh: pick the material for the value, and size them up a little.</summary>
        public static void Skin(GameObject go, Reward r)
        {
            if (r.kind != RewardKind.Glimmers) return;
            string m = r.amount >= 50 ? "M_GlimmerViolet" : r.amount >= 20 ? "M_GlimmerRed" : r.amount >= 5 ? "M_GlimmerBlue" : "M_GlimmerGreen";
            var mat = Art.Mat(m);
            if (mat) foreach (var rr in go.GetComponentsInChildren<Renderer>()) rr.sharedMaterial = mat;
            go.transform.localScale = Vector3.one * 1.5f;
        }

        public static Color GemColor(int amount) => amount >= 50 ? new Color(0.75f, 0.4f, 1f) : amount >= 20 ? new Color(1f, 0.3f, 0.3f) : amount >= 5 ? new Color(0.35f, 0.6f, 1f) : new Color(0.35f, 1f, 0.45f);

        public static GameObject FallbackModel(Reward r)
        {
            var go = new GameObject("Pickup_" + r.kind);
            switch (r.kind)
            {
                case RewardKind.Glimmers:
                {
                    var mb = new MeshBuilder();
                    mb.Cone(Vector3.zero, 0.12f, 0.22f, 6);
                    mb.matrix = Matrix4x4.Rotate(Quaternion.Euler(180, 0, 0));
                    mb.Cone(Vector3.zero, 0.12f, 0.16f, 6);
                    var m = Prim.Mesh(go.transform, mb, Art.Mat(r.amount >= 50 ? "GemViolet" : r.amount >= 20 ? "GemRed" : r.amount >= 5 ? "GemBlue" : "GemGreen"));
                    m.transform.localPosition = Vector3.up * 0.2f;
                    break;
                }
                case RewardKind.HeartContainer:
                case RewardKind.HeartPiece:
                {
                    var m = Prim.Sphere(go.transform, Vector3.up * 0.3f, 0.22f, Art.Mat("GemRed"));
                    break;
                }
                case RewardKind.SmallKey:
                case RewardKind.BossKey:
                    Prim.Box(go.transform, Vector3.up * 0.3f, new Vector3(0.06f, 0.35f, 0.03f), Art.Mat("Brass"), false);
                    Prim.Sphere(go.transform, Vector3.up * 0.5f, 0.07f, Art.Mat("Brass"));
                    break;
                default:
                    Prim.Sphere(go.transform, Vector3.up * 0.25f, 0.15f, Art.Mat(r.kind == RewardKind.Seeds ? "Leather" : "Brass"));
                    break;
            }
            return go;
        }

        /// <summary>Health heart, for drops.</summary>
        public static Pickup Heart(Vector3 pos)
        {
            var go = Art.Spawn("Heart");
            if (!go) { go = new GameObject("Heart"); Prim.Sphere(go.transform, Vector3.up * 0.25f, 0.14f, Art.Mat("GemRed")); }
            if (Game.Instance && Game.Instance.RegionRoot) go.transform.SetParent(Game.Instance.RegionRoot, true);
            go.transform.position = pos + Vector3.up * 0.3f;
            var p = go.AddComponent<Pickup>();
            p.reward = new Reward { kind = RewardKind.HeartPiece, amount = -4 }; // amount -4 marks "heal one heart"
            p.vel = new Vector3(0, 4f, 0);
            p.life = 12f;
            return p;
        }

        void Update()
        {
            float dt = Time.deltaTime;
            t += dt;
            if (!grounded)
            {
                vel.y -= 18f * dt;
                Vector3 next = transform.position + vel * dt;
                if (vel.y < 0 && Physics.Raycast(transform.position + Vector3.up * 0.2f, Vector3.down, out var h, 0.25f + -vel.y * dt, Layers.GroundMask, QueryTriggerInteraction.Ignore))
                {
                    next.y = h.point.y + 0.05f;
                    if (vel.y < -2f) vel = new Vector3(vel.x * 0.5f, -vel.y * 0.35f, vel.z * 0.5f);
                    else { grounded = true; bobBase = next.y; }
                }
                transform.position = next;
            }
            else
            {
                transform.position = new Vector3(transform.position.x, bobBase + 0.12f + Mathf.Sin(t * 3f) * 0.06f, transform.position.z);
            }
            transform.Rotate(0, 120f * dt, 0, Space.World);
            if (life > 0)
            {
                life -= dt;
                if (life < 3f) foreach (var r in GetComponentsInChildren<Renderer>()) r.enabled = Mathf.Repeat(t * 10f, 1f) > 0.4f;
                if (life <= 0) { Destroy(gameObject); return; }
            }
            var p = Game.Instance ? Game.Instance.Player : null;
            if (p && t > 0.35f && Vector3.Distance(p.transform.position + Vector3.up * 0.6f, transform.position) < 1.0f) Collect(p);
        }

        void Collect(PlayerController p)
        {
            if (reward.kind == RewardKind.HeartPiece && reward.amount == -4)
            {
                p.Heal(4);
                AudioManager.Sfx("heart_pickup");
                Destroy(gameObject);
                return;
            }
            if (reward.kind == RewardKind.Glimmers || reward.kind == RewardKind.Seeds || (reward.kind == RewardKind.EmberBranches && Game.Save.Has(ItemId.EmberBranch)))
            {
                reward.Grant();
                AudioManager.Sfx(reward.kind == RewardKind.Glimmers ? (reward.amount >= 20 ? "glimmer_pickup_big" : "glimmer_pickup") : "key_pickup");
                if (reward.kind == RewardKind.Glimmers) Fx.Sparkle(transform.position, GemColor(reward.amount), 8, 0.2f);
                Destroy(gameObject);
                return;
            }
            // keys and treasures: hold it up
            if (!string.IsNullOrEmpty(flag)) Game.Save.SetFlag(flag);
            enabled = false;
            Destroy(gameObject);
            if (reward.kind == RewardKind.SmallKey) { reward.Grant(); AudioManager.Sfx("key_pickup"); UIRoot.Instance.Hud.Toast("You got a small key!"); return; }
            Game.Instance.StartCoroutine(ItemGet.Present(p, reward));
        }
    }

    // ====================================================================== Sign
    public class Sign : Interactable
    {
        public string text;
        public override string Verb(PlayerController p) => "Read";
        public override void Interact(PlayerController p) => UIRoot.Instance.Dialogue.Say("", text, null);
    }

    // ====================================================================== Doors
    public class Door : Interactable, IActivatable
    {
        public enum Kind { Plain, Locked, Boss, Barred, Sealed }
        public Kind kind = Kind.Plain;
        public string id;
        public string dungeon;
        Transform panel;
        Vector3 closedPos;
        bool open;
        Collider blocker;

        public static Door Create(Transform parent, string id, Vector3 pos, float yaw, Kind kind, string dungeon = "rootdeep")
        {
            string model = kind switch { Kind.Locked => "DoorLocked", Kind.Boss => "DoorBoss", Kind.Barred => "DoorBarred", _ => "DoorWood" };
            var root = new GameObject("Door_" + id);
            root.transform.SetParent(parent, false);
            root.transform.SetPositionAndRotation(pos, Quaternion.Euler(0, yaw, 0));
            var frame = Art.Spawn("DoorFrame", root.transform);
            if (frame) { Prim.AddColliders(frame, Surface.Stone); }
            var p = Art.Spawn(model, root.transform);
            if (!p)
            {
                p = new GameObject("panel");
                p.transform.SetParent(root.transform, false);
                var mat = Art.Mat(kind == Kind.Barred ? "Iron" : kind == Kind.Boss ? "DoorBoss" : "Wood");
                if (kind == Kind.Barred)
                    for (int i = -2; i <= 2; i++) Prim.Cylinder(p.transform, new Vector3(i * 0.45f, 0, 0), 0.05f, 3.2f, mat);
                else Prim.Box(p.transform, new Vector3(0, 1.6f, 0), new Vector3(2.4f, 3.2f, 0.2f), mat, false);
                if (kind == Kind.Locked)
                {
                    Prim.Box(p.transform, new Vector3(0, 1.4f, 0.16f), new Vector3(0.4f, 0.5f, 0.14f), Art.Mat("Brass"), false);
                    Prim.Box(p.transform, new Vector3(0, 1.6f, 0.13f), new Vector3(2.3f, 0.12f, 0.06f), Art.Mat("Iron"), false);
                }
            }
            foreach (var c in p.GetComponentsInChildren<Collider>()) UnityEngine.Object.Destroy(c);
            var d = root.AddComponent<Door>();
            d.id = id; d.kind = kind; d.dungeon = dungeon;
            d.panel = p.transform;
            d.closedPos = p.transform.localPosition;
            var col = root.AddComponent<BoxCollider>();
            col.center = new Vector3(0, 1.6f, 0); col.size = new Vector3(2.5f, 3.2f, 0.4f);
            d.blocker = col;
            root.AddComponent<SurfaceTag>().surface = Surface.Wood;
            d.range = 2.2f;
            d.facingCone = 60f;
            if (Game.Save.Flag("door:" + id)) d.SetOpen(true, true);
            return d;
        }

        public override string Verb(PlayerController p)
        {
            if (open) return null;
            switch (kind)
            {
                case Kind.Plain: return "Open";
                case Kind.Locked: return Game.Save.Keys(dungeon) > 0 ? "Unlock" : "Check";
                case Kind.Boss: return Game.Save.Has(ItemId.BossKey) ? "Unlock" : "Check";
                default: return null;
            }
        }

        public override void Interact(PlayerController p)
        {
            switch (kind)
            {
                case Kind.Plain: SetOpen(true, false); break;
                case Kind.Locked:
                    if (Game.Save.Keys(dungeon) > 0) { Game.Save.AddKeys(dungeon, -1); Game.Save.SetFlag("door:" + id); AudioManager.SfxAt("door_unlock", transform.position); Game.Instance.Delay(0.5f, () => SetOpen(true, false)); }
                    else UIRoot.Instance.Dialogue.Say("", "It's locked tight. A {small key} would open it.", null);
                    break;
                case Kind.Boss:
                    if (Game.Save.Has(ItemId.BossKey)) { Game.Save.SetFlag("door:" + id); AudioManager.SfxAt("door_unlock", transform.position); AudioManager.Instance.Jingle("jingle_door_unlock"); Game.Instance.Delay(1.2f, () => SetOpen(true, false)); }
                    else UIRoot.Instance.Dialogue.Say("", "A great door, bound in living thorns. The lock is shaped like a twisted root. You'll need its {key}.", null);
                    break;
            }
        }

        public void Activate(bool on) => SetOpen(on, false);

        public void SetOpen(bool o, bool instant)
        {
            if (o == open) return;
            open = o;
            if (o && (kind == Kind.Locked || kind == Kind.Boss))
            {
                var lk = Kit.Find(transform, "lock");
                if (lk) lk.gameObject.SetActive(false);
            }
            if (kind == Kind.Plain && o) Game.Save.SetFlag("door:" + id);
            if (kind == Kind.Barred && o && !string.IsNullOrEmpty(id)) Game.Save.SetFlag("door:" + id);
            blocker.enabled = !o;
            if (instant) { panel.localPosition = closedPos + (o ? Vector3.up * 3.3f : Vector3.zero); return; }
            AudioManager.SfxAt(kind == Kind.Barred ? "bars_open" : "door_slide", transform.position);
            Game.Instance.StartCoroutine(Slide(o));
        }

        IEnumerator Slide(bool o)
        {
            Vector3 from = panel.localPosition, to = closedPos + (o ? Vector3.up * 3.3f : Vector3.zero);
            float t = 0;
            while (t < 0.8f) { t += Time.deltaTime; if (!panel) yield break; panel.localPosition = Vector3.Lerp(from, to, Mathf.SmoothStep(0, 1, t / 0.8f)); yield return null; }
            if (o) Game.Instance.Cam.Shake(0.08f);
        }
    }

    // ====================================================================== Push block
    public class PushBlock : MonoBehaviour
    {
        public float GridSize = 2f;
        public float PushDuration = 0.7f;
        bool moving;
        public Action<PushBlock> Moved;

        public static PushBlock Create(Transform parent, Vector3 pos)
        {
            var go = Prim.Place("PushBlock", parent, pos, 0, 1f, true, Surface.Stone, t => Prim.Box(t, new Vector3(0, 1f, 0), new Vector3(2f, 2f, 2f), Art.Mat("BlockRune"), true));
            return go.AddComponent<PushBlock>();
        }

        public bool TryPush(Vector3 dir, PlayerController p)
        {
            if (moving) return false;
            // snap to the main axis
            dir = Mathf.Abs(dir.x) > Mathf.Abs(dir.z) ? new Vector3(Mathf.Sign(dir.x), 0, 0) : new Vector3(0, 0, Mathf.Sign(dir.z));
            Vector3 c = transform.position + Vector3.up * 1f;
            var self = GetComponentsInChildren<Collider>();
            foreach (var s in self) s.enabled = false;
            bool blocked = Physics.BoxCast(c, new Vector3(0.9f, 0.85f, 0.9f), dir, Quaternion.identity, GridSize, Layers.WorldMask | (1 << Layers.Enemy), QueryTriggerInteraction.Ignore);
            // needs floor under the new spot
            bool floor = Physics.Raycast(c + dir * GridSize, Vector3.down, 1.3f, Layers.WorldMask, QueryTriggerInteraction.Ignore);
            foreach (var s in self) s.enabled = true;
            if (blocked || !floor) return false;
            Game.Instance.StartCoroutine(Move(dir));
            return true;
        }

        IEnumerator Move(Vector3 dir)
        {
            moving = true;
            Vector3 a = transform.position, b = a + dir * GridSize;
            AudioManager.SfxAt("block_push_loop", a);
            float t = 0;
            while (t < PushDuration) { t += Time.deltaTime; transform.position = Vector3.Lerp(a, b, Mathf.SmoothStep(0, 1, t / PushDuration)); yield return null; }
            transform.position = b;
            Fx.Dust(b, 0.5f);
            moving = false;
            Moved?.Invoke(this);
        }
    }

    // ====================================================================== Switches
    public class FloorSwitch : MonoBehaviour
    {
        public string eventId;
        public bool latch = true;
        public bool Pressed { get; private set; }
        Transform plate;
        float plateY;

        public static FloorSwitch Create(Transform parent, Vector3 pos, string eventId, bool latch = true)
        {
            var go = Prim.Place("FloorSwitch", parent, pos, 0, 1f, false, Surface.Stone, t =>
            {
                var g = new GameObject("plate"); g.transform.SetParent(t, false);
                Prim.Cylinder(g.transform, Vector3.zero, 0.8f, 0.12f, Art.Mat("SwitchBlue"));
                return g;
            });
            var s = go.AddComponent<FloorSwitch>();
            s.eventId = eventId; s.latch = latch;
            s.plate = go.transform.Find("plate") ?? go.transform;
            s.plateY = s.plate.localPosition.y;
            return s;
        }

        void Update()
        {
            bool weight = Physics.CheckBox(transform.position + Vector3.up * 0.4f, new Vector3(0.7f, 0.35f, 0.7f), Quaternion.identity,
                (1 << Layers.Player) | Layers.WorldMask, QueryTriggerInteraction.Ignore) && HasWeight();
            if (weight && !Pressed)
            {
                Pressed = true;
                AudioManager.SfxAt("switch_press", transform.position);
                WorldEvents.Raise(eventId);
            }
            else if (!weight && Pressed && !latch)
            {
                Pressed = false;
                WorldEvents.Raise(eventId + ":off");
            }
            plate.localPosition = new Vector3(plate.localPosition.x, Mathf.MoveTowards(plate.localPosition.y, plateY - (Pressed ? 0.08f : 0f), Time.deltaTime), plate.localPosition.z);
        }

        bool HasWeight()
        {
            var cols = Physics.OverlapBox(transform.position + Vector3.up * 0.4f, new Vector3(0.7f, 0.35f, 0.7f), Quaternion.identity, (1 << Layers.Player) | Layers.WorldMask, QueryTriggerInteraction.Ignore);
            foreach (var c in cols)
            {
                if (c.GetComponentInParent<PlayerController>() || c.GetComponentInParent<PushBlock>()) return true;
            }
            return false;
        }
    }

    public class EyeSwitch : MonoBehaviour, IDamageable
    {
        public string eventId;
        public bool hit;
        Renderer eye;
        public bool Alive => !hit;

        static System.Collections.IEnumerator CloseLids(Transform lids)
        {
            float t = 0; Vector3 s0 = lids.localScale;
            while (t < 0.25f && lids) { t += Time.deltaTime; lids.localScale = new Vector3(s0.x, s0.y, Mathf.Lerp(s0.z, 1f, t / 0.25f)); yield return null; }
        }

        public static EyeSwitch Create(Transform parent, Vector3 pos, float yaw, string eventId)
        {
            var go = Prim.Place("EyeSwitch", parent, pos, yaw, 1f, true, Surface.Stone, t =>
            {
                Prim.Box(t, new Vector3(0, 0, -0.1f), new Vector3(1.0f, 1.0f, 0.2f), Art.Mat("StoneDark"), true);
                var e = Prim.Sphere(t, new Vector3(0, 0, 0.05f), 0.28f, Art.Mat("EyeGlow"), true);
                e.name = "eye";
                return e;
            });
            var s = go.AddComponent<EyeSwitch>();
            s.eventId = eventId;
            var tg = go.AddComponent<Targetable>(); tg.kind = TargetKind.Thing; tg.offset = Vector3.zero; tg.range = 20f;
            tg.fenHint = "That carved eye is staring right at us... Maybe it doesn't like being stared back at. Something to hit it from far away?";
            foreach (var r in go.GetComponentsInChildren<Renderer>()) if (r.name.Contains("eye") || r.name.Contains("iris")) s.eye = r;
            return s;
        }

        public bool TakeHit(HitInfo h)
        {
            if (hit || !h.byPlayer || (h.kind != HitKind.Seed && h.kind != HitKind.Reflected)) return false;
            hit = true;
            AudioManager.SfxAt("eye_switch_hit", transform.position);
            if (eye) eye.sharedMaterial = Art.Mat("StoneDark");
            var lids = Kit.Find(transform, "lids");
            if (lids) Game.Instance.StartCoroutine(CloseLids(lids));
            GetComponent<Targetable>().canTarget = false;
            Fx.Sparkle(transform.position, new Color(1f, 0.6f, 0.2f), 16, 0.3f);
            WorldEvents.Raise(eventId);
            return true;
        }
    }

    // ====================================================================== Fire
    public class Torch : MonoBehaviour, IDamageable
    {
        public static readonly List<Torch> All = new();
        public bool Lit { get; private set; }
        public string group;
        public float burnTime = -1;   // > 0: goes out after this long
        GameObject fire;
        float burnLeft;
        Transform sock, embers;
        public Vector3 FlamePoint => sock ? sock.position : transform.position + Vector3.up * 1.35f;
        public bool Alive => true;

        public static Torch Create(Transform parent, Vector3 pos, bool lit, string group = null, float burnTime = -1)
        {
            var go = Prim.Place("Brazier", parent, pos, 0, 1f, true, Surface.Stone, t =>
            {
                Prim.Cylinder(t, Vector3.zero, 0.18f, 1.1f, Art.Mat("StoneDark"), true);
                return Prim.Mesh(t, new MeshBuilder().Cylinder(new Vector3(0, 1.1f, 0), 0.22f, 0.22f, 12, 0.36f), Art.Mat("Iron"));
            });
            var tc = go.AddComponent<Torch>();
            tc.group = group; tc.burnTime = burnTime;
            tc.sock = Kit.Find(go.transform, "socket_light");
            tc.embers = Kit.Find(go.transform, "embers");
            if (tc.embers) tc.embers.gameObject.SetActive(lit);
            if (lit) tc.Light(true);
            return tc;
        }

        void OnEnable() => All.Add(this);
        void OnDisable() => All.Remove(this);

        public void Light(bool silent = false)
        {
            if (Lit) { burnLeft = burnTime; return; }
            Lit = true;
            burnLeft = burnTime;
            fire = sock ? Fx.Fire(sock, Vector3.zero, 0.9f) : Fx.Fire(transform, new Vector3(0, 1.3f, 0), 0.9f);
            if (embers) embers.gameObject.SetActive(true);
            if (!silent) { AudioManager.SfxAt("torch_ignite", FlamePoint); CheckGroup(); }
        }

        public void Extinguish()
        {
            if (!Lit) return;
            Lit = false;
            if (fire) Destroy(fire);
            if (embers) embers.gameObject.SetActive(false);
            Fx.Puff(FlamePoint, new Color(0.3f, 0.3f, 0.3f, 0.6f), 0.4f);
        }

        void Update()
        {
            if (Lit && burnTime > 0)
            {
                burnLeft -= Time.deltaTime;
                if (burnLeft <= 0 && !groupDone) Extinguish();
            }
        }
        bool groupDone;

        void CheckGroup()
        {
            if (string.IsNullOrEmpty(group)) return;
            foreach (var t in All) if (t.group == group && !t.Lit) return;
            foreach (var t in All) if (t.group == group) t.groupDone = true;
            WorldEvents.Raise(group);
        }

        public bool TakeHit(HitInfo h)
        {
            if (h.kind == HitKind.Fire && !Lit) { Light(); return true; }
            return false;
        }
    }

    /// <summary>Webs and bramble walls that burn away.</summary>
    public class Burnable : MonoBehaviour, IDamageable
    {
        public static readonly List<Burnable> All = new();
        public float radius = 2f;
        public string id;
        public bool Alive => true;
        void OnEnable() => All.Add(this);
        void OnDisable() => All.Remove(this);

        public bool TakeHit(HitInfo h)
        {
            if (h.kind == HitKind.Fire) { Burn(); return true; }
            if (h.byPlayer) { AudioManager.SfxAt("sword_hit_wood", h.point, 0.5f); if (Game.Instance.Player.Fen) Game.Instance.Player.Fen.PendingHint = "These thorns are too tough to cut. But they look awfully dry... I bet they'd burn!"; }
            return false;
        }

        public void Burn()
        {
            if (!string.IsNullOrEmpty(id)) Game.Save.SetFlag("burnt:" + id);
            Game.Instance.StartCoroutine(BurnAway());
        }

        IEnumerator BurnAway()
        {
            enabled = false;
            All.Remove(this);
            AudioManager.SfxAt("torch_ignite", transform.position + Vector3.up);
            var f = Fx.Fire(transform, Vector3.up * 1.2f, 2.2f);
            yield return new WaitForSeconds(0.9f);
            var rs = GetComponentsInChildren<Renderer>();
            float t = 0;
            while (t < 1f)
            {
                t += Time.deltaTime;
                foreach (var r in rs) if (r && !(r is ParticleSystemRenderer)) { var mpb = new MaterialPropertyBlock(); r.GetPropertyBlock(mpb); mpb.SetFloat("_Dissolve", t); r.SetPropertyBlock(mpb); }
                yield return null;
            }
            Fx.Puff(transform.position + Vector3.up, new Color(0.2f, 0.2f, 0.2f, 0.7f), 1.5f);
            Destroy(gameObject);
        }
    }

    // ====================================================================== Breakables
    public class Breakable : MonoBehaviour, IDamageable, IBonkable
    {
        public enum Kind { Pot, Bush, Grass, Crate }
        public Kind kind;
        public float dropChance = 0.4f;
        public bool Alive => !broken;
        bool broken;

        public static Breakable Create(Transform parent, Vector3 pos, Kind kind, float yaw = 0)
        {
            string id = kind switch { Kind.Pot => "Pot", Kind.Bush => "BushCuttable", Kind.Crate => "Crate", _ => "GrassClump" };
            var go = Prim.Place(id, parent, pos, yaw, 1f, kind != Kind.Grass, kind == Kind.Pot ? Surface.Stone : Surface.Wood, t =>
            {
                switch (kind)
                {
                    case Kind.Pot: return Prim.Mesh(t, new MeshBuilder().Sphere(new Vector3(0, 0.35f, 0), new Vector3(0.32f, 0.36f, 0.32f)).Cylinder(new Vector3(0, 0.62f, 0), 0.16f, 0.12f, 12), Art.Mat("Clay"), "pot", true);
                    case Kind.Crate: return Prim.Box(t, new Vector3(0, 0.45f, 0), Vector3.one * 0.9f, Art.Mat("Wood"), true);
                    default: return Prim.Mesh(t, new MeshBuilder().Sphere(new Vector3(0, 0.35f, 0), new Vector3(0.55f, 0.45f, 0.55f)), Art.Mat("BushLeaves"), "bush", kind == Kind.Bush);
                }
            });
            if (kind == Kind.Bush && !go.GetComponentInChildren<Collider>())
            {
                var c = go.AddComponent<CapsuleCollider>(); c.radius = 0.45f; c.height = 1f; c.center = new Vector3(0, 0.5f, 0);
            }
            var b = go.AddComponent<Breakable>();
            b.kind = kind;
            if (kind == Kind.Grass)
            {
                var c = go.AddComponent<SphereCollider>(); c.isTrigger = true; c.radius = 0.4f; c.center = new Vector3(0, 0.3f, 0);
                go.layer = Layers.Hitbox;
            }
            return b;
        }

        public bool TakeHit(HitInfo h)
        {
            if (broken || !h.byPlayer) return false;
            Break();
            return true;
        }

        public void Bonk(PlayerController p) { if (kind == Kind.Crate || kind == Kind.Pot) Break(); }

        void Break()
        {
            broken = true;
            Vector3 p = transform.position;
            switch (kind)
            {
                case Kind.Pot: AudioManager.SfxAt("pot_break", p); Fx.Puff(p + Vector3.up * 0.3f, new Color(0.6f, 0.45f, 0.3f, 0.8f), 0.6f); break;
                case Kind.Crate: AudioManager.SfxAt("pot_break", p, 1f, 0.7f); Fx.Puff(p + Vector3.up * 0.4f, new Color(0.5f, 0.4f, 0.3f, 0.8f), 0.7f); break;
                default: AudioManager.SfxAt(kind == Kind.Bush ? "bush_cut" : "grass_cut", p); Fx.Puff(p + Vector3.up * 0.3f, new Color(0.35f, 0.6f, 0.2f, 0.9f), kind == Kind.Bush ? 0.8f : 0.4f); break;
            }
            Drops.Roll(p, dropChance);
            Destroy(gameObject);
        }
    }

    public static class Drops
    {
        /// <summary>Random drop: hearts when hurt, otherwise glimmers, sometimes seeds if you own the sling.</summary>
        public static void Roll(Vector3 p, float chance)
        {
            if (UnityEngine.Random.value > chance) return;
            var s = Game.Save;
            float r = UnityEngine.Random.value;
            if (s.health < s.maxHealth && r < 0.35f) { Pickup.Heart(p); return; }
            if (s.Has(ItemId.SeedSling) && s.seeds < 20 && r < 0.55f) { Pickup.Drop(p, new Reward { kind = RewardKind.Seeds, amount = 5 }); return; }
            Pickup.Drop(p, Reward.Glim(UnityEngine.Random.value < 0.15f ? 5 : 1));
        }
    }

    // ====================================================================== Volumes
    public class Climbable : MonoBehaviour
    {
        public float Bottom, Top;
        public Vector3 TopExit;
        public float width = 1.2f;

        public static Climbable Create(Transform parent, Vector3 basePos, float yaw, float height, Vector3 topExit, string model = "LadderWood")
        {
            var root = new GameObject("Climb");
            root.transform.SetParent(parent, false);
            root.transform.SetPositionAndRotation(basePos, Quaternion.Euler(0, yaw, 0));
            var m = model != null ? Art.Spawn(model, root.transform) : null;
            if (!m && model != null)
            {
                var mat = Art.Mat(model.Contains("Vine") ? "Vines" : "Wood");
                Prim.Cylinder(root.transform, new Vector3(-0.35f, 0, 0), 0.04f, height, mat);
                Prim.Cylinder(root.transform, new Vector3(0.35f, 0, 0), 0.04f, height, mat);
                for (float y = 0.3f; y < height; y += 0.35f)
                {
                    var rung = Prim.Mesh(root.transform, new MeshBuilder { matrix = Matrix4x4.TRS(new Vector3(-0.35f, y, 0), Quaternion.Euler(0, 0, -90), Vector3.one) }.Cylinder(Vector3.zero, 0.03f, 0.7f, 6), mat);
                }
            }
            else if (m) m.transform.localScale = new Vector3(1, height / 5f, 1);
            var c = root.AddComponent<BoxCollider>();
            c.isTrigger = true;
            c.center = new Vector3(0, height / 2, 0.5f);
            c.size = new Vector3(1.2f, height, 1.2f);
            root.layer = Layers.Interact;
            var cl = root.AddComponent<Climbable>();
            cl.Bottom = basePos.y;
            cl.Top = basePos.y + height - 1.0f;
            cl.TopExit = topExit;
            return cl;
        }

        public bool CanGrab(PlayerController p)
        {
            Vector3 d = transform.position - p.transform.position; d.y = 0;
            return Vector3.Angle(p.transform.forward, d) < 70f && Vector3.Angle(transform.forward, -d) < 80f;
        }

        public Vector3 SnapPoint(Vector3 p)
        {
            Vector3 local = transform.InverseTransformPoint(p);
            local.x = 0; local.z = 0.42f;
            local.y = Mathf.Clamp(local.y, 0, Top - Bottom + 0.05f);
            return transform.TransformPoint(local);
        }
    }

    public class WaterVolume : MonoBehaviour
    {
        public float surfaceY;
        public bool deadly;   // deep pit water: back to the shore
        public void OnPlayerEnter(PlayerController p)
        {
            if (deadly) { AudioManager.SfxAt("water_splash", p.transform.position); Fx.Splash(new Vector3(p.transform.position.x, surfaceY, p.transform.position.z)); p.FallRespawn(1); return; }
            p.EnterWater(surfaceY);
        }
        public void OnPlayerStay(PlayerController p) { if (!deadly) p.EnterWater(surfaceY); }
    }

    public class Hazard : MonoBehaviour
    {
        public int damage = 2;
        public bool pit;
        float cooldown;
        void OnTriggerStay(Collider c)
        {
            var p = c.GetComponentInParent<PlayerController>();
            if (!p) return;
            if (pit) { p.FallRespawn(damage); return; }
            if (Time.time < cooldown) return;
            cooldown = Time.time + 0.5f;
            p.TakeHit(new HitInfo { damage = damage, kind = HitKind.Enemy, from = transform.position, knockback = 5f, source = gameObject });
        }
    }

    public class LoadingZone : MonoBehaviour
    {
        public string region, spawn;
        public Func<bool> condition;
        public string blockedText;
        float cooldown;

        public static LoadingZone Create(Transform parent, Vector3 pos, Vector3 size, float yaw, string region, string spawn)
        {
            var go = new GameObject($"To_{region}_{spawn}");
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(pos, Quaternion.Euler(0, yaw, 0));
            var c = go.AddComponent<BoxCollider>(); c.isTrigger = true; c.size = size; c.center = new Vector3(0, size.y / 2, 0);
            go.layer = Layers.Interact;
            var z = go.AddComponent<LoadingZone>();
            z.region = region; z.spawn = spawn;
            return z;
        }

        public void Trigger(PlayerController p)
        {
            if (Time.time < cooldown || Game.Instance.Loading) return;
            if (condition != null && !condition())
            {
                cooldown = Time.time + 3f;
                if (!string.IsNullOrEmpty(blockedText)) UIRoot.Instance.Hud.Toast(blockedText, 3f);
                return;
            }
            cooldown = Time.time + 2f;
            Game.Instance.TravelTo(region, spawn);
        }
    }

    public class StoryTrigger : MonoBehaviour
    {
        public string id;
        public bool once = true;
        public Func<bool> condition;
        public Action<PlayerController> action;
        bool fired;

        public static StoryTrigger Create(Transform parent, Vector3 pos, Vector3 size, string id, Action<PlayerController> action, Func<bool> condition = null)
        {
            var go = new GameObject("Trigger_" + id);
            go.transform.SetParent(parent, false);
            go.transform.position = pos;
            var c = go.AddComponent<BoxCollider>(); c.isTrigger = true; c.size = size; c.center = new Vector3(0, size.y / 2, 0);
            go.layer = Layers.Interact;
            var t = go.AddComponent<StoryTrigger>();
            t.id = id; t.action = action; t.condition = condition;
            if (Game.Save.Flag("trigger:" + id)) t.fired = true;
            return t;
        }

        public void Fire(PlayerController p)
        {
            if (fired && once) return;
            if (condition != null && !condition()) return;
            if (Game.Instance.Mode != GameMode.Playing) return;
            fired = true;
            if (once) Game.Save.SetFlag("trigger:" + id);
            action?.Invoke(p);
        }
    }
}

namespace Elderglen
{
    /// <summary>A volume that cancels fall damage (the drop into a boss lair).</summary>
    public class FallReset : UnityEngine.MonoBehaviour { }
}

namespace Elderglen
{
    /// <summary>Floor spikes that thrust up on a rhythm. Time your crossing.</summary>
    public class SpikeTrap : UnityEngine.MonoBehaviour
    {
        UnityEngine.Transform spikes;
        float phase, period = 2.4f, up;
        UnityEngine.Vector3 restPos;
        float hurtCooldown;

        public static SpikeTrap Create(UnityEngine.Transform parent, UnityEngine.Vector3 pos, float phase)
        {
            var go = Prim.Place("Dng_SpikeTrap", parent, pos, 0, 1f, true, Surface.Stone, t =>
            {
                var g = new UnityEngine.GameObject("spikes"); g.transform.SetParent(t, false);
                for (int i = 0; i < 9; i++)
                    Prim.Mesh(g.transform, new MeshBuilder().Cone(new UnityEngine.Vector3((i % 3 - 1) * 0.6f, -0.1f, (i / 3 - 1) * 0.6f), 0.08f, 0.7f, 6), Art.Mat("Iron"));
                Prim.Box(t, new UnityEngine.Vector3(0, -0.04f, 0), new UnityEngine.Vector3(2f, 0.08f, 2f), Art.Mat("StoneDark"), true);
                return g;
            });
            var s = go.AddComponent<SpikeTrap>();
            s.phase = phase;
            s.spikes = Kit.Find(go.transform, "spikes");
            if (s.spikes) s.restPos = s.spikes.localPosition;
            return s;
        }

        void Update()
        {
            float t = UnityEngine.Mathf.Repeat(UnityEngine.Time.time + phase, period) / period;
            // rest, a quick thrust, hold, retract
            float target = t < 0.45f ? 0f : t < 0.5f ? (t - 0.45f) / 0.05f : t < 0.8f ? 1f : UnityEngine.Mathf.Max(0, 1f - (t - 0.8f) / 0.1f);
            if (target > 0.95f && up < 0.95f) AudioManager.SfxAt("sword_hit_stone", transform.position, 0.5f, 0.6f);
            up = target;
            if (spikes) spikes.localPosition = restPos + UnityEngine.Vector3.up * 0.68f * up;
            hurtCooldown -= UnityEngine.Time.deltaTime;
            var p = Game.Instance ? Game.Instance.Player : null;
            if (p && up > 0.6f && hurtCooldown <= 0)
            {
                var d = p.transform.position - transform.position;
                if (UnityEngine.Mathf.Abs(d.x) < 1.05f && UnityEngine.Mathf.Abs(d.z) < 1.05f && d.y < 0.9f && d.y > -0.3f)
                {
                    hurtCooldown = 0.8f;
                    p.TakeHit(new HitInfo { damage = 2, kind = HitKind.Enemy, from = p.transform.position - p.transform.forward, knockback = 6f, source = gameObject });
                }
            }
        }
    }
}
