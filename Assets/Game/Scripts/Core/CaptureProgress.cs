using System.Collections;
using UnityEngine;

namespace Elderglen
{
    /// <summary>The "progress" tour: plays the whole slice through its real mechanics (start to ending) and
    /// reports each step. Run: -egShots dir -egTour progress</summary>
    public partial class Capture
    {
        public static Vector3 FakeWorld;
        public static bool GodMode;
        int passed, failed;

        void Check(string step, bool ok)
        {
            if (ok) passed++; else failed++;
            Debug.Log($"[EG] {(ok ? "PASS" : "FAIL")} {step}");
        }

        IEnumerator Drain(float max = 25f)
        {
            float t = 0, quiet = 0;
            yield return Wait(0.3f);
            while (t < max && quiet < 0.6f)
            {
                bool busy = UIRoot.Instance.Dialogue.Open || Game.Instance.Mode != GameMode.Playing;
                if (busy) { quiet = 0; PressSubmit(); } else quiet += 0.12f;
                yield return Wait(0.12f);
                t += 0.12f;
            }
        }

        IEnumerator Talk(string npc)
        {
            var n = FindNpc(npc);
            if (!n) { Check("find " + npc, false); yield break; }
            var p = Game.Instance.Player;
            p.Teleport(n.transform.position + n.transform.forward * 1.6f, Quaternion.LookRotation(-n.transform.forward));
            yield return Wait(0.3f);
            n.Interact(p);
            yield return Drain();
        }

        IEnumerator OpenChest(string id, string shot = null)
        {
            Chest c = null;
            foreach (var x in FindObjectsByType<Chest>(FindObjectsSortMode.None)) if (x.id == id) c = x;
            if (!c) { Check("find chest " + id, false); yield break; }
            var p = Game.Instance.Player;
            p.Teleport(c.transform.position + c.transform.forward * 1.3f, Quaternion.LookRotation(-c.transform.forward));
            yield return Wait(0.3f);
            c.Interact(p);
            if (shot != null) { yield return Wait(c.big ? 3.2f : 1.6f); yield return Snap(shot); }
            yield return Drain();
            Check("chest " + id, Game.Save.Flag("chest:" + id));
        }

        /// <summary>Grab the climbable nearest to `near` and climb with the stick until off the top.</summary>
        IEnumerator Climb(Vector3 near, string label)
        {
            var p = Game.Instance.Player;
            Climbable best = null; float bd = 99;
            foreach (var c in FindObjectsByType<Climbable>(FindObjectsSortMode.None)) { float d = Vector3.Distance(c.transform.position, near); if (d < bd) { bd = d; best = c; } }
            if (!best) { Check("find climbable " + label, false); yield break; }
            p.GrabLadder(best);
            FakeMove = new Vector2(0, 1);
            float t = 0;
            while (t < 8f && p.Current != PlayerController.State.Normal) { t += Time.deltaTime; yield return null; }
            FakeMove = Vector2.zero;
            yield return Wait(0.4f);
            Check("climbed " + label, p.transform.position.y > best.Top - 0.5f);
        }

        Door FindDoor(string id) { foreach (var d in FindObjectsByType<Door>(FindObjectsSortMode.None)) if (d.id == id) return d; return null; }

        IEnumerator UseDoor(string id)
        {
            var d = FindDoor(id);
            if (!d) { Check("find door " + id, false); yield break; }
            var p = Game.Instance.Player;
            p.Teleport(d.transform.position - d.transform.forward * 1.6f, Quaternion.LookRotation(d.transform.forward));
            yield return Wait(0.2f);
            if (d.Verb(p) == null) { p.Teleport(d.transform.position + d.transform.forward * 1.6f, Quaternion.LookRotation(-d.transform.forward)); yield return Wait(0.2f); }
            d.Interact(p);
            yield return Drain(4f);
            yield return Wait(1.5f);
        }

        IEnumerator Push(PushBlock b, Vector3 dir, int times)
        {
            var p = Game.Instance.Player;
            for (int i = 0; i < times; i++)
            {
                Vector3 from = b.transform.position - dir * 1.75f;
                p.Teleport(from, Quaternion.LookRotation(dir));
                yield return Wait(0.15f);
                FakeWorld = dir;
                float t = 0;
                Vector3 start = b.transform.position;
                while (t < 2.2f && Vector3.Distance(start, b.transform.position) < 1.9f) { t += Time.deltaTime; yield return null; }
                FakeWorld = Vector3.zero;
                yield return Wait(0.8f);
            }
        }

