using System.Collections;
using UnityEngine;

namespace Elderglen
{
    // ====================================================================== Snapvine: rooted biter
    public class Snapvine : EnemyBase
    {
        enum S { Idle, Windup, Lunge, Recoil }
        S s;
        Transform head, stalk;
        float cooldown;
        Vector3 headRest = new(0, 1.55f, 0.2f);

        public override void Init(string id)
        {
            maxHp = 2; contactDamage = 0; dropChance = 1f;
            base.Init(id);
            head = Kit.Find(transform, "head");
        }

        protected override float TargetHeight => 1.4f;
        protected override void SetupBody()
        {
            if (!head) head = Kit.Find(transform, "head");
            var c = gameObject.AddComponent<CapsuleCollider>(); c.radius = 0.35f; c.height = 1.8f; c.center = new Vector3(0, 0.9f, 0);
            var hc = new GameObject("HeadHurt").AddComponent<SphereCollider>();
            hc.transform.SetParent(head ? head : transform, false);
            if (!head) hc.transform.localPosition = headRest;
            hc.radius = 0.45f;
        }
        protected override Vector3 ContactPoint => head ? head.position : transform.position + transform.rotation * headRest;

        protected override void BuildPlaceholder(Transform root)
        {
            stalk = new GameObject("stalk").transform; stalk.SetParent(root, false);
            Part(stalk, new MeshBuilder().Cylinder(Vector3.zero, 0.14f, 1.4f, 8, 0.08f), "Vines");
            Part(root, new MeshBuilder().Sphere(new Vector3(0, 0.05f, 0), new Vector3(0.7f, 0.15f, 0.7f), 10, 4), "BushLeaves");
            head = new GameObject("head").transform; head.SetParent(root, false); head.localPosition = headRest;
            Part(head, new MeshBuilder().Sphere(Vector3.zero, new Vector3(0.38f, 0.32f, 0.45f), 12, 8), "Clay");
            var jaw = new MeshBuilder();
            for (int i = 0; i < 6; i++) { jaw.matrix = Matrix4x4.TRS(new Vector3(Mathf.Cos(i) * 0.25f, -0.05f, 0.3f + Mathf.Sin(i) * 0.05f), Quaternion.Euler(90, 0, 0), Vector3.one); jaw.Cone(Vector3.zero, 0.05f, 0.18f, 5); }
            Part(head, jaw, "Linen");
            Part(head, new MeshBuilder().Sphere(new Vector3(0, 0.2f, 0.25f), new Vector3(0.07f, 0.07f, 0.07f), 6, 4), "EyeGlow");
        }

        protected override void Think(float dt)
        {
            float d = DistToPlayer;
            cooldown -= dt;
            Vector3 headTarget = headRest;
            switch (s)
            {
                case S.Idle:
                    headTarget = headRest + new Vector3(Mathf.Sin(Time.time * 1.7f + id.Length) * 0.25f, Mathf.Sin(Time.time * 2.3f) * 0.1f, 0);
                    if (Player) Face(Player.transform.position, 120f, dt);
                    if (!HasAnim("idle") || anim.CurrentName != "idle") Anim("idle", 0.2f, 1f, false);
                    if (d < 4.6f && cooldown <= 0) { s = S.Windup; stateTime = 0; Anim("attack", 0.1f); AudioManager.SfxAt("snapvine_snap", transform.position, 0.5f, 0.7f); }
                    break;
                case S.Windup:
                    headTarget = headRest + new Vector3(0, 0.35f, -0.45f);
                    if (Player) Face(Player.transform.position, 300f, dt);
                    if (stateTime > 0.55f) { s = S.Lunge; stateTime = 0; Anim("lunge", 0.05f); AudioManager.SfxAt("snapvine_snap", transform.position); }
                    break;
                case S.Lunge:
                    float k = Mathf.Clamp01(stateTime / 0.18f);
                    headTarget = Vector3.Lerp(headRest, new Vector3(0, 0.75f, 2.5f), k);
                    if (k >= 1f && stateTime < 0.25f && Player)
                    {
                        Vector3 hp = transform.TransformPoint(headTarget);
                        if (Vector3.Distance(hp, Player.transform.position + Vector3.up * 0.8f) < 1.1f) HitPlayer(2, 4f, transform.position);
                    }
                    if (stateTime > 0.35f) { s = S.Recoil; stateTime = 0; Anim("recoil", 0.1f); }
                    break;
                case S.Recoil:
                    headTarget = Vector3.Lerp(new Vector3(0, 0.75f, 2.2f), headRest, Mathf.Clamp01(stateTime / 1.2f));
                    if (stateTime > 1.3f) { s = S.Idle; stateTime = 0; cooldown = 1.2f; }
                    break;
            }
            if (head && anim == null) head.localPosition = Vector3.Lerp(head.localPosition, headTarget, dt * (s == S.Lunge ? 30f : 8f));
            if (stalk && head)
            {
                // stretch the stalk to the head
                Vector3 to = head.localPosition;
                stalk.localRotation = Quaternion.FromToRotation(Vector3.up, to.normalized);
                stalk.localScale = new Vector3(1, to.magnitude / 1.4f, 1);
            }
        }

