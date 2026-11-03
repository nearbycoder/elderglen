using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    /// <summary>Greenreach: the open field between Mossbrook and the Warden's Grove. Day/night, river, ruins.</summary>
    public class GreenreachRegion : Region
    {
        public override string Id => "greenreach";
        public override string DisplayName => "Greenreach";

        static readonly Vector2[] River = { new(30, 240), new(44, 140), new(34, 60), new(38, 0), new(22, -80), new(30, -160), new(10, -240) };
        static readonly Vector2[] Road = { new(-124, 156), new(-100, 120), new(-60, 80), new(-20, 40), new(10, 22), new(60, 18), new(110, 40), new(150, 58), new(190, 62) };
        static readonly Vector2[] RoadRuins = { new(-20, 40), new(-40, -10), new(-62, -46) };
        static readonly Vector2[] RoadTree = { new(-40, -10), new(-20, -70), new(-8, -108) };
        static readonly Vector2 Ruins = new(-66, -52), LoneTree = new(-6, -112), Bridge = new(38, 19);
        const float RoadY = 2f;

        HeightField hf;
        readonly List<EnemyBase> nightEnemies = new();
        float nightSpawn;
        Transform enemiesRoot;

        public GreenreachRegion()
        {
            Mood = new LightingMood
            {
                timeFlows = true, fogMul = 0.85f, fogFalloff = 0.03f, fogHeight = 0f, fogStart = 30f, cloudCover = 0.5f, bloom = 0.7f, saturation = 8f,
                clouds = 0.4f, lift = new Color(1.0f, 1.0f, 1.02f), gain = new Color(1.03f, 1.01f, 0.95f),
            };
            musicDay = "greenreach_day"; musicNight = "greenreach_night";
            ambDay = "amb_field_day"; ambNight = "amb_field_night";
            SaveSpawn = "from_mossbrook"; RespawnSpawn = "from_mossbrook";
            KillY = -30f;
        }

        float Height(float x, float z)
        {
            var p = new Vector2(x, z);
            float h = HeightField.Noise(x, z, 0.007f, 3, 2.2f) * 9f + HeightField.Noise(x, z, 0.03f, 3, 7f) * 1.4f + 3f;
            // edges climb into hills and cliffs
            float edge = Mathf.Max(Mathf.Abs(x), Mathf.Abs(z));
            h += Mathf.SmoothStep(0, 1, Mathf.InverseLerp(165f, 215f, edge)) * (28f + HeightField.Noise(x, z, 0.02f, 3, 4f) * 12f);
            // the road is graded
            float rd = Mathf.Min(HeightField.DistToPath(p, Road, out _), Mathf.Min(HeightField.DistToPath(p, RoadRuins, out _), HeightField.DistToPath(p, RoadTree, out _)));
            h = Mathf.Lerp(h, Mathf.Lerp(h, RoadY + HeightField.Noise(x, z, 0.01f, 2, 1f) * 3f, 0.7f), Mathf.SmoothStep(1, 0, Mathf.InverseLerp(4f, 14f, rd)));
            // keep the entrances open (cut through the edge hills)
            float ent = Mathf.Min(Vector2.Distance(p, new Vector2(-124, 156)), Vector2.Distance(p, new Vector2(190, 62)));
            h = Mathf.Lerp(h, RoadY + 1f, Mathf.SmoothStep(1, 0, Mathf.InverseLerp(14f, 40f, ent)));
            // the river valley
            float rv = HeightField.DistToPath(p, River, out _);
            h = Mathf.Lerp(h, Mathf.Min(h, RoadY - 0.5f), Mathf.SmoothStep(1, 0, Mathf.InverseLerp(9f, 26f, rv)));
            // a broad, soft channel: the water's edge (mesh half-width 7.2) tucks under a gentle grassy bank
            h -= 4.2f * Mathf.SmoothStep(1, 0, Mathf.InverseLerp(1.5f, 10.5f, rv));
            // ruins sit on a low rise; the lone tree on a knoll
            h += 3f * Mathf.SmoothStep(1, 0, Mathf.InverseLerp(10f, 26f, Vector2.Distance(p, Ruins)));
            h += 2.5f * Mathf.SmoothStep(1, 0, Mathf.InverseLerp(6f, 22f, Vector2.Distance(p, LoneTree)));
            return h;
        }

        Color Splat(float x, float z, float y, Vector3 n)
        {
            var p = new Vector2(x, z);
            float rd = Mathf.Min(HeightField.DistToPath(p, Road, out _), Mathf.Min(HeightField.DistToPath(p, RoadRuins, out _), HeightField.DistToPath(p, RoadTree, out _)));
            float dirt = Mathf.SmoothStep(1, 0, Mathf.InverseLerp(1.4f, 3.2f, rd)) * (0.8f + HeightField.Noise(x, z, 0.25f, 2, 3f) * 0.4f);
            float flowers = Mathf.Clamp01(HeightField.Noise(x, z, 0.02f, 2, 11f) * 2f - 0.2f) * (1 - dirt);
            float rv = HeightField.DistToPath(p, River, out _);
            // pebbles only on the river bed and at the waterline (ragged, not a paved band); muddy patches above
            float rvn = rv + HeightField.Noise(x, z, 0.12f, 2, 9f) * 3.5f;
            float stone = Mathf.SmoothStep(1, 0, Mathf.InverseLerp(5.4f, 7.4f, rvn));
            float mud = Mathf.SmoothStep(1, 0, Mathf.InverseLerp(7f, 9.8f, rvn)) * (1 - stone) * Mathf.Clamp01(0.45f + HeightField.Noise(x, z, 0.3f, 2, 4f) * 1.5f);
            dirt = Mathf.Max(dirt, mud * 0.75f);
            stone = Mathf.Max(stone, Mathf.SmoothStep(1, 0, Mathf.InverseLerp(9f, 14f, Vector2.Distance(p, Ruins))) * 0.8f);
            float rock = Mathf.Clamp01(Mathf.InverseLerp(185f, 205f, Mathf.Max(Mathf.Abs(x), Mathf.Abs(z))));
            return new Color(flowers * (1 - stone), dirt * (1 - stone), rock, stone);
        }

        protected override void BuildRegion()
        {
            hf = new HeightField { bounds = new Rect(-224, -224, 448, 448), cell = 2f, chunk = 32, height = Height, splat = Splat };
            hf.Build(root, Art.Mat("TerrainField"));
            Vector3 P(float x, float z) => new(x, hf.H(x, z), z);
            enemiesRoot = new GameObject("Enemies").transform; enemiesRoot.SetParent(root, false);

            Spawn("from_mossbrook", P(-106, 129), 145);
            Spawn("from_grove", P(176, 60), 265);
            Spawn("bridge", P(14, 20), 90);

            // exits
            LoadingZone.Create(root, P(-132, 166), new Vector3(16, 8, 4), 145, "mossbrook", "from_field");
            LoadingZone.Create(root, P(198, 63), new Vector3(4, 8, 16), 90, "grove", "entry");
            // forest walls flank the exits
            for (int i = -3; i <= 3; i++)
            {
                if (i == 0) continue;
                Kit.GiantTree(root, P(-132 + i * 9f, 160 - i * 6f) - Vector3.up, 0.7f, i);
                Kit.Tree(root, P(196 + Mathf.Abs(i) * 2f, 62 + i * 9f), 1.4f, i + 3);
            }

            // river, deep enough to swim; the bridge crosses it
            Water.River(root, River, (x, z) => hf.H(x, z), 12f, 2.6f, new Vector2(-0.1f, -1f));
            var rw = new GameObject("RiverVolume"); rw.transform.SetParent(root, false);
            for (int i = 0; i < River.Length - 1; i++)
            {
                Vector2 a = River[i], b = River[i + 1];
                var seg = new GameObject("seg" + i); seg.transform.SetParent(rw.transform, false);
                Vector2 mid = (a + b) / 2;
                seg.transform.position = new Vector3(mid.x, hf.H(mid.x, mid.y) + 1.2f, mid.y);
                seg.transform.rotation = Quaternion.LookRotation(new Vector3(b.x - a.x, 0, b.y - a.y));
                var bc = seg.AddComponent<BoxCollider>(); bc.isTrigger = true; bc.size = new Vector3(9f, 4f, Vector2.Distance(a, b) + 4f);
                seg.layer = Layers.Interact;
                seg.AddComponent<WaterVolume>().surfaceY = hf.H(mid.x, mid.y) + 2.6f;
            }
            // the stone bridge spans its local X across the river; its deck ends sit at ground level 8.5 m either side
            float bx = RiverXAt(Bridge.y);
            float bridgeY = Mathf.Max(hf.H(bx - 8.5f, Bridge.y), hf.H(bx + 8.5f, Bridge.y));
            Kit.Prop(root, "StoneBridge", new Vector3(bx, bridgeY - 0.05f, Bridge.y), 0, 1f, true, Surface.Stone, t =>
            {
                var g = new GameObject("bridge"); g.transform.SetParent(t, false);
                Prim.Box(g.transform, new Vector3(0, 0.3f, 0), new Vector3(18f, 0.6f, 4f), Art.Mat("Stone"), true);
                Prim.Box(g.transform, new Vector3(0, 0.9f, 1.8f), new Vector3(18f, 0.8f, 0.4f), Art.Mat("Stone"), true);
                Prim.Box(g.transform, new Vector3(0, 0.9f, -1.8f), new Vector3(18f, 0.8f, 0.4f), Art.Mat("Stone"), true);
                return g;
            });
            Kit.Prop(root, "Ruin_Paving", P(Ruins.x, Ruins.y) - Vector3.up * 0.1f, 15, 1.4f, false, Surface.Stone);

            // the road's waymarks
            Kit.Prop(root, Art.HasModel("Signpost_Field") ? "Signpost_Field" : "Signpost", P(-18, 46), 135, 1f, true).AddComponent<Sign>().text = "↖ Mossbrook\n→ The Warden's Grove\n↓ Old Ruins · Lone Oak";
            Kit.Prop(root, Art.HasModel("Signpost_Field") ? "Signpost_Field" : "Signpost", P(150, 50), 270, 1f, true).AddComponent<Sign>().text = "→ The Warden's Grove|\"Tread softly. The old stag listens.\"";
            foreach (var s in new[] { new Vector2(-30, 28), new Vector2(80, 30), new Vector2(120, 46), new Vector2(-80, 100) })
                Kit.Lantern(root, P(s.x, s.y), Kit.Hash(new Vector3(s.x, 0, s.y)) * 360f);

            BuildRuins(P);
            // the lone oak on its knoll
            Kit.Tree(root, P(LoneTree.x, LoneTree.y), 2.2f, 0).AddComponent<BonkTree>();
            // standing stones in a ring
            for (int i = 0; i < 7; i++)
            {
                float a = i / 7f * Mathf.PI * 2;
                var sp = new Vector2(100, -60) + new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * 9f;
                Kit.Prop(root, "StandingStone", P(sp.x, sp.y) - Vector3.up * 0.3f, -a * Mathf.Rad2Deg, 1f, true, Surface.Stone,
                    t => Prim.Box(t, new Vector3(0, 1.8f, 0), new Vector3(1.2f, 3.6f, 0.7f), Art.Mat("Stone"), true));
            }
            Chest.Create(root, "field_stones", P(100, -60), 0, new Reward { kind = RewardKind.HeartPiece }, false);
            // waystones along the old road: the land remembers
            var lore = new[]
            {
                (new Vector2(-70, 92), "Runes, softly glowing:|\"WHERE THE STAG SLEEPS, THE VALE STAYS GREEN.\""),
                (new Vector2(20, 26), "Runes, softly glowing:|\"SEVEN STONES STAND WHERE THE SUN RISES LATE. WHAT THEY GUARD, THEY GIVE.\""),
                (new Vector2(132, 50), "Runes, softly glowing:|\"PLAY THE DAWN, AND NIGHT WILL YIELD. PLAY IT AGAIN, AND DAY WILL KNEEL.\""),
                (new Vector2(-44, -22), "Runes, half buried:|\"THE TOWER'S VINES HOLD A PIECE OF SOMEONE'S HEART.\""),
            };
            foreach (var (wp, text) in lore)
            {
                var ws = Kit.Prop(root, "Waystone", P(wp.x, wp.y) - Vector3.up * 0.2f, Kit.Hash(new Vector3(wp.x, 0, wp.y)) * 360f, 1f, true, Surface.Stone,
                    t => Prim.Box(t, new Vector3(0, 1.4f, 0), new Vector3(0.9f, 2.8f, 0.6f), Art.Mat("Stone"), true));
                ws.AddComponent<Sign>().text = text;
                var rl = new GameObject("RuneLight"); rl.transform.SetParent(ws.transform, false); rl.transform.localPosition = new Vector3(0, 1.6f, 0.6f);
                var l = rl.AddComponent<Light>(); l.type = LightType.Point; l.color = new Color(0.5f, 0.9f, 1f); l.range = 4f; l.intensity = 1.2f; l.shadows = LightShadows.None;
                rl.AddComponent<NightLight>();
            }
            // reeds along the river and a few fallen logs
            var deco = new System.Random(31);
            for (int i = 0; i < 70; i++)
            {
                int seg = deco.Next(0, River.Length - 1);
                Vector2 a0 = River[seg], a1 = River[seg + 1];
                Vector2 q = Vector2.Lerp(a0, a1, (float)deco.NextDouble());
                Vector2 side = new Vector2(-(a1 - a0).normalized.y, (a1 - a0).normalized.x) * ((deco.NextDouble() > 0.5 ? 1 : -1) * (7.5f + (float)deco.NextDouble() * 2f));
                Vector2 rp = q + side;
                if (Mathf.Abs(rp.x) > 175 || Mathf.Abs(rp.y) > 175 || Mathf.Abs(rp.y - Bridge.y) < 6) continue;
                Prim.Place(deco.NextDouble() > 0.5 ? "Reeds_A" : "Reeds_B", root, P(rp.x, rp.y) - Vector3.up * 0.1f, (float)deco.NextDouble() * 360f, 0.9f, false);
            }
            foreach (var lp in new[] { new Vector2(-80, 40), new Vector2(40, -60), new Vector2(110, 110), new Vector2(-120, -40), new Vector2(150, -120) })
                Prim.Place(deco.NextDouble() > 0.5 ? "Log_A" : "Log_B", root, P(lp.x, lp.y), (float)deco.NextDouble() * 360f, 1.2f, true, Surface.Wood);

            // scatter
            var rnd = new System.Random(21);
            for (int i = 0; i < 260; i++)
            {
                float x = (float)rnd.NextDouble() * 380 - 190, z = (float)rnd.NextDouble() * 380 - 190;
                var pp = new Vector2(x, z);
                if (!Free(pp)) continue;
                float k = (float)rnd.NextDouble();
                if (k < 0.18f) Kit.Tree(root, P(x, z), 0.9f + (float)rnd.NextDouble() * 0.6f, rnd.Next(0, 6));
                else if (k < 0.45f) Kit.Rock(root, P(x, z) - Vector3.up * 0.2f, 0.5f + (float)rnd.NextDouble() * 1.4f, rnd.Next(0, 5));
                else if (k < 0.65f) Kit.Bush(root, P(x, z), 0.8f + (float)rnd.NextDouble() * 0.6f);
                else if (k < 0.9f) Kit.Flowers(root, P(x, z), 1f);
                else Breakable.Create(root, P(x, z), Breakable.Kind.Bush).dropChance = 0.5f;
            }
            // forest belts along the edges
            for (int i = 0; i < 140; i++)
            {
                float a = (float)rnd.NextDouble() * Mathf.PI * 2;
                float r = 175f + (float)rnd.NextDouble() * 30f;
                var pp = new Vector2(Mathf.Cos(a) * r, Mathf.Sin(a) * r);
                pp.x = Mathf.Clamp(pp.x, -205, 205); pp.y = Mathf.Clamp(pp.y, -205, 205);
                if (Vector2.Distance(pp, new Vector2(-124, 156)) < 22 || Vector2.Distance(pp, new Vector2(190, 62)) < 22 || HeightField.DistToPath(pp, River, out _) < 12) continue;
                Kit.Tree(root, P(pp.x, pp.y), 1.1f + (float)rnd.NextDouble() * 0.7f, rnd.Next(0, 6));
            }

            // cuttable grass patches for glimmers
            foreach (var patch in new[] { new Vector2(-90, 110), new Vector2(-40, 60), new Vector2(70, -10), new Vector2(120, 80), new Vector2(-20, -60), new Vector2(60, -100) })
                for (int i = 0; i < 10; i++)
                {
                    var pp = patch + new Vector2((float)rnd.NextDouble() * 10 - 5, (float)rnd.NextDouble() * 10 - 5);
                    Breakable.Create(root, P(pp.x, pp.y), Breakable.Kind.Grass).dropChance = 0.45f;
                }

            // ---------------- composition: copses, flower drifts, tall grass, the life of an old road
            var cmp = new System.Random(44);
            var copses = new List<Vector2>();
            for (int c = 0; c < 9; c++)
            {
                Vector2 cc = Vector2.zero; bool ok = false;
                for (int k = 0; k < 60 && !ok; k++)
                {
                    cc = new Vector2((float)cmp.NextDouble() * 300 - 150, (float)cmp.NextDouble() * 300 - 150);
                    ok = Free(cc) && copses.TrueForAll(o => Vector2.Distance(o, cc) > 32f);
                }
                if (!ok) continue;
                copses.Add(cc);
                int species = cmp.Next(0, 6);
                int n = 4 + cmp.Next(0, 4);
                for (int i = 0; i < n; i++)
                {
                    float a = (float)cmp.NextDouble() * Mathf.PI * 2, r = 2.5f + (float)cmp.NextDouble() * 8f;
                    var tp = cc + new Vector2(Mathf.Cos(a) * r, Mathf.Sin(a) * r);
                    if (!Free(tp)) continue;
                    Kit.Tree(root, P(tp.x, tp.y), 0.9f + (float)cmp.NextDouble() * 0.6f, species + (cmp.NextDouble() < 0.25 ? 1 : 0));
                }
                for (int i = 0; i < 5; i++)
                {
                    float a = (float)cmp.NextDouble() * Mathf.PI * 2, r = 3f + (float)cmp.NextDouble() * 9f;
                    var bp = cc + new Vector2(Mathf.Cos(a) * r, Mathf.Sin(a) * r);
                    if (!Free(bp)) continue;
                    if (cmp.NextDouble() < 0.5) Kit.Bush(root, P(bp.x, bp.y), 0.7f + (float)cmp.NextDouble() * 0.6f);
                    else Kit.Fern(root, P(bp.x, bp.y), 0.9f + (float)cmp.NextDouble() * 0.5f);
                }
            }
            string[] flowerIds = { "Flowers_Daisy", "Flowers_Poppy", "Flowers_Bluebell", "Flowers_Lupin" };
            for (int dft = 0; dft < 14; dft++)
            {
                var dc = new Vector2((float)cmp.NextDouble() * 320 - 160, (float)cmp.NextDouble() * 320 - 160);
                if (!Free(dc)) continue;
                string fid = flowerIds[cmp.Next(flowerIds.Length)];
                float ang = (float)cmp.NextDouble() * Mathf.PI;
                int n = 14 + cmp.Next(0, 12);
                for (int i = 0; i < n; i++)
                {
                    float u = (float)cmp.NextDouble() * 2 - 1, v = (float)cmp.NextDouble() * 2 - 1;
                    if (u * u + v * v > 1) continue;
                    var fp = dc + new Vector2(u * 8f * Mathf.Cos(ang) - v * 4f * Mathf.Sin(ang), u * 8f * Mathf.Sin(ang) + v * 4f * Mathf.Cos(ang));
                    if (!Free(fp)) continue;
                    Prim.Place(fid, root, P(fp.x, fp.y), (float)cmp.NextDouble() * 360f, 0.9f + (float)cmp.NextDouble() * 0.4f, false, Surface.Grass);
                }
            }
            string[] grassIds = { "Grass_A", "Grass_B", "Grass_C", "Grass_D", "GrassPatch_A", "GrassPatch_B" };
            for (int i = 0; i < 170; i++)
            {
                Vector2 gp;
                if (i < 95)
                {
                    int seg = cmp.Next(0, River.Length - 1);
                    Vector2 a0 = River[seg], a1 = River[seg + 1];
                    Vector2 q = Vector2.Lerp(a0, a1, (float)cmp.NextDouble());
                    Vector2 sd = new Vector2(-(a1 - a0).normalized.y, (a1 - a0).normalized.x) * ((cmp.NextDouble() > 0.5 ? 1 : -1) * (9f + (float)cmp.NextDouble() * 5f));
                    gp = q + sd;
                    if (Mathf.Abs(gp.x) > 170 || Mathf.Abs(gp.y) > 170 || Mathf.Abs(gp.y - Bridge.y) < 7) continue;
                }
                else { gp = new Vector2((float)cmp.NextDouble() * 320 - 160, (float)cmp.NextDouble() * 320 - 160); if (!Free(gp)) continue; }
                Prim.Place(grassIds[cmp.Next(grassIds.Length)], root, P(gp.x, gp.y) - Vector3.up * 0.05f, (float)cmp.NextDouble() * 360f, 0.8f + (float)cmp.NextDouble() * 0.5f, false, Surface.Grass);
            }
            // split-rail fences along stretches of the road
            bool rail = Art.HasModel("Fence_Rail_4m");
            if (rail || Art.HasModel("Fence_2m"))
            {
                float segLen = rail ? 4f : 2f; string fid = rail ? "Fence_Rail_4m" : "Fence_2m";
                for (int run = 0; run < 7; run++)
                {
                    int si = cmp.Next(1, Road.Length - 2);
                    Vector2 a0 = Road[si], a1 = Road[si + 1];
                    Vector2 dir = (a1 - a0).normalized; Vector2 nrm = new(-dir.y, dir.x);
                    float sideSign = cmp.NextDouble() < 0.5 ? 1 : -1;
                    float len = Vector2.Distance(a0, a1);
                    float start = (float)cmp.NextDouble() * Mathf.Max(0, len - 24f);
                    int n = 3 + cmp.Next(0, 4);
                    for (int k = 0; k < n; k++)
                    {
                        float along = start + (k + 0.5f) * segLen;
                        if (along > len - 2) break;
                        Vector2 fp = a0 + dir * along + nrm * sideSign * 5.5f;
                        if (HeightField.DistToPath(fp, River, out _) < 10f) break;
                        float yaw = Mathf.Atan2(-dir.y, dir.x) * Mathf.Rad2Deg;
                        bool broken = k == n - 1 && rail && Art.HasModel("Fence_Rail_Broken") && cmp.NextDouble() < 0.5;
                        Prim.Place(broken ? "Fence_Rail_Broken" : fid, root, P(fp.x, fp.y) - Vector3.up * 0.05f, yaw, 1f, true, Surface.Wood);
                    }
                }
            }
            // a wayside shrine by the crossroads, hay in the meadow by the Mossbrook road, a broken cart, dead trees, cairns, mossy boulders
            var shrine = Prim.Place("Shrine_Roadside", root, P(-14f, 50f), 140, 1f, true, Surface.Stone);
            if (shrine)
            {
                var sl = Kit.Find(shrine.transform, "socket_light");
                var lg = new GameObject("CandleLight"); lg.transform.SetParent(sl ? sl : shrine.transform, false);
                if (!sl) lg.transform.localPosition = new Vector3(0, 0.9f, 0.3f);
                var l = lg.AddComponent<Light>(); l.type = LightType.Point; l.color = new Color(1f, 0.75f, 0.4f); l.range = 5f; l.intensity = 1.4f; l.shadows = LightShadows.None;
                lg.AddComponent<Flicker>(); lg.AddComponent<NightLight>();
                Fx.Fire(sl ? sl : shrine.transform, sl ? Vector3.zero : new Vector3(0, 0.9f, 0.3f), 0.25f, false);
            }
            Prim.Place("Cart_Broken", root, P(-33f, -2f), 25, 1f, true, Surface.Wood);
            for (int i = 0; i < 6; i++)
            {
                var hp = new Vector2(-98 + (float)cmp.NextDouble() * 26, 104 + (float)cmp.NextDouble() * 24);
                if (Free(hp)) Prim.Place("Haycock_A", root, P(hp.x, hp.y), (float)cmp.NextDouble() * 360f, 0.9f + (float)cmp.NextDouble() * 0.3f, true, Surface.Grass);
            }
            for (int i = 0; i < 5; i++)
            {
                var dp = new Vector2((float)cmp.NextDouble() * 320 - 160, (float)cmp.NextDouble() * 320 - 160);
                if (Free(dp)) Prim.Place("DeadTree_A", root, P(dp.x, dp.y) - Vector3.up * 0.1f, (float)cmp.NextDouble() * 360f, 0.9f + (float)cmp.NextDouble() * 0.4f, true, Surface.Wood);
            }
            foreach (var cp in new[] { new Vector2(150, -140), new Vector2(-150, 24), new Vector2(44, 152), new Vector2(-30, -150) })
                if (Free(cp)) Prim.Place("Cairn_A", root, P(cp.x, cp.y), (float)cmp.NextDouble() * 360f, 1f, true, Surface.Stone);
            for (int i = 0; i < 7; i++)
            {
                var bp = new Vector2((float)cmp.NextDouble() * 320 - 160, (float)cmp.NextDouble() * 320 - 160);
                if (Free(bp)) Prim.Place("Boulder_Mossy_A", root, P(bp.x, bp.y) - Vector3.up * 0.3f, (float)cmp.NextDouble() * 360f, 0.8f + (float)cmp.NextDouble() * 0.6f, true, Surface.Stone);
            }

            // daytime residents
            Enemies.Spawn("Podspitter", enemiesRoot, P(-48, -34));
            Enemies.Spawn("Podspitter", enemiesRoot, P(-80, -62));
            Enemies.Spawn("Snapvine", enemiesRoot, P(130, 66));
            Enemies.Spawn("Snapvine", enemiesRoot, P(140, 48));
            Enemies.Spawn("Snapvine", enemiesRoot, P(-58, 96));

            Ambient.Motes(root, new Vector3(0, 3, 0), 120f, 160);

            Horizon.Build(root, 950f, 5);
            GrassField.Create(root, hf, new Rect(-180, -180, 360, 360), 4.2f,
                (x, z) =>
                {
                    var p = new Vector2(x, z);
                    float rd = Mathf.Min(HeightField.DistToPath(p, Road, out _), Mathf.Min(HeightField.DistToPath(p, RoadRuins, out _), HeightField.DistToPath(p, RoadTree, out _)));
                    if (rd < 2.6f) return 0;
                    if (HeightField.DistToPath(p, River, out _) < 8.5f) return 0;
                    if (Vector2.Distance(p, Ruins) < 9f) return 0.2f;
                    return Mathf.Clamp01(Mathf.InverseLerp(2.6f, 6f, rd)) * (0.65f + HeightField.Noise(x, z, 0.04f, 2, 6f) * 0.7f);
                },
                (x, z) => 0.7f + Mathf.Clamp01(HeightField.Noise(x, z, 0.02f, 3, 9f) + 0.4f) * 0.9f,
                (x, z) => Mathf.Clamp01(0.12f + HeightField.Noise(x, z, 0.01f, 2, 17f) * 0.6f - z * 0.001f), Art.Mat("GrassField"), 9);

            // ---------------- life
            var life = new System.Random(61);
            Wildlife.Birds(root, Wildlife.TreePerches(root, hf.H, life, 140), 18, 1);
            Wildlife.Butterflies(root, Wildlife.FlowerSpots(root, 140), 22, 2);
            Wildlife.Fish(root, River, (x, z) => hf.H(x, z), 2.6f, 10, 3, 4f);
            var riverSpots = new List<Vector3>();
            for (int i = 0; i < River.Length - 1; i++) for (int k = 0; k < 3; k++) { Vector2 q = Vector2.Lerp(River[i], River[i + 1], k / 3f); if (Mathf.Abs(q.x) < 170 && Mathf.Abs(q.y) < 170) riverSpots.Add(new Vector3(q.x, hf.H(q.x, q.y) + 2.6f, q.y)); }
            Wildlife.Butterflies(root, riverSpots, 6, 4, true);
            Wildlife.Squirrels(root, Wildlife.TreeBases(root), 4, 5);
            // a doe and her companions graze by the copses, well off the road
            var grazing = new List<Vector3>();
            foreach (var cc in copses) { if (Free(cc + new Vector2(12, 0))) grazing.Add(P(cc.x + 12, cc.y)); if (Free(cc - new Vector2(12, 0))) grazing.Add(P(cc.x - 12, cc.y)); }
            Wildlife.Deer(root, grazing, 3, 6);
            Wildlife.Leaves(root, P(LoneTree.x, LoneTree.y), 7f, 10f, 30, new Color(0.6f, 0.62f, 0.25f));
        }

        static float RiverXAt(float z)
        {
            for (int i = 0; i < River.Length - 1; i++)
            {
                Vector2 a = River[i], b = River[i + 1];
                if ((z <= a.y && z >= b.y) || (z >= a.y && z <= b.y)) return Mathf.Lerp(a.x, b.x, Mathf.InverseLerp(a.y, b.y, z));
            }
            return Bridge.x;
        }

        bool Free(Vector2 p)
        {
            if (Mathf.Abs(p.x) > 170 || Mathf.Abs(p.y) > 170) return false;
            float rd = Mathf.Min(HeightField.DistToPath(p, Road, out _), Mathf.Min(HeightField.DistToPath(p, RoadRuins, out _), HeightField.DistToPath(p, RoadTree, out _)));
            if (rd < 6f) return false;
            if (HeightField.DistToPath(p, River, out _) < 12f) return false;
            if (Vector2.Distance(p, Ruins) < 18f || Vector2.Distance(p, LoneTree) < 14f || Vector2.Distance(p, new Vector2(100, -60)) < 14f) return false;
            if (Vector2.Distance(p, new Vector2(-106, 129)) < 16f || Vector2.Distance(p, new Vector2(176, 60)) < 16f) return false;
            return true;
        }

        void BuildRuins(System.Func<float, float, Vector3> P)
        {
            Vector3 c = P(Ruins.x, Ruins.y);
            // broken walls and arches round a court
            for (int i = 0; i < 8; i++)
            {
                float a = i / 8f * Mathf.PI * 2;
                if (i == 2) continue; // gap facing the road
                Vector3 wp = c + new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)) * 10f;
                string id = i % 3 == 0 ? "RuinArch" : "RuinWall";
                Kit.Prop(root, id, new Vector3(wp.x, hf.H(wp.x, wp.z) - 0.3f, wp.z), -a * Mathf.Rad2Deg + 90, 1f, true, Surface.Stone,
                    t => Prim.Box(t, new Vector3(0, 1.5f + (i % 2) * 0.8f, 0), new Vector3(6f, 3f + (i % 2) * 1.6f, 1f), Art.Mat("Stone"), true));
            }
            for (int i = 0; i < 5; i++)
                Kit.Prop(root, "RuinPillar", c + Quaternion.Euler(0, i * 72 + 20, 0) * Vector3.forward * 5f + Vector3.down * 0.2f, i * 40, 1f, true, Surface.Stone,
                    t => Prim.Cylinder(t, Vector3.zero, 0.5f, 2.5f + (i % 3), Art.Mat("Stone"), true));
            // the tower: climb the vines for the heart piece
            Vector3 tower = c + new Vector3(4f, 0, 4f);
            bool towerKit = Art.HasModel("Ruin_Tower");
            Kit.Prop(root, towerKit ? "Ruin_Tower" : "RuinTower", tower, 45, 1f, true, Surface.Stone, t =>
            {
                var g = new GameObject("tower"); g.transform.SetParent(t, false);
                Prim.Box(g.transform, new Vector3(0, 3.5f, 0), new Vector3(4f, 7f, 4f), Art.Mat("Stone"), true);
                return g;
            });
            // the kit tower carries its own vine lattice on its front face: only the climb volume is needed
            Climbable.Create(root, tower + Quaternion.Euler(0, 45, 0) * new Vector3(0, 0, 2.05f), 45, 7f, tower + Vector3.up * 7.05f, towerKit ? null : "VineWall");
            if (!Game.Save.Flag("hp_ruins"))
            {
                var hp = Pickup.Drop(tower + Vector3.up * 7.4f, new Reward { kind = RewardKind.HeartPiece }, false, -1);
                hp.flag = "hp_ruins";
            }
            for (int i = 0; i < 4; i++) Breakable.Create(root, c + new Vector3(-3 + i * 1.6f, 0, -5f), Breakable.Kind.Pot);
        }

        // ------------------------------------------------------------------ night
        public override void OnEnter()
        {
            nightSpawn = 4f;
            Game.Instance.StartCoroutine(NightLoop());
            if (Game.Save.Flag("gate_open") && !Game.Save.Flag("entered_field"))
            {
                Game.Save.SetFlag("entered_field");
                Game.Instance.Player.Fen.PendingHint = "So this is Greenreach... it's huge! The Warden's Grove is east. Follow the road over the bridge.";
            }
        }

        System.Collections.IEnumerator NightLoop()
        {
            var me = this;
            while (Game.Instance.CurrentRegion == me)
            {
                yield return new WaitForSeconds(1f);
                nightEnemies.RemoveAll(e => !e);
                if (!WorldLighting.Instance.IsNight) { foreach (var e in nightEnemies) if (e) e.TakeHit(new HitInfo { damage = 99, byPlayer = true, from = e.transform.position }); continue; }
                nightSpawn -= 1f;
                var p = Game.Instance.Player;
                if (nightSpawn <= 0 && nightEnemies.Count < 3 && p && Game.Instance.Mode == GameMode.Playing)
                {
                    nightSpawn = Random.Range(6f, 12f);
                    Vector2 off = Random.insideUnitCircle.normalized * Random.Range(9f, 16f);
                    Vector3 pos = p.transform.position + new Vector3(off.x, 0, off.y);
                    if (HeightField.DistToPath(new Vector2(pos.x, pos.z), River, out _) < 9f) continue;
                    pos.y = hf.H(pos.x, pos.z);
                    nightEnemies.Add(Enemies.Spawn("Twigling", enemiesRoot, pos));
                }
            }
        }

        public override MapData Minimap()
        {
            var d = MapPainter.PaintCached("greenreach", new Rect(-210, -210, 420, 420), 256, (x, z) =>
                HeightField.DistToPath(new Vector2(x, z), River, out _) < 6.5f ? MapPainter.Water : MapPainter.FromSplat(hf, x, z));
            d.markers.Add((new Vector3(-124, 0, 156), UIKit.Gold));
            d.markers.Add((new Vector3(190, 0, 62), UIKit.Gold));
            return d;
        }

        public override List<string> MapLines(SaveData s) => new()
        {
            "Greenreach — rolling fields between the forest and the hills.",
            "• Mossbrook — the forest gap, north-west",
            "• The Warden's Grove — follow the road east, over the stone bridge",
            "• Old ruins — south-west, on the rise",
            "• The lone oak — south, on its knoll",
            "• A ring of standing stones — south-east",
            "Beware: the dead wood walks at night.",
        };
    }

    /// <summary>The lone oak: roll into it and something falls out (once a day).</summary>
    public class BonkTree : MonoBehaviour, IBonkable
    {
        float last = -999;
        public void Bonk(PlayerController p)
        {
            if (Time.time - last < 60f) return;
            last = Time.time;
            AudioManager.SfxAt("bush_cut", transform.position + Vector3.up * 5f);
            Fx.Puff(transform.position + Vector3.up * 6f, new Color(0.4f, 0.6f, 0.25f, 0.8f), 2f);
            Pickup.Drop(transform.position + Vector3.up * 5f + transform.forward * 2f, Reward.Glim(Game.Save.Flag("bonk_oak") ? 5 : 20));
            Game.Save.SetFlag("bonk_oak");
        }
    }
}