        static Vector3 Ground(Vector3 p)
        {
            // from just above (rooms with ceilings), else from high above (open terrain)
            if (Physics.Raycast(p + Vector3.up * 0.5f, Vector3.down, out var h, 6f, Layers.GroundMask, QueryTriggerInteraction.Ignore)) return h.point + Vector3.up * 0.05f;
            if (Physics.Raycast(new Vector3(p.x, 300f, p.z), Vector3.down, out h, 600f, Layers.GroundMask, QueryTriggerInteraction.Ignore)) return h.point + Vector3.up * 0.05f;
            return p;
        }

        IEnumerator CarryFlame(Torch lit, params Vector3[] targets)
        {
            var p = Game.Instance.Player;
            p.DebugUseItem(ItemId.EmberBranch);
            yield return Wait(0.3f);
            p.Teleport(Ground(lit.FlamePoint - Vector3.forward * 0.9f), Quaternion.LookRotation(Vector3.forward));
            yield return Wait(0.2f);
            Vector3 off = lit.FlamePoint - p.EmberTip; off.y = 0;
            p.Teleport(p.transform.position + off, p.transform.rotation);
            yield return Wait(0.5f);
            Check("ember caught fire", p.EmberLit);
            foreach (var tgt in targets)
            {
                p.Teleport(Ground(tgt - Vector3.forward * 0.9f), Quaternion.LookRotation(Vector3.forward));
                yield return Wait(0.2f);
                Vector3 o2 = tgt - p.EmberTip; o2.y = 0;
                p.Teleport(p.transform.position + o2, p.transform.rotation);
                yield return Wait(0.6f);
            }
        }

