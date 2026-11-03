using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    /// <summary>Mossbrook: Wren's village, a glade ringed by giant trees, split by a brook.</summary>
    public class MossbrookRegion : Region
    {
        public bool TitleMode;
        public override string Id => "mossbrook";
        public override string DisplayName => "Mossbrook";

        static readonly Vector2[] Brook = { new(22, 90), new(16, 48), new(9, 18), new(4, -4), new(-10, -24), new(-30, -50), new(-52, -90) };
        static readonly Vector2[] PathMain = { new(-26, 4), new(-12, 2), new(0, 4), new(6, 8), new(16, 12), new(28, 20) };
        static readonly Vector2[] PathGate = { new(0, 4), new(4, -14), new(10, -36), new(15, -58), new(16, -78) };
        static readonly Vector2[] PathShop = { new(-12, 2), new(-12, 16), new(-10, 28) };
        static readonly Vector2[] PathGrove = { new(16, 12), new(14, 30), new(18, 42), new(30, 48) };
        static readonly Vector2 Pond = new(-4, -14);
        static readonly Vector2 GroveCenter = new(40, 52);

        HeightField hf;
        Collider gateBlocker;
        NPC kit;
        Vector3 ysoldeSpot, pellSpot, deckPoint, deckRight;
        float pellYaw;
        Transform gate;

        public MossbrookRegion()
        {
            Mood = new LightingMood
            {
                fixedTime = 0.36f, fogMul = 1.25f, fogHeight = 0f, fogFalloff = 0.12f, fogStart = 9f,
                tint = new Color(1f, 0.97f, 0.9f), fogTint = new Color(0.85f, 0.95f, 0.85f), cloudCover = 0.4f, bloom = 0.75f,
                saturation = 10f, ambientMul = 1.05f, clouds = 0.28f,
                lift = new Color(1.0f, 1.0f, 1.0f), gain = new Color(1.04f, 1.0f, 0.94f),
            };
            musicDay = "mossbrook"; ambDay = "amb_forest_day";
            SaveSpawn = "wren_house"; RespawnSpawn = "wren_house";
        }

        float Height(float x, float z)
        {
            float r = new Vector2(x, z).magnitude;
            float h = HeightField.Noise(x, z, 0.035f, 4, 3.1f) * 0.7f;
            // bowl rim behind the giant trees
            h += Mathf.SmoothStep(0, 1, Mathf.InverseLerp(56f, 80f, r)) * (12f + HeightField.Noise(x, z, 0.05f, 3, 9f) * 5f);
            // gate pass stays low
            float gate = HeightField.DistToPath(new Vector2(x, z), PathGate, out _);
            h = Mathf.Lerp(h, HeightField.Noise(x, z, 0.04f, 2, 1f) * 0.4f, Mathf.SmoothStep(1, 0, Mathf.InverseLerp(6f, 14f, gate)) * Mathf.InverseLerp(40f, 60f, r));
            // brook bed
            float bd = HeightField.DistToPath(new Vector2(x, z), Brook, out _);
            h -= 1.4f * Mathf.SmoothStep(1, 0, Mathf.InverseLerp(1.2f, 3.2f, bd));
            // pond by the water-wheel
            float pd = Vector2.Distance(new Vector2(x, z), Pond);
            h -= 1.8f * Mathf.SmoothStep(1, 0, Mathf.InverseLerp(4f, 9f, pd));
            // training grove: a hollow with a pit and stepping stumps
            float gd = Vector2.Distance(new Vector2(x, z), GroveCenter + new Vector2(0, 2));
            h = Mathf.Lerp(h, -2.2f, Mathf.SmoothStep(1, 0, Mathf.InverseLerp(7.6f, 8.6f, gd)));
            // flatten building plots
            foreach (var plot in Plots) h = Mathf.Lerp(h, plot.z, Mathf.SmoothStep(1, 0, Mathf.InverseLerp(plot.w, plot.w + 4f, Vector2.Distance(new Vector2(x, z), new Vector2(plot.x, plot.y)))));
            return h;
        }

        // x, z, height, radius
        static readonly Vector4[] Plots = { new(-30, 6, 0.3f, 6), new(30, 24, 0.6f, 7), new(-11, 32, 0.4f, 6), new(33, -22, 0.2f, 5), new(-20, -30, 0.1f, 5), new(-38, 22, 0.4f, 5) };

        Color Splat(float x, float z, float y, Vector3 n)
        {
            var p = new Vector2(x, z);
            float r = p.magnitude;
            float forest = Mathf.Clamp01(Mathf.InverseLerp(44f, 58f, r) + HeightField.Noise(x, z, 0.08f, 2, 5f) * 0.4f);
            float dirt = 0;
            foreach (var path in new[] { PathMain, PathGate, PathShop, PathGrove })
                dirt = Mathf.Max(dirt, Mathf.SmoothStep(1, 0, Mathf.InverseLerp(1.0f, 2.6f, HeightField.DistToPath(p, path, out _))));
            dirt *= 0.85f + HeightField.Noise(x, z, 0.3f, 2, 2f) * 0.3f;
            float bd = HeightField.DistToPath(p, Brook, out _);
            float sand = Mathf.SmoothStep(1, 0, Mathf.InverseLerp(2.5f, 5f, bd));
            sand = Mathf.Max(sand, Mathf.SmoothStep(1, 0, Mathf.InverseLerp(6f, 10f, Vector2.Distance(p, Pond))));
            float rock = Mathf.Clamp01(Mathf.InverseLerp(68f, 80f, r));
            float total = forest + dirt + rock + sand;
            if (total > 1) { forest /= total; dirt /= total; rock /= total; sand /= total; }
            return new Color(forest * (1 - dirt), dirt, rock, sand);
        }

        protected override void BuildRegion()
        {
            hf = new HeightField { bounds = new Rect(-96, -96, 192, 192), cell = 1f, chunk = 32, height = Height, splat = Splat };
            hf.Build(root, Art.Mat("TerrainVale"));
            float Y(float x, float z) => hf.H(x, z);
            Vector3 P(float x, float z) => new(x, Y(x, z), z);

            Spawn("gate", P(14.5f, -52), 15);
            Spawn("from_field", P(15.5f, -60), 10);

            // ---------------- water
            Water.River(root, Brook, Y, 3.8f, 1.0f, new Vector2(-0.4f, -1f));
            Water.Pool(root, new Vector3(Pond.x, -0.85f, Pond.y), 9.5f);
            for (int i = 0; i < Brook.Length - 1; i++)
            {
                Vector2 a = Brook[i], b = Brook[i + 1], mid = (a + b) / 2;
                var seg = new GameObject("Shallows" + i); seg.transform.SetParent(root, false);
                float bed = Y(mid.x, mid.y);
                seg.transform.position = new Vector3(mid.x, bed + 0.5f, mid.y);
                seg.transform.rotation = Quaternion.LookRotation(new Vector3(b.x - a.x, 0, b.y - a.y));
                var shc = seg.AddComponent<BoxCollider>(); shc.isTrigger = true; shc.size = new Vector3(4f, 1.6f, Vector2.Distance(a, b) + 2f);
                seg.layer = Layers.Interact;
                seg.AddComponent<WaterVolume>().surfaceY = bed + 1.0f;
            }
            var pondVol = new GameObject("PondShallows"); pondVol.transform.SetParent(root, false);
            pondVol.transform.position = new Vector3(Pond.x, -1.6f, Pond.y);
            var pbc = pondVol.AddComponent<BoxCollider>(); pbc.isTrigger = true; pbc.size = new Vector3(15f, 1.8f, 15f);
            pondVol.layer = Layers.Interact;
            pondVol.AddComponent<WaterVolume>().surfaceY = -0.85f;

            // ---------------- giant trees ring
            int ring = 22;
            for (int i = 0; i < ring; i++)
            {
                float a = i / (float)ring * Mathf.PI * 2 + 0.13f;
                float rr = 66f + Mathf.Sin(i * 2.7f) * 4f;
                Vector2 pp = new(Mathf.Cos(a) * rr, Mathf.Sin(a) * rr);
                if (Vector2.Distance(pp, new Vector2(16, -66)) < 14f) continue; // keep the gate pass open
                if (HeightField.DistToPath(pp, Brook, out _) < 8f) continue;
                // the Training Grove sits on the ring: push trees back out of its hedge and pit
                Vector2 fromGrove = pp - GroveCenter;
                if (fromGrove.magnitude < 19f) pp = GroveCenter + fromGrove.normalized * 19f;
                Kit.GiantTree(root, P(pp.x, pp.y) - Vector3.up * 0.5f, 0.9f + (i % 3) * 0.12f, i);
            }
            // regular trees inside the glade
            var rnd = new System.Random(11);
            for (int i = 0; i < 70; i++)
            {
                float a = (float)rnd.NextDouble() * Mathf.PI * 2, rr = 38f + (float)rnd.NextDouble() * 22f;
                Vector2 pp = new(Mathf.Cos(a) * rr, Mathf.Sin(a) * rr);
                if (!Free(pp, 5f)) continue;
                Kit.Tree(root, P(pp.x, pp.y), 0.8f + (float)rnd.NextDouble() * 0.5f, rnd.Next(0, 6));
            }
            for (int i = 0; i < 160; i++)
            {
                float x = (float)rnd.NextDouble() * 120 - 60, z = (float)rnd.NextDouble() * 120 - 60;
                var pp = new Vector2(x, z);
                if (!Free(pp, 2.5f) || pp.magnitude > 62) continue;
                float k = (float)rnd.NextDouble();
                if (k < 0.4f) Kit.Fern(root, P(x, z), 0.8f + k);
                else if (k < 0.65f) Kit.Bush(root, P(x, z), 0.7f + k * 0.5f);
                else if (k < 0.8f) Kit.Rock(root, P(x, z), 0.5f + k * 0.6f, rnd.Next(0, 3));
                else Kit.Flowers(root, P(x, z), 1f);
            }

            // ---------------- buildings (each turned to face the square or the path)
            var wren = Building("StumpHouse1", new Vector2(-30, 6), new Vector2(0, 4), 4.2f);
            Spawn("wren_house", wren.position + wren.forward * 6.5f, wren.eulerAngles.y);
            var ys = Building("StumpHouseGreat", new Vector2(30, 24), new Vector2(8, 12), 6f);
            ysoldeSpot = ys.position + ys.forward * 5.4f;
            var shop = Building("ShopPell", new Vector2(-11, 32), new Vector2(-11, 10), 4.5f);
            var pellSock = Kit.Find(shop, "socket_npc_shopkeeper");
            pellSpot = pellSock ? pellSock.position : shop.position + shop.forward * 2.2f;
            pellYaw = shop.eulerAngles.y;
            Building("StumpHouse2", new Vector2(-20, -30), new Vector2(0, -10), 4f);
            Building("StumpHouse3", new Vector2(-38, 22), new Vector2(-14, 8), 3.8f);
            // Bram's stilt house, with its ladder up to the deck
            var stilt = Building("StiltHouse1", new Vector2(33, -22), new Vector2(10, -16), 4f, true);
            bool realStilt = Art.HasModel("StiltHouse1");
            Vector3 ladderBase = realStilt ? stilt.TransformPoint(new Vector3(-1.9f, 0, 3.75f)) : stilt.TransformPoint(new Vector3(0, 0, 3.6f));
            float deckY = realStilt ? 2.75f : 4.3f;
            Climbable.Create(root, new Vector3(ladderBase.x, Y(ladderBase.x, ladderBase.z), ladderBase.z), stilt.eulerAngles.y, deckY + 0.9f,
                stilt.TransformPoint(new Vector3(realStilt ? -1.4f : 0, deckY + 0.05f, 1.6f)), realStilt ? null : "LadderWood");
            deckPoint = stilt.TransformPoint(new Vector3(0, deckY + 0.05f, 0.6f));
            deckRight = stilt.right;
            // the water-wheel turns with the brook
            Vector2 wheelAt = new(3.2f, -6.5f);
            Vector2 flow = (Brook[4] - Brook[3]).normalized;
            float bedY = Y(wheelAt.x, wheelAt.y);
            var wheel = Prim.Place("Waterwheel", root, new Vector3(wheelAt.x, Art.HasModel("Waterwheel") ? bedY + 0.7f : bedY + 0.2f, wheelAt.y),
                Mathf.Atan2(flow.x, flow.y) * Mathf.Rad2Deg, 1f, true, Surface.Wood, t => PhWheel(t));
            var spin = wheel.AddComponent<Spin>(); spin.axis = Vector3.right; spin.speed = -35f;
            Kit.Prop(root, "Well", P(-4, 14), 0, 1f, true, Surface.Stone, t => Prim.Cylinder(t, Vector3.zero, 0.9f, 0.9f, Art.Mat("Stone"), true));
            Bridge(new Vector2(9.6f, 17.6f));
            Bridge(new Vector2(-3.4f, -8.4f));
            Kit.Prop(root, "LaundryLine", P(-21, -3), 30, 1f, false);
            Kit.Prop(root, "TrainingDummy", P(-24, -12), 160, 1f, true, Surface.Wood, t => Prim.Cylinder(t, Vector3.zero, 0.15f, 1.6f, Art.Mat("Wood"), true));
            Kit.Prop(root, "TrainingDummy", P(-27, -14), 200, 1f, true, Surface.Wood, t => Prim.Cylinder(t, Vector3.zero, 0.15f, 1.6f, Art.Mat("Wood"), true));
            for (int i = 0; i < 4; i++) Kit.Prop(root, i % 2 == 0 ? "Barrel" : "Crate", shop.TransformPoint(new Vector3(3.6f + (i % 2) * 0.8f, 0, -1f + i * 0.7f)), i * 37, 1f, true);
            Kit.Prop(root, "Woodpile", stilt.TransformPoint(new Vector3(3.2f, 0, 1f)), stilt.eulerAngles.y, 1f, true);
            Kit.Prop(root, "Bench", P(-3, 4), 30, 1f, true);
            Kit.Prop(root, "Table", P(-24.5f, 11.5f), 70, 1f, true);
            Kit.Prop(root, "BannerPole", P(2, 9), 0, 1f, true);
            Kit.Prop(root, "BannerPole", P(-6, 10.5f), 0, 1f, true);
            Kit.Prop(root, "Bunting", P(-2, 9.8f) + Vector3.up * 3.4f, 15, 1f, false);
            Kit.Prop(root, "Signpost", P(4, -26), 200, 1f, true).AddComponent<Sign>().text = "↓ Village Gate · Greenreach beyond|↑ Elder's Stump · Training Grove";

            // lanterns along the paths
            foreach (var lp in new[] { new Vector2(-18, 6), new Vector2(-4, 8), new Vector2(12, 14), new Vector2(22, 18), new Vector2(3, -18), new Vector2(9, -38), new Vector2(-14, 20), new Vector2(18, 36), new Vector2(13, -54) })
                Kit.Lantern(root, P(lp.x, lp.y), Kit.Hash(new Vector3(lp.x, 0, lp.y)) * 360f);

            // fences around the dummies and the gate
            for (int i = 0; i < 6; i++) Kit.Prop(root, "FenceSection", P(-31 + i * 2.1f, -17.5f), 0, 1f, true, Surface.Wood, t => Prim.Box(t, new Vector3(0, 0.5f, 0), new Vector3(2f, 1f, 0.12f), Art.Mat("Wood"), true));

            // ---------------- the village gate (Kit blocks it)
            gate = Kit.Prop(root, "VillageGate", P(15.5f, -60), 10, 1f, true, Surface.Wood, t =>
            {
                Prim.Box(t, new Vector3(-3.2f, 2.5f, 0), new Vector3(0.6f, 5f, 0.6f), Art.Mat("Wood"), true);
                Prim.Box(t, new Vector3(3.2f, 2.5f, 0), new Vector3(0.6f, 5f, 0.6f), Art.Mat("Wood"), true);
                return Prim.Box(t, new Vector3(0, 5.1f, 0), new Vector3(7.4f, 0.6f, 0.8f), Art.Mat("Wood"), true);
            }).transform;
            // rocks flank the pass so the gate is the only way
            for (int i = 0; i < 5; i++)
            {
                Kit.Rock(root, P(8f - i * 2.5f, -61f - i * 1.5f), 2.2f, 3 + i % 2);
                Kit.Rock(root, P(23f + i * 2.5f, -59f - i * 1.5f), 2.2f, 3 + (i + 1) % 2);
            }
            var block = new GameObject("GateBlock");
            block.transform.SetParent(root, false);
            block.transform.SetPositionAndRotation(P(15.5f, -59f), Quaternion.Euler(0, 10, 0));
            var bc = block.AddComponent<BoxCollider>(); bc.size = new Vector3(6.4f, 4f, 1f); bc.center = new Vector3(0, 2f, 0);
            gateBlocker = bc;
            if (!TitleMode)
            {
                LoadingZone.Create(root, P(16.5f, -74f), new Vector3(12, 6, 3), 10, "greenreach", "from_mossbrook");
                StoryTrigger.Create(root, P(15.5f, -54f), new Vector3(8, 3, 3), "kit_stop", p =>
                {
                    if (!Game.Save.Flag("gate_open")) kit.Interact(p);
                }, () => !Game.Save.Flag("gate_open")).once = false;
            }

            // ---------------- people
            if (!TitleMode)
            {
                NPC.Create(root, "Ysolde", "Elder Ysolde", ysoldeSpot, Mathf.Atan2(-ysoldeSpot.x + 8, -ysoldeSpot.z + 12) * Mathf.Rad2Deg, "staff_idle", new Color(0.25f, 0.4f, 0.3f));
                NPC.Create(root, "Tamsin", "Tamsin", P(-1.5f, -6.5f), 160, "play_pipe", new Color(0.2f, 0.55f, 0.55f));
                NPC.Create(root, "Pell", "Pell", pellSpot, pellYaw, "wipe_counter", new Color(0.75f, 0.6f, 0.25f));
                kit = NPC.Create(root, "Kit", "Kit", P(15.2f, -56.5f), 190, "swing_practice", new Color(0.7f, 0.2f, 0.15f));
                NPC.Create(root, "Bram", "Bram", P(36, -16), 250, "chop", new Color(0.55f, 0.25f, 0.2f));
                NPC.Create(root, "Lia", "Lia", P(-19.5f, -6), 120, "sweep", new Color(0.6f, 0.45f, 0.55f));
                ApplyGate(Game.Save.Flag("gate_open"));
            }

            // ---------------- things to cut and smash
            var cut = new System.Random(5);
            foreach (var patch in new[] { new Vector2(-16, -14), new Vector2(-34, -6), new Vector2(20, -6), new Vector2(-4, 22), new Vector2(26, -36), new Vector2(-24, 40), new Vector2(38, 4) })
                for (int i = 0; i < 9; i++)
                {
                    var pp = patch + new Vector2((float)cut.NextDouble() * 6 - 3, (float)cut.NextDouble() * 6 - 3);
                    if (!Free(pp, 1.2f)) continue;
                    Breakable.Create(root, P(pp.x, pp.y), Breakable.Kind.Grass).dropChance = 0.55f;
                }
            foreach (var pp in new[] { new Vector2(-26.5f, 9f), new Vector2(-25.5f, 10f), new Vector2(26, 28.5f), new Vector2(-8.6f, 31f), new Vector2(-17, -27), new Vector2(-16, -28.4f) })
                Breakable.Create(root, P(pp.x, pp.y), Breakable.Kind.Pot).dropChance = 0.7f;
            // pots up on Bram's deck: the bigger reward for climbing
            for (int i = 0; i < 3; i++) Breakable.Create(root, deckPoint + deckRight * (-1.6f + i * 0.9f) + Vector3.up * 0.02f, Breakable.Kind.Pot).dropChance = 1f;
            if (!TitleMode) Chest.Create(root, "mossbrook_deck", deckPoint + deckRight * 1.2f + Vector3.up * 0.02f, 0, Reward.Glim(20), false);
            foreach (var pp in new[] { new Vector2(-34, 30), new Vector2(40, -8), new Vector2(-8, -40) }) Breakable.Create(root, P(pp.x, pp.y), Breakable.Kind.Bush);

            BuildTrainingGrove(P);

            // ---------------- life along the water and under the trees
            var deco = new System.Random(77);
            for (int i = 0; i < 40; i++)
            {
                // reeds on the brook banks
                int seg = deco.Next(1, Brook.Length - 2);
                Vector2 a0 = Brook[seg], a1 = Brook[seg + 1];
                Vector2 q = Vector2.Lerp(a0, a1, (float)deco.NextDouble());
                Vector2 side = new Vector2(-(a1 - a0).normalized.y, (a1 - a0).normalized.x) * (deco.NextDouble() > 0.5 ? 2.6f : -2.6f);
                Vector2 rp = q + side;
                if (rp.magnitude > 60 || !FreeOfBuildings(rp)) continue;
                Kit.Prop(root, deco.NextDouble() > 0.5 ? "Reeds_A" : "Reeds_B", P(rp.x, rp.y) - Vector3.up * 0.1f, (float)deco.NextDouble() * 360f, 0.8f + (float)deco.NextDouble() * 0.4f, false);
            }
            for (int i = 0; i < 6; i++)
                Kit.Prop(root, "LilyPads_A", new Vector3(Pond.x + (float)deco.NextDouble() * 10 - 5, -0.84f, Pond.y + (float)deco.NextDouble() * 10 - 5), (float)deco.NextDouble() * 360f, 1f, false);
            foreach (var lp in new[] { new Vector2(-44, -18), new Vector2(42, 10), new Vector2(-30, 44), new Vector2(20, -46) })
                Kit.Prop(root, deco.NextDouble() > 0.5 ? "Log_A" : "Log_B", P(lp.x, lp.y), (float)deco.NextDouble() * 360f, 1f, true, Surface.Wood);
            for (int i = 0; i < 30; i++)
            {
                float a = (float)deco.NextDouble() * Mathf.PI * 2, r = 46f + (float)deco.NextDouble() * 12f;
                Vector2 mp = new(Mathf.Cos(a) * r, Mathf.Sin(a) * r);
                string[] ms = { "Mushroom_Red", "Mushroom_Brown", "Mushroom_Pale", "Mushroom_Glow" };
                Kit.Prop(root, ms[deco.Next(ms.Length)], P(mp.x, mp.y), (float)deco.NextDouble() * 360f, 0.8f + (float)deco.NextDouble() * 0.6f, false);
            }
            // a lookout deck in the trees, with a heart piece for anyone who climbs it
            if (Art.HasModel("Deck_Platform"))
            {
                var deck = Kit.Prop(root, "Deck_Platform", P(-44, 4), 80, 1f, true, Surface.Wood).transform;
                Vector3 lb = deck.TransformPoint(new Vector3(0, 0, 2.55f));
                Climbable.Create(root, new Vector3(lb.x, Y(lb.x, lb.z), lb.z), deck.eulerAngles.y, 3.5f, deck.TransformPoint(new Vector3(0, 2.65f, 1.2f)), null);
                if (!TitleMode && !Game.Save.Flag("hp_lookout"))
                {
                    var hp = Pickup.Drop(deck.TransformPoint(new Vector3(0, 2.75f, 0.2f)), new Reward { kind = RewardKind.HeartPiece }, false, -1);
                    hp.flag = "hp_lookout";
                }
                Kit.Prop(root, "Lantern_Hanging", deck.TransformPoint(new Vector3(1.6f, 2.65f, 1.6f)), 0, 1f, false);
            }

            // ---------------- the small things of a lived-in village
            Prim.Place("Birdhouse_Post", root, P(-34f, 11f), 20, 1f, true, Surface.Wood);
            Prim.Place("Birdhouse_Post", root, P(-14f, -9f), 200, 1f, true, Surface.Wood);
            Prim.Place("Beehive_Skep", root, P(36f, 30f), 60, 1f, true, Surface.Wood);
            Prim.Place("Beehive_Skep", root, P(38f, 27.5f), 110, 0.9f, true, Surface.Wood);
            Prim.Place("Cart_Hay", root, P(7f, -31f), 25, 1f, true, Surface.Wood);
            Prim.Place("Washtub", root, P(-18.5f, -1.5f), 140, 1f, true, Surface.Wood);
            foreach (var fp in new[] { new Vector2(-33.5f, 2.5f), new Vector2(-26.5f, 2f), new Vector2(-9f, 29f), new Vector2(-13f, 29.5f) })
                Prim.Place("Flowerbox", root, P(fp.x, fp.y), Kit.Hash(new Vector3(fp.x, 0, fp.y)) * 360f, 1f, false, Surface.Wood);

            // ---------------- atmosphere
            var sunCol = new Color(1f, 0.85f, 0.55f, 0.16f);
            foreach (var s in new[] { new Vector3(-10, 28, 0), new Vector3(14, 30, -20), new Vector3(-24, 26, 18), new Vector3(28, 28, 30), new Vector3(0, 30, 40) })
                Kit.Shaft(root, s, new Vector3(0.35f, -1f, 0.25f), 32f, 5f, sunCol);
            Ambient.Motes(root, new Vector3(0, 2, 0), 60f, 140);

            // ---------------- grass
            Horizon.Build(root, 900f, 3);
            // ---------------- life
            var life = new System.Random(23);
            Wildlife.Birds(root, Wildlife.TreePerches(root, Y, life, 120), 14, 11);
            Wildlife.Butterflies(root, Wildlife.FlowerSpots(root, 100), 16, 12);
            Wildlife.Fish(root, Brook, Y, 1.0f, 8, 13, 2.2f);
            Wildlife.PondFish(root, new Vector3(Pond.x, -0.85f, Pond.y), 8f, -0.85f, 6, 14);
            var pondSpots = new List<Vector3>();
            for (int i = 0; i < 6; i++) { float a = i / 6f * Mathf.PI * 2; pondSpots.Add(new Vector3(Pond.x + Mathf.Cos(a) * 6f, -0.3f, Pond.y + Mathf.Sin(a) * 6f)); }
            Wildlife.Butterflies(root, pondSpots, 4, 15, true);
            Wildlife.Squirrels(root, Wildlife.TreeBases(root), 3, 16);
            Wildlife.Leaves(root, new Vector3(0, 0, 4), 44f, 24f, 70, new Color(0.62f, 0.66f, 0.3f));
            GrassField.Create(root, hf, new Rect(-62, -70, 124, 132), 5.2f,
                (x, z) =>
                {
                    var p = new Vector2(x, z);
                    if (!Free(p, 2.2f)) return 0;
                    float path = 1;
                    foreach (var pth in new[] { PathMain, PathGate, PathShop, PathGrove }) path = Mathf.Min(path, Mathf.InverseLerp(1.6f, 3.4f, HeightField.DistToPath(p, pth, out _)));
                    float brook = Mathf.InverseLerp(3.5f, 5.5f, HeightField.DistToPath(p, Brook, out _));
                    float pond = Mathf.InverseLerp(9.5f, 11f, Vector2.Distance(p, Pond));
                    return path * brook * pond * Mathf.Clamp01(Mathf.InverseLerp(64f, 50f, p.magnitude)) * (0.55f + HeightField.Noise(x, z, 0.06f, 2, 4f) * 0.9f);
                },
                (x, z) => 0.55f + Mathf.Clamp01(HeightField.Noise(x, z, 0.05f, 2, 8f) + 0.3f) * 0.55f,
                (x, z) => Mathf.Clamp01(HeightField.Noise(x, z, 0.03f, 2, 13f) * 0.8f), Art.Mat("Grass"), 3);
        }

        static readonly Vector3[] Buildings = { new(-30, 0, 6), new(30, 0, 24), new(-11, 0, 32), new(-20, 0, -30), new(-38, 0, 22), new(33, 0, -22), new(1.5f, 0, -9), new(-4, 0, 14) };

        bool FreeOfBuildings(Vector2 p)
        {
            foreach (var b in Buildings) if (Vector2.Distance(p, new Vector2(b.x, b.z)) < 7f) return false;
            return Vector2.Distance(p, GroveCenter) > 14f;
        }

        bool Free(Vector2 p, float margin)
        {
            foreach (var b in Buildings) if (Vector2.Distance(p, new Vector2(b.x, b.z)) < 7f + margin) return false;
            if (HeightField.DistToPath(p, Brook, out _) < 3.5f + margin * 0.5f) return false;
            if (Vector2.Distance(p, Pond) < 9.5f + margin) return false;
            if (Vector2.Distance(p, GroveCenter) < 15f + margin) return false;
            foreach (var path in new[] { PathMain, PathGate, PathShop, PathGrove }) if (HeightField.DistToPath(p, path, out _) < 1.8f + margin * 0.5f) return false;
            return true;
        }

        Transform Building(string id, Vector2 pos, Vector2 faceTowards, float radius, bool stilts = false)
        {
            float yaw = Mathf.Atan2(faceTowards.x - pos.x, faceTowards.y - pos.y) * Mathf.Rad2Deg;
            return House(id, new Vector3(pos.x, hf.H(pos.x, pos.y), pos.y), yaw, radius, stilts).transform;
        }

        /// <summary>A footbridge across the brook at this point (the kit bridge spans its local X).</summary>
        void Bridge(Vector2 at)
        {
            HeightField.DistToPath(at, Brook, out float along);
            // brook direction near this point
            Vector2 dir = Vector2.down;
            float acc = 0;
            for (int i = 0; i < Brook.Length - 1; i++)
            {
                float len = Vector2.Distance(Brook[i], Brook[i + 1]);
                if (along <= acc + len) { dir = (Brook[i + 1] - Brook[i]).normalized; break; }
                acc += len;
            }
            // local X must run across the brook: yaw so that (cos y, -sin y) = perpendicular
            Vector2 across = new(dir.y, -dir.x);
            float yaw = Mathf.Atan2(-across.y, across.x) * Mathf.Rad2Deg;
            bool longKit = Art.HasModel("Footbridge_Long");
            float reach = longKit ? 3.4f : 2.6f;   // the deck ends rest on the banks
            float bank = Mathf.Max(hf.H(at.x + across.x * reach, at.y + across.y * reach), hf.H(at.x - across.x * reach, at.y - across.y * reach));
            Kit.Prop(root, longKit ? "Footbridge_Long" : "Footbridge", new Vector3(at.x, bank - 0.05f, at.y), yaw, longKit ? 1f : 1.15f, true, Surface.Wood,
                t => Prim.Box(t, new Vector3(0, 0.15f, 0), new Vector3(6f, 0.3f, 2.2f), Art.Mat("Wood"), true));
        }

        GameObject House(string id, Vector3 pos, float yaw, float radius, bool stilts = false)
        {
            return Prim.Place(id, root, pos, yaw, 1f, true, Surface.Wood, t =>
            {
                var g = new GameObject("house"); g.transform.SetParent(t, false);
                if (stilts)
                {
                    for (int i = 0; i < 4; i++) Prim.Cylinder(g.transform, new Vector3((i % 2 - 0.5f) * 5f, 0, (i / 2 - 0.5f) * 5f), 0.25f, 4.3f, Art.Mat("Wood"), true);
                    Prim.Box(g.transform, new Vector3(0, 4.15f, 0), new Vector3(6.4f, 0.3f, 6.4f), Art.Mat("Planks"), true);
                    Prim.Box(g.transform, new Vector3(0, 6f, 0.8f), new Vector3(4f, 3.4f, 3.2f), Art.Mat("Planks"), true);
                    Prim.Mesh(g.transform, new MeshBuilder().Cone(new Vector3(0, 7.6f, 0.8f), 3.4f, 2.4f, 4), Art.Mat("Thatch"), "roof", true);
                }
                else
                {
                    Prim.Mesh(g.transform, new MeshBuilder().Cylinder(Vector3.zero, radius, radius * 1.2f, 20, radius * 0.92f), Art.Mat("Bark"), "stump", true);
                    Prim.Mesh(g.transform, new MeshBuilder().Cone(new Vector3(0, radius * 1.2f - 0.2f, 0), radius * 1.2f, radius * 0.9f, 20), Art.Mat("Thatch"), "roof", true);
                    Prim.Box(g.transform, new Vector3(0, 1.1f, radius * 0.97f), new Vector3(1.3f, 2.2f, 0.3f), Art.Mat("Door"), false);
                    Prim.Mesh(g.transform, new MeshBuilder().Sphere(new Vector3(radius * 0.6f, radius * 0.7f, radius * 0.75f), new Vector3(0.45f, 0.45f, 0.1f), 10, 6), Art.Mat("WindowGlow"), "window");
                }
                return g;
            });
        }

        static GameObject PhWheel(Transform t)
        {
            var g = new GameObject("wheel"); g.transform.SetParent(t, false);
            g.transform.localPosition = new Vector3(0, 2.2f, 0);
            var mb = new MeshBuilder { matrix = Matrix4x4.Rotate(Quaternion.Euler(0, 0, 90)) };
            mb.Cylinder(new Vector3(0, -0.4f, 0), 2.2f, 0.8f, 16, -1, true);
            Prim.Mesh(g.transform, mb, Art.Mat("Planks"), "wheel");
            return g;
        }

        void BuildTrainingGrove(System.Func<float, float, Vector3> P)
        {
            Vector2 c = GroveCenter;
            // stepping stones across the brook
            foreach (var s in new[] { new Vector2(13.6f, 30f), new Vector2(15.4f, 31.8f), new Vector2(17.3f, 33.4f) })
                Kit.Prop(root, "SteppingStone", new Vector3(s.x, -0.7f, s.y), Kit.Hash(new Vector3(s.x, 0, s.y)) * 360f, 1f, true, Surface.Stone,
                    t => Prim.Cylinder(t, Vector3.zero, 0.9f, 0.85f, Art.Mat("Stone"), true));
            // hedge ring with an opening to the south-west
            for (int i = 0; i < 26; i++)
            {
                float a = i / 26f * Mathf.PI * 2;
                if (a > 3.6f && a < 4.25f) continue;
                Vector2 pp = c + new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * 13.5f;
                Kit.Prop(root, "Hedge", P(pp.x, pp.y), -a * Mathf.Rad2Deg + 90, 1f, true, Surface.Grass,
                    t => Prim.Mesh(t, new MeshBuilder().Box(new Vector3(0, 1.6f, 0), new Vector3(3.6f, 3.2f, 1.6f), 0.5f), Art.Mat("BushLeaves"), "hedge", true));
            }
            Kit.Prop(root, "Signpost", P(c.x - 13f, c.y - 9f), 230, 1f, true).AddComponent<Sign>().text = "TRAINING GROVE|Run and leap! Don't look down.";
            // the pit is full of murky water: falling in sends you back
            Vector2 pc = c + new Vector2(0, 2);
            var pit = new GameObject("PitWater");
            pit.transform.SetParent(root, false);
            pit.transform.position = new Vector3(pc.x, -1.6f, pc.y);
            var bc = pit.AddComponent<BoxCollider>(); bc.isTrigger = true; bc.size = new Vector3(18, 1.2f, 18);
            pit.layer = Layers.Interact;
            pit.AddComponent<WaterVolume>().deadly = true;
            Water.Pool(root, new Vector3(pc.x, -1.35f, pc.y), 8.6f, true);
            // stepping stumps from the south-west rim to the island (gaps you clear with a running leap)
            Vector2 dir = new Vector2(-0.707f, -0.707f), side = new Vector2(0.707f, -0.707f);
            Vector2[] stumps = { pc + dir * 7.3f, pc + dir * 4.6f + side * 1.6f };
            foreach (var s2 in stumps)
                Kit.Prop(root, "Stump", new Vector3(s2.x, -2.4f, s2.y), Kit.Hash(new Vector3(s2.x, 0, s2.y)) * 360f, 1f, true, Surface.Wood,
                    t => Prim.Cylinder(t, Vector3.zero, 1.0f, 2.6f, Art.Mat("Bark"), true));
            // the island with the chest
            if (Art.HasModel("Stump_Island")) Prim.Place("Stump_Island", root, new Vector3(pc.x, -2.3f, pc.y), 200, 1f, true, Surface.Wood);
            else Kit.Prop(root, "Ledge", new Vector3(pc.x, -2.3f, pc.y), 45, 1f, true, Surface.Stone,
                t => Prim.Box(t, new Vector3(0, 1.25f, 0), new Vector3(3.6f, 2.5f, 3.6f), Art.Mat("Stone"), true));
            if (!TitleMode)
            {
                Chest.Create(root, "wayblade", new Vector3(pc.x + 0.5f, 0.2f, pc.y + 0.5f), 225, Reward.Of(ItemId.Wayblade), true);
                Pickup.Drop(new Vector3(stumps[1].x, 0.4f, stumps[1].y), Reward.Glim(5), false, -1);
            }
            Kit.Shaft(root, new Vector3(c.x, 26, c.y), new Vector3(0.2f, -1f, 0.1f), 28f, 6f, new Color(1f, 0.9f, 0.6f, 0.22f));
        }

        void ApplyGate(bool open)
        {
            if (gateBlocker) gateBlocker.enabled = !open;
            if (gate)
            {
                var dl = Kit.Find(gate, "door_L"); var dr = Kit.Find(gate, "door_R"); var dc = Kit.Find(gate, "collider_doors");
                if (dl) dl.localRotation = Quaternion.Euler(0, open ? -100 : 0, 0) * Quaternion.identity;
                if (dr) dr.localRotation = Quaternion.Euler(0, open ? 100 : 0, 0);
                if (dc) foreach (var c in dc.GetComponents<Collider>()) c.enabled = !open;
            }
            if (open && kit) { kit.transform.position = new Vector3(10.5f, hf.H(10.5f, -55f), -55f); kit.transform.rotation = Quaternion.Euler(0, 120, 0); }
        }

        public override void OnStoryFlag(string flag)
        {
            if (flag == "gate_open") ApplyGate(true);
        }

        public override void OnEnter()
        {
            if (Game.Save.Flag("met_fen") && !Game.Save.Flag("talked_ysolde")) Game.Instance.Player.Fen.PendingHint = "Elder Ysolde lives in the great stump across the brook. Let's go and see her!";
        }

        public override MapData Minimap()
        {
            var d = MapPainter.PaintCached("mossbrook", new Rect(-72, -82, 144, 154), 256, (x, z) =>
            {
                foreach (var b in Buildings) if (Vector2.Distance(new Vector2(x, z), new Vector2(b.x, b.z)) < 3.6f) return MapPainter.Building;
                if (Vector2.Distance(new Vector2(x, z), GroveCenter + new Vector2(0, 2)) < 8f) return MapPainter.Water * 0.8f;
                return MapPainter.FromSplat(hf, x, z, -0.75f);
            });
            d.markers.Add((new Vector3(16, 0, -70), UIKit.Gold));
            if (!Game.Save.Flag("talked_ysolde")) d.markers.Add((new Vector3(27, 0, 20), UIKit.Sky));
            else if (!Game.Save.Has(ItemId.Wayblade)) d.markers.Add((new Vector3(40, 0, 54), UIKit.Sky));
            return d;
        }

        public override List<string> MapLines(SaveData s) => new()
        {
            "Mossbrook — a glade of giant trees, cut by a quick brook.",
            "• Your home — west",
            "• Elder Ysolde's stump — across the footbridge, east",
            "• Pell's shop — north, by the well",
            "• Training Grove — over the stepping stones, north-east",
            "• The water-wheel and pond — south of the square",
            "• Village gate to Greenreach — follow the south road",
        };
    }

    public class Spin : MonoBehaviour
    {
        public Vector3 axis = Vector3.up;
        public float speed = 20f;
        Transform t;
        void Start() { t = Kit.Find(transform, "wheel") ?? (transform.childCount > 0 ? transform.GetChild(0) : transform); }
        void Update() => t.Rotate(axis, speed * Time.deltaTime, Space.Self);
    }
}