        protected override void DropLoot()
        {
            var s = Game.Save;
            if (Random.value < 0.6f) Pickup.Drop(transform.position + Vector3.up * 0.5f, new Reward { kind = RewardKind.EmberBranches, amount = 1 });
            else Drops.Roll(transform.position, 0.8f);
        }
    }

    // ====================================================================== Podspitter: hides, pops, spits
    public class Podspitter : EnemyBase
    {
        enum S { Hidden, Up, Spit, Fleeing }
        S s = S.Hidden;
        Transform body;
        float fire;

        public override void Init(string id) { maxHp = 1; contactDamage = 0; base.Init(id); body = model; }
        protected override float TargetHeight => 0.6f;
        protected override void SetupBody() { var c = gameObject.AddComponent<SphereCollider>(); c.radius = 0.5f; c.center = new Vector3(0, 0.5f, 0); }
        protected override bool ContactActive => false;

        protected override void BuildPlaceholder(Transform root)
        {
            Part(root, new MeshBuilder().Sphere(new Vector3(0, 0.45f, 0), new Vector3(0.45f, 0.42f, 0.45f), 12, 8), "Clay");
            Part(root, new MeshBuilder { matrix = Matrix4x4.TRS(new Vector3(0, 0.5f, 0.35f), Quaternion.Euler(90, 0, 0), Vector3.one) }.Cylinder(Vector3.zero, 0.12f, 0.3f, 10, 0.16f), "Bark");
            for (int i = 0; i < 5; i++) Part(root, new MeshBuilder { matrix = Matrix4x4.TRS(new Vector3(0, 0.85f, 0), Quaternion.Euler(-30, i * 72, 0), Vector3.one) }.Cone(Vector3.zero, 0.12f, 0.5f, 5), "BushLeaves");
            Part(root, new MeshBuilder().Sphere(new Vector3(0.15f, 0.65f, 0.35f), Vector3.one * 0.06f, 6, 4), "EyeGlow");
            Part(root, new MeshBuilder().Sphere(new Vector3(-0.15f, 0.65f, 0.35f), Vector3.one * 0.06f, 6, 4), "EyeGlow");
        }

