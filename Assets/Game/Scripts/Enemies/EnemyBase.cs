using System;
using System.Collections;
using UnityEngine;

namespace Elderglen
{
    /// <summary>Shared enemy behaviour: health, flashes, knockback, i-frames, death and drops, animation, simple physics.</summary>
    public abstract class EnemyBase : MonoBehaviour, IDamageable
    {
        public string id;
        public int maxHp = 2, hp;
        public float contactRadius = 0.7f;
        public int contactDamage = 2;
        public float dropChance = 0.6f;
        public bool boss;
        public Action<EnemyBase> Died;
        public bool Alive => hp > 0;

        protected Transform model;
        protected AnimDriver anim;
        protected Targetable target;
        protected CharacterController cc;
        protected PlayerController Player => Game.Instance ? Game.Instance.Player : null;
        protected float stateTime;
        protected Vector3 knock;
        protected float vy;
        float invuln;
        float flash;
        Renderer[] renderers;
        MaterialPropertyBlock mpb;
        protected bool dying;
        /// <summary>Within this distance of the camera the body dithers away instead of filling the screen.</summary>
        protected virtual float CamFade => 1.2f;

        public virtual void Init(string id)
        {
            this.id = id;
            hp = maxHp;
            gameObject.layer = Layers.Enemy;
            var m = Art.Spawn(id, transform);
            if (m)
            {
                model = m.transform;
                foreach (var c in m.GetComponentsInChildren<Collider>()) Destroy(c);
                var clips = Art.Clips(id);
                if (clips.Length > 0)
                {
                    var animator = m.GetComponentInChildren<Animator>() ?? m.AddComponent<Animator>();
                    animator.applyRootMotion = false;
                    anim = new AnimDriver(animator, clips, id);
                    Anim("idle", 0f);
                }
            }
            else
            {
                model = new GameObject("Placeholder").transform;
                model.SetParent(transform, false);
                BuildPlaceholder(model);
            }
            renderers = GetComponentsInChildren<Renderer>(true);
            mpb = new MaterialPropertyBlock();
            target = gameObject.AddComponent<Targetable>();
            target.kind = TargetKind.Enemy;
            target.offset = new Vector3(0, TargetHeight, 0);
            target.range = boss ? 40f : 18f;
            SetupBody();
            foreach (var t in GetComponentsInChildren<Transform>(true)) t.gameObject.layer = Layers.Enemy;
        }

        protected virtual float TargetHeight => 1f;
        protected abstract void BuildPlaceholder(Transform root);

        /// <summary>Default body: a character controller.</summary>
        protected virtual void SetupBody()
        {
            cc = gameObject.AddComponent<CharacterController>();
            cc.radius = 0.45f; cc.height = 1.4f; cc.center = new Vector3(0, 0.7f, 0); cc.stepOffset = 0.3f; cc.slopeLimit = 50;
        }

        protected bool Anim(string n, float fade = 0.15f, float speed = 1f, bool restart = true) => anim != null && anim.Play(n, fade, speed, restart);
        protected bool HasAnim(string n) => anim != null && anim.Has(n);

        protected virtual void Update()
        {
            float dt = Time.deltaTime;
            if (dt <= 0) return;
            stateTime += dt;
            anim?.Update(dt);
            invuln -= dt;
            flash = Mathf.MoveTowards(flash, 0, dt * 5f);
            if (renderers != null && mpb != null)
            {
                // a warm, brief flash (pure white read as a blown-out silhouette)
                mpb.SetColor("_FlashColor", new Color(1f, 0.92f, 0.8f, flash * flash * 0.55f));
                mpb.SetFloat("_CamFade", CamFade);
                foreach (var r in renderers) if (r && !(r is ParticleSystemRenderer)) r.SetPropertyBlock(mpb);
            }
            if (dying) return;
            if (Game.Instance.Mode != GameMode.Playing) return;
            Think(dt);
            ContactDamage();
        }

        protected abstract void Think(float dt);

        protected virtual bool ContactActive => true;

        void ContactDamage()
        {
            var p = Player;
            if (!p || !ContactActive || contactDamage <= 0) return;
            Vector3 d = p.transform.position + Vector3.up * 0.8f - ContactPoint;
            if (d.magnitude < contactRadius + 0.35f) p.TakeHit(new HitInfo { damage = contactDamage, kind = HitKind.Enemy, from = transform.position, knockback = 5f, source = gameObject });
        }

        protected virtual Vector3 ContactPoint => transform.position + Vector3.up * 0.8f;

        // ------------------------------------------------------------------ movement helpers
        protected void Move(Vector3 planar, float dt)
        {
            if (!cc || !cc.enabled) return;
            knock = Vector3.MoveTowards(knock, Vector3.zero, 14f * dt);
            if (cc.isGrounded && vy < 0) vy = -2f; else vy -= 25f * dt;
            cc.Move((planar + knock + Vector3.up * vy) * dt);
            if (transform.position.y < -60f) { hp = 0; Destroy(gameObject); }
        }

