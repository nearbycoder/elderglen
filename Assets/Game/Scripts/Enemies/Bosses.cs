using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    // ====================================================================== Barkknight: the guarded duel
    public class Barkknight : EnemyBase
    {
        enum S { Intro, Stalk, Guard, Windup, Smash, Stuck, Stagger, Combo }
        S s = S.Intro;
        bool smashed;
        int hitsSinceStagger;
        float guardTimer;

        public override void Init(string id)
        {
            maxHp = 10; contactDamage = 0; dropChance = 1f; boss = true;
            base.Init(id);
            target.range = 30f;
            target.cameraBoost = 1.5f;
        }

        protected override float TargetHeight => 1.7f;
        protected override float KnockbackScale => 0.2f;
        protected override void SetupBody() { base.SetupBody(); cc.radius = 0.75f; cc.height = 2.6f; cc.center = new Vector3(0, 1.3f, 0); }

        protected override void BuildPlaceholder(Transform root)
        {
            Part(root, new MeshBuilder().Cylinder(Vector3.zero, 0.85f, 2.2f, 14, 0.7f), "Bark");
            Part(root, new MeshBuilder().Sphere(new Vector3(0, 2.4f, 0), new Vector3(0.6f, 0.5f, 0.6f), 12, 8), "Roots");
            Part(root, new MeshBuilder().Sphere(new Vector3(0.2f, 2.45f, 0.48f), Vector3.one * 0.09f, 6, 4).Sphere(new Vector3(-0.2f, 2.45f, 0.48f), Vector3.one * 0.09f, 6, 4), "EyeGlow");
            var shield = Part(root, new MeshBuilder { matrix = Matrix4x4.TRS(new Vector3(-0.9f, 1.4f, 0.6f), Quaternion.Euler(80, 20, 0), Vector3.one) }.Cylinder(Vector3.zero, 0.75f, 0.15f, 14), "Bark");
            var axe = new GameObject("axe").transform; axe.SetParent(root, false); axe.localPosition = new Vector3(1.0f, 1.6f, 0.3f);
            Part(axe, new MeshBuilder().Cylinder(new Vector3(0, -0.4f, 0), 0.07f, 1.8f, 6), "Wood");
            Part(axe, new MeshBuilder().Box(new Vector3(0, 1.3f, 0.2f), new Vector3(0.15f, 0.6f, 0.6f)), "StoneDark");
        }

        protected override void Think(float dt)
        {
            var p = Player;
            if (!p) return;
            float d = DistToPlayer;
            switch (s)
            {
                case S.Intro:
                    Move(Vector3.zero, dt);
                    if (stateTime > 1.5f) { s = S.Stalk; stateTime = 0; }
                    break;
                case S.Stalk:
                    Face(p.transform.position, 120f, dt);
                    Anim("move", 0.2f, 1f, false);
                    Move(d > 2.6f ? transform.forward * 2.2f : Vector3.zero, dt);
                    if (d < 3.2f && stateTime > 0.6f)
                    {
                        if (Random.value < 0.35f) { s = S.Guard; guardTimer = Random.Range(1.2f, 2.2f); Anim("block", 0.1f); }
                        else { s = S.Windup; Anim("heavy_attack", 0.08f); AudioManager.SfxAt("barkknight_clank", transform.position, 1f, 0.7f); }
                        stateTime = 0;
                    }
                    break;
                case S.Guard:
                    Face(p.transform.position, 200f, dt);
                    Move(Vector3.zero, dt);
                    if (stateTime > guardTimer) { s = S.Windup; stateTime = 0; Anim("heavy_attack", 0.08f); AudioManager.SfxAt("barkknight_clank", transform.position, 1f, 0.7f); }
                    break;
                case S.Windup:
                    Face(p.transform.position, 60f, dt);
                    Move(Vector3.zero, dt);
                    if (anim == null) model.localRotation = Quaternion.Euler(-12f * Mathf.Clamp01(stateTime / 0.9f), 0, 0);
                    if (stateTime > 0.95f) { s = S.Smash; stateTime = 0; smashed = false; }
                    break;
                case S.Smash:
                    Move(transform.forward * (stateTime < 0.15f ? 6f : 0f), dt);
                    if (anim == null) model.localRotation = Quaternion.Euler(Mathf.Lerp(-12f, 18f, Mathf.Clamp01(stateTime / 0.15f)), 0, 0);
                    if (!smashed && stateTime > 0.15f)
                    {
                        smashed = true;
                        Vector3 impact = transform.position + transform.forward * 2.2f;
                        Fx.Dust(impact, 1.4f);
                        AudioManager.SfxAt("boss_hit", impact, 1f, 1.3f);
                        Game.Instance.Cam.Shake(0.35f);
                        GameInput.Rumble(0.8f, 0.4f, 0.25f);
                        if (Vector3.Distance(Flat(impact), Flat(p.transform.position)) < 1.9f) HitPlayer(4, 8f, transform.position);
                    }
                    if (stateTime > 0.3f) { s = S.Stuck; stateTime = 0; Anim("stagger", 0.1f); }
                    break;
                case S.Stuck:
                    Move(Vector3.zero, dt);
                    if (stateTime > 1.5f) { s = S.Stalk; stateTime = 0; if (anim == null) model.localRotation = Quaternion.identity; }
                    break;
                case S.Stagger:
                    Move(Vector3.zero, dt);
                    if (stateTime > 1.0f) { s = S.Stalk; stateTime = 0; }
                    break;
            }
        }

        // the bark shield stops frontal blows unless it's stuck after a smash (or you get round the side)
        protected override bool CanBeHurt(HitInfo h)
        {
            if (s == S.Stuck || s == S.Stagger || s == S.Windup && h.kind == HitKind.Jump) return true;
            Vector3 dir = h.from - transform.position; dir.y = 0;
            return Vector3.Angle(transform.forward, dir) > 75f;
        }

        protected override void Deflect(HitInfo h)
        {
            base.Deflect(h);
            AudioManager.SfxAt("barkknight_clank", h.point);
            if (s == S.Stalk && Random.value < 0.5f) { s = S.Windup; stateTime = 0; Anim("heavy_attack", 0.08f); }
            if (Game.Instance.Player && Game.Instance.Player.Fen) Game.Instance.Player.Fen.PendingHint = "His bark shield stops everything from the front! Wait for him to swing that axe, then strike while it's stuck, or hop round his side!";
        }

        protected override void OnHurt(HitInfo h)
        {
            hitsSinceStagger++;
            AudioManager.SfxAt("barkknight_clank", transform.position, 0.8f, 1.2f);
            if (hitsSinceStagger >= 3 && s != S.Stuck) { s = S.Stagger; stateTime = 0; hitsSinceStagger = 0; Anim("stagger", 0.05f); }
        }

        protected override void DropLoot() { Pickup.Heart(transform.position); Pickup.Heart(transform.position + Vector3.right); }
    }

    // ====================================================================== Gorrath, the Thornmother
    public class Gorrath : EnemyBase
    {
        enum S { Intro, Ceiling, Drop, Ground, EyeOpen, Stunned, Climb, Summon }
        S s = S.Intro;
        float ceilingY;
        Vector3 arenaCenter;
        public float arenaRadius = 11f;
        Transform eye;
        Light eyeLight;
        GameObject shadow;
        Vector3 dropAt;
        readonly List<EnemyBase> adds = new();
        int stunHits;
        bool phase2;
        float legAttack;

        public override void Init(string id)
        {
            maxHp = 6; contactDamage = 2; contactRadius = 1.8f; boss = true; dropChance = 0;
            base.Init(id);
            target.range = 45f;
            target.offset = new Vector3(0, 1.4f, 0);
            target.cameraBoost = 5f;
            arenaCenter = new Vector3(transform.position.x, transform.position.y, transform.position.z);
            ceilingY = transform.position.y + 10f;
            eye = Kit.Find(transform, "eye") ?? Kit.Find(transform, "Eye");
            var lg = new GameObject("EyeLight");
            lg.transform.SetParent(eye ? eye : transform, false);
            if (!eye) lg.transform.localPosition = new Vector3(0, 1.4f, 0.9f);
            eyeLight = lg.AddComponent<Light>();
            eyeLight.type = LightType.Point; eyeLight.color = new Color(1f, 0.6f, 0.2f); eyeLight.range = 9f; eyeLight.intensity = 2f; eyeLight.shadows = LightShadows.None;
            transform.position = new Vector3(arenaCenter.x, ceilingY, arenaCenter.z);
            if (cc) cc.enabled = false;
            target.canTarget = false;
        }

        protected override float TargetHeight => 1.4f;
        protected override float CamFade => 3.5f;
        protected override void SetupBody()
        {
            cc = gameObject.AddComponent<CharacterController>();
            cc.radius = 1.6f; cc.height = 2.6f; cc.center = new Vector3(0, 1.3f, 0);
            var eyeCol = new GameObject("EyeHurt").AddComponent<SphereCollider>();
            eyeCol.transform.SetParent(transform, false);
            eyeCol.transform.localPosition = new Vector3(0, 1.4f, 1.1f);
            eyeCol.radius = 0.8f;
        }
        protected override Vector3 ContactPoint => transform.position + Vector3.up * 1.0f;
        protected override bool ContactActive => s == S.Ground || s == S.Drop;

        protected override void BuildPlaceholder(Transform root)
        {
            Part(root, new MeshBuilder().Sphere(new Vector3(0, 1.4f, 0), new Vector3(1.8f, 1.2f, 2.0f), 16, 10), "Thorns");
            var e = Part(root, new MeshBuilder().Sphere(Vector3.zero, Vector3.one * 0.6f, 14, 10), "EyeGlow", "eye");
            e.transform.localPosition = new Vector3(0, 1.5f, 1.6f);
            for (int i = 0; i < 8; i++)
            {
                float a = (i < 4 ? -1 : 1) * (35 + (i % 4) * 30);
                var leg = new GameObject("leg" + i).transform; leg.SetParent(root, false); leg.localPosition = new Vector3(0, 1.3f, 0);
                leg.localRotation = Quaternion.Euler(0, a, 0);
                Part(leg, new MeshBuilder { matrix = Matrix4x4.TRS(Vector3.zero, Quaternion.Euler(0, 0, -70), Vector3.one) }.Cylinder(Vector3.zero, 0.16f, 3.2f, 6, 0.1f), "Thorns");
                Part(leg, new MeshBuilder { matrix = Matrix4x4.TRS(new Vector3(3.0f, 1.1f, 0), Quaternion.Euler(0, 0, 160), Vector3.one) }.Cylinder(Vector3.zero, 0.1f, 2.6f, 6, 0.02f), "Thorns");
            }
        }

        public void Begin() { s = S.Ceiling; stateTime = 0; }
        public bool IsEyeOpen => s == S.EyeOpen;

        /// <summary>Hang from the arena's own ceiling socket when there is one (clamped so she stays reachable by the sling).</summary>
        public void SetCeiling(float y)
        {
            ceilingY = Mathf.Clamp(y - 2.5f, arenaCenter.y + 7f, arenaCenter.y + 13f);
            if (s == S.Intro || s == S.Ceiling) transform.position = new Vector3(transform.position.x, ceilingY, transform.position.z);
        }
        public bool IsStunned => s == S.Stunned;

        protected override void Think(float dt)
        {
            var p = Player;
            if (!p) return;
            adds.RemoveAll(a => !a);
            eyeLight.intensity = s == S.EyeOpen ? 4f + Mathf.Sin(Time.time * 10f) * 1.5f : s == S.Stunned ? 0.6f : 1.4f;
            switch (s)
            {
                case S.Intro:
                    break;
                case S.Ceiling:
                    target.canTarget = false;
                    Anim("ceiling_idle", 0.2f, 1f, false);
                    // creep above the hero, then drop
                    Vector3 above = new(p.transform.position.x, ceilingY, p.transform.position.z);
                    Vector3 off = above - arenaCenter; off.y = 0;
                    if (off.magnitude > arenaRadius - 2.5f) above = arenaCenter + off.normalized * (arenaRadius - 2.5f) + Vector3.up * (ceilingY - arenaCenter.y);
                    transform.position = Vector3.MoveTowards(transform.position, above, dt * (phase2 ? 5f : 3.5f));
                    ShowShadow(true);
                    if (stateTime > (phase2 ? 2.5f : 3.5f))
                    {
                        s = S.Drop; stateTime = 0; dropAt = new Vector3(transform.position.x, arenaCenter.y, transform.position.z);
                        Anim("drop", 0.05f);
                        AudioManager.SfxAt("boss_roar", transform.position);
                    }
                    break;
                case S.Drop:
                    // the drop animation lands on frame ~20: bring the root down over the same 0.66 s
                    float dropSpeed = Mathf.Max(8f, (ceilingY - dropAt.y) / 0.66f);
                    transform.position = Vector3.MoveTowards(transform.position, dropAt, dt * dropSpeed);
                    if (Vector3.Distance(transform.position, dropAt) < 0.05f)
                    {
                        ShowShadow(false);
                        if (cc) cc.enabled = true;
                        Game.Instance.Cam.Shake(0.5f);
                        GameInput.Rumble(1f, 0.6f, 0.4f);
                        Fx.Dust(transform.position, 2.5f);
                        AudioManager.SfxAt("boss_hit", transform.position, 1f, 0.6f);
                        if (Vector3.Distance(Flat(transform.position), Flat(p.transform.position)) < 3f) HitPlayer(4, 9f, transform.position);
                        s = S.Ground; stateTime = 0; target.canTarget = true;
                        if (Game.Instance.Player.Fen) Game.Instance.Player.Fen.PendingHint = "Her eye! When it glows open, hit it with the Seed Sling!";
                    }
                    break;
                case S.Ground:
                    Face(p.transform.position, 70f, dt);
                    Anim("move", 0.2f, 1f, false);
                    Move(DistToPlayer > 3.5f ? transform.forward * (phase2 ? 3f : 2.2f) : Vector3.zero, dt);
                    legAttack -= dt;
                    if (DistToPlayer < 4f && legAttack <= 0)
                    {
                        legAttack = 2.2f; Anim("attack", 0.05f);
                        Game.Instance.Delay(0.4f, () => { if (this && !dying && DistToPlayer < 4.2f && PlayerInFront(80f)) HitPlayer(3, 7f, transform.position); });
                        AudioManager.SfxAt("swing_heavy", transform.position, 1f, 0.6f);
                    }
                    if (stateTime > 2.2f && adds.Count < (phase2 ? 4 : 2) && Random.value < 0.4f) { s = S.Summon; stateTime = 0; Anim("summon", 0.1f); AudioManager.SfxAt("boss_roar", transform.position, 0.8f, 1.3f); break; }
                    if (stateTime > 3.0f) { s = S.EyeOpen; stateTime = 0; Anim("roar", 0.1f); AudioManager.SfxAt("boss_roar", transform.position, 0.6f, 1.5f); }
                    break;
                case S.Summon:
                    Move(Vector3.zero, dt);
                    if (stateTime > 0.8f && stateTime - dt <= 0.8f)
                        for (int i = 0; i < (phase2 ? 3 : 2); i++)
                        {
                            var a = Enemies.Spawn("Thornling", transform.parent, transform.position + Quaternion.Euler(0, i * 120, 0) * Vector3.forward * 2.8f);
                            adds.Add(a);
                        }
                    if (stateTime > 1.4f) { s = S.Ground; stateTime = 0.5f; }
                    break;
                case S.EyeOpen:
                    Face(p.transform.position, 90f, dt);
                    Move(Vector3.zero, dt);
                    if (stateTime > (phase2 ? 2.2f : 3.2f)) { s = S.Climb; stateTime = 0; }
                    break;
                case S.Stunned:
                    Move(Vector3.zero, dt);
                    if (anim == null) model.localRotation = Quaternion.Slerp(model.localRotation, Quaternion.Euler(12, 0, 0), dt * 6f);
                    if (stateTime > 4.5f || stunHits >= 2) { s = S.Climb; stateTime = 0; stunHits = 0; if (anim == null) model.localRotation = Quaternion.identity; }
                    break;
                case S.Climb:
                    if (cc) cc.enabled = false;
                    target.canTarget = false;
                    transform.position = Vector3.MoveTowards(transform.position, new Vector3(transform.position.x, ceilingY, transform.position.z), dt * 7f);
                    if (transform.position.y >= ceilingY - 0.05f) { s = S.Ceiling; stateTime = 0; }
                    break;
            }
        }

        void ShowShadow(bool on)
        {
            if (on && !shadow)
            {
                shadow = Prim.Mesh(null, new MeshBuilder().Disc(Vector3.zero, 2.5f, Vector3.up, 24), Art.Mat("FxAlpha"), "shadow", false, false);
                var mpb = new MaterialPropertyBlock(); mpb.SetColor("_BaseColor", new Color(0, 0, 0, 0.8f));
                shadow.GetComponent<Renderer>().SetPropertyBlock(mpb);
            }
            if (shadow)
            {
                shadow.SetActive(on);
                if (on) shadow.transform.position = new Vector3(transform.position.x, arenaCenter.y + 0.05f, transform.position.z);
                float k = 0.6f + Mathf.Sin(Time.time * 6f) * 0.1f;
                shadow.transform.localScale = Vector3.one * k;
            }
        }

        protected override bool CanBeHurt(HitInfo h)
        {
            bool shot = h.kind == HitKind.Seed || h.kind == HitKind.Reflected;
            if (s == S.EyeOpen && shot)
            {
                // the seed doesn't hurt her: it stuns her and exposes the eye
                s = S.Stunned; stateTime = 0; stunHits = 0;
                Anim("stunned", 0.05f);
                AudioManager.SfxAt("boss_hit", transform.position, 1f, 1.4f);
                Fx.Sparkle(transform.position + Vector3.up * 1.5f, new Color(1f, 0.6f, 0.2f), 30, 1f);
                if (Game.Instance.Player.Fen) Game.Instance.Player.Fen.PendingHint = "Now! Strike her eye with your blade!";
                return false;
            }
            return s == S.Stunned && !shot;
        }

        protected override void Deflect(HitInfo h)
        {
            if (s == S.Stunned) return;
            if (h.kind == HitKind.Seed || h.kind == HitKind.Reflected) { AudioManager.SfxAt("seed_hit", h.point); return; }
            AudioManager.SfxAt("sword_hit_wood", h.point);
            Fx.Spark(h.point, new Color(0.9f, 0.6f, 0.3f));
        }

        protected override void OnHurt(HitInfo h)
        {
            stunHits++;
            AudioManager.SfxAt("boss_hit", transform.position);
            Game.Instance.Cam.Shake(0.25f);
            if (!phase2 && hp <= maxHp / 2) { phase2 = true; AudioManager.SfxAt("boss_roar", transform.position, 1f, 0.9f); }
        }

        protected override IEnumerator Die()
        {
            ShowShadow(false);
            foreach (var a in adds) if (a) Destroy(a.gameObject);
            AudioManager.Instance.PlayMusic(null, 0.5f);
            AudioManager.SfxAt("boss_die", transform.position);
            Game.Instance.SetMode(GameMode.Cutscene);
            var cam = Game.Instance.Cam;
            cam.Shot(transform.position + transform.forward * 9f + Vector3.up * 4f, transform.position + Vector3.up * 1.5f);
            for (int i = 0; i < 8; i++)
            {
                Fx.Defeat(transform.position + Random.insideUnitSphere * 2f + Vector3.up * 1.5f, 1.5f);
                cam.Shake(0.3f);
                yield return new WaitForSeconds(0.3f);
            }
            Game.Instance.SetMode(GameMode.Playing);
            cam.EndShot();
            yield return base.Die();
        }

        protected override void DropLoot()
        {
            var hc = Pickup.Drop(transform.position + Vector3.up, new Reward { kind = RewardKind.HeartContainer }, false, -1);
            hc.flag = "rootdeep_heart";
        }
    }
}