        IEnumerator Progress()
        {
            var g = Game.Instance;
            var s = Game.Save;
            var p = g.Player;
            GodMode = true;
            s.items.Clear(); s.slotX = s.slotY = s.slotR = "None"; s.seeds = 0; s.glimmers = 0; s.maxHealth = 12; s.health = 12;
            p.Vis.RefreshProps();

            // ---------------- Mossbrook
            yield return Travel("mossbrook", "wren_house", 0.36f);
            yield return Talk("Ysolde");
            Check("talked to Ysolde", s.Flag("talked_ysolde"));
            yield return OpenChest("wayblade", "p_wayblade_get");
            Check("has Wayblade", s.Has(ItemId.Wayblade));
            yield return Talk("Kit");
            Check("Kit blocks without a shield", !s.Flag("gate_open"));
            s.glimmers = 45;
            yield return Talk("Pell");
            Check("bought Bark Shield", s.Has(ItemId.BarkShield) && s.glimmers == 5);
            yield return Talk("Kit");
            Check("gate open", s.Flag("gate_open"));
            yield return Snap("p_gate");
            yield return Talk("Tamsin");
            Check("Reed Pipe + Song of Dawn", s.Has(ItemId.ReedPipe) && s.songs.Contains("song_dawn"));
            yield return Climb(new Vector3(-44, 0, 6), "the lookout ladder");
            foreach (var pk in FindObjectsByType<Pickup>(FindObjectsSortMode.None))
                if (pk.flag == "hp_lookout") { FakeWorld = (pk.transform.position - g.Player.transform.position); FakeWorld.y = 0; FakeWorld.Normalize(); }
            yield return Wait(0.5f);
            FakeWorld = Vector3.zero;
            yield return Wait(2f);
            yield return Drain(8f);
            Check("heart piece on the lookout", s.Flag("hp_lookout"));

            // ---------------- Greenreach → the grove
            yield return Travel("greenreach", "from_mossbrook", 0.45f);
            yield return Walk(new Vector2(0, 1), 1.5f);
            yield return Snap("p_field");
            yield return OpenChest("field_stones");
            yield return Climb(new Vector3(-62, 0, -48), "the ruin tower vines");
            yield return Wait(2f);
            yield return Drain(8f);
            Check("heart piece on the ruin tower", s.Flag("hp_ruins"));
            Check($"three heart pieces (have {s.heartPieces}, max {s.maxHealth})", s.heartPieces == 3);
            yield return Travel("grove", "entry", 0.6f);
            var voice = FindAnyObjectByType<WardenVoice>();
            if (voice) { p.Teleport(voice.transform.position, Quaternion.LookRotation(Vector3.forward)); yield return Wait(0.3f); voice.Interact(p); yield return Drain(); }
            Check("met the Warden", s.Flag("met_warden"));
            s.emberBranches = 3; s.Give(ItemId.EmberBranch);
            Torch lit = null; foreach (var t in Torch.All) if (t.Lit) { lit = t; break; }
            var thorns = FindAnyObjectByType<Burnable>();
            if (lit && thorns) yield return CarryFlame(lit, thorns.transform.position + Vector3.up * 1.4f);
            yield return Wait(1.0f);
            yield return Snap("p_thorns_burning");
            yield return Wait(2.0f);
            Check("thorns burnt", s.Flag("burnt:grove_thorns"));

            // ---------------- Rootdeep Hollow
            yield return Travel("rootdeep", "entry", 0.5f);
            yield return OpenChest("rd_embers");
            yield return UseDoor("rd_r0");
            yield return Climb(new Vector3(-9.7f, 0, 28), "the vine wall");
            yield return OpenChest("rd_heartpiece");
            Check($"fourth heart piece makes a heart (have {s.heartPieces}, max {s.maxHealth})", s.heartPieces == 4 && s.maxHealth == 16);
            yield return UseDoor("rd_r2");
            var block = FindAnyObjectByType<PushBlock>();
            if (block)
            {
                yield return Push(block, Vector3.left, 2);
                yield return Push(block, Vector3.forward, 2);
                yield return Snap("p_block");
            }
            yield return Wait(1f);
            Check("block on the switch (bars open)", s.Flag("door:rd_r2bars"));
            yield return OpenChest("rd_key1");
            Check("small key 1", s.Keys("rootdeep") == 1);
            yield return OpenChest("rd_map");
            yield return UseDoor("rd_r3");
            Torch r3lit = null;
            foreach (var t in Torch.All) if (t.Lit && Vector3.Distance(t.transform.position, new Vector3(14, 0, 12)) < 1f) r3lit = t;
            var unlit = new System.Collections.Generic.List<Vector3>();
            foreach (var t in Torch.All) if (!t.Lit && t.group == "rd_r3torch") unlit.Add(t.FlamePoint);
            if (r3lit) yield return CarryFlame(r3lit, unlit.ToArray());
            yield return Wait(1.5f);
            Check("torches lit (bars open)", s.Flag("door:rd_r3bars"));
            yield return OpenChest("rd_compass");
            yield return UseDoor("rd_r5");
            Check("key used on the north door", s.Flag("door:rd_r5"));
            p.Teleport(new Vector3(0, 0.1f, 31.6f), Quaternion.identity);
            yield return Wait(0.2f);
            p.Teleport(new Vector3(0, 0.1f, 34.2f), Quaternion.identity);
            yield return Wait(2.5f);
            var knight = FindAnyObjectByType<Barkknight>();
            Check("Barkknight appeared", knight);
            if (knight)
            {
                yield return Snap("p_barkknight");
                float t = 0;
                while (knight && knight.Alive && t < 20f)
                {
                    knight.TakeHit(new HitInfo { damage = 1, kind = HitKind.Slash, byPlayer = true, from = knight.transform.position - knight.transform.forward * 2f, point = knight.transform.position + Vector3.up, knockback = 2 });
                    yield return Wait(0.35f); t += 0.35f;
                }
                yield return Wait(3f);
            }
            Check("Barkknight defeated", s.Flag("rd_knight"));
            yield return OpenChest("rd_sling", "p_sling_get");
            Check("has Seed Sling", s.Has(ItemId.SeedSling) && s.seeds > 0);

            // eye switch above the R3 north bars
            p.Teleport(new Vector3(23.5f, 0.1f, 23f), Quaternion.identity);
            yield return Wait(0.4f);
            p.DebugFire(new Vector3(23.5f, 4.6f, 29.7f));
            yield return Wait(1.5f);
            Check("eye switch 1 (R6 bars)", s.Flag("door:rd_r6"));
            yield return OpenChest("rd_key2");
            yield return UseDoor("rd_r7");
            p.Teleport(new Vector3(28.5f, 0.1f, 40f), Quaternion.LookRotation(Vector3.right));
            yield return Wait(0.4f);
            p.DebugFire(new Vector3(45.7f, 3.2f, 40f));
            yield return Wait(1.2f);
            yield return Snap("p_bridge");
            yield return Wait(3f);
            Check("bridge raised", s.Flag("rd_bridge"));
            yield return OpenChest("rd_bosskey", "p_bosskey_get");
            Check("has Thorn Key", s.Has(ItemId.BossKey));
            yield return UseDoor("rd_boss");
            Check("boss door open", s.Flag("door:rd_boss"));
            p.Teleport(new Vector3(-34f, 0.2f, 20f), Quaternion.LookRotation(Vector3.left));
            for (int i = 0; i < 6; i++) { yield return Wait(0.5f); Debug.Log($"[EG] drop: hero at {p.transform.position} state {p.Current} mode {g.Mode}"); }
            yield return Wait(3.5f);
            var boss = FindAnyObjectByType<Gorrath>();
            Check("Gorrath appeared", boss);
            if (boss)
            {
                float t = 0; bool shot = false;
                while (boss && boss.Alive && t < 150f)
                {
                    if (boss.IsEyeOpen) { boss.TakeHit(new HitInfo { damage = 1, kind = HitKind.Seed, byPlayer = true, from = p.transform.position, point = boss.transform.position + Vector3.up * 1.5f }); }
                    if (boss.IsStunned)
                    {
                        if (!shot) { shot = true; yield return Snap("p_boss_stunned"); }
                        boss.TakeHit(new HitInfo { damage = 1, kind = HitKind.Slash, byPlayer = true, from = boss.transform.position + boss.transform.forward * 2f, point = boss.transform.position + Vector3.up * 1.5f, knockback = 1 });
                    }
                    yield return Wait(0.3f); t += 0.3f;
                }
                yield return Wait(6f);
            }
            Check("Gorrath defeated", s.Flag("boss_defeated"));
            yield return Snap("p_boss_defeated");
            yield return Drain(6f);
            // heart container
            foreach (var pk in FindObjectsByType<Pickup>(FindObjectsSortMode.None))
                if (pk.reward.kind == RewardKind.HeartContainer) { p.Teleport(pk.transform.position - Vector3.up * 0.8f, p.transform.rotation); yield return Wait(1f); yield return Drain(); }
            Check("heart container", s.maxHealth == 20);
            var warp = GameObject.Find("Warp");
            Check("warp appeared", warp);
            if (warp) { p.Teleport(warp.transform.position, p.transform.rotation); yield return Wait(2.5f); while (g.Loading) yield return null; yield return Wait(1f); }
            Check("back in the grove", g.CurrentRegion is GroveRegion);
            voice = FindAnyObjectByType<WardenVoice>();
            if (voice) { p.Teleport(voice.transform.position, Quaternion.LookRotation(Vector3.forward)); yield return Wait(0.3f); voice.Interact(p); yield return Wait(2f); yield return Snap("p_ending"); yield return Drain(40f); }
            Check("learned Warden's Lullaby", s.songs.Contains("song_warden_lullaby"));
            Debug.Log($"[EG] PROGRESS {passed} passed, {failed} failed");
            GodMode = false;
        }
    }
}

