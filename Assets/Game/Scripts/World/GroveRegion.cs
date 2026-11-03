using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    /// <summary>The Warden's Grove: a misty clearing, the colossal stag statue, the thorn-sealed way down.</summary>
    public class GroveRegion : Region
    {
        public override string Id => "grove";
        public override string DisplayName => "The Warden's Grove";
        HeightField hf;
        static readonly Vector3 WardenPos = new(0, 0, 34);

        public GroveRegion()
        {
            Mood = new LightingMood
            {
                fixedTime = 0.63f, fogMul = 1.1f, fogFalloff = 0.16f, fogHeight = 0f, fogStart = 10f, fogMax = 0.8f,
                tint = new Color(1f, 0.93f, 0.8f), fogTint = new Color(0.95f, 0.95f, 0.85f), cloudCover = 0.55f, bloom = 0.95f, saturation = 4f,
                exposure = 0.2f, vignette = 0.3f, clouds = 0.15f,
                lift = new Color(0.97f, 1.0f, 1.03f), gain = new Color(1.05f, 1.0f, 0.9f),
            };
            musicDay = "warden_grove"; ambDay = "amb_wind_grove";
            SaveSpawn = "entry"; RespawnSpawn = "entry";
        }

        float Height(float x, float z)
        {
            var p = new Vector2(x, z);
            float r = p.magnitude;
            float h = HeightField.Noise(x, z, 0.05f, 3, 4f) * 0.5f;
            h += Mathf.SmoothStep(0, 1, Mathf.InverseLerp(36f, 60f, r)) * 16f * (0.8f + HeightField.Noise(x, z, 0.04f, 2, 2f) * 0.5f);
            // the path in from the south
            float path = Mathf.Abs(x) < 6f && z < -20 ? 1 : 0;
            h = Mathf.Lerp(h, 0.2f, Mathf.SmoothStep(0, 1, Mathf.InverseLerp(10f, 4f, Mathf.Abs(x))) * Mathf.InverseLerp(-20f, -40f, z));
            // the statue's mound
            h += 1.5f * Mathf.SmoothStep(1, 0, Mathf.InverseLerp(8f, 18f, Vector2.Distance(p, new Vector2(WardenPos.x, WardenPos.z))));
            return h;
        }

        Color Splat(float x, float z, float y, Vector3 n)
        {
            var p = new Vector2(x, z);
            float path = Mathf.SmoothStep(1, 0, Mathf.InverseLerp(1.5f, 3f, Mathf.Abs(x))) * (z < 18 ? 1 : 0);
            float moss = Mathf.Clamp01(HeightField.Noise(x, z, 0.06f, 2, 5f) + 0.4f);
            float stone = Mathf.SmoothStep(1, 0, Mathf.InverseLerp(6f, 12f, Vector2.Distance(p, new Vector2(WardenPos.x, WardenPos.z - 10))));
            return new Color(moss * (1 - path), path * 0.8f, Mathf.Clamp01(Mathf.InverseLerp(50f, 64f, p.magnitude)), stone * 0.7f);
        }

        protected override void BuildRegion()
        {
            hf = new HeightField { bounds = new Rect(-80, -80, 160, 160), cell = 1f, chunk = 32, height = Height, splat = Splat };
            hf.Build(root, Art.Mat("TerrainGrove"));
            Vector3 P(float x, float z) => new(x, hf.H(x, z), z);

            Spawn("entry", P(0, -48), 0);
            LoadingZone.Create(root, P(0, -66), new Vector3(14, 8, 4), 0, "greenreach", "from_grove");

            // the Antlered Warden
            var warden = Prim.Place("AntleredWarden", root, P(WardenPos.x, WardenPos.z) - Vector3.up * 0.4f, 180, 1f, true, Surface.Stone, t => PhWarden(t));
            // the doorway: the statue's own socket if the real model is in, else a stand-in arch
            var sock = Kit.Find(warden.transform, "socket_entrance");
            Vector3 fwd = warden.transform.forward;   // the stag faces the way in (south)
            Vector3 mouth = sock ? sock.position : P(0, 20.5f);
            if (Capture.Active)
            {
                var rs = warden.GetComponentsInChildren<Renderer>();
                Bounds bb = rs.Length > 0 ? rs[0].bounds : new Bounds();
                foreach (var r in rs) if (r.enabled) bb.Encapsulate(r.bounds);
                Debug.Log($"[EG] warden root {warden.transform.position} rot {warden.transform.eulerAngles} scale {warden.transform.lossyScale} bounds {bb.center} size {bb.size} sock {(sock ? sock.position.ToString() : "none")} fwd {warden.transform.forward} renderers {rs.Length}");
                foreach (var r in rs) Debug.Log($"[EG]   r {r.name} enabled {r.enabled} {r.bounds.center} {r.bounds.size} lod {r.GetComponentInParent<LODGroup>() != null}");
            }
            if (!sock)
                Kit.Prop(root, "DungeonEntrance", mouth, 180, 1f, true, Surface.Stone, t =>
                {
                    var g = new GameObject("mouth"); g.transform.SetParent(t, false);
                    Prim.Box(g.transform, new Vector3(-2.6f, 2f, 0), new Vector3(1.4f, 4f, 2f), Art.Mat("Roots"), true);
                    Prim.Box(g.transform, new Vector3(2.6f, 2f, 0), new Vector3(1.4f, 4f, 2f), Art.Mat("Roots"), true);
                    Prim.Box(g.transform, new Vector3(0, 4.3f, 0), new Vector3(6.6f, 1f, 2f), Art.Mat("Roots"), true);
                    Prim.Box(g.transform, new Vector3(0, 2f, -1.2f), new Vector3(3.8f, 4f, 0.3f), Art.Mat("Eye"), false);
                    return g;
                });
            Spawn("dungeon_exit", mouth + fwd * 5f, Quaternion.LookRotation(fwd).eulerAngles.y);
            foreach (var eyeName in new[] { "socket_eye_L", "socket_eye_R" })
            {
                var e = Kit.Find(warden.transform, eyeName);
                if (!e) continue;
                var g = Fx.Glow(e, new Color(0.55f, 1f, 0.75f), 0.55f);
                var l = g.AddComponent<Light>(); l.type = LightType.Point; l.color = new Color(0.5f, 1f, 0.7f); l.range = 5f; l.intensity = 2f; l.shadows = LightShadows.None;
            }
            var doorLight = Kit.Find(warden.transform, "socket_light");
            if (doorLight)
            {
                var lg = new GameObject("DoorLight"); lg.transform.SetParent(doorLight, false);
                var l = lg.AddComponent<Light>(); l.type = LightType.Point; l.color = new Color(1f, 0.75f, 0.45f); l.range = 9f; l.intensity = 2.2f; l.shadows = LightShadows.None;
                lg.AddComponent<Flicker>();
            }
            var spirit = Kit.Find(warden.transform, "socket_spirit");
            if (spirit) Ambient.Motes(spirit, spirit.position, 3f, 40);
            // a soft key light on the statue so it reads through the mist
            var key = new GameObject("WardenKey"); key.transform.SetParent(root, false);
            key.transform.position = warden.transform.position + fwd * 16f + Vector3.up * 20f;
            key.transform.LookAt(warden.transform.position + Vector3.up * 9f);
            var kl = key.AddComponent<Light>(); kl.type = LightType.Spot; kl.spotAngle = 50f; kl.range = 45f; kl.intensity = 3.5f; kl.color = new Color(1f, 0.9f, 0.75f); kl.shadows = LightShadows.None;
            var wTalk = new GameObject("WardenVoice");
            wTalk.transform.SetParent(root, false);
            wTalk.transform.position = mouth + fwd * 3.2f;
            var wi = wTalk.AddComponent<WardenVoice>();
            wi.range = 4.2f;
            wi.facingCone = 80f;
            wi.focusOffset = new Vector3(0, 6f, 0);
            var zone = LoadingZone.Create(root, mouth - fwd * 1.2f, new Vector3(3.4f, 4, 1.5f), Quaternion.LookRotation(fwd).eulerAngles.y, "rootdeep", "entry");
            if (!Game.Save.Flag("burnt:grove_thorns"))
            {
                var thorns = Kit.Prop(root, "ThornWall", mouth + fwd * 0.4f, Quaternion.LookRotation(fwd).eulerAngles.y, 1f, true, Surface.Wood, t =>
                {
                    var g = new GameObject("thorns"); g.transform.SetParent(t, false);
                    var rnd = new System.Random(3);
                    for (int i = 0; i < 30; i++)
                    {
                        var mb = new MeshBuilder { matrix = Matrix4x4.TRS(new Vector3((float)rnd.NextDouble() * 3.4f - 1.7f, (float)rnd.NextDouble() * 3.4f, (float)rnd.NextDouble() * 0.6f - 0.3f), Quaternion.Euler((float)rnd.NextDouble() * 360, (float)rnd.NextDouble() * 360, 0), Vector3.one) };
                        mb.Cylinder(Vector3.zero, 0.07f, 1.8f, 5, 0.02f);
                        Prim.Mesh(g.transform, mb, Art.Mat("Thorns"), "thorn");
                    }
                    Prim.Box(g.transform, new Vector3(0, 1.8f, 0), new Vector3(3.4f, 3.6f, 0.6f), Art.Mat("Thorns"), true).GetComponent<Renderer>().enabled = false;
                    return g;
                });
                var b = thorns.AddComponent<Burnable>();
                b.id = "grove_thorns"; b.radius = 2.6f;
                zone.condition = () => Game.Save.Flag("burnt:grove_thorns");
                var tg = thorns.AddComponent<Targetable>(); tg.kind = TargetKind.Thing; tg.offset = new Vector3(0, 2f, 0);
                tg.fenHint = "Thorns! Too tough to cut... but they're bone dry. If only we had a flame to carry over here. Those braziers are burning!";
            }
            Vector3 side = Vector3.Cross(Vector3.up, fwd);
            Torch.Create(root, mouth + fwd * 6f + side * 4.5f + Vector3.down * 0.0f, true);
            Torch.Create(root, mouth + fwd * 6f - side * 4.5f, true);
            if (!Game.Save.Has(ItemId.EmberBranch)) Chest.Create(root, "grove_embers", P(-12, 4), 60, new Reward { kind = RewardKind.EmberBranches, amount = 3 }, false);
            Enemies.Spawn("Snapvine", root, P(-14, -14));
            Enemies.Spawn("Snapvine", root, P(13, -20));
            // fallen pieces of the Warden's antlers and plinth
            Prim.Place("Warden_Rubble_A", root, mouth + fwd * 9f + side * 8f, 40, 1f, true, Surface.Stone);
            Prim.Place("Warden_Rubble_B", root, mouth + fwd * 4f - side * 10f, 200, 1f, true, Surface.Stone);
            Prim.Place("Warden_Rubble_A", root, mouth - fwd * 2f + side * 11f, 290, 0.8f, true, Surface.Stone);

            // the grove
            for (int i = 0; i < 28; i++)
            {
                float a = i / 28f * Mathf.PI * 2;
                float r = 48f + Mathf.Sin(i * 3.1f) * 5f;
                var pp = new Vector2(Mathf.Cos(a) * r, Mathf.Sin(a) * r);
                if (pp.y < -30 && Mathf.Abs(pp.x) < 12) continue;
                Kit.GiantTree(root, P(pp.x, pp.y) - Vector3.up * 0.6f, 0.75f + (i % 4) * 0.1f, i);
            }
            var rnd2 = new System.Random(8);
            for (int i = 0; i < 120; i++)
            {
                float x = (float)rnd2.NextDouble() * 90 - 45, z = (float)rnd2.NextDouble() * 90 - 45;
                var pp = new Vector2(x, z);
                if (pp.magnitude > 44 || (Mathf.Abs(x) < 6 && z < 22) || Vector2.Distance(pp, new Vector2(0, 30)) < 14) continue;
                float k = (float)rnd2.NextDouble();
                if (k < 0.45f) Kit.Fern(root, P(x, z), 1f + k);
                else if (k < 0.6f) Kit.Rock(root, P(x, z) - Vector3.up * 0.3f, 0.8f + k, rnd2.Next(0, 5));
                else if (k < 0.75f) Kit.Prop(root, k < 0.68f ? "MushroomGlow" : "Mushroom_Glow", P(x, z), k * 360f, 1f, false);
                else Kit.Bush(root, P(x, z), 1f);
            }
            // god rays through the canopy
            for (int i = 0; i < 9; i++)
            {
                float a = i * 0.7f;
                Kit.Shaft(root, new Vector3(Mathf.Cos(a) * 18f - 6f, 34f, Mathf.Sin(a) * 14f + 2f), new Vector3(0.3f, -1f, 0.2f), 40f, 4f + (i % 3) * 1.5f, new Color(1f, 0.88f, 0.6f, 0.11f));
            }
            Ambient.Motes(root, new Vector3(0, 2, 10), 40f, 220);
            // stone lanterns light the way in from the south
            foreach (var lp in new[] { new Vector2(-5.5f, -44), new Vector2(5.5f, -40), new Vector2(-5.5f, -34), new Vector2(5.5f, -28), new Vector2(-6f, -22), new Vector2(6.5f, -18) })
            {
                var sl = Prim.Place("Grove_StoneLantern", root, P(lp.x, lp.y), lp.x < 0 ? 90 : 270, 1f, true, Surface.Stone);
                if (!sl) continue;
                var lsock = Kit.Find(sl.transform, "socket_light");
                var lg = new GameObject("LanternLight"); lg.transform.SetParent(lsock ? lsock : sl.transform, false);
                if (!lsock) lg.transform.localPosition = new Vector3(0, 1.3f, 0);
                var l = lg.AddComponent<Light>(); l.type = LightType.Point; l.color = new Color(1f, 0.78f, 0.45f); l.range = 7f; l.intensity = 1.6f; l.shadows = LightShadows.None;
                lg.AddComponent<Flicker>();
                Fx.Fire(lsock ? lsock : sl.transform, lsock ? Vector3.zero : new Vector3(0, 1.3f, 0), 0.3f, false);
            }
            // life under the great trees
            var life = new System.Random(37);
            Wildlife.Birds(root, Wildlife.TreePerches(root, hf.H, life, 100), 8, 21);
            Wildlife.Butterflies(root, Wildlife.FlowerSpots(root, 60), 5, 22);
            Wildlife.Squirrels(root, Wildlife.TreeBases(root), 2, 23);
            Wildlife.Leaves(root, new Vector3(0, 0, 8), 34f, 26f, 60, new Color(0.7f, 0.62f, 0.28f));
            Horizon.Build(root, 760f, 8);
            GrassField.Create(root, hf, new Rect(-46, -60, 92, 100), 3.8f,
                (x, z) => (Mathf.Abs(x) < 3.5f && z < 18) || new Vector2(x, z - 30).magnitude < 13f ? 0 : Mathf.Clamp01(Mathf.InverseLerp(46f, 36f, new Vector2(x, z).magnitude)) * 0.8f,
                (x, z) => 0.6f + HeightField.Noise(x, z, 0.08f, 2, 3f) * 0.3f, (x, z) => 0.15f, Art.Mat("GrassGrove"), 5, 0.25f);
        }

        GameObject PhWarden(Transform t)
        {
            var g = new GameObject("warden"); g.transform.SetParent(t, false);
            var stone = Art.Mat("StoneDark"); var moss = Art.Mat("BushLeaves");
            Prim.Mesh(g.transform, new MeshBuilder().Box(new Vector3(0, 1.5f, 0), new Vector3(12f, 3f, 9f)), stone, "plinth", true);
            Prim.Mesh(g.transform, new MeshBuilder().Sphere(new Vector3(0, 6.5f, 0), new Vector3(3.2f, 2.8f, 5.2f), 16, 10), stone, "body", true);
            foreach (var lx in new[] { -2f, 2f }) foreach (var lz in new[] { -3f, 3f })
                Prim.Mesh(g.transform, new MeshBuilder().Cylinder(new Vector3(lx, 3f, lz), 0.6f, 3.5f, 10), stone, "leg", true);
            Prim.Mesh(g.transform, new MeshBuilder { matrix = Matrix4x4.TRS(new Vector3(0, 8.5f, 4.2f), Quaternion.Euler(-35, 0, 0), Vector3.one) }.Cylinder(Vector3.zero, 1.1f, 3.5f, 12, 0.8f), stone, "neck", true);
            Prim.Mesh(g.transform, new MeshBuilder().Sphere(new Vector3(0, 11.2f, 6.3f), new Vector3(1.3f, 1.4f, 2.1f), 14, 10), stone, "head", true);
            for (int s = -1; s <= 1; s += 2)
                for (int i = 0; i < 4; i++)
                {
                    var mb = new MeshBuilder { matrix = Matrix4x4.TRS(new Vector3(0.8f * s, 12.4f + i * 1.0f, 6f - i * 0.3f), Quaternion.Euler(-20 + i * 10, 0, -45 * s + i * 15 * s), Vector3.one) };
                    mb.Cylinder(Vector3.zero, 0.22f - i * 0.03f, 2.6f, 6, 0.1f);
                    Prim.Mesh(g.transform, mb, stone, "antler");
                }
            Prim.Mesh(g.transform, new MeshBuilder().Sphere(new Vector3(0, 8.9f, 0), new Vector3(3.4f, 0.8f, 5.2f), 14, 6), moss, "moss");
            Prim.Mesh(g.transform, new MeshBuilder().Sphere(new Vector3(0.5f, 11.4f, 7.9f), Vector3.one * 0.18f, 8, 6).Sphere(new Vector3(-0.5f, 11.4f, 7.9f), Vector3.one * 0.18f, 8, 6), Art.Mat("EyeGlow"), "eyes");
            return g;
        }

        public override void OnEnter()
        {
            if (!Game.Save.Flag("met_warden")) Game.Instance.Player.Fen.PendingHint = "Look! The Antlered Warden! Go and stand before him...";
            if (Game.Save.Flag("boss_defeated") && !Game.Save.Flag("warden_thanks")) Game.Instance.Player.Fen.PendingHint = "The Warden is waiting for you, Wren.";
        }

        public override void OnSong(string song, PlayerController p)
        {
            if (song == "song_warden_lullaby") UIRoot.Instance.Dialogue.Say("The Antlered Warden", "...Yes. That old tune. It has been a long time since anyone played it for me.", null);
            else base.OnSong(song, p);
        }

        public override MapData Minimap()
        {
            var d = MapPainter.PaintCached("grove", new Rect(-64, -72, 128, 136), 256, (x, z) =>
                new Vector2(x, z - WardenPos.z).magnitude < 7f ? MapPainter.Rock : MapPainter.FromSplat(hf, x, z));
            d.markers.Add((new Vector3(0, 0, -64), UIKit.Gold));
            d.markers.Add((new Vector3(0, 0, 27), UIKit.Sky));
            return d;
        }

        public override List<string> MapLines(SaveData s) => new()
        {
            "The Warden's Grove — a hush of old trees and mist.",
            "• The Antlered Warden — the great stag of stone, north",
            "• Rootdeep Hollow — the way down between his roots",
            "• Greenreach — the path south",
        };
    }

    /// <summary>The statue speaks.</summary>
    public class WardenVoice : Interactable
    {
        public override string Verb(PlayerController p) => "Listen";

        public override void Interact(PlayerController p) => Game.Instance.StartCoroutine(Speak(p));

        IEnumerator Speak(PlayerController p)
        {
            var s = Game.Save;
            var d = UIRoot.Instance.Dialogue;
            var g = Game.Instance;
            g.Cam.Shot(transform.position + new Vector3(6, 2, -10), transform.position + new Vector3(0, 8, 14));
            const string W = "The Antlered Warden";
            if (s.Flag("boss_defeated"))
            {
                if (!s.Flag("warden_thanks"))
                {
                    yield return d.SayRoutine(W, "Wren of Mossbrook. The thorn-mother is ash, and my roots drink clean water again. The vale breathes because you did not turn back.");
                    yield return d.SayRoutine(W, "Take this melody. It was sung to me when the world was young, and it opens what was sealed by the Oath.");
                    s.SetFlag("warden_thanks");
                    g.Cam.EndShot();
                    yield return Story.TeachSong(p, "song_warden_lullaby");
                    g.Cam.Shot(transform.position + new Vector3(6, 2, -10), transform.position + new Vector3(0, 8, 14));
                    yield return d.SayRoutine(W, "But hear me. The blight did not wake on its own. Far beyond the hills, in the ash-lands, a king without a crown is gathering the old curses.|Rest tonight, little one. Tomorrow, the road is long.");
                    yield return d.SayRoutine("", "<color=#F2C46B>— End of the first chapter —</color>|Thank you for playing ELDERGLEN. Your journey continues... and the vale is yours to wander.");
                }
                else yield return d.SayRoutine(W, "The ash-lands lie beyond the eastern hills. When you are ready, the road will be waiting.");
            }
            else if (!s.Flag("met_warden"))
            {
                s.SetFlag("met_warden");
                yield return d.SayRoutine(W, "...Closer, little one. My voice is slow, like stone settling.|I am the Warden of this vale. For a thousand winters I have kept the {Verdant Oath}, and the vale has kept me.");
                yield return d.SayRoutine(W, "Now a blight gnaws at my roots. Below me lies {Rootdeep Hollow}, and in its dark a hungry thing has made her nest. {Gorrath}, the Thornmother.|Her thorns seal the way. They are dry and old. {Fire} will open it.");
                yield return d.SayRoutine(W, "Go down, Wren. Find her heart, and break it. My sprite will light your way.");
                p.Fen.PendingHint = "Fire... The braziers by the roots are burning! Light an Ember Branch from one and touch it to the thorns.";
            }
            else yield return d.SayRoutine(W, "The thorns, Wren. Fire will open them. Then go down.");
            g.Cam.EndShot();
        }
    }
}