        protected override void Think(float dt)
        {
            float d = DistToPlayer;
            float targetY = 0;
            switch (s)
            {
                case S.Hidden:
                    targetY = -0.9f;
                    target.canTarget = false;
                    if (stateTime > 1.5f && d > 3.5f && d < 15f) { s = S.Up; stateTime = 0; Anim("popup", 0.05f); AudioManager.SfxAt("grass_cut", transform.position, 0.6f); }
                    break;
                case S.Up:
                    target.canTarget = true;
                    if (Player) Face(Player.transform.position, 300f, dt);
                    if (d < 3.2f) { s = S.Hidden; stateTime = 0; Anim("hide", 0.05f); break; }
                    fire -= dt;
                    if (stateTime > 0.8f && fire <= 0) { s = S.Spit; stateTime = 0; Anim("spit", 0.05f); }
                    if (stateTime > 6f) { s = S.Hidden; stateTime = 0; Anim("hide", 0.1f); }
                    break;
                case S.Spit:
                    if (Player) Face(Player.transform.position, 300f, dt);
                    if (stateTime > 0.35f && fire <= 0)
                    {
                        fire = 2.4f;
                        Vector3 mouth = transform.position + transform.forward * 0.55f + Vector3.up * 0.5f;
                        Vector3 aim = (Player.transform.position + Vector3.up * 1.0f - mouth).normalized;
                        var pr = Projectile.Spawn(mouth, aim * 11f, false, gameObject, 2, null, new Color(0.7f, 1f, 0.3f));
                        if (Capture.Active) Debug.Log($"[EG] podspitter spits at d={d:0.0}");
                        AudioManager.SfxAt("podspitter_spit", mouth);
                    }
                    if (stateTime > 0.8f) { s = S.Up; stateTime = 1f; }
                    break;
            }
            if (body && anim == null) body.localPosition = new Vector3(0, Mathf.MoveTowards(body.localPosition.y, targetY, dt * 4f), 0);
        }

        protected override bool CanBeHurt(HitInfo h) => s != S.Hidden;
    }

    // ====================================================================== Duskwing: swooping bat
    public class Duskwing : EnemyBase
    {
        enum S { Hover, Swoop, Return }
        S s;
        Vector3 home;
        Vector3 swoopFrom, swoopTo;
        Transform wings;
        float wait;

        public override void Init(string id) { maxHp = 1; contactDamage = 1; contactRadius = 0.5f; base.Init(id); home = transform.position + Vector3.up * 3.2f; transform.position = home; wait = Random.Range(1f, 3f); }
        protected override float TargetHeight => 0f;
        protected override void SetupBody() { var c = gameObject.AddComponent<SphereCollider>(); c.radius = 0.45f; }
        protected override Vector3 ContactPoint => transform.position;
        protected override bool ContactActive => s == S.Swoop;

        protected override void BuildPlaceholder(Transform root)
        {
            Part(root, new MeshBuilder().Sphere(Vector3.zero, new Vector3(0.22f, 0.2f, 0.28f), 10, 6), "Hair");
            Part(root, new MeshBuilder().Sphere(new Vector3(0, 0.05f, 0.22f), Vector3.one * 0.07f, 6, 4), "EyeGlow");
            wings = new GameObject("wings").transform; wings.SetParent(root, false);
            for (int i = 0; i < 2; i++)
            {
                var w = new GameObject("w" + i).transform; w.SetParent(wings, false);
                float sgn = i == 0 ? 1 : -1;
                Part(w, new MeshBuilder().Box(new Vector3(0.45f * sgn, 0, 0), new Vector3(0.8f, 0.03f, 0.4f)), "Leather");
            }
        }