namespace Elderglen
{
    public partial class Capture
    {
        public static bool FakeShield;

        IEnumerator Fight(string id, Vector3 offset, float seconds, bool shield = false)
        {
            var g = Game.Instance;
            var p = g.Player;
            var e = Enemies.Spawn(id, g.RegionRoot, p.transform.position + p.transform.TransformDirection(offset));
            yield return Wait(1.2f);
            Targeting.ForceTarget = true;
            FakeShield = shield;
            float t = 0;
            bool shot = false;
            while (e && e.Alive && t < seconds)
            {
                if (!shield) ForceAttack = true;
                yield return Wait(0.35f);
                t += 0.35f;
                if (!shot && t > 1.0f) { shot = true; yield return Snap("c_" + id.ToLower()); }
            }
            Targeting.ForceTarget = false;
            FakeShield = false;
            yield return Wait(1.6f);
            Check($"defeated {id}", !e || !e.Alive);
            if (e) Destroy(e.gameObject);
        }

        IEnumerator CombatTest()
        {
            var g = Game.Instance;
            var s = Game.Save;
            GodMode = true;
            s.Give(ItemId.Wayblade); s.Give(ItemId.BarkShield); s.Give(ItemId.SeedSling); s.seeds = 30;
            g.Player.Vis.RefreshProps();
            yield return Travel("greenreach", "from_mossbrook", 0.42f);
            g.Player.Teleport(Ground(new Vector3(70, 20, 22)), Quaternion.LookRotation(Vector3.right));
            g.Cam.SnapBehind();
            yield return Wait(1f);
            yield return Fight("Twigling", new Vector3(0, 0, 3f), 14f);
            yield return Fight("Snapvine", new Vector3(0, 0, 2.6f), 14f);
            yield return Fight("Thornling", new Vector3(0, 0, 3f), 10f);
            yield return Fight("Duskwing", new Vector3(0, 0, 4f), 16f);
            yield return Fight("Podspitter", new Vector3(0, 0, 7f), 20f, shield: true);
            Debug.Log($"[EG] COMBAT {passed} passed, {failed} failed");
            GodMode = false;
        }
    }
}