        protected void Face(Vector3 p, float degPerSec, float dt)
        {
            Vector3 d = p - transform.position; d.y = 0;
            if (d.sqrMagnitude < 0.001f) return;
            transform.rotation = Quaternion.RotateTowards(transform.rotation, Quaternion.LookRotation(d), degPerSec * dt);
        }

        protected float DistToPlayer => Player ? Vector3.Distance(Flat(transform.position), Flat(Player.transform.position)) : 999f;
        protected static Vector3 Flat(Vector3 v) => new(v.x, 0, v.z);
        protected bool PlayerInFront(float cone) { if (!Player) return false; Vector3 d = Player.transform.position - transform.position; d.y = 0; return Vector3.Angle(transform.forward, d) < cone; }

        protected void HitPlayer(int damage, float knockback, Vector3 from)
        {
            Player?.TakeHit(new HitInfo { damage = damage, kind = HitKind.Enemy, from = from, knockback = knockback, source = gameObject });
        }

        // ------------------------------------------------------------------ damage
        public virtual bool TakeHit(HitInfo h)
        {
            if (!Alive || dying || invuln > 0) return false;
            if (!h.byPlayer && h.kind != HitKind.Reflected) return false;
            if (!CanBeHurt(h)) { Deflect(h); return false; }
            hp -= Mathf.Max(1, h.damage);
            invuln = 0.25f;
            flash = 1f;
            AudioManager.SfxAt(h.kind == HitKind.Seed || h.kind == HitKind.Reflected ? "seed_hit" : "enemy_hit", h.point);
            AudioManager.SfxAt("sword_hit_flesh", h.point, 0.7f);
            Fx.Spark(h.point, new Color(1f, 0.85f, 0.6f));
            Vector3 dir = transform.position - h.from; dir.y = 0;
            knock = dir.normalized * h.knockback * KnockbackScale;
            OnHurt(h);
            if (hp <= 0) StartCoroutine(Die());
            return true;
        }

        protected virtual float KnockbackScale => 1f;
        protected virtual bool CanBeHurt(HitInfo h) => true;
        protected virtual void OnHurt(HitInfo h) { if (HasAnim("hurt")) Anim("hurt", 0.05f); }

        protected virtual void Deflect(HitInfo h)
        {
            AudioManager.SfxAt("sword_hit_stone", h.point);
            Fx.Spark(h.point, new Color(1f, 0.8f, 0.4f));
            GameInput.Rumble(0.2f, 0.3f, 0.08f);
        }

        protected virtual IEnumerator Die()
        {
            dying = true;
            target.canTarget = false;
            if (cc) cc.enabled = false;
            Anim("die", 0.05f);
            AudioManager.SfxAt("enemy_die", transform.position);
            Game.Instance.Hitstop(boss ? 0.25f : 0.08f);
            yield return new WaitForSeconds(HasAnim("die") ? Mathf.Min(anim.Length("die"), 1.2f) : 0.35f);
            float t = 0;
            while (t < 0.6f)
            {
                t += Time.deltaTime;
                foreach (var r in renderers) if (r && !(r is ParticleSystemRenderer)) { r.GetPropertyBlock(mpb); mpb.SetFloat("_Dissolve", t / 0.6f); r.SetPropertyBlock(mpb); }
                yield return null;
            }
            Fx.Defeat(transform.position + Vector3.up * TargetHeight, boss ? 3f : 1f);
            DropLoot();
            Died?.Invoke(this);
            Destroy(gameObject);
        }

        protected virtual void DropLoot() => Drops.Roll(transform.position + Vector3.up * 0.3f, dropChance);

        void OnDestroy() => anim?.Destroy();

        // ------------------------------------------------------------------ placeholder helpers
        protected static GameObject Part(Transform parent, MeshBuilder mb, string mat, string name = "part")
        {
            var g = Prim.Mesh(parent, mb, Art.Mat(mat), name);
            return g;
        }
    }

    public static class Enemies
    {
        public static EnemyBase Spawn(string id, Transform parent, Vector3 pos, float yaw = -1)
        {
            var go = new GameObject("Enemy_" + id);
            go.transform.SetParent(parent, false);
            if (Physics.Raycast(pos + Vector3.up * 3f, Vector3.down, out var hit, 10f, Layers.GroundMask, QueryTriggerInteraction.Ignore)) pos = hit.point;
            go.transform.position = pos;
            go.transform.rotation = Quaternion.Euler(0, yaw < 0 ? UnityEngine.Random.value * 360f : yaw, 0);
            EnemyBase e = id switch
            {
                "Snapvine" => go.AddComponent<Snapvine>(),
                "Podspitter" => go.AddComponent<Podspitter>(),
                "Duskwing" => go.AddComponent<Duskwing>(),
                "Twigling" => go.AddComponent<Twigling>(),
                "Thornling" => go.AddComponent<Thornling>(),
                "Barkknight" => go.AddComponent<Barkknight>(),
                "Gorrath" => go.AddComponent<Gorrath>(),
                _ => go.AddComponent<Snapvine>(),
            };
            e.Init(id);
            return e;
        }
    }
}
