using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    /// <summary>Rootdeep Hollow: the shrine beneath the Warden. Rooms on a grid; puzzles; the Barkknight; Gorrath.</summary>
    public class RootdeepRegion : Region
    {
        public override string Id => "rootdeep";
        public override string DisplayName => "Rootdeep Hollow";
        public override string DungeonId => "rootdeep";

        const float H = 7f;          // wall height
        const float ArenaY = -20f;
        static readonly Vector3 ArenaC = new(-42, ArenaY, 20);
        const float ArenaR = 12f;

        struct Room { public string id; public Rect r; public float y; public bool ceiling; }
        readonly List<Room> rooms = new();
        readonly List<(Vector3 p, bool xWall)> doors = new();
        readonly List<Rect> holes = new();
        Transform geo;
        Gorrath boss;

        public RootdeepRegion()
        {
            Mood = new LightingMood
            {
                outdoor = false, fogStart = 3f, fogMax = 0.85f, indoorFogDensity = 0.035f,
                indoorAmbientSky = new Color(0.36f, 0.42f, 0.36f), indoorAmbientGround = new Color(0.16f, 0.13f, 0.1f),
                indoorFog = new Color(0.08f, 0.1f, 0.08f), indoorKey = new Color(0.3f, 0.38f, 0.34f), indoorKeyDir = new Vector3(55, 30, 0),
                bloom = 1.0f, saturation = 4f, contrast = 14f, exposure = 0.55f, vignette = 0.32f,
            };
            musicDay = "rootdeep"; ambDay = "amb_dungeon";
            SaveSpawn = "entry"; RespawnSpawn = "entry";
            KillY = -45f;
        }

        static Rect R(float x0, float z0, float x1, float z1) => Rect.MinMaxRect(x0, z0, x1, z1);

        protected override void BuildRegion()
        {
            geo = new GameObject("Geometry").transform; geo.SetParent(root, false);
            Spawn("entry", new Vector3(0, 0.05f, -4.5f), 0);
            Spawn("arena", ArenaC + new Vector3(0, 0.1f, -8), 0);

            // ---------------- rooms
            AddRoom("R0", R(-6, -8, 6, 8));
            AddRoom("R1", R(-10, 8, 10, 32));
            AddRoom("R2", R(-26, 12, -10, 28));
            AddRoom("R2a", R(-22, 28, -16, 32));          // key alcove
            AddRoom("R3", R(10, 12, 26, 32));
            AddRoom("R3a", R(26, 18, 30, 24));             // compass alcove
            AddRoom("R5", R(-8, 32, 8, 48));
            AddRoom("R5b", R(-5, 48, 5, 56));
            AddRoom("R6", R(10, 32, 26, 48));
            AddRoom("R7", R(26, 32, 46, 48));
            AddRoom("C", R(-36, 16, -26, 24));             // corridor to the boss hole
            // doors (position on a wall line, and whether the wall runs along x)
            doors.Add((new Vector3(0, 0, 8), true));        // R0 - R1
            doors.Add((new Vector3(-10, 0, 20), false));    // R1 - R2
            doors.Add((new Vector3(10, 0, 20), false));     // R1 - R3
            doors.Add((new Vector3(0, 0, 32), true));       // R1 - R5 (locked)
            doors.Add((new Vector3(-19, 0, 28), true));     // R2 - alcove (bars)
            doors.Add((new Vector3(26, 0, 21), false));     // R3 - alcove (bars)
            doors.Add((new Vector3(0, 0, 48), true));       // R5 - R5b (bars)
            doors.Add((new Vector3(18, 0, 32), true));      // R3 - R6 (bars, eye)
            doors.Add((new Vector3(26, 0, 40), false));     // R6 - R7 (locked)
            doors.Add((new Vector3(-26, 0, 20), false));    // R2 - corridor (boss door)
            doors.Add((new Vector3(0, 0, -8), true));       // entrance
            holes.Add(R(-35, 18, -31, 22));                 // the drop to Gorrath
            holes.Add(R(32, 34, 40, 46));                   // R7 chasm

            BuildGeometry();
            BuildArena();
            Populate();
        }

        void AddRoom(string id, Rect r, float y = 0, bool ceiling = true) => rooms.Add(new Room { id = id, r = r, y = y, ceiling = ceiling });

        // ------------------------------------------------------------------ geometry
        void BuildGeometry()
        {
            var floorMat = Art.Mat("DungeonFloor");
            var wallMat = Art.Mat("DungeonWall");
            // floors (minus holes) and ceilings
            foreach (var rm in rooms)
            {
                foreach (var piece in Subtract(rm.r, holes))
                {
                    var f = Prim.Box(geo, new Vector3(piece.center.x, rm.y - 0.5f, piece.center.y), new Vector3(piece.width, 1f, piece.height), floorMat, true, "floor_" + rm.id, 0.25f);
                    f.AddComponent<SurfaceTag>().surface = Surface.Stone;
                    WorldUV(f);
                }
                if (rm.ceiling)
                {
                    var c = Prim.Box(geo, new Vector3(rm.r.center.x, rm.y + H + 0.5f, rm.r.center.y), new Vector3(rm.r.width + 1, 1f, rm.r.height + 1), wallMat, true, "ceiling_" + rm.id, 0.25f);
                    c.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.TwoSided;
                }
            }
            // walls: merge every room side onto shared lines, then cut the doors out
            var lines = new Dictionary<(bool, int), List<Vector2>>();
            void AddSide(bool alongX, float coord, float a, float b)
            {
                var key = (alongX, Mathf.RoundToInt(coord * 10));
                if (!lines.TryGetValue(key, out var l)) lines[key] = l = new List<Vector2>();
                l.Add(new Vector2(Mathf.Min(a, b), Mathf.Max(a, b)));
            }
            foreach (var rm in rooms)
            {
                AddSide(true, rm.r.yMin, rm.r.xMin, rm.r.xMax);
                AddSide(true, rm.r.yMax, rm.r.xMin, rm.r.xMax);
                AddSide(false, rm.r.xMin, rm.r.yMin, rm.r.yMax);
                AddSide(false, rm.r.xMax, rm.r.yMin, rm.r.yMax);
            }
            foreach (var kv in lines)
            {
                bool alongX = kv.Key.Item1;
                float coord = kv.Key.Item2 / 10f;
                var merged = Merge(kv.Value);
                // remove the parts shared by two rooms that touch along their whole length?  No: interior lines between rooms
                // are real walls; door gaps make the openings.
                foreach (var seg in merged)
                {
                    var solid = new List<Vector2> { seg };
                    foreach (var d in doors)
                    {
                        if (d.xWall != alongX) continue;
                        float dc = alongX ? d.p.z : d.p.x, da = alongX ? d.p.x : d.p.z;
                        if (Mathf.Abs(dc - coord) > 0.1f) continue;
                        solid = Cut(solid, da - 1.3f, da + 1.3f);
                        // lintel over the door
                        Wall(alongX, coord, da - 1.3f, da + 1.3f, 3.3f, H, wallMat);
                    }
                    foreach (var s in solid) Wall(alongX, coord, s.x, s.y, 0, H, wallMat);
                }
            }
            // walls round the holes (drop shafts) so they read as pits, plus kill volumes beneath
            foreach (var h in holes)
            {
                var pit = new GameObject("PitHazard"); pit.transform.SetParent(geo, false);
                bool chasm = h.center.x > 0;
                pit.transform.position = new Vector3(h.center.x, chasm ? -6f : ArenaY - 30f, h.center.y);
                var bc = pit.AddComponent<BoxCollider>(); bc.isTrigger = true; bc.size = new Vector3(h.width, 2f, h.height);
                pit.layer = Layers.Interact;
                if (chasm)
                {
                    pit.AddComponent<Hazard>().pit = true;
                    // chasm walls going down into darkness
                    Prim.Box(geo, new Vector3(h.center.x, -4f, h.yMin - 0.3f), new Vector3(h.width, 8f, 0.6f), wallMat, true);
                    Prim.Box(geo, new Vector3(h.center.x, -4f, h.yMax + 0.3f), new Vector3(h.width, 8f, 0.6f), wallMat, true);
                    Prim.Box(geo, new Vector3(h.xMin - 0.3f, -4f, h.center.y), new Vector3(0.6f, 8f, h.height), wallMat, true);
                    Prim.Box(geo, new Vector3(h.xMax + 0.3f, -4f, h.center.y), new Vector3(0.6f, 8f, h.height), wallMat, true);
                }
                else
                {
                    // the boss shaft
                    Prim.Box(geo, new Vector3(h.center.x, ArenaY / 2f + 2f, h.yMin - 0.3f), new Vector3(h.width + 1.2f, -ArenaY - 4f, 0.6f), wallMat, true);
                    Prim.Box(geo, new Vector3(h.center.x, ArenaY / 2f + 2f, h.yMax + 0.3f), new Vector3(h.width + 1.2f, -ArenaY - 4f, 0.6f), wallMat, true);
                    Prim.Box(geo, new Vector3(h.xMin - 0.3f, ArenaY / 2f + 2f, h.center.y), new Vector3(0.6f, -ArenaY - 4f, h.height), wallMat, true);
                    Prim.Box(geo, new Vector3(h.xMax + 0.3f, ArenaY / 2f + 2f, h.center.y), new Vector3(0.6f, -ArenaY - 4f, h.height), wallMat, true);
                }
            }
            // decoration: the great root column in R1, hanging roots, pillars
            Kit.Prop(geo, "RootColumn", new Vector3(0, 0, 20), 0, 1f, true, Surface.Wood, t =>
            {
                var g = new GameObject("column"); g.transform.SetParent(t, false);
                Prim.Mesh(g.transform, new MeshBuilder().Cylinder(Vector3.zero, 2.6f, H, 16, 1.8f), Art.Mat("Roots"), "trunk", true);
                for (int i = 0; i < 6; i++)
                {
                    var mb = new MeshBuilder { matrix = Matrix4x4.TRS(Quaternion.Euler(0, i * 60, 0) * new Vector3(0, 0.3f, 2.2f), Quaternion.Euler(70, i * 60, 0), Vector3.one) };
                    mb.Cylinder(Vector3.zero, 0.5f, 2.6f, 8, 0.15f);
                    Prim.Mesh(g.transform, mb, Art.Mat("Roots"), "root", true);
                }
                return g;
            });
            foreach (var rm in rooms)
            {
                if (rm.r.width < 10) continue;
                for (int i = 0; i < 3; i++)
                {
                    var p = new Vector3(rm.r.xMin + 2 + Kit.Hash(new Vector3(rm.r.x + i, 0, rm.r.y)) * (rm.r.width - 4), H, rm.r.yMin + 2 + Kit.Hash(new Vector3(rm.r.y, 0, rm.r.x + i)) * (rm.r.height - 4));
                    Kit.Prop(geo, "HangingRoots", p, i * 70, 1f, false, Surface.Wood, t =>
                        Prim.Mesh(t, new MeshBuilder().Cylinder(new Vector3(0, -2.5f, 0), 0.04f, 2.5f, 5, 0.12f).Cylinder(new Vector3(0.3f, -1.8f, 0.2f), 0.03f, 1.8f, 5, 0.1f), Art.Mat("Roots"), "roots"));
                }
            }
        }

        static void WorldUV(GameObject g)
        {
            var mf = g.GetComponent<MeshFilter>();
            var m = mf.sharedMesh;
            var v = m.vertices; var n = m.normals; var uv = new Vector2[v.Length];
            for (int i = 0; i < v.Length; i++)
            {
                Vector3 w = g.transform.TransformPoint(v[i]);
                uv[i] = Mathf.Abs(n[i].y) > 0.5f ? new Vector2(w.x, w.z) : Mathf.Abs(n[i].x) > 0.5f ? new Vector2(w.z, w.y) : new Vector2(w.x, w.y);
            }
            m.uv = uv;
            m.RecalculateTangents();
        }

        void Wall(bool alongX, float coord, float a, float b, float y0, float y1, Material mat)
        {
            float len = b - a;
            if (len < 0.05f) return;
            float mid = (a + b) / 2;
            Vector3 c = alongX ? new Vector3(mid, (y0 + y1) / 2, coord) : new Vector3(coord, (y0 + y1) / 2, mid);
            Vector3 size = alongX ? new Vector3(len, y1 - y0, 0.6f) : new Vector3(0.6f, y1 - y0, len);
            var w = Prim.Box(geo, c, size, mat, true, "wall", 0.25f);
            w.AddComponent<SurfaceTag>().surface = Surface.Stone;
            WorldUV(w);
        }

        static List<Vector2> Merge(List<Vector2> segs)
        {
            segs.Sort((p, q) => p.x.CompareTo(q.x));
            var outL = new List<Vector2>();
            foreach (var s in segs)
            {
                if (outL.Count > 0 && s.x <= outL[^1].y + 0.01f) outL[^1] = new Vector2(outL[^1].x, Mathf.Max(outL[^1].y, s.y));
                else outL.Add(s);
            }
            return outL;
        }

        static List<Vector2> Cut(List<Vector2> segs, float a, float b)
        {
            var o = new List<Vector2>();
            foreach (var s in segs)
            {
                if (b <= s.x || a >= s.y) { o.Add(s); continue; }
                if (a > s.x) o.Add(new Vector2(s.x, a));
                if (b < s.y) o.Add(new Vector2(b, s.y));
            }
            return o;
        }

        static List<Rect> Subtract(Rect r, List<Rect> holes)
        {
            var list = new List<Rect> { r };
            foreach (var h in holes)
            {
                var next = new List<Rect>();
                foreach (var p in list)
                {
                    if (!p.Overlaps(h)) { next.Add(p); continue; }
                    if (h.yMin > p.yMin) next.Add(Rect.MinMaxRect(p.xMin, p.yMin, p.xMax, h.yMin));
                    if (h.yMax < p.yMax) next.Add(Rect.MinMaxRect(p.xMin, h.yMax, p.xMax, p.yMax));
                    float y0 = Mathf.Max(p.yMin, h.yMin), y1 = Mathf.Min(p.yMax, h.yMax);
                    if (h.xMin > p.xMin) next.Add(Rect.MinMaxRect(p.xMin, y0, h.xMin, y1));
                    if (h.xMax < p.xMax) next.Add(Rect.MinMaxRect(h.xMax, y0, p.xMax, y1));
                }
                list = next;
            }
            return list;
        }

        // ------------------------------------------------------------------ the boss arena
        void BuildArena()
        {
            var floor = Prim.Mesh(geo, new MeshBuilder().Cylinder(new Vector3(0, -1f, 0), ArenaR + 1f, 1f, 40), Art.Mat("DungeonFloor"), "arena_floor", true);
            floor.transform.position = ArenaC;
            WorldUV(floor);
            floor.AddComponent<SurfaceTag>().surface = Surface.Stone;
            for (int i = 0; i < 20; i++)
            {
                float a = i / 20f * Mathf.PI * 2;
                Vector3 p = ArenaC + new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)) * (ArenaR + 0.6f);
                var w = Prim.Box(geo, p + Vector3.up * 6f, new Vector3(4.2f, 12f, 1f), Art.Mat("DungeonWall"), true, "arena_wall");
                w.transform.rotation = Quaternion.Euler(0, -a * Mathf.Rad2Deg + 90, 0);
                WorldUV(w);
                w.AddComponent<SurfaceTag>().surface = Surface.Stone;
                Kit.Prop(geo, "RootColumn", p + Vector3.up * 0f, a * 57f, 0.5f, false, Surface.Wood, null);
            }
            // a webbed ceiling with a hole where you fell through
            var web = Prim.Mesh(geo, new MeshBuilder().Disc(Vector3.zero, ArenaR + 1f, Vector3.down, 40), Art.Mat("Thorns"), "arena_ceiling");
            web.transform.position = ArenaC + Vector3.up * 12f;
            for (int i = 0; i < 6; i++)
            {
                float a = i * 60 * Mathf.Deg2Rad;
                Torch.Create(geo, ArenaC + new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)) * (ArenaR - 1.5f), true);
            }
            Kit.Shaft(geo, new Vector3(-33, ArenaY + 12, 20), Vector3.down, 12f, 4f, new Color(0.6f, 0.8f, 0.6f, 0.25f));
        }

        // ------------------------------------------------------------------ contents
        void Populate()
        {
            var s = Game.Save;
            // R0: entrance
            Torch.Create(root, new Vector3(-4, 0, -2), true);
            Torch.Create(root, new Vector3(4, 0, -2), true);
            Chest.Create(root, "rd_embers", new Vector3(-4, 0, 5), 90, new Reward { kind = RewardKind.EmberBranches, amount = 3 }, false);
            for (int i = 0; i < 3; i++) Breakable.Create(root, new Vector3(4 - i * 0.9f, 0, 6.5f), Breakable.Kind.Pot);
            var exit = LoadingZone.Create(root, new Vector3(0, 0, -8.6f), new Vector3(3, 3, 0.8f), 0, "grove", "dungeon_exit");
            Door.Create(root, "rd_r0", new Vector3(0, 0, 8), 0, Door.Kind.Plain);
            Kit.Shaft(root, new Vector3(2, H, 0), new Vector3(0.2f, -1, 0.1f), 7.5f, 2.5f, new Color(0.7f, 0.9f, 0.7f, 0.25f));

            // R1: the great root chamber
            Door.Create(root, "rd_r2", new Vector3(-10, 0, 20), 90, Door.Kind.Plain);
            Door.Create(root, "rd_r3", new Vector3(10, 0, 20), 90, Door.Kind.Plain);
            Door.Create(root, "rd_r5", new Vector3(0, 0, 32), 0, Door.Kind.Locked);
            foreach (var p in new[] { new Vector3(-8, 0, 10), new Vector3(8, 0, 10), new Vector3(-8, 0, 30), new Vector3(8, 0, 30) }) Torch.Create(root, p, true);
            Enemies.Spawn("Snapvine", root, new Vector3(-6, 0, 14));
            Enemies.Spawn("Snapvine", root, new Vector3(6, 0, 26));
            for (int i = 0; i < 4; i++) Breakable.Create(root, new Vector3(-8.5f, 0, 18 + i * 0.9f), Breakable.Kind.Pot);
            Kit.Shaft(root, new Vector3(-3, H, 17), new Vector3(0.3f, -1, 0.2f), 7.5f, 3f, new Color(0.7f, 0.9f, 0.7f, 0.22f));
            Kit.Shaft(root, new Vector3(4, H, 24), new Vector3(-0.2f, -1, -0.1f), 7.5f, 2.5f, new Color(0.7f, 0.9f, 0.7f, 0.18f));

            // R2: the block and the switch → key; map; the boss door
            var block = PushBlock.Create(root, new Vector3(-16, 0, 20));
            FloorSwitch.Create(root, new Vector3(-20, 0.02f, 24), "rd_r2switch");
            var bars2 = Door.Create(root, "rd_r2bars", new Vector3(-19, 0, 28), 0, Door.Kind.Barred);
            WorldEvents.On("rd_r2switch", () => { bars2.Activate(true); Solved(); });
            if (s.Flag("door:rd_r2bars")) bars2.SetOpen(true, true);
            Chest.Create(root, "rd_key1", new Vector3(-19, 0, 30.5f), 180, new Reward { kind = RewardKind.SmallKey }, false);
            Chest.Create(root, "rd_map", new Vector3(-23, 0, 14.5f), 0, new Reward { kind = RewardKind.Map }, true);
            Door.Create(root, "rd_boss", new Vector3(-26, 0, 20), 90, Door.Kind.Boss);
            Torch.Create(root, new Vector3(-24, 0, 26), true);
            Torch.Create(root, new Vector3(-12, 0, 14), true);
            var sign = Kit.Prop(root, "Tablet", new Vector3(-12.6f, 0, 26), 270, 1f, true, Surface.Stone, t => Prim.Box(t, new Vector3(0, 0.8f, 0), new Vector3(1.2f, 1.6f, 0.3f), Art.Mat("StoneDark"), true));
            sign.AddComponent<Sign>().text = "Carved letters, half lost to roots:|\"WHAT IS HEAVY OPENS WHAT IS BARRED.\"";

            // R3: torches → compass; the eye above the north bars
            Torch.Create(root, new Vector3(14, 0, 14), true);
            Torch.Create(root, new Vector3(13, 0, 29), false, "rd_r3torch", 30f);
            Torch.Create(root, new Vector3(23, 0, 29), false, "rd_r3torch", 30f);
            var bars3 = Door.Create(root, "rd_r3bars", new Vector3(26, 0, 21), 90, Door.Kind.Barred);
            WorldEvents.On("rd_r3torch", () => { bars3.Activate(true); Solved(); });
            if (s.Flag("door:rd_r3bars")) bars3.SetOpen(true, true);
            Chest.Create(root, "rd_compass", new Vector3(28.3f, 0, 21), 270, new Reward { kind = RewardKind.Compass }, true);
            Enemies.Spawn("Duskwing", root, new Vector3(18, 0, 22));
            Enemies.Spawn("Duskwing", root, new Vector3(22, 0, 16));
            var bars6 = Door.Create(root, "rd_r6", new Vector3(18, 0, 32), 0, Door.Kind.Barred);
            if (s.Flag("door:rd_r6")) bars6.SetOpen(true, true);
            else EyeSwitch.Create(root, new Vector3(21.5f, 5.2f, 31.6f), 180, "rd_eye1");
            WorldEvents.On("rd_eye1", () => { bars6.Activate(true); Solved(); });

            // R5: the Barkknight
            Door.Create(root, "rd_r5b", new Vector3(0, 0, 48), 0, Door.Kind.Barred);
            var bars5 = FindDoor("rd_r5b");
            foreach (var p in new[] { new Vector3(-6, 0, 34), new Vector3(6, 0, 34), new Vector3(-6, 0, 46), new Vector3(6, 0, 46) }) Torch.Create(root, p, true);
            if (!s.Flag("rd_knight"))
            {
                StoryTrigger.Create(root, new Vector3(0, 0, 36), new Vector3(10, 3, 2), "rd_knight_intro", p =>
                {
                    var k = Enemies.Spawn("Barkknight", root, new Vector3(0, 0, 44), 180);
                    k.Died += _ => { s.SetFlag("rd_knight"); bars5.Activate(true); Solved(); AudioManager.Instance.PlayMusic(musicDay); };
                    AudioManager.Instance.PlayMusic("miniboss", 0.5f);
                    UIRoot.Instance.Hud.ShowAreaName("Barkknight", "Guardian of the Hollow");
                    p.Fen.PendingHint = "Watch his shield arm! Wait for the big axe swing, then strike!";
                });
            }
            else bars5.SetOpen(true, true);
            Chest.Create(root, "rd_sling", new Vector3(0, 0, 53), 180, Reward.Of(ItemId.SeedSling), true);

            // R6: podspitters (reflect their seeds), second key
            Door.Create(root, "rd_r7", new Vector3(26, 0, 40), 90, Door.Kind.Locked);
            Enemies.Spawn("Podspitter", root, new Vector3(14, 0, 44));
            Enemies.Spawn("Podspitter", root, new Vector3(22, 0, 45));
            Enemies.Spawn("Duskwing", root, new Vector3(18, 0, 38));
            Chest.Create(root, "rd_key2", new Vector3(23.5f, 0, 46), 180, new Reward { kind = RewardKind.SmallKey }, false);
            foreach (var p in new[] { new Vector3(12, 0, 34), new Vector3(24, 0, 34) }) Torch.Create(root, p, true);

            // R7: the chasm; shoot the far eye to extend the bridge
            var bridge = Kit.Prop(root, "RootBridge", new Vector3(36, -0.25f, 40), 90, 1f, true, Surface.Wood,
                t => Prim.Box(t, new Vector3(0, 0, 0), new Vector3(2.4f, 0.5f, 8.4f), Art.Mat("Roots"), true));
            bool bridgeOut = s.Flag("rd_bridge");
            bridge.SetActive(bridgeOut);
            if (!bridgeOut)
            {
                EyeSwitch.Create(root, new Vector3(45.6f, 3.2f, 40), 270, "rd_eye2");
                WorldEvents.On("rd_eye2", () => { s.SetFlag("rd_bridge"); Game.Instance.StartCoroutine(RaiseBridge(bridge)); });
            }
            Chest.Create(root, "rd_bosskey", new Vector3(43.5f, 0, 40), 270, new Reward { kind = RewardKind.BossKey }, true);
            foreach (var p in new[] { new Vector3(28, 0, 34), new Vector3(28, 0, 46), new Vector3(44, 0, 34), new Vector3(44, 0, 46) }) Torch.Create(root, p, true);
            Kit.Shaft(root, new Vector3(36, H, 40), new Vector3(0.1f, -1f, 0), 16f, 4f, new Color(0.6f, 0.85f, 0.65f, 0.2f));

            // the corridor and the drop
            Torch.Create(root, new Vector3(-28, 0, 22.5f), true);
            StoryTrigger.Create(root, ArenaC + new Vector3(0, 0.2f, 0), new Vector3(ArenaR * 2, 4, ArenaR * 2), "rd_boss_intro", p => Game.Instance.StartCoroutine(BossIntro(p)),
                () => !Game.Save.Flag("boss_defeated"));
            if (s.Flag("boss_defeated")) SpawnWarp();
            var soft = new GameObject("SoftLanding"); soft.transform.SetParent(root, false);
            soft.transform.position = new Vector3(-33, ArenaY + 4f, 20);
            var sbc = soft.AddComponent<BoxCollider>(); sbc.isTrigger = true; sbc.size = new Vector3(6, 3, 6);
            soft.layer = Layers.Interact;
            soft.AddComponent<FallReset>();
        }

        Door FindDoor(string id)
        {
            foreach (var d in root.GetComponentsInChildren<Door>(true)) if (d.id == id) return d;
            return null;
        }

        static void Solved()
        {
            AudioManager.Instance.Jingle("jingle_puzzle_solved");
        }

        IEnumerator RaiseBridge(GameObject bridge)
        {
            Solved();
            var g = Game.Instance;
            g.SetMode(GameMode.Cutscene);
            g.Cam.Shot(new Vector3(30, 5, 34), new Vector3(36, 0, 40));
            yield return new WaitForSeconds(0.6f);
            bridge.SetActive(true);
            Vector3 end = bridge.transform.position;
            float t = 0;
            AudioManager.SfxAt("door_slide", end, 1f, 0.7f);
            while (t < 1.4f)
            {
                t += Time.deltaTime;
                bridge.transform.position = end + Vector3.down * 6f * (1 - Mathf.SmoothStep(0, 1, t / 1.4f));
                yield return null;
            }
            bridge.transform.position = end;
            g.Cam.Shake(0.2f);
            yield return new WaitForSeconds(0.5f);
            g.Cam.EndShot();
            g.SetMode(GameMode.Playing);
        }

        IEnumerator BossIntro(PlayerController p)
        {
            var g = Game.Instance;
            g.SetMode(GameMode.Cutscene);
            AudioManager.Instance.PlayMusic(null, 0.3f);
            boss = (Gorrath)Enemies.Spawn("Gorrath", root, ArenaC, 180);
            g.Cam.Shot(ArenaC + new Vector3(0, 3, -10), ArenaC + new Vector3(0, 10, 0));
            yield return new WaitForSeconds(1.2f);
            AudioManager.SfxAt("boss_roar", ArenaC + Vector3.up * 10);
            g.Cam.Shake(0.4f);
            UIRoot.Instance.Hud.ShowAreaName("Gorrath", "the Thornmother");
            yield return new WaitForSeconds(2.4f);
            g.Cam.EndShot();
            g.SetMode(GameMode.Playing);
            AudioManager.Instance.PlayMusic("boss", 0.3f);
            boss.Begin();
            boss.Died += _ =>
            {
                Game.Save.SetFlag("boss_defeated");
                AudioManager.Instance.Jingle("jingle_boss_defeated");
                Game.Instance.Delay(4f, () => { AudioManager.Instance.PlayMusic("rootdeep"); SpawnWarp(); });
                p.Fen.PendingHint = "You did it! That blue light... it'll take us back up to the Warden!";
            };
        }

        void SpawnWarp()
        {
            var w = new GameObject("Warp");
            w.transform.SetParent(root, false);
            w.transform.position = ArenaC + new Vector3(0, 0.1f, 4);
            Fx.Glow(w.transform, new Color(0.4f, 0.7f, 1f), 3f, 8f).transform.localPosition = Vector3.up * 1.5f;
            Prim.Mesh(w.transform, new MeshBuilder().Cylinder(Vector3.zero, 1.6f, 0.05f, 32), Art.Mat("SwitchBlue"), "warp_disc");
            Kit.Shaft(w.transform, w.transform.position + Vector3.up * 12f, Vector3.down, 12f, 3f, new Color(0.4f, 0.7f, 1f, 0.4f));
            var z = LoadingZone.Create(root, w.transform.position, new Vector3(2.4f, 3f, 2.4f), 0, "grove", "dungeon_exit");
        }

        /// <summary>Shots for the capture tour.</summary>
        public IEnumerable<(string, Vector3, Vector3)> ShotList()
        {
            yield return ("r1", new Vector3(-8, 5, 10), new Vector3(2, 1, 22));
            yield return ("r2", new Vector3(-12, 5, 14), new Vector3(-20, 1, 22));
            yield return ("r3", new Vector3(12, 5, 14), new Vector3(20, 1, 26));
            yield return ("r7", new Vector3(28, 5, 34), new Vector3(42, 1, 42));
            yield return ("arena", ArenaC + new Vector3(-9, 6, -9), ArenaC + Vector3.up * 2);
        }

        public override List<string> MapLines(SaveData s)
        {
            if (!s.Has(ItemId.Map)) return new List<string> { "You don't have this place's map yet.", "", "Somewhere in these chambers, a chest holds one." };
            var l = new List<string>
            {
                "Rootdeep Hollow — chambers beneath the Warden's roots.",
                "◆ Entry hall → the great root chamber",
                "◆ West: a chamber with a stone block" + (s.Flag("chest:rd_key1") ? "  ✓" : ""),
                "◆ East: a chamber of cold braziers" + (s.Flag("chest:rd_compass") ? "  ✓" : ""),
                "◆ North: the guardian's hall (locked)" + (s.Flag("rd_knight") ? "  ✓" : ""),
                "◆ North-east: a chamber beyond iron bars, and a chasm",
                "◆ The thorn-bound door — west, past the block",
            };
            if (s.Has(ItemId.Compass))
                l.Add("<color=#F2C46B>Compass:</color> treasure remains — " + (s.Flag("chest:rd_bosskey") ? "none." : "far east, past the chasm.") + "  The Thornmother sleeps deep below the west.");
            return l;
        }
    }
}