namespace Elderglen
{
    public partial class Capture
    {
        IEnumerator Portraits()
        {
            var g = Game.Instance;
            var s = Game.Save;
            var p = g.Player;
            s.Give(ItemId.Wayblade); s.Give(ItemId.BarkShield);
            p.Vis.RefreshProps();
            yield return Travel("mossbrook", "wren_house", 0.36f);
            // Wren, front and three-quarter
            Vector3 w = p.transform.position;
            foreach (var n in new[] { "socket_back", "socket_sheath", "Sheath", "BarkShield", "Wayblade", "chest" })
            {
                Transform t = null;
                foreach (var x in p.GetComponentsInChildren<Transform>(true)) if (x.name == n || x.name == n + "(Clone)") { t = x; break; }
                if (!t) { Debug.Log($"[EG] socket {n}: missing"); continue; }
                Vector3 lp = p.transform.InverseTransformPoint(t.position), lu = p.transform.InverseTransformDirection(t.up), lf = p.transform.InverseTransformDirection(t.forward);
                Debug.Log($"[EG] socket {n}: parent {t.parent?.name} pos {lp:F2} up {lu:F2} fwd {lf:F2} scale {t.lossyScale:F2}");
                foreach (var r in t.GetComponentsInChildren<Renderer>(true))
                {
                    if (r.transform.parent != t && r.transform != t) continue;
                    var mf = r.GetComponent<MeshFilter>(); var smr = r as SkinnedMeshRenderer;
                    var mesh = mf ? mf.sharedMesh : smr ? smr.sharedMesh : null;
                    if (!mesh) continue;
                    Vector3 a = p.transform.InverseTransformPoint(r.transform.TransformPoint(mesh.bounds.min)), b = p.transform.InverseTransformPoint(r.transform.TransformPoint(mesh.bounds.max));
                    Debug.Log($"[EG]    mesh {r.name} ({r.GetType().Name}) local rot {r.transform.localEulerAngles:F0} meshBounds {mesh.bounds.min:F2}..{mesh.bounds.max:F2} → hero {a:F2}..{b:F2}");
                }
            }
            yield return Fixed(w + p.transform.forward * 2.2f + Vector3.up * 1.3f, w + Vector3.up * 1.0f, "por_wren_front");
            yield return Fixed(w + p.transform.forward * 1.1f + p.transform.right * 0.6f + Vector3.up * 1.45f, w + Vector3.up * 1.35f, "por_wren_face");
            yield return Fixed(w - p.transform.forward * 2.0f + p.transform.right * 1.4f + Vector3.up * 1.4f, w + Vector3.up * 0.9f, "por_wren_back");
            foreach (var id in new[] { "Ysolde", "Tamsin", "Pell", "Kit", "Bram", "Lia" })
            {
                var n = FindNpc(id);
                if (!n) continue;
                Vector3 np = n.transform.position;
                yield return Fixed(np + n.transform.forward * 2.4f + Vector3.up * 1.4f, np + Vector3.up * 1.1f, "por_" + id.ToLower());
            }
            // the combo, frame by frame
            p.Teleport(p.transform.position, p.transform.rotation);
            var cam = g.Cam;
            Vector3 c = p.transform.position + p.transform.right * 3.2f + p.transform.forward * 1.2f + Vector3.up * 1.5f;
            cam.Shot(c, p.transform.position + Vector3.up * 0.9f);
            yield return Wait(1.2f);
            Time.captureFramerate = 20;
            ForceAttack = true;
            for (int i = 0; i < 24; i++)
            {
                if (i == 6 || i == 13) ForceAttack = true;
                yield return null;
                if (i % 2 == 0) yield return Snap($"combo_{i:00}");
            }
            Time.captureFramerate = 0;
            cam.EndShot();
        }
    }
}

