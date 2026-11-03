using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    public partial class PlayerController
    {
        class AttackDef
        {
            public string anim; public float dur, a0, a1, yaw0, yaw1, reach = 1.6f, height = 0.95f, lunge = 2.2f;
            public int damage = 1; public HitKind kind = HitKind.Slash; public float comboOpen = 0.2f; public float knock = 4f;
            public bool line; // thrust: straight line instead of an arc
        }

        static readonly Dictionary<string, AttackDef> Attacks = new()
        {
            ["slash_1"] = new AttackDef { anim = "slash_1", dur = 0.42f, a0 = 0.09f, a1 = 0.2f, yaw0 = 75, yaw1 = -65, comboOpen = 0.16f },
            ["slash_2"] = new AttackDef { anim = "slash_2", dur = 0.42f, a0 = 0.09f, a1 = 0.2f, yaw0 = -70, yaw1 = 70, comboOpen = 0.16f },
            ["slash_3"] = new AttackDef { anim = "slash_3", dur = 0.6f, a0 = 0.16f, a1 = 0.3f, yaw0 = 90, yaw1 = -100, damage = 2, knock = 7f, lunge = 3.2f, comboOpen = 99f, reach = 1.8f },
            ["thrust"] = new AttackDef { anim = "thrust", dur = 0.4f, a0 = 0.1f, a1 = 0.22f, yaw0 = 0, yaw1 = 0, line = true, reach = 2.0f, kind = HitKind.Thrust, lunge = 3.6f, comboOpen = 0.2f },
            ["slash_l"] = new AttackDef { anim = "slash_1", dur = 0.42f, a0 = 0.09f, a1 = 0.2f, yaw0 = 80, yaw1 = -40, comboOpen = 0.18f },
            ["slash_r"] = new AttackDef { anim = "slash_2", dur = 0.42f, a0 = 0.09f, a1 = 0.2f, yaw0 = -80, yaw1 = 40, comboOpen = 0.18f },
            ["jump_attack"] = new AttackDef { anim = "jump_attack", dur = 0.85f, a0 = 0.42f, a1 = 0.58f, yaw0 = 20, yaw1 = -20, damage = 2, kind = HitKind.Jump, knock = 6f, lunge = 0, comboOpen = 99f, reach = 1.9f, height = 0.6f },
            ["spin_attack"] = new AttackDef { anim = "spin_attack", dur = 0.7f, a0 = 0.06f, a1 = 0.42f, yaw0 = 180, yaw1 = -200, damage = 2, kind = HitKind.Spin, knock = 8f, lunge = 0.6f, comboOpen = 99f, reach = 2.1f },
            ["ember_swing"] = new AttackDef { anim = "slash_1", dur = 0.45f, a0 = 0.09f, a1 = 0.22f, yaw0 = 70, yaw1 = -60, kind = HitKind.Fire, comboOpen = 99f, reach = 1.5f },
        };

        AttackDef attack;
        readonly HashSet<Object> hitThisSwing = new();
        bool queuedCombo;
        int comboIndex;
        bool charging;
        float chargeTime;
        bool clanged;
        Vector3 jumpFrom, jumpTo;

        bool HandleCombatInput()
        {
            bool hasSword = Game.Save.Has(ItemId.Wayblade);
            if (carryingEmber && GameInput.Pressed(GameInput.Attack)) { StartAttack("ember_swing"); return true; }
            if (!hasSword) return false;

            if (charging)
            {
                chargeTime += Time.deltaTime;
                Vis.SetCharge(Mathf.Clamp01(chargeTime / 0.9f));
                if (!GameInput.Held(GameInput.Attack))
                {
                    charging = false;
                    Vis.SetCharge(0);
                    if (chargeTime > 0.9f) { StartAttack("spin_attack"); return true; }
                }
                return false;
            }

            if (GameInput.Pressed(GameInput.Attack) || Capture.ForceAttack)
            {
                Capture.ForceAttack = false;
                if (Target.Locked)
                {
                    Vector3 local = transform.InverseTransformDirection(moveWorld);
                    if (local.z > 0.5f) StartAttack("thrust");
                    else if (local.x < -0.5f) StartAttack("slash_l");
                    else if (local.x > 0.5f) StartAttack("slash_r");
                    else StartAttack(comboIndex % 2 == 0 ? "slash_1" : "slash_2");
                }
                else StartAttack("slash_1");
                return true;
            }
            return false;
        }

        void StartAttack(string id)
        {
            if (!Attacks.TryGetValue(id, out var a)) return;
            if (id != "ember_swing") Draw();
            attack = a;
            hitThisSwing.Clear();
            queuedCombo = false;
            clanged = false;
            SetState(State.Attack);
            float speed = 1f;
            Vis.Play(a.anim, 0.06f, speed);
            Vis.Trail(id != "thrust" && id != "ember_swing");
            if (id == "spin_attack")
            {
                AudioManager.SfxAt("spin_attack", transform.position);
                Vis.Voice("hero_attack", 1f);
                GameInput.Rumble(0.3f, 0.6f, 0.25f);
            }
            else
            {
                AudioManager.SfxAt(id == "slash_3" ? "swing_heavy" : "swing", transform.position, 0.9f);
                if (id == "slash_3" || id == "jump_attack" || Random.value < 0.3f) Vis.Voice("hero_attack", id == "slash_3" ? 1f : 0.6f);
            }
            if (id == "jump_attack")
            {
                jumpFrom = transform.position;
                Vector3 tp = Target.Current ? Target.Current.transform.position : transform.position + transform.forward * 3f;
                Vector3 d = tp - jumpFrom; d.y = 0;
                float len = Mathf.Clamp(d.magnitude - 1.3f, 0, 4.5f);
                jumpTo = jumpFrom + d.normalized * len;
                AudioManager.SfxAt("jump", transform.position);
            }
            comboIndex++;
        }

        void UpdateAttack(float dt)
        {
            var a = attack;
            float t = stateTime;

            // queue the next swing during the combo window
            if (GameInput.Pressed(GameInput.Attack) && t > a.comboOpen * 0.5f) queuedCombo = true;

            // move: lunge early in the swing
            if (attack == Attacks["jump_attack"])
            {
                float k = Mathf.Clamp01(t / 0.55f);
                Vector3 p = Vector3.Lerp(jumpFrom, jumpTo, Mathf.SmoothStep(0, 1, k));
                p.y = jumpFrom.y + Mathf.Sin(k * Mathf.PI) * 1.1f;
                Cc.Move(p - transform.position);
                if (k >= 1f && t < 0.6f && !jumpLanded) { jumpLanded = true; Fx.Dust(transform.position, 0.8f); AudioManager.SfxAt("land", transform.position); GameInput.Rumble(0.5f, 0.3f, 0.15f); }
            }
            else
            {
                float lunge = t < 0.16f ? a.lunge : 0f;
                Vector3 fwd = transform.forward;
                // track the stick a little at the start (not while locked)
                if (t < 0.08f && !Target.Locked && moveWorld.sqrMagnitude > 0.2f)
                    transform.rotation = Quaternion.RotateTowards(transform.rotation, Quaternion.LookRotation(moveWorld), 720f * dt);
                planar = Vector3.MoveTowards(planar, fwd * lunge, 40f * dt);
                MoveCharacter(dt, false);
            }

            // hits during the active window
            if (t >= a.a0 && t <= a.a1 + dt) SweepHits(a, Mathf.InverseLerp(a.a0, a.a1, t));
            if (t > a.a1) Vis.Trail(false);

            // chain
            if (t >= a.comboOpen && t < a.dur && queuedCombo)
            {
                if (a == Attacks["slash_1"] || a == Attacks["slash_l"]) { StartAttack(Target.Locked ? "slash_r" : "slash_2"); return; }
                if (a == Attacks["slash_2"] || a == Attacks["slash_r"]) { StartAttack("slash_3"); return; }
                if (a == Attacks["thrust"]) { StartAttack("thrust"); return; }
            }

            if (t >= a.dur)
            {
                jumpLanded = false;
                SetState(State.Normal);
                // holding B after a swing begins charging a spin
                if (GameInput.Held(GameInput.Attack) && a.kind != HitKind.Spin && a.kind != HitKind.Fire) { charging = true; chargeTime = 0; }
                if (a.kind == HitKind.Spin || a == Attacks["slash_3"]) comboIndex = 0;
            }
        }
        bool jumpLanded;

        void SweepHits(AttackDef a, float k)
        {
            Vector3 origin = transform.position + Vector3.up * a.height;
            int steps = a.line ? 1 : 3;
            for (int s = 0; s < steps; s++)
            {
                float kk = Mathf.Clamp01(k + s * 0.08f);
                Vector3 dir = a.line ? transform.forward : Quaternion.Euler(0, Mathf.Lerp(a.yaw0, a.yaw1, kk), 0) * transform.forward;
                for (float r = 0.45f; r <= a.reach; r += 0.38f)
                {
                    Vector3 p = origin + dir * r;
                    var cols = Physics.OverlapSphere(p, 0.36f, Layers.WorldMask | (1 << Layers.Enemy) | (1 << Layers.Hitbox), QueryTriggerInteraction.Collide);
                    foreach (var c in cols)
                    {
                        if (c.transform.IsChildOf(transform)) continue;
                        var d = c.GetComponentInParent<IDamageable>();
                        if (d != null)
                        {
                            var key = d as Object;
                            if (key == null || hitThisSwing.Contains(key)) continue;
                            hitThisSwing.Add(key);
                            bool landed = d.TakeHit(new HitInfo
                            {
                                damage = a.damage, kind = a.kind, point = c.ClosestPoint(origin), from = transform.position,
                                knockback = a.knock, source = gameObject, byPlayer = true,
                            });
                            if (landed && c.GetComponentInParent<EnemyBase>())
                            {
                                Game.Instance.Hitstop(a.kind == HitKind.Spin || a.damage > 1 ? 0.09f : 0.055f);
                                GameInput.Rumble(0.35f, 0.5f, 0.1f);
                                Game.Instance.Cam.Shake(a.damage > 1 ? 0.18f : 0.1f);
                            }
                        }
                        else if (!clanged && !c.isTrigger && r > 0.8f && c.gameObject.layer == Layers.Default)
                        {
                            // blade meets a wall: sparks and a clang (stone) or a thunk (wood)
                            var tag = c.GetComponentInParent<SurfaceTag>();
                            if (tag && (tag.surface == Surface.Stone || tag.surface == Surface.Wood))
                            {
                                clanged = true;
                                Vector3 hp = c.ClosestPoint(p);
                                AudioManager.SfxAt(tag.surface == Surface.Stone ? "sword_hit_stone" : "sword_hit_wood", hp, 0.8f);
                                if (tag.surface == Surface.Stone) Fx.Spark(hp, new Color(1f, 0.8f, 0.4f));
                                GameInput.Rumble(0.2f, 0.3f, 0.07f);
                            }
                        }
                    }
                }
            }
        }

        public void Draw()
        {
            if (SwordDrawn || !Game.Save.Has(ItemId.Wayblade)) return;
            SwordDrawn = true;
            Vis.SetDrawn(true);
        }

        public void Sheathe()
        {
            if (!SwordDrawn) return;
            SwordDrawn = false;
            Vis.SetDrawn(false);
            AudioManager.SfxAt("shield_raise", transform.position, 0.4f, 1.3f);
        }

        // ------------------------------------------------------------------ evasion
        void StartRoll()
        {
            SetState(State.Roll);
            Vector3 dir = moveWorld.sqrMagnitude > 0.05f ? moveWorld.normalized : transform.forward;
            transform.rotation = Quaternion.LookRotation(dir);
            planar = dir * 8.6f;
            Vis.Play("roll", 0.05f, 1.1f);
            AudioManager.SfxAt("roll", transform.position);
            charging = false;
        }

        void UpdateRoll(float dt)
        {
            float k = stateTime / 0.55f;
            planar = transform.forward * Mathf.Lerp(8.6f, 3.2f, k);
            // a roll into a wall bonks you
            if (Physics.SphereCast(transform.position + Vector3.up * 0.5f, 0.25f, transform.forward, out var hit, Radius + 0.2f, Layers.WorldMask, QueryTriggerInteraction.Ignore)
                && Vector3.Angle(-hit.normal, transform.forward) < 30f && stateTime > 0.08f && hit.normal.y < 0.5f)
            {
                var hitTarget = hit.collider.GetComponentInParent<IBonkable>();
                hitTarget?.Bonk(this);
                planar = -transform.forward * 2.5f;
                Game.Instance.Cam.Shake(0.15f);
                AudioManager.SfxAt("land", transform.position, 1f, 0.8f);
                GameInput.Rumble(0.6f, 0.2f, 0.12f);
                StartBusy(0.45f, "shield_hit", 0.05f);
                return;
            }
            MoveCharacter(dt, true);
            if (state != State.Roll) return;
            if (stateTime >= 0.55f) { SetState(State.Normal); planar *= 0.6f; }
        }

        void StartHop(bool back, int side)
        {
            SetState(back ? State.Backflip : State.Sidehop);
            vy = back ? 6.4f : 4.8f;
            Vector3 dir = back ? -transform.forward : transform.right * side;
            planar = dir * (back ? 5.2f : 7.2f);
            Vis.Play(back ? "backflip" : side < 0 ? "sidehop_left" : "sidehop_right", 0.05f);
            AudioManager.SfxAt("jump", transform.position, 0.8f);
            Grounded = false;
        }

        void UpdateHop(float dt)
        {
            vy -= Gravity * dt;
            var flags = Cc.Move((planar + Vector3.up * vy) * dt);
            if (Target.Locked)
            {
                Vector3 to = Target.FacingDirection(this);
                if (to.sqrMagnitude > 0.001f) transform.rotation = Quaternion.LookRotation(to);
            }
            if (stateTime > 0.15f && ((flags & CollisionFlags.Below) != 0 || GroundProbe(0.05f)))
            {
                Grounded = true; vy = -4f;
                planar *= 0.3f;
                AudioManager.SfxAt("land", transform.position, 0.5f);
                SetState(State.Normal);
            }
        }

        // ------------------------------------------------------------------ taking damage
        public bool TakeHit(HitInfo hit)
        {
            if (state == State.Dead) return false;
            if (Time.time < invulnUntil || Capture.GodMode) return false;
            if (hit.kind != HitKind.Fall && hit.kind != HitKind.Fire && hit.kind != HitKind.Explosion && ShieldBlocks(hit.from))
            {
                AudioManager.SfxAt("shield_block", transform.position + transform.forward * 0.5f + Vector3.up);
                Fx.Spark(transform.position + transform.forward * 0.5f + Vector3.up, new Color(1f, 0.9f, 0.6f));
                Vector3 back = transform.position - hit.from; back.y = 0;
                planar = back.normalized * Mathf.Min(hit.knockback, 4f);
                Vis.Play("shield_hit", 0.03f);
                GameInput.Rumble(0.4f, 0.4f, 0.1f);
                Game.Instance.Hitstop(0.05f);
                return false;
            }
            Damage(hit.damage, hit.from, hit.knockback, true);
            return true;
        }

        public void Damage(int quarters, Vector3 from, float knockback, bool stagger)
        {
            if (state == State.Dead) return;
            var save = Game.Save;
            save.health = Mathf.Max(0, save.health - quarters);
            invulnUntil = Time.time + 1.3f;
            Vis.Flash(1.3f);
            Vis.Voice("hero_hurt", 1f);
            PostFX.Instance?.HurtPulse();
            GameInput.Rumble(0.7f, 0.5f, 0.2f);
            Game.Instance.Cam.Shake(0.2f);
            Game.Instance.Hitstop(0.07f);
            charging = false; Vis.SetCharge(0);
            ShieldUp = false; Vis.ShieldUp(false);
            if (save.health <= 0)
            {
                Die();
                return;
            }
            if (stagger)
            {
                Vector3 back = transform.position - from; back.y = 0;
                if (back.sqrMagnitude < 0.01f) back = -transform.forward;
                planar = back.normalized * Mathf.Max(3f, knockback);
                vy = knockback > 5f ? 4f : 1.5f;
                Grounded = false;
                SetState(State.Hurt);
                Vis.Play(knockback > 5f ? "knockback" : "hurt", 0.04f);
            }
        }

        void UpdateHurt(float dt)
        {
            planar = Vector3.MoveTowards(planar, Vector3.zero, 9f * dt);
            vy -= Gravity * dt;
            var flags = Cc.Move((planar + Vector3.up * vy) * dt);
            if ((flags & CollisionFlags.Below) != 0) vy = -2f;
            if (stateTime > 0.5f && ((flags & CollisionFlags.Below) != 0 || GroundProbe(0.1f))) SetState(State.Normal);
        }

        void Die()
        {
            SetState(State.Dead);
            planar = Vector3.zero;
            Vis.Play("die", 0.1f);
            Target.Release();
            Game.Instance.GameOver();
        }

        public void Heal(int quarters)
        {
            var s = Game.Save;
            s.health = Mathf.Min(s.maxHealth, s.health + quarters);
        }
    }

    /// <summary>Things that react to being rolled into (trees drop items, crates wobble).</summary>
    public interface IBonkable { void Bonk(PlayerController p); }
}
