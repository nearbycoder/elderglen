using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    /// <summary>Wren's model, animation, props, flashes, trails, footsteps and voice.</summary>
    public class PlayerVisual : MonoBehaviour
    {
        PlayerController pc;
        Transform model;
        AnimDriver anim;
        Animator animator;
        Transform sockWeapon, sockShield, sockBack, sockSheath, sockHead;
        GameObject sword, sheath, shield, ember, emberFire;
        TrailRenderer trail;
        Transform swordTip;
        SkinnedMeshRenderer face;
        int blinkIndex = -1;
        float blinkTimer = 2f, blinkT = -1;
        Renderer[] renderers;
        MaterialPropertyBlock mpb;
        float flashUntil;
        float stepAccum;
        float charge;
        Light chargeLight;
        bool drawn;
        // the props' import rotation (their axis conversion lives on the model root): "identity" in a socket means this
        Quaternion emberRot = Quaternion.identity, swordRot = Quaternion.identity, sheathRot = Quaternion.identity, shieldRot = Quaternion.identity;
        bool hasShield, hasSword;
        // placeholder rig
        Transform phHips, phLegL, phLegR, phArmL, phArmR, phBody;
        float phPhase;
        string locoName;
        string oneShot;
        float oneShotEnd;

        public bool HasRealModel => anim != null;
        public bool HasClip(string n) => anim != null && anim.Has(n);
        public Vector3 HandPoint => sockWeapon ? sockWeapon.position : transform.position + transform.right * 0.3f + Vector3.up * 0.9f;

        static readonly Dictionary<string, string[]> Fallbacks = new()
        {
            ["idle_alert"] = new[] { "idle" }, ["walk_back"] = new[] { "walk" }, ["strafe_left"] = new[] { "walk" }, ["strafe_right"] = new[] { "walk" },
            ["shield_walk"] = new[] { "shield_hold", "walk" }, ["shield_hold"] = new[] { "idle_alert", "idle" }, ["spin_charge"] = new[] { "idle_alert", "idle" },
            ["sidehop_left"] = new[] { "roll" }, ["sidehop_right"] = new[] { "roll" }, ["backflip"] = new[] { "roll" },
            ["jump_attack"] = new[] { "slash_3", "slash_1" }, ["thrust"] = new[] { "slash_1" }, ["slash_2"] = new[] { "slash_1" }, ["slash_3"] = new[] { "slash_1" },
            ["spin_attack"] = new[] { "slash_3", "slash_1" }, ["fall"] = new[] { "jump", "idle" }, ["land"] = new[] { "idle" }, ["knockback"] = new[] { "hurt" },
            ["ladder_climb"] = new[] { "climb_up", "idle" }, ["swim"] = new[] { "walk" }, ["play_pipe"] = new[] { "idle" }, ["aim"] = new[] { "idle_alert", "idle" },
            ["item_get"] = new[] { "idle" }, ["open_chest"] = new[] { "idle" }, ["push"] = new[] { "walk" }, ["shield_hit"] = new[] { "hurt" },
        };

        void Awake()
        {
            pc = GetComponent<PlayerController>();
            mpb = new MaterialPropertyBlock();
            Build();
        }

        void Build()
        {
            var m = Art.Spawn("Wren", transform);
            if (m)
            {
                model = m.transform;
                model.localPosition = Vector3.zero;
                model.localRotation = Quaternion.identity;
                animator = m.GetComponentInChildren<Animator>();
                if (!animator) animator = m.AddComponent<Animator>();
                animator.applyRootMotion = false;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                anim = new AnimDriver(animator, Art.Clips("Wren"), "Wren");
                sockWeapon = Find(model, "socket_weapon");
                sockShield = Find(model, "socket_shield");
                sockBack = Find(model, "socket_back");
                sockSheath = Find(model, "socket_sheath");
                sockHead = Find(model, "socket_head_top");
                foreach (var smr in m.GetComponentsInChildren<SkinnedMeshRenderer>())
                {
                    smr.updateWhenOffscreen = true;
                    if (smr.sharedMesh && smr.sharedMesh.GetBlendShapeIndex("blink") >= 0) { face = smr; blinkIndex = smr.sharedMesh.GetBlendShapeIndex("blink"); }
                }
                foreach (var c in m.GetComponentsInChildren<Collider>()) Destroy(c);
                anim.Play("idle", 0f);
            }
            else BuildPlaceholder();

            if (!sockWeapon) sockWeapon = phArmR ? phArmR.Find("hand") : transform;
            if (!sockShield) sockShield = phArmL ? phArmL.Find("hand") : transform;
            if (!sockBack) sockBack = phBody ? phBody : transform;
            RefreshProps();
            renderers = GetComponentsInChildren<Renderer>(true);

            chargeLight = new GameObject("ChargeLight").AddComponent<Light>();
            chargeLight.transform.SetParent(transform, false);
            chargeLight.transform.localPosition = new Vector3(0, 1, 0.4f);
            chargeLight.type = LightType.Point;
            chargeLight.range = 4f;
            chargeLight.color = new Color(0.6f, 0.85f, 1f);
            chargeLight.intensity = 0;
            chargeLight.shadows = LightShadows.None;
        }

        static Transform Find(Transform root, string name)
        {
            foreach (var t in root.GetComponentsInChildren<Transform>(true)) if (t.name == name) return t;
            return null;
        }

        /// <summary>Show the sword/shield props the hero owns, on the back or in hand.</summary>
        public void RefreshProps()
        {
            var save = Game.Save;
            hasSword = save != null && save.Has(ItemId.Wayblade);
            hasShield = save != null && save.Has(ItemId.BarkShield);
            if (hasSword && !sword)
            {
                sword = Art.Spawn("Wayblade") ?? PlaceholderSword();
                swordRot = sword.transform.localRotation;
                StripColliders(sword);
                sheath = Art.Spawn("Sheath");
                if (sheath) { sheathRot = sheath.transform.localRotation; StripColliders(sheath); }
                swordTip = new GameObject("Tip").transform;
                swordTip.SetParent(sword.transform, false);
                swordTip.localPosition = new Vector3(0, 0.62f, 0);
                var tipBase = new GameObject("TrailBase").transform;
                tipBase.SetParent(sword.transform, false);
                tipBase.localPosition = new Vector3(0, 0.38f, 0);
                trail = swordTip.gameObject.AddComponent<TrailRenderer>();
                trail.time = 0.12f;
                trail.minVertexDistance = 0.02f;
                trail.widthMultiplier = 0.32f;
                trail.widthCurve = new AnimationCurve(new Keyframe(0, 1), new Keyframe(1, 0.1f));
                trail.colorGradient = Grad(new Color(1f, 1f, 0.95f, 0.55f), new Color(0.6f, 0.85f, 1f, 0f));
                trail.material = Art.Mat("FxAdditive");
                trail.emitting = false;
                trail.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            if (hasShield && !shield)
            {
                shield = Art.Spawn("BarkShield") ?? PlaceholderShield();
                shieldRot = shield.transform.localRotation;
                StripColliders(shield);
            }
            Attach();
            renderers = GetComponentsInChildren<Renderer>(true);
        }

        static void StripColliders(GameObject g) { foreach (var c in g.GetComponentsInChildren<Collider>()) Destroy(c); }

        static Gradient Grad(Color a, Color b)
        {
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(a, 0), new GradientColorKey(b, 1) }, new[] { new GradientAlphaKey(a.a, 0), new GradientAlphaKey(b.a, 1) });
            return g;
        }

        void Attach()
        {
            if (sword)
            {
                Transform parent = drawn ? sockWeapon : (sheath ? sheath.transform : sockBack);
                sword.transform.SetParent(parent, false);
                if (drawn) { sword.transform.localPosition = Vector3.zero; sword.transform.localRotation = swordRot; }
                // inside the sheath: undo the sheath's own import rotation, then apply the sword's
                else if (sheath) { sword.transform.localPosition = Vector3.zero; sword.transform.localRotation = Quaternion.Inverse(sheathRot) * swordRot; }
                else { sword.transform.localPosition = new Vector3(0.1f, 0.1f, -0.16f); sword.transform.localRotation = Quaternion.Euler(0, 0, 145); }
                sword.transform.localScale = Vector3.one;
            }
            if (sheath)
            {
                // the rig's socket_sheath carries the scabbard diagonally across the back (hilt by the right shoulder);
                // the sheath's pivot is the sheathed sword's grip, so everything sits at identity
                sheath.transform.SetParent(sockSheath ? sockSheath : sockBack, false);
                sheath.transform.localPosition = Vector3.zero;
                sheath.transform.localRotation = sheathRot;
            }
            if (shield)
            {
                bool inHand = drawn || pc.ShieldUp;
                shield.transform.SetParent(inHand ? sockShield : sockBack, false);
                shield.transform.localPosition = inHand || HasRealModel ? Vector3.zero : new Vector3(0, 0.25f, -0.2f);
                shield.transform.localRotation = inHand || HasRealModel ? shieldRot : Quaternion.Euler(0, 180, 0);
            }
        }

        public void SetDrawn(bool d)
        {
            drawn = d;
            Attach();
            if (d) AudioManager.SfxAt("shield_raise", transform.position, 0.5f, 1.4f);
        }

        public void ShieldUp(bool up) => Attach();

        // ------------------------------------------------------------------ animation API
        public void Loco(string n, float speed, float fade = 0.2f)
        {
            if (oneShot != null && Time.time < oneShotEnd) return;
            oneShot = null;
            locoName = n;
            if (anim != null)
            {
                string r = Resolve(n);
                if (r == null) return;
                if (anim.CurrentName != r) anim.Play(r, fade, Mathf.Max(speed, 0.05f), false);
                else anim.SetSpeed(Mathf.Max(speed, 0.0f));
            }
        }

        public void Play(string n, float fade = 0.1f, float speed = 1f)
        {
            locoName = null;
            if (anim != null)
            {
                string r = Resolve(n);
                if (r == null) return;
                anim.Play(r, fade, speed, true);
                oneShot = r;
                oneShotEnd = Time.time + anim.Length(r) / Mathf.Max(speed, 0.01f) * 0.92f;
                if (anim.Length(r) <= 0) oneShot = null;
            }
            else { oneShot = n; oneShotEnd = Time.time + 0.4f; }
        }

        /// <summary>Release any one-shot so locomotion takes over immediately.</summary>
        public void ClearOneShot() { oneShot = null; }

        string Resolve(string n)
        {
            if (anim.Has(n)) return n;
            if (Fallbacks.TryGetValue(n, out var list)) foreach (var f in list) if (anim.Has(f)) return f;
            return anim.Has("idle") ? "idle" : null;
        }

        float dbg;
        bool hiddenByCam;
        public void Tick(float dt)
        {
            anim?.Update(dt);
            if (Capture.Active && anim != null && (dbg -= dt) <= 0) { dbg = 3f; Debug.Log("[EG] anim " + anim.Debug()); }
            if (anim == null) TickPlaceholder(dt);

            // blink
            if (face)
            {
                blinkTimer -= dt;
                if (blinkTimer <= 0 && blinkT < 0) { blinkT = 0; blinkTimer = Random.Range(2f, 5f); }
                if (blinkT >= 0)
                {
                    blinkT += dt / 0.16f;
                    face.SetBlendShapeWeight(blinkIndex, Mathf.Sin(Mathf.Clamp01(blinkT) * Mathf.PI) * 100f);
                    if (blinkT >= 1) { blinkT = -1; face.SetBlendShapeWeight(blinkIndex, 0); }
                }
            }

            // damage flicker + flash
            bool flashing = Time.time < flashUntil;
            float f = flashing ? (Mathf.Repeat(Time.time * 14f, 1f) < 0.5f ? 0.55f : 0f) : 0f;
            float chargeFlash = charge >= 1f ? (Mathf.Repeat(Time.time * 6f, 1f) < 0.5f ? 0.25f : 0.08f) : 0f;
            mpb.SetColor("_FlashColor", flashing ? new Color(1f, 0.25f, 0.2f, f) : new Color(0.7f, 0.9f, 1f, chargeFlash));
            if (renderers != null) foreach (var r in renderers) if (r && !(r is TrailRenderer) && !(r is ParticleSystemRenderer)) r.SetPropertyBlock(mpb);

            chargeLight.intensity = Mathf.MoveTowards(chargeLight.intensity, charge * (charge >= 1 ? 3.5f : 1.5f), dt * 10f);

            // hide the hero if the camera gets squeezed into him
            var cam = Game.Instance && Game.Instance.Cam ? Game.Instance.Cam.Cam : null;
            if (cam && renderers != null)
            {
                bool close = Vector3.Distance(cam.transform.position, transform.position + Vector3.up * 1.2f) < 0.75f;
                if (close != hiddenByCam)
                {
                    hiddenByCam = close;
                    foreach (var r in renderers) if (r && !(r is ParticleSystemRenderer) && !(r is TrailRenderer))
                        r.shadowCastingMode = close ? UnityEngine.Rendering.ShadowCastingMode.ShadowsOnly : UnityEngine.Rendering.ShadowCastingMode.On;
                }
            }

            // footsteps
            float sp = pc.PlanarVelocity.magnitude;
            if (pc.Grounded && sp > 0.8f && (pc.Current == PlayerController.State.Normal || pc.Current == PlayerController.State.Shielding))
            {
                stepAccum += sp * dt;
                float stride = sp > 4f ? 1.15f : 0.7f;
                if (stepAccum > stride)
                {
                    stepAccum = 0;
                    if (Time.time < pc.WadeUntil)
                    {
                        AudioManager.SfxAt("water_splash", transform.position, sp > 4f ? 0.3f : 0.18f, 1.4f);
                        Fx.Ripple(new Vector3(transform.position.x, pc.WaterSurface + 0.02f, transform.position.z));
                    }
                    else AudioManager.SfxAt("step_" + SurfaceUnder().ToString().ToLower(), transform.position, sp > 4f ? 0.55f : 0.35f);
                    if (sp > 5f && SurfaceUnder() == Surface.Dirt) Fx.Dust(transform.position, 0.15f);
                }
            }
        }

        Surface SurfaceUnder()
        {
            if (Physics.Raycast(transform.position + Vector3.up * 0.3f, Vector3.down, out var h, 1f, Layers.GroundMask, QueryTriggerInteraction.Ignore))
            {
                var tag = h.collider.GetComponentInParent<SurfaceTag>();
                if (tag) return tag.surface == Surface.Dirt ? Surface.Grass : tag.surface;
            }
            return Surface.Grass;
        }

        public void Flash(float seconds) => flashUntil = Time.time + seconds;

        public void SetCharge(float k)
        {
            if (k >= 1f && charge < 1f) { AudioManager.SfxAt("sling_draw", transform.position, 0.7f, 1.6f); Fx.Spark(HandPoint, new Color(0.7f, 0.9f, 1f)); }
            charge = k;
        }

        public void Trail(bool on) { if (trail) { trail.emitting = on; if (on) trail.Clear(); } }

        public void Voice(string id, float chance)
        {
            if (Random.value <= chance) AudioManager.SfxAt(id, transform.position + Vector3.up, 0.8f);
        }
        public void Voice(string id) => Voice(id, 1f);

        public void HoldEmber(bool on)
        {
            if (on && !ember)
            {
                ember = Art.Spawn("EmberBranch") ?? Prim.Cylinder(null, Vector3.zero, 0.03f, 0.7f, Art.Mat("Bark"));
                emberRot = ember.transform.localRotation;
                StripColliders(ember);
            }
            if (ember)
            {
                ember.SetActive(on);
                ember.transform.SetParent(sockWeapon, false);
                ember.transform.localPosition = Vector3.zero;
                ember.transform.localRotation = emberRot;
            }
            if (sword) sword.SetActive(!on);
            renderers = GetComponentsInChildren<Renderer>(true);
        }

        public void EmberFire(bool on)
        {
            if (on && !emberFire && ember)
            {
                emberFire = Fx.Fire(ember.transform, new Vector3(0, 0.68f, 0), 0.5f);
            }
            if (emberFire) emberFire.SetActive(on);
        }

        // ------------------------------------------------------------------ placeholder (until the Blender hero is delivered)
        void BuildPlaceholder()
        {
            var root = new GameObject("Placeholder").transform;
            root.SetParent(transform, false);
            model = root;
            var skin = Art.Mat("Skin"); var tunic = Art.Mat("Tunic"); var leather = Art.Mat("Leather"); var hair = Art.Mat("Hair"); var cloth = Art.Mat("Cloth");
            phHips = Node(root, "hips", new Vector3(0, 0.78f, 0));
            phBody = Node(phHips, "body", Vector3.zero);
            Prim.Mesh(phBody, new MeshBuilder().Cylinder(new Vector3(0, -0.12f, 0), 0.27f, 0.62f, 18, 0.17f), tunic);   // tunic
            Prim.Mesh(phBody, new MeshBuilder().Cylinder(new Vector3(0, 0.0f, 0), 0.2f, 0.07f, 18), leather);           // belt
            Prim.Mesh(phBody, new MeshBuilder().Cylinder(new Vector3(0, 0.42f, 0), 0.26f, 0.1f, 18, 0.12f), Art.Mat("Mantle")); // mantle
            var head = Node(phBody, "head", new Vector3(0, 0.66f, 0));
            Prim.Mesh(head, new MeshBuilder().Sphere(Vector3.zero, new Vector3(0.15f, 0.17f, 0.155f)), skin);
            Prim.Mesh(head, new MeshBuilder().Sphere(new Vector3(0, 0.05f, -0.02f), new Vector3(0.165f, 0.15f, 0.165f)), hair);
            Prim.Mesh(head, new MeshBuilder().Sphere(new Vector3(0.055f, 0.0f, 0.135f), new Vector3(0.025f, 0.03f, 0.02f)), Art.Mat("Eye"));
            Prim.Mesh(head, new MeshBuilder().Sphere(new Vector3(-0.055f, 0.0f, 0.135f), new Vector3(0.025f, 0.03f, 0.02f)), Art.Mat("Eye"));
            phLegL = Limb(phHips, "legL", new Vector3(-0.1f, -0.05f, 0), 0.075f, 0.74f, cloth, leather);
            phLegR = Limb(phHips, "legR", new Vector3(0.1f, -0.05f, 0), 0.075f, 0.74f, cloth, leather);
            phArmL = Limb(phBody, "armL", new Vector3(-0.27f, 0.45f, 0), 0.055f, 0.56f, Art.Mat("Linen"), skin);
            phArmR = Limb(phBody, "armR", new Vector3(0.27f, 0.45f, 0), 0.055f, 0.56f, Art.Mat("Linen"), skin);
        }

        static Transform Node(Transform parent, string n, Vector3 p)
        {
            var t = new GameObject(n).transform;
            t.SetParent(parent, false);
            t.localPosition = p;
            return t;
        }

        static Transform Limb(Transform parent, string n, Vector3 p, float r, float len, Material upper, Material lower)
        {
            var t = Node(parent, n, p);
            Prim.Mesh(t, new MeshBuilder().Cylinder(new Vector3(0, -len * 0.5f, 0), r * 0.9f, len * 0.5f, 10, r), upper);
            Prim.Mesh(t, new MeshBuilder().Cylinder(new Vector3(0, -len, 0), r * 1.1f, len * 0.5f, 10, r * 0.9f), lower);
            var hand = Node(t, "hand", new Vector3(0, -len, 0.02f));
            hand.localRotation = Quaternion.Euler(90, 0, 0);
            return t;
        }

        void TickPlaceholder(float dt)
        {
            if (!phHips) return;
            float sp = pc.PlanarVelocity.magnitude;
            phPhase += dt * (2f + sp * 1.6f);
            float sw = Mathf.Clamp01(sp / 5f);
            float s = Mathf.Sin(phPhase);
            phLegL.localRotation = Quaternion.Euler(s * 40f * sw, 0, 0);
            phLegR.localRotation = Quaternion.Euler(-s * 40f * sw, 0, 0);
            phHips.localPosition = new Vector3(0, 0.78f + Mathf.Abs(Mathf.Cos(phPhase)) * 0.05f * sw + Mathf.Sin(Time.time * 2f) * 0.008f, 0);
            phBody.localRotation = Quaternion.Euler(8f * sw, 0, 0);
            bool attacking = pc.Current == PlayerController.State.Attack;
            phArmL.localRotation = Quaternion.Euler(pc.ShieldUp ? -80 : -s * 35f * sw, 0, pc.ShieldUp ? 30 : 6);
            if (attacking)
            {
                float k = Mathf.Repeat(Time.time * 3f, 1f);
                phArmR.localRotation = Quaternion.Euler(-90 + Mathf.Sin(k * Mathf.PI) * 40, -60 + k * 120, 0);
            }
            else phArmR.localRotation = Quaternion.Euler(drawn ? -35 : s * 35f * sw, 0, -6);
            if (pc.Current == PlayerController.State.Roll)
                model.localRotation = Quaternion.Euler(Mathf.Repeat(Time.time * 700f, 360f), 0, 0);
            else model.localRotation = Quaternion.identity;
        }

        GameObject PlaceholderSword()
        {
            var g = new GameObject("SwordPH");
            Prim.Mesh(g.transform, new MeshBuilder().Box(new Vector3(0, 0.4f, 0), new Vector3(0.05f, 0.62f, 0.012f)), Art.Mat("Steel"));
            Prim.Mesh(g.transform, new MeshBuilder().Box(new Vector3(0, 0.07f, 0), new Vector3(0.18f, 0.03f, 0.04f)), Art.Mat("Brass"));
            Prim.Mesh(g.transform, new MeshBuilder().Cylinder(new Vector3(0, -0.09f, 0), 0.018f, 0.15f, 8), Art.Mat("Leather"));
            return g;
        }

        GameObject PlaceholderShield()
        {
            var g = new GameObject("ShieldPH");
            var mb = new MeshBuilder();
            mb.matrix = Matrix4x4.Rotate(Quaternion.Euler(90, 0, 0));
            mb.Cylinder(new Vector3(0, 0.0f, 0), 0.27f, 0.05f, 20);
            Prim.Mesh(g.transform, mb, Art.Mat("Wood"));
            return g;
        }

        void OnDestroy() => anim?.Destroy();
    }
}