namespace Elderglen
{
    public partial class Capture
    {
        IEnumerator UiTour()
        {
            var g = Game.Instance;
            // title menu
            yield return Wait(3f);
            PressSubmit();
            var title = UIRoot.Instance.Title;
            yield return Wait(0.3f);
            // the title reads Submit itself; give it a frame with the flag set
            yield return Wait(1.0f);
            yield return Snap("ui_title_menu");
            UIRoot.Instance.PauseMenu.OpenOptionsFromTitle();
            yield return Wait(0.6f);
            yield return Snap("ui_title_options");
            UIRoot.Instance.PauseMenu.SendMessage("Close");
            UIRoot.Instance.Dialogue.Say("", "<color=#F2C46B>ELDERGLEN</color>|Credits test.", null);
            yield return Wait(1.2f);
            yield return Snap("ui_credits");
            yield return Drain(6f);
            g.NewGame();
            while (g.Mode == GameMode.Title || g.Loading || !g.Player) yield return null;
            yield return Drain(30f);
            var s = Game.Save; var p = g.Player;
            s.Give(ItemId.Wayblade); s.Give(ItemId.BarkShield); s.Give(ItemId.SeedSling); s.Give(ItemId.ReedPipe); s.Give(ItemId.EmberBranch);
            s.SetSlot(0, ItemId.SeedSling); s.SetSlot(1, ItemId.ReedPipe); s.SetSlot(2, ItemId.EmberBranch); s.seeds = 24; s.emberBranches = 2;
            s.songs.Add("song_dawn"); s.heartPieces = 1; s.glimmers = 63;
            p.Vis.RefreshProps();
            for (int tab = 0; tab < 4; tab++)
            {
                UIRoot.Instance.PauseMenu.Open(tab);
                yield return Wait(0.6f);
                yield return Snap("ui_pause_" + tab);
                UIRoot.Instance.PauseMenu.SendMessage("Close");
                yield return Wait(0.3f);
            }
            // the pipe
            p.DebugUseItem(ItemId.ReedPipe);
            yield return Wait(1.2f);
            yield return Snap("ui_pipe");
            p.SendMessage("EndPipe", SendMessageOptions.DontRequireReceiver);
            yield return Wait(0.5f);
            // save, then game over and continue
            g.SaveGame();
            Check("save written", SaveData.Exists());
            GodMode = false;
            p.Damage(99, p.transform.position + p.transform.forward, 3f, true);
            yield return Wait(3.5f);
            yield return Snap("ui_gameover");
            Check("game over", g.Mode == GameMode.GameOver || UIRoot.Instance.Dialogue.Open);
            yield return Drain(20f);
            yield return Wait(2f);
            Check("continued after game over", g.Mode == GameMode.Playing && s.health > 0 && p.Current != PlayerController.State.Dead);
            var loaded = SaveData.Read();
            Check("save reads back", loaded != null && loaded.Has(ItemId.ReedPipe) && loaded.glimmers == 63);
            Debug.Log($"[EG] UI {passed} passed, {failed} failed");
        }
    }
}