        protected override void Think(float dt)
        {
            if (anim == null && wings)
            {
                float f = Mathf.Sin(Time.time * (s == S.Swoop ? 18f : 26f)) * 50f;
                wings.GetChild(0).localRotation = Quaternion.Euler(0, 0, f);
                wings.GetChild(1).localRotation = Quaternion.Euler(0, 0, -f);
            }
            if (!HasAnim("fly") || anim.CurrentName != "fly") if (s != S.Swoop) Anim("fly", 0.2f, 1f, false);
            var p = Player;
            switch (s)
            {
                case S.Hover:
                    transform.position = Vector3.Lerp(transform.position, home + new Vector3(Mathf.Sin(Time.time * 1.3f) * 1.2f, Mathf.Sin(Time.time * 2.1f) * 0.4f, Mathf.Cos(Time.time * 1.1f) * 1.2f), dt * 2f);
                    if (p) Face(p.transform.position, 200f, dt);
                    wait -= dt;
                    if (p && wait <= 0 && Vector3.Distance(transform.position, p.transform.position) < 11f)
                    {
                        s = S.Swoop; stateTime = 0; swoopFrom = transform.position;
                        swoopTo = p.transform.position + Vector3.up * 1.0f + (p.transform.position - transform.position).normalized * 1.5f;
                        Anim("swoop", 0.05f);
                        AudioManager.SfxAt("duskwing_screech", transform.position);
                    }
                    break;
                case S.Swoop:
                    float k = Mathf.Clamp01(stateTime / 0.75f);
                    Vector3 pos = Vector3.Lerp(swoopFrom, swoopTo, k);
                    pos.y -= Mathf.Sin(k * Mathf.PI) * 0.6f;
                    transform.position = pos;
                    if (k >= 1) { s = S.Return; stateTime = 0; }
                    break;
                case S.Return:
                    transform.position = Vector3.MoveTowards(transform.position, home, dt * 4f);
                    if (stateTime > 1.5f) { s = S.Hover; wait = Random.Range(1.5f, 3.5f); }
                    break;
            }
            transform.position += knock * dt;
            knock = Vector3.MoveTowards(knock, Vector3.zero, dt * 10f);
        }

        protected override IEnumerator Die()
        {
            // flutter to the ground
            dying = true;
            float t = 0;
            while (t < 0.5f && !Physics.Raycast(transform.position, Vector3.down, 0.2f, Layers.GroundMask)) { t += Time.deltaTime; transform.position += Vector3.down * 6f * Time.deltaTime; yield return null; }
            dying = false;
            hp = 0;
            yield return base.Die();
        }
    }

    // ====================================================================== Twigling: night shambler
    public class Twigling : EnemyBase
    {
        enum S { Rise, Walk, Windup, Swipe, Stagger }
        S s;
        bool swiped;

        public override void Init(string id) { maxHp = 3; contactDamage = 0; base.Init(id); Anim("rise", 0f); AudioManager.SfxAt("twigling_rattle", transform.position); }
        protected override float TargetHeight => 1.2f;

        protected override void BuildPlaceholder(Transform root)
        {
            Part(root, new MeshBuilder().Cylinder(new Vector3(-0.15f, 0, 0), 0.06f, 0.8f, 6, 0.04f).Cylinder(new Vector3(0.15f, 0, 0), 0.06f, 0.8f, 6, 0.04f), "Bark");
            Part(root, new MeshBuilder().Cylinder(new Vector3(0, 0.75f, 0), 0.18f, 0.7f, 8, 0.12f), "Bark");
            Part(root, new MeshBuilder().Sphere(new Vector3(0, 1.65f, 0), new Vector3(0.3f, 0.34f, 0.3f), 10, 6), "Linen");
            Part(root, new MeshBuilder().Sphere(new Vector3(0.1f, 1.67f, 0.26f), Vector3.one * 0.06f, 6, 4).Sphere(new Vector3(-0.1f, 1.67f, 0.26f), Vector3.one * 0.06f, 6, 4), "EyeGlow");
            Part(root, new MeshBuilder { matrix = Matrix4x4.TRS(new Vector3(0.3f, 1.3f, 0.1f), Quaternion.Euler(60, 0, -30), Vector3.one) }.Cylinder(Vector3.zero, 0.04f, 0.9f, 5, 0.02f), "Bark");
            Part(root, new MeshBuilder { matrix = Matrix4x4.TRS(new Vector3(-0.3f, 1.3f, 0.1f), Quaternion.Euler(60, 0, 30), Vector3.one) }.Cylinder(Vector3.zero, 0.04f, 0.9f, 5, 0.02f), "Bark");
        }

