using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    public enum HitKind { Slash, Thrust, Spin, Jump, Seed, Fire, Enemy, Fall, Explosion, Reflected }

    public struct HitInfo
    {
        public int damage;          // in quarter hearts for the hero; hit points for enemies
        public HitKind kind;
        public Vector3 point;
        public Vector3 from;        // where the hit came from (knockback direction)
        public float knockback;
        public GameObject source;
        public bool byPlayer;
    }

    public interface IDamageable
    {
        /// <summary>Returns true if the hit connected (false if blocked/immune).</summary>
        bool TakeHit(HitInfo hit);
        bool Alive { get; }
    }

    public enum TargetKind { Enemy, Person, Thing }

    /// <summary>Something the hero can lock on to (and Fen can fly to).</summary>
    public class Targetable : MonoBehaviour
    {
        public static readonly List<Targetable> All = new();
        public TargetKind kind = TargetKind.Enemy;
        public Vector3 offset = new(0, 1f, 0);
        public float range = 18f;
        public bool canTarget = true;
        public string fenHint;   // what Fen says when you look at it (LB)
        public float cameraBoost; // big targets: the lock-on camera pulls back this far (m)
        public Vector3 Point => transform.position + transform.rotation * offset;

        void OnEnable() => All.Add(this);
        void OnDisable() => All.Remove(this);
    }

    /// <summary>Projectile seeds, enemy spit, reflected shots.</summary>
    public class Projectile : MonoBehaviour
    {
        public Vector3 velocity;
        public int damage = 1;
        public bool fromPlayer;
        public float life = 4f;
        public float radius = 0.15f;
        public HitKind kind = HitKind.Seed;
        public bool reflectable = true;
        public GameObject owner;
        public string hitSound = "seed_hit";
        public float gravity = 0f;

        void Update()
        {
            float dt = Time.deltaTime;
            life -= dt;
            if (life <= 0) { Destroy(gameObject); return; }
            velocity += Vector3.down * gravity * dt;
            Vector3 step = velocity * dt;
            int mask = Layers.WorldMask | (1 << Layers.Enemy) | (1 << Layers.Player);
            if (Physics.SphereCast(transform.position, radius, step.normalized, out var hit, step.magnitude, mask, QueryTriggerInteraction.Ignore))
            {
                if (hit.collider.gameObject == owner || (owner && hit.collider.transform.IsChildOf(owner.transform)))
                {
                    transform.position += step; return;
                }
                var player = hit.collider.GetComponentInParent<PlayerController>();
                if (Capture.Active) Debug.Log($"[EG] proj hit {hit.collider.name} in {(hit.collider.transform.parent ? hit.collider.transform.parent.name : "-")} at {hit.point} fromPlayer={fromPlayer} player={(player != null)} shieldUp={(player ? player.ShieldUp : false)} state={(player ? player.Current.ToString() : "-")}");
                if (player)
                {
                    if (fromPlayer) { transform.position += step; return; }
                    if (reflectable && player.ShieldBlocks(transform.position - velocity))
                    {
                        // bounce straight back at the shooter
                        AudioManager.SfxAt("shield_block", hit.point);
                        Fx.Spark(hit.point, new Color(1f, 0.9f, 0.6f));
                        fromPlayer = true;
                        kind = HitKind.Reflected;
                        var shooter = owner;
                        owner = player.gameObject;   // the seed now belongs to whoever sent it back
                        velocity = shooter ? (shooter.transform.position + Vector3.up * 0.6f - transform.position).normalized * velocity.magnitude * 1.2f : -velocity;
                        transform.position = hit.point + velocity.normalized * 0.3f;
                        life = 3f;
                        if (Capture.Active) Debug.Log($"[EG] reflect: shooter {(shooter ? shooter.transform.position.ToString() : "null")} seed {transform.position} vel {velocity}");
                        return;
                    }
                    player.TakeHit(new HitInfo { damage = damage, kind = kind, point = hit.point, from = transform.position - velocity, knockback = 3f, source = gameObject });
                    Destroy(gameObject);
                    return;
                }
                var d = hit.collider.GetComponentInParent<IDamageable>();
                if (d != null && fromPlayer)
                    d.TakeHit(new HitInfo { damage = damage, kind = kind, point = hit.point, from = transform.position - velocity, knockback = 2f, source = gameObject, byPlayer = true });
                else if (d is not null && !fromPlayer && hit.collider.GetComponentInParent<EnemyBase>()) { transform.position += step; return; }
                AudioManager.SfxAt(hitSound, hit.point, 0.8f);
                Fx.Puff(hit.point, new Color(0.7f, 0.6f, 0.4f), 0.4f);
                Destroy(gameObject);
                return;
            }
            transform.position += step;
            if (velocity.sqrMagnitude > 0.01f) transform.rotation = Quaternion.LookRotation(velocity);
        }

        public static Projectile Spawn(Vector3 pos, Vector3 vel, bool fromPlayer, GameObject owner, int damage = 1, string model = null, Color? glow = null)
        {
            var go = model != null ? Art.Spawn(model) : null;
            if (!go)
            {
                go = Prim.Sphere(null, Vector3.zero, 0.12f, Art.Mat(fromPlayer ? "Seed" : "EnemySpit"));
            }
            go.transform.position = pos;
            foreach (var c in go.GetComponentsInChildren<Collider>()) Object.Destroy(c);
            var p = go.AddComponent<Projectile>();
            p.velocity = vel; p.fromPlayer = fromPlayer; p.owner = owner; p.damage = damage;
            if (glow.HasValue) Fx.Glow(go.transform, glow.Value, 0.6f);
            return p;
        }
    }
}