namespace Elderglen
{
    public partial class Capture
    {
        IEnumerator Extras()
        {
            yield return Travel("mossbrook", "wren_house", 0.4f);
            yield return Fixed(new Vector3(-36, 5, 10), new Vector3(-44, 2.5f, 4), "x_lookout");
            yield return Fixed(new Vector3(-10, 2.5f, -22), new Vector3(-4, -0.5f, -14), "x_pond");
            yield return Travel("greenreach", "from_mossbrook", 0.45f);
            yield return Fixed(new Vector3(26, 4, 30), new Vector3(36, 1, 19), "x_bridge");
            yield return Fixed(new Vector3(-62, 4, 86), new Vector3(-70, 1.5f, 92), "x_waystone");
            yield return Fixed(new Vector3(-50, 8, -30), new Vector3(-66, 3, -52), "x_ruins");
            yield return Travel("rootdeep", "entry", 0.5f);
            yield return Fixed(new Vector3(-2, 3, 22), new Vector3(-9.5f, 3, 25), "x_vinewall");
            yield return Fixed(new Vector3(-24, 3, 20), new Vector3(-30, 0, 20), "x_spikes");
        }
    }
}

namespace Elderglen
{
    public partial class Capture
    {
        /// <summary>Raycast a grid of screen points from a camera pose and log what each hits (finding stray geometry).</summary>
        IEnumerator Probe(Vector3 pos, Vector3 look, string label)
        {
            var cam = Game.Instance.Cam;
            cam.Shot(pos, look);
            yield return Wait(1.2f);
            var c = cam.Cam;
            var hits = new System.Collections.Generic.Dictionary<string, int>();
            for (int y = 0; y <= 8; y++)
                for (int x = 0; x <= 12; x++)
                {
                    var ray = c.ViewportPointToRay(new Vector3(x / 12f, y / 8f, 0));
                    if (Physics.Raycast(ray, out var h, 60f, ~0, QueryTriggerInteraction.Ignore))
                    {
                        var t = h.collider.transform;
                        string n = t.name; int depth = 0;
                        while (t.parent && depth++ < 3) { t = t.parent; n = t.name + "/" + n; }
                        string key = $"{n} @y{h.point.y:0.0}";
                        hits[key] = hits.TryGetValue(key, out int k) ? k + 1 : 1;
                    }
                }
            foreach (var kv in hits) Debug.Log($"[EG] probe {label}: {kv.Key} x{kv.Value}");
            yield return Snap("probe_" + label);
            cam.EndShot();
        }

        IEnumerator WaitForPlay()
        {
            var g = Game.Instance;
            while (g.Mode == GameMode.Title || g.Mode == GameMode.Boot || g.Loading || !g.Player) yield return null;
            yield return Wait(1f);
            yield return Drain(30f);
        }

        IEnumerator ProbeCritter<T>(string label, float dist, float up) where T : Critter
        {
            var pl = Game.Instance.Player.transform;
            T best = null; float bd = float.MaxValue;
            foreach (var c in FindObjectsByType<T>(FindObjectsSortMode.None))
            {
                float d = Vector3.Distance(c.transform.position, pl.position);
                if (d < bd) { bd = d; best = c; }
            }
            if (!best) { Debug.Log($"[EG] probe {label}: none found"); yield break; }
            Vector3 p = best.transform.position;
            Debug.Log($"[EG] probe {label}: at {p} ({bd:0.0} m from the hero)");
            yield return Probe(p + new Vector3(dist * 0.7f, up, -dist * 0.7f), p, label);
        }