        protected override void Think(float dt)
        {
            var p = Player;
            float d = DistToPlayer;
            switch (s)
            {
                case S.Rise:
                    if (anim == null) model.localPosition = new Vector3(0, Mathf.Lerp(-1.8f, 0f, stateTime / 1.2f), 0);
                    if (stateTime > 1.2f) { s = S.Walk; stateTime = 0; }
                    Move(Vector3.zero, dt);
                    return;
                case S.Walk:
                    if (p) Face(p.transform.position, 140f, dt);
                    Anim(d < 16f ? "move" : "idle", 0.2f, 1f, false);
                    Move(d < 16f && d > 1.6f ? transform.forward * 1.9f : Vector3.zero, dt);
                    if (d < 2.0f && stateTime > 0.8f) { s = S.Windup; stateTime = 0; Anim("attack", 0.08f); AudioManager.SfxAt("twigling_rattle", transform.position, 0.8f, 1.2f); }
                    break;
                case S.Windup:
                    if (p) Face(p.transform.position, 90f, dt);
                    Move(Vector3.zero, dt);
                    if (stateTime > 0.6f) { s = S.Swipe; stateTime = 0; swiped = false; }
                    break;
                case S.Swipe:
                    Move(transform.forward * 3f * Mathf.Clamp01(0.2f - stateTime) * 5f, dt);
                    if (!swiped && stateTime > 0.08f)
                    {
                        swiped = true;
                        if (d < 2.3f && PlayerInFront(70f)) HitPlayer(2, 4f, transform.position);
                        AudioManager.SfxAt("swing", transform.position, 0.6f, 0.7f);
                    }
                    if (stateTime > 0.6f) { s = S.Walk; stateTime = 0; }
                    break;
                case S.Stagger:
                    Move(Vector3.zero, dt);
                    if (stateTime > 0.5f) { s = S.Walk; stateTime = 0; }
                    break;
            }
            if (anim == null && model) model.localRotation = Quaternion.Euler(Mathf.Sin(Time.time * 6f) * 4f, 0, Mathf.Sin(Time.time * 3f) * 5f);
        }

        protected override void OnHurt(HitInfo h) { base.OnHurt(h); s = S.Stagger; stateTime = 0; AudioManager.SfxAt("twigling_rattle", transform.position); }
    }

    // ====================================================================== Thornling: boss add
    public class Thornling : EnemyBase
    {
        float jitter;
        public override void Init(string id) { maxHp = 1; contactDamage = 1; contactRadius = 0.45f; dropChance = 0.5f; base.Init(id); }
        protected override float TargetHeight => 0.35f;
        protected override void SetupBody() { base.SetupBody(); cc.radius = 0.35f; cc.height = 0.6f; cc.center = new Vector3(0, 0.35f, 0); }
        protected override Vector3 ContactPoint => transform.position + Vector3.up * 0.3f;

        protected override void BuildPlaceholder(Transform root)
        {
            Part(root, new MeshBuilder().Sphere(new Vector3(0, 0.35f, 0), new Vector3(0.3f, 0.22f, 0.35f), 10, 6), "Thorns");
            for (int i = 0; i < 6; i++)
            {
                float sgn = i < 3 ? 1 : -1;
                Part(root, new MeshBuilder { matrix = Matrix4x4.TRS(new Vector3(0.2f * sgn, 0.3f, (i % 3 - 1) * 0.18f), Quaternion.Euler(0, 0, 120 * sgn), Vector3.one) }.Cylinder(Vector3.zero, 0.03f, 0.45f, 4, 0.01f), "Thorns");
            }
            Part(root, new MeshBuilder().Sphere(new Vector3(0, 0.42f, 0.3f), Vector3.one * 0.07f, 6, 4), "EyeGlow");
        }

        protected override void Think(float dt)
        {
            var p = Player;
            if (!p) return;
            jitter -= dt;
            Vector3 aim = p.transform.position + (jitter > 0 ? Vector3.zero : new Vector3(Mathf.Sin(Time.time * 3 + id.Length) * 2f, 0, Mathf.Cos(Time.time * 2.3f) * 2f));
            if (jitter < -1.5f) jitter = 1f;
            Face(aim, 360f, dt);
            Anim("move", 0.1f, 1.5f, false);
            Move(transform.forward * 4.2f, dt);
        }
    }
}