        IEnumerator ProbeTour()
        {
            yield return WaitForPlay();
            yield return Travel("rootdeep", "entry", 0.5f);
            yield return Probe(new Vector3(0, 2.5f, 10), new Vector3(0, 5f, 22), "r1_up");
            yield return Probe(new Vector3(-6, 2.5f, 14), new Vector3(6, 3f, 26), "r1_diag");
            yield return Probe(new Vector3(-18, 2.5f, 14), new Vector3(-18, 4f, 28), "r2_north");
            yield return Probe(new Vector3(18, 2.5f, 26), new Vector3(18, 3f, 12), "r3_south");
            yield return Probe(new Vector3(36, 3f, 32.5f), new Vector3(36, 2f, 44), "r7");
            yield return Probe(new Vector3(-6, 1.6f, 7f), new Vector3(4, 5.5f, 22), "r1_low");
            // the arena (centre -41,-20,20)
            yield return Probe(new Vector3(-41, -17.5f, 9.5f), new Vector3(-41, -16f, 30), "arena_n");
            yield return Probe(new Vector3(-50, -18f, 20), new Vector3(-30, -10f, 20), "arena_up");
            // the field river and bridge, and village grass
            yield return Travel("greenreach", "bridge", 0.5f);
            Vector3 b = Ground(new Vector3(14, 0, 20));
            yield return Probe(b + new Vector3(-10, 4f, -14), b + new Vector3(8, -1f, 6), "river");
            yield return Probe(Ground(new Vector3(60, 0, 10)) + new Vector3(0, 1.6f, 0), Ground(new Vector3(40, 0, 18)), "river_low");
            Vector3 hill = Ground(new Vector3(-60, 0, 100));
            yield return Probe(hill + new Vector3(0, 3f, 0), hill + new Vector3(60, 0, -80), "field_horizon");
            yield return ProbeCritter<DeerBehaviour>("deer", 5f, 1.2f);
            yield return Probe(Ground(new Vector3(-10, 0, 40)) + new Vector3(0, 0.9f, 0), Ground(new Vector3(0, 0, 50)) + new Vector3(0, 0.5f, 0), "field_grass_close");
            Game.Save.timeOfDay = 0.75f; yield return Wait(1.5f);
            yield return Probe(hill + new Vector3(0, 2.2f, 0), hill + new Vector3(-30, 2, -60), "field_sunset_ground");
            Game.Save.timeOfDay = 0.95f; yield return Wait(1.5f);
            yield return Probe(hill + new Vector3(0, 2.2f, 0), hill + new Vector3(30, 1, -60), "field_night_ground");
            Game.Save.timeOfDay = 0.4f; yield return Wait(1f);
            yield return Travel("mossbrook", "wren_house", 0.5f);
            var pl = Game.Instance.Player.transform;
            Vector3 v = pl.position;
            yield return Probe(v - pl.forward * 2f + Vector3.up * 1.7f, v + pl.forward * 8f, "grass");
            yield return Probe(v + pl.right * 3f + Vector3.up * 1.2f, v - pl.right * 6f + pl.forward * 4f, "grass_side");
            yield return ProbeCritter<Flutterer>("butterfly", 0.45f, 0.12f);
            yield return ProbeCritter<Bird>("bird", 0.7f, 0.2f);
            yield return ProbeCritter<FishSwimmer>("fish", 1.2f, 0.9f);
            yield return ProbeCritter<Squirrel>("squirrel", 1.4f, 0.4f);
            // the new kit pieces and the houses from all sides
            yield return Probe(new Vector3(31, 2.5f, 44), new Vector3(40, -0.5f, 54), "island");
            Vector3 fb = Ground(new Vector3(9.6f, 0, 17.6f));
            yield return Probe(fb + new Vector3(-6, 2.2f, -5), fb, "footbridge");
            yield return Probe(fb + new Vector3(5, 3f, 6), fb + new Vector3(-10, 1, -14), "village_back");
            yield return Probe(new Vector3(-10, 22, -30), new Vector3(0, 0, 0), "village_top");
            yield return Travel("greenreach", "from_mossbrook", 0.5f);
            Vector3 tw = Ground(new Vector3(-62, 0, -48));
            yield return Probe(tw + new Vector3(9, 3f, 9), tw + new Vector3(0, 3.5f, 0), "tower");
            yield return Probe(tw + new Vector3(-8, 9f, -9), tw + new Vector3(0, 6f, 0), "tower_back");
            yield return Travel("grove", "entry", 0.5f);
            Vector3 wd = Ground(new Vector3(0, 0, 22)); wd.z = 34;   // ground level in front (a ray at 34 lands on the statue)
            yield return Probe(wd + new Vector3(-3, 2f, -15), wd + new Vector3(0, 6f, 0), "warden");
            yield return Probe(wd + new Vector3(0, 1.7f, -7.5f), wd + new Vector3(0, 2f, 0), "warden_door");
        }
    }
}
