using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    /// <summary>Rootdeep Hollow: the shrine beneath the Warden. Built from the dungeon kit on its 4 m grid
    /// (room edges at 4k+2, so every door sits in the middle of a 4 m wall segment); procedural stand-ins
    /// where a kit piece is missing. Puzzles, the Barkknight, Gorrath.</summary>
    public class RootdeepRegion : Region
    {
        public override string Id => "rootdeep";
        public override string DisplayName => "Rootdeep Hollow";
        public override string DungeonId => "rootdeep";

        const float H = 6f;          // wall height (the kit's)
        const float ArenaY = -20f;
        static readonly Vector3 ArenaC = new(-41, ArenaY, 20);
        const float ArenaR = 12f;

        struct Room { public string id; public Rect r; }
        readonly List<Room> rooms = new();
        readonly List<Vector3> doors = new();          // positions on wall lines
        readonly List<Rect> holes = new();
        readonly Dictionary<Vector2Int, string> specialWalls = new();
        Transform geo;
        Gorrath boss;
        bool kit;

        public RootdeepRegion()
        {
            Mood = new LightingMood
            {
                outdoor = false, fogStart = 3f, fogMax = 0.85f, indoorFogDensity = 0.03f,
                indoorAmbientSky = new Color(0.34f, 0.44f, 0.4f), indoorAmbientGround = new Color(0.16f, 0.13f, 0.1f),
                indoorFog = new Color(0.06f, 0.09f, 0.08f), indoorKey = new Color(0.28f, 0.4f, 0.36f), indoorKeyDir = new Vector3(55, 30, 0),
                lift = new Color(0.96f, 1.0f, 0.98f), gain = new Color(1.05f, 0.99f, 0.9f),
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
            kit = Art.HasModel("Dng_Wall_Plain");
            Spawn("entry", new Vector3(0, 0.05f, -6.5f), 0);
            Spawn("arena", ArenaC + new Vector3(0, 0.1f, -8), 0);

            AddRoom("R0", R(-6, -10, 6, 6));
            AddRoom("R1", R(-10, 6, 10, 30));
            AddRoom("R2", R(-26, 10, -10, 30));
            AddRoom("R2a", R(-22, 30, -18, 34));         // key alcove
            AddRoom("R3", R(10, 10, 26, 30));
            AddRoom("R3a", R(26, 18, 30, 22));           // compass alcove
            AddRoom("R5", R(-6, 30, 6, 46));
            AddRoom("R5b", R(-6, 46, 6, 54));
            AddRoom("R6", R(10, 30, 26, 46));
            AddRoom("R7", R(26, 30, 46, 46));
            AddRoom("C", R(-38, 14, -26, 26));           // corridor to the boss shaft
            doors.Add(new Vector3(0, 0, -10));           // entrance
            doors.Add(new Vector3(0, 0, 6));             // R0 - R1
            doors.Add(new Vector3(-10, 0, 20));          // R1 - R2
            doors.Add(new Vector3(10, 0, 20));           // R1 - R3
            doors.Add(new Vector3(0, 0, 30));            // R1 - R5 (locked)
            doors.Add(new Vector3(-20, 0, 30));          // R2 - alcove (bars)
            doors.Add(new Vector3(26, 0, 20));           // R3 - alcove (bars)
            doors.Add(new Vector3(0, 0, 46));            // R5 - R5b (bars)
            doors.Add(new Vector3(20, 0, 30));           // R3 - R6 (bars, eye)
            doors.Add(new Vector3(26, 0, 40));           // R6 - R7 (locked)
            doors.Add(new Vector3(-26, 0, 20));          // R2 - corridor (boss door)
            holes.Add(R(-38, 14, -30, 26));              // the shaft down to Gorrath
            holes.Add(R(30, 34, 42, 42));                // R7 chasm

            specialWalls[new Vector2Int(-100, 280)] = "Dng_Wall_Vines";   // R1 west wall, z 26..30

            BuildGeometry();
            BuildArena();
            Populate();
            Dress();
        }

        bool NearDoor(Vector3 p, float r) { foreach (var d in doors) if (Vector3.Distance(new Vector3(d.x, 0, d.z), new Vector3(p.x, 0, p.z)) < r) return true; return false; }
        bool InHole(Vector3 p) { foreach (var h in holes) if (h.Contains(new Vector2(p.x, p.z))) return true; return false; }

        // ------------------------------------------------------------------ dressing: what makes the halls feel old and alive
        void Dress()
        {
            var d = new System.Random(19);
            bool rubble = Art.HasModel("Dng_Rubble_A"), web = Art.HasModel("Dng_Cobweb_Corner"), moss = Art.HasModel("Dng_Moss_Patch_A");
            bool puddle = Art.HasModel("Dng_Puddle_A"), chain = Art.HasModel("Dng_Chain_Hanging"), banner = Art.HasModel("Dng_Banner_Torn"), relief = Art.HasModel("Dng_Relief_Stag");
            foreach (var rm in rooms)
            {
                var r = rm.r;
                bool big = r.width >= 16 && r.height >= 16;
                // pillars down the long walls of the halls
                if (big && kit)
                {
                    bool alongX = r.width >= r.height;
                    float len = alongX ? r.width : r.height;
                    for (float k = 6; k < len - 5; k += 8)
                        foreach (float sd in new[] { -1f, 1f })
                        {
                            Vector3 p = alongX ? new Vector3(r.xMin + k, 0, r.center.y + sd * (r.height / 2 - 1.4f)) : new Vector3(r.center.x + sd * (r.width / 2 - 1.4f), 0, r.yMin + k);
                            if (NearDoor(p, 3.4f) || InHole(p)) continue;
                            Prim.Place("Dng_Pillar", geo, p, 0, 1f, true, Surface.Stone);
                        }
                }
                // corners: cobwebs up high, rubble and moss low
                var corners = new[] { new Vector3(r.xMin, 0, r.yMin), new Vector3(r.xMax, 0, r.yMin), new Vector3(r.xMin, 0, r.yMax), new Vector3(r.xMax, 0, r.yMax) };
                foreach (var corner in corners)
                {
                    Vector3 inward = new Vector3(corner.x < r.center.x ? 1 : -1, 0, corner.z < r.center.y ? 1 : -1);
                    float yaw = Mathf.Atan2(inward.x, inward.z) * Mathf.Rad2Deg;
                    if (web && d.NextDouble() < 0.6) Prim.Place("Dng_Cobweb_Corner", geo, corner + inward * 0.75f + Vector3.up * (H - 2.2f), yaw, 1f, false, Surface.Stone);
                    if (rubble && d.NextDouble() < 0.45 && !NearDoor(corner + inward * 1.8f, 3f))
                        Prim.Place(d.NextDouble() < 0.5 ? "Dng_Rubble_A" : "Dng_Rubble_B", geo, corner + inward * 1.7f, (float)d.NextDouble() * 360f, 0.8f + (float)d.NextDouble() * 0.4f, true, Surface.Stone);
                    if (moss && d.NextDouble() < 0.7)
                        Prim.Place(d.NextDouble() < 0.5 ? "Dng_Moss_Patch_A" : "Dng_Moss_Patch_B", geo, corner + inward * (1.5f + (float)d.NextDouble() * 2f) + Vector3.up * 0.01f, (float)d.NextDouble() * 360f, 1f + (float)d.NextDouble() * 0.5f, false, Surface.Stone);
                }
                // puddles under drips from the roots
                if (big)
                    for (int i = 0; i < 2; i++)
                    {
                        Vector3 p = new Vector3(r.xMin + 3 + (float)d.NextDouble() * (r.width - 6), 0.015f, r.yMin + 3 + (float)d.NextDouble() * (r.height - 6));
                        if (InHole(p) || NearDoor(p, 2.5f)) continue;
                        if (puddle) Prim.Place("Dng_Puddle_A", geo, p, (float)d.NextDouble() * 360f, 0.8f + (float)d.NextDouble() * 0.6f, false, Surface.Stone);
                        AmbientDust.Drips(geo, p + Vector3.up * (H - 0.1f), 0.5f);
                    }
                if (chain && big)
                    for (int i = 0; i < 2; i++)
                        Prim.Place("Dng_Chain_Hanging", geo, new Vector3(r.xMin + 4 + (float)d.NextDouble() * (r.width - 8), H - 0.05f, r.yMin + 4 + (float)d.NextDouble() * (r.height - 8)), (float)d.NextDouble() * 360f, 1f, false, Surface.Stone);
            }
            // banners flank the boss door (R2's west wall) and the Barkknight's hall (R5's north wall)
            if (banner)
            {
                Prim.Place("Dng_Banner_Torn", geo, new Vector3(-25.55f, H - 0.35f, 16.5f), 90, 1f, false, Surface.Stone);
                Prim.Place("Dng_Banner_Torn", geo, new Vector3(-25.55f, H - 0.35f, 23.5f), 90, 1f, false, Surface.Stone);
                Prim.Place("Dng_Banner_Torn", geo, new Vector3(-4f, H - 0.35f, 45.55f), 180, 1f, false, Surface.Stone);
                Prim.Place("Dng_Banner_Torn", geo, new Vector3(4f, H - 0.35f, 45.55f), 180, 1f, false, Surface.Stone);
            }
            // the Warden's likeness carved where the builders prayed
            if (relief)
            {
                Prim.Place("Dng_Relief_Stag", geo, new Vector3(-18f, 1.6f, 29.7f), 180, 1f, false, Surface.Stone);
                Prim.Place("Dng_Relief_Stag", geo, new Vector3(-3.3f, 1.6f, 53.7f), 180, 1f, false, Surface.Stone);
            }
            // dust turning in the light shafts
            foreach (var sp in new[] { new Vector3(2, 3, -2), new Vector3(-3, 3, 15), new Vector3(4, 3, 24), new Vector3(36, 3, 38) })
                AmbientDust.Dust(geo, sp, 2.2f, 40);
        }

        void AddRoom(string id, Rect r) => rooms.Add(new Room { id = id, r = r });

        // ------------------------------------------------------------------ geometry
        void BuildGeometry()
        {
            var floorMat = Art.Mat("DungeonFloor");
            var wallMat = Art.Mat("DungeonWall");
            var ceilMat = Art.Mat("DungeonCeiling");
            if (!ceilMat) ceilMat = wallMat;
            string[] wallVariants = { "Dng_Wall_Plain", "Dng_Wall_Plain_B", "Dng_Wall_Roots", "Dng_Wall_Plain", "Dng_Wall_Roots" };
            foreach (var rm in rooms)
            {
                // base floor (minus holes), just under the kit tiles
                foreach (var piece in Subtract(rm.r, holes))
                {
                    var f = Prim.Box(geo, new Vector3(piece.center.x, -0.53f, piece.center.y), new Vector3(piece.width, 1f, piece.height), floorMat, true, "floor_" + rm.id, 0.25f);
                    f.AddComponent<SurfaceTag>().surface = Surface.Stone;
                    WorldUV(f);
                }
                // ceiling slab above, kit ceiling tiles below it
                // its underside sits just below the wall caps (6.0) so no seam of light shows between them
                var c = Prim.Box(geo, new Vector3(rm.r.center.x, H + 0.42f, rm.r.center.y), new Vector3(rm.r.width + 1.4f, 1f, rm.r.height + 1.4f), ceilMat, true, "ceiling_" + rm.id, 0.25f);
                c.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.TwoSided;
                WorldUV(c);
                // stone ribs across the short span on the 4 m grid, resting on the wall caps
                bool alongX = rm.r.width <= rm.r.height;
                float span = alongX ? rm.r.width : rm.r.height, len = alongX ? rm.r.height : rm.r.width;
                for (float k = 4; k < len - 0.5f; k += 4)
                {
                    Vector3 bp = alongX ? new Vector3(rm.r.center.x, H - 0.25f, rm.r.yMin + k) : new Vector3(rm.r.xMin + k, H - 0.25f, rm.r.center.y);
                    Vector3 bs = alongX ? new Vector3(span + 0.4f, 0.5f, 0.55f) : new Vector3(0.55f, 0.5f, span + 0.4f);
                    var rib = Prim.Box(geo, bp, bs, ceilMat, false, "rib_" + rm.id, 0.25f);
                    rib.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    WorldUV(rib);
                }
                for (float x = rm.r.xMin; x + 3.99f <= rm.r.xMax; x += 4)
                    for (float z = rm.r.yMin; z + 3.99f <= rm.r.yMax; z += 4)
                    {
                        var tile = R(x, z, x + 4, z + 4);
                        bool inHole = false; foreach (var h in holes) if (h.Overlaps(tile)) inHole = true;
                        if (!inHole && kit) Prim.Place("Dng_Floor_Stone", geo, new Vector3(x + 2, 0, z + 2), 90f * (Mathf.Abs((int)(x + z)) % 4), 1f, false, Surface.Stone);
                    }
                // walls on each side, facing into the room
                Side(rm, new Vector2(rm.r.xMin, rm.r.yMin), new Vector2(rm.r.xMax, rm.r.yMin), Vector3.forward, wallVariants, wallMat);
                Side(rm, new Vector2(rm.r.xMin, rm.r.yMax), new Vector2(rm.r.xMax, rm.r.yMax), Vector3.back, wallVariants, wallMat);
                Side(rm, new Vector2(rm.r.xMin, rm.r.yMin), new Vector2(rm.r.xMin, rm.r.yMax), Vector3.right, wallVariants, wallMat);
                Side(rm, new Vector2(rm.r.xMax, rm.r.yMin), new Vector2(rm.r.xMax, rm.r.yMax), Vector3.left, wallVariants, wallMat);
                if (kit)
                    foreach (var corner in new[] { new Vector3(rm.r.xMin, 0, rm.r.yMin), new Vector3(rm.r.xMax, 0, rm.r.yMin), new Vector3(rm.r.xMin, 0, rm.r.yMax), new Vector3(rm.r.xMax, 0, rm.r.yMax) })
                        Prim.Place("Dng_Corner_Pillar", geo, corner, 0, 1f, true, Surface.Stone);
            }
            // pits: walls down into the dark, and what's at the bottom
            foreach (var h in holes)
            {
                bool chasm = h.center.x > 0;
                // the shaft's walls stop above the lair's web dome (it starts ~14 m below); below is darkness
                float depth = chasm ? 8f : 5.5f;
                float midY = -depth / 2f;
                Prim.Box(geo, new Vector3(h.center.x, midY, h.yMin - 0.3f), new Vector3(h.width + 1.2f, depth, 0.6f), wallMat, true);
                Prim.Box(geo, new Vector3(h.center.x, midY, h.yMax + 0.3f), new Vector3(h.width + 1.2f, depth, 0.6f), wallMat, true);
                Prim.Box(geo, new Vector3(h.xMin - 0.3f, midY, h.center.y), new Vector3(0.6f, depth, h.height), wallMat, true);
                Prim.Box(geo, new Vector3(h.xMax + 0.3f, midY, h.center.y), new Vector3(0.6f, depth, h.height), wallMat, true);
                if (chasm)
                {
                    var pit = new GameObject("PitHazard"); pit.transform.SetParent(geo, false);
                    pit.transform.position = new Vector3(h.center.x, -6f, h.center.y);
                    var bc = pit.AddComponent<BoxCollider>(); bc.isTrigger = true; bc.size = new Vector3(h.width, 2f, h.height);
                    pit.layer = Layers.Interact;
                    pit.AddComponent<Hazard>().pit = true;
                }
            }
            // the great root column in R1
            Kit.Prop(geo, "RootColumn", new Vector3(0, 0, 18), 0, 1.2f, true, Surface.Wood, t =>
            {
                var g = new GameObject("column"); g.transform.SetParent(t, false);
                Prim.Mesh(g.transform, new MeshBuilder().Cylinder(Vector3.zero, 2.6f, H, 16, 1.8f), Art.Mat("Roots"), "trunk", true);
                return g;
            });
            foreach (var rm in rooms)
            {
                if (rm.r.width < 10) continue;
                // (no hanging root cards: against the dark ceiling they read as black scribbles)
                // wall torches on the long sides
                if (rm.r.width >= 12 && kit)
                {
                    WallTorch(new Vector3(rm.r.center.x - 3f, 2.3f, rm.r.yMin + 0.3f), 0);
                    WallTorch(new Vector3(rm.r.center.x + 3f, 2.3f, rm.r.yMax - 0.3f), 180);
                }
            }
        }

        void WallTorch(Vector3 p, float yaw)
        {
            foreach (var d in doors) if (Vector3.Distance(new Vector3(d.x, 0, d.z), new Vector3(p.x, 0, p.z)) < 2.6f) return;
            var t = Prim.Place("Dng_Torch_Wall", geo, p, yaw, 1f, false, Surface.Stone);
            if (!t) return;
            var sock = Kit.Find(t.transform, "socket_light");
            Fx.Fire(sock ? sock : t.transform, sock ? Vector3.zero : new Vector3(0, 0.3f, 0.2f), 0.45f);
        }

        /// <summary>One side of a room: kit walls in 4 m pieces facing `inward`, door-wall pieces at doors, boxes for leftovers.</summary>
        void Side(Room rm, Vector2 a, Vector2 b, Vector3 inward, string[] variants, Material wallMat)
        {
            bool alongX = Mathf.Abs(a.y - b.y) < 0.01f;
            float line = alongX ? a.y : a.x;
            float s0 = alongX ? a.x : a.y, s1 = alongX ? b.x : b.y;
            var solid = new List<Vector2> { new(s0, s1) };
            float yaw = Mathf.Atan2(inward.x, inward.z) * Mathf.Rad2Deg;
            foreach (var d in doors)
            {
                float dc = alongX ? d.z : d.x, da = alongX ? d.x : d.z;
                if (Mathf.Abs(dc - line) > 0.1f || da < s0 || da > s1) continue;
                solid = Cut(solid, da - 2f, da + 2f);
                Vector3 dp = alongX ? new Vector3(da, 0, line) : new Vector3(line, 0, da);
                if (kit) Prim.Place("Dng_Wall_Door", geo, dp + inward * 0.3f, yaw, 1f, true, Surface.Stone);
                else
                {
                    Wall(alongX, line, da - 2f, da - 1.3f, 0, H, wallMat);
                    Wall(alongX, line, da + 1.3f, da + 2f, 0, H, wallMat);
                    Wall(alongX, line, da - 1.3f, da + 1.3f, 3.3f, H, wallMat);
                }
            }
            foreach (var seg in solid)
            {
                float x = seg.x;
                if (kit)
                    for (; x + 3.99f <= seg.y; x += 4f)
                    {
                        Vector3 c = alongX ? new Vector3(x + 2, 0, line) : new Vector3(line, 0, x + 2);
                        string v = variants[(int)(Kit.Hash(c + Vector3.one * rm.r.x) * variants.Length) % variants.Length];
                        if (specialWalls.TryGetValue(new Vector2Int(Mathf.RoundToInt(c.x * 10), Mathf.RoundToInt(c.z * 10)), out var special) && Art.HasModel(special)) v = special;
                        Prim.Place(v, geo, c + inward * 0.3f, yaw, 1f, true, Surface.Stone);
                    }
                if (seg.y - x > 0.05f) Wall(alongX, line, x, seg.y, 0, H, wallMat);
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
                Vector3 wn = g.transform.TransformDirection(n[i]);
                uv[i] = Mathf.Abs(wn.y) > 0.5f ? new Vector2(w.x, w.z) : Mathf.Abs(wn.x) > 0.5f ? new Vector2(w.z, w.y) : new Vector2(w.x, w.y);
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
            var arena = Art.HasModel("Dng_BossArena") ? Prim.Place("Dng_BossArena", geo, ArenaC, 0, 1f, true, Surface.Stone) : null;
            if (arena)
            {
                // the web ceiling would stop the drop: no collision there
                var web = Kit.Find(arena.transform, "ceiling_web");
                if (web) foreach (var c in web.GetComponentsInChildren<Collider>()) c.enabled = false;
            }
            else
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
                }
            }
            // the lair's doorway (+Z) leads nowhere in this slice: seal it with the great door and stone behind
            if (arena)
            {
                Prim.Place("Dng_Door_Boss", geo, ArenaC + new Vector3(0, 0, 12.45f), 180, 1f, true, Surface.Stone);
                Prim.Box(geo, ArenaC + new Vector3(0, 2.1f, 13.3f), new Vector3(7.4f, 4.4f, 0.6f), Art.Mat("DungeonWall"), true, "arena_door_back");
            }
            // a guaranteed floor collider under the arena
            var safety = new GameObject("ArenaFloorSafety"); safety.transform.SetParent(geo, false);
            safety.transform.position = ArenaC + Vector3.down * 0.5f;
            var sb = safety.AddComponent<BoxCollider>(); sb.size = new Vector3(ArenaR * 2 + 2, 1f, ArenaR * 2 + 2);
            safety.AddComponent<SurfaceTag>().surface = Surface.Stone;
            for (int i = 0; i < 6; i++)
            {
                // offset from the axes (where the drop and the fight put the camera) and in from the wall,
                // so a brazier never ends up right in front of the lens
                float a = (i * 60 + 30) * Mathf.Deg2Rad;
                Torch.Create(geo, ArenaC + new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)) * (ArenaR - 3.4f), true);
            }
            Kit.Shaft(geo, new Vector3(-34, ArenaY + 14, 20), Vector3.down, 14f, 5f, new Color(0.6f, 0.8f, 0.6f, 0.22f));
        }

        // ------------------------------------------------------------------ contents
        void Populate()
        {
            var s = Game.Save;
            // R0: entrance
            Torch.Create(root, new Vector3(-4, 0, -6), true);
            Torch.Create(root, new Vector3(4, 0, -6), true);
            Chest.Create(root, "rd_embers", new Vector3(-4, 0, 2), 90, new Reward { kind = RewardKind.EmberBranches, amount = 3 }, false);
            for (int i = 0; i < 3; i++) Breakable.Create(root, new Vector3(4.5f - i * 0.9f, 0, 4.4f), Breakable.Kind.Pot);
            LoadingZone.Create(root, new Vector3(0, 0, -10.8f), new Vector3(3, 3, 0.8f), 0, "grove", "dungeon_exit");
            Door.Create(root, "rd_r0", new Vector3(0, 0, 6), 0, Door.Kind.Plain);
            Kit.Shaft(root, new Vector3(2, H, -2), new Vector3(0.2f, -1, 0.1f), 6.5f, 2.5f, new Color(0.7f, 0.9f, 0.7f, 0.25f));

            // R1: the great root chamber
            Door.Create(root, "rd_r2", new Vector3(-10, 0, 20), 90, Door.Kind.Plain);
            Door.Create(root, "rd_r3", new Vector3(10, 0, 20), 90, Door.Kind.Plain);
            Door.Create(root, "rd_r5", new Vector3(0, 0, 30), 0, Door.Kind.Locked);
            foreach (var p in new[] { new Vector3(-8, 0, 8), new Vector3(8, 0, 8), new Vector3(-8, 0, 28), new Vector3(8, 0, 28) }) Torch.Create(root, p, true);
            Enemies.Spawn("Snapvine", root, new Vector3(-6, 0, 12));
            Enemies.Spawn("Snapvine", root, new Vector3(6, 0, 25));
            for (int i = 0; i < 4; i++) Breakable.Create(root, new Vector3(-8.6f, 0, 14 + i * 0.9f), Breakable.Kind.Pot);
            Kit.Shaft(root, new Vector3(-3, H, 15), new Vector3(0.3f, -1, 0.2f), 6.5f, 3f, new Color(0.7f, 0.9f, 0.7f, 0.22f));
            Kit.Shaft(root, new Vector3(4, H, 24), new Vector3(-0.2f, -1, -0.1f), 6.5f, 2.5f, new Color(0.7f, 0.9f, 0.7f, 0.18f));

            // a vine wall up to a ledge: the hollow's piece of heart
            Climbable.Create(root, new Vector3(-9.7f, 0, 28), 90, 4.8f, new Vector3(-8.9f, 3.85f, 24.4f), Art.HasModel("Dng_Wall_Vines") ? null : "VineWall");
            Kit.Prop(root, "Dng_Ledge", new Vector3(-9.7f, 3.8f, 24), 90, 1f, true, Surface.Stone,
                t => Prim.Box(t, new Vector3(0, -0.2f, 0.7f), new Vector3(4f, 0.4f, 1.4f), Art.Mat("DungeonWall"), true));
            Chest.Create(root, "rd_heartpiece", new Vector3(-9.0f, 3.8f, 23.0f), 0, new Reward { kind = RewardKind.HeartPiece }, false);
            foreach (var px in new[] { -3.2f, 3.2f }) Kit.Prop(root, "Dng_Pillar", new Vector3(px, 0, -1.5f), 0, 1f, true, Surface.Stone, null);

            // R2: the block and the switch → key; map; the boss door
            PushBlock.Create(root, new Vector3(-14, 0, 20));
            FloorSwitch.Create(root, new Vector3(-18, 0.02f, 24), "rd_r2switch");
            var bars2 = Door.Create(root, "rd_r2bars", new Vector3(-20, 0, 30), 0, Door.Kind.Barred);
            WorldEvents.On("rd_r2switch", () => { bars2.Activate(true); Solved(); });
            if (s.Flag("door:rd_r2bars")) bars2.SetOpen(true, true);
            Chest.Create(root, "rd_key1", new Vector3(-20, 0, 32.6f), 180, new Reward { kind = RewardKind.SmallKey }, false);
            Chest.Create(root, "rd_map", new Vector3(-23.5f, 0, 12.4f), 0, new Reward { kind = RewardKind.Map }, true);
            Door.Create(root, "rd_boss", new Vector3(-26, 0, 20), 90, Door.Kind.Boss);
            Torch.Create(root, new Vector3(-24, 0, 28), true);
            Torch.Create(root, new Vector3(-12, 0, 12), true);
            var sign = Kit.Prop(root, "Tablet", new Vector3(-11.2f, 0, 27f), 270, 1f, true, Surface.Stone, t => Prim.Box(t, new Vector3(0, 0.8f, 0), new Vector3(1.2f, 1.6f, 0.3f), Art.Mat("StoneDark"), true));
            sign.AddComponent<Sign>().text = "Carved letters, half lost to roots:|\"WHAT IS HEAVY OPENS WHAT IS BARRED.\"";

            // R3: torches → compass; the eye above the north bars
            Torch.Create(root, new Vector3(14, 0, 12), true);
            Torch.Create(root, new Vector3(13, 0, 28), false, "rd_r3torch", 30f);
            Torch.Create(root, new Vector3(23, 0, 28), false, "rd_r3torch", 30f);
            var bars3 = Door.Create(root, "rd_r3bars", new Vector3(26, 0, 20), 90, Door.Kind.Barred);
            WorldEvents.On("rd_r3torch", () => { bars3.Activate(true); Solved(); });
            if (s.Flag("door:rd_r3bars")) bars3.SetOpen(true, true);
            Chest.Create(root, "rd_compass", new Vector3(28.4f, 0, 20), 270, new Reward { kind = RewardKind.Compass }, true);
            Enemies.Spawn("Duskwing", root, new Vector3(18, 0, 20));
            Enemies.Spawn("Duskwing", root, new Vector3(22, 0, 14));
            var bars6 = Door.Create(root, "rd_r6", new Vector3(20, 0, 30), 0, Door.Kind.Barred);
            if (s.Flag("door:rd_r6")) bars6.SetOpen(true, true);
            else EyeSwitch.Create(root, new Vector3(23.5f, 4.6f, 29.7f), 180, "rd_eye1");
            WorldEvents.On("rd_eye1", () => { bars6.Activate(true); Solved(); });

            // R5: the Barkknight
            var bars5 = Door.Create(root, "rd_r5b", new Vector3(0, 0, 46), 0, Door.Kind.Barred);
            foreach (var p in new[] { new Vector3(-4, 0, 32), new Vector3(4, 0, 32), new Vector3(-4, 0, 44), new Vector3(4, 0, 44) }) Torch.Create(root, p, true);
            if (!s.Flag("rd_knight"))
            {
                StoryTrigger.Create(root, new Vector3(0, 0, 34), new Vector3(10, 3, 2), "rd_knight_intro", p =>
                {
                    var k = Enemies.Spawn("Barkknight", root, new Vector3(0, 0, 41), 180);
                    k.Died += _ => { s.SetFlag("rd_knight"); bars5.Activate(true); Solved(); AudioManager.Instance.PlayMusic(musicDay); };
                    AudioManager.Instance.PlayMusic("miniboss", 0.5f);
                    UIRoot.Instance.Hud.ShowAreaName("Barkknight", "Guardian of the Hollow");
                    p.Fen.PendingHint = "Watch his shield arm! Wait for the big axe swing, then strike!";
                });
            }
            else bars5.SetOpen(true, true);
            Chest.Create(root, "rd_sling", new Vector3(0, 0, 51), 180, Reward.Of(ItemId.SeedSling), true);

            // R6: podspitters (reflect their seeds), second key
            Door.Create(root, "rd_r7", new Vector3(26, 0, 40), 90, Door.Kind.Locked);
            Enemies.Spawn("Podspitter", root, new Vector3(14, 0, 42));
            Enemies.Spawn("Podspitter", root, new Vector3(22, 0, 43));
            Enemies.Spawn("Duskwing", root, new Vector3(18, 0, 36));
            Chest.Create(root, "rd_key2", new Vector3(23.5f, 0, 44.4f), 180, new Reward { kind = RewardKind.SmallKey }, false);
            foreach (var p in new[] { new Vector3(12, 0, 32), new Vector3(24, 0, 32) }) Torch.Create(root, p, true);

            // R7: the chasm; shoot the far eye to raise the root bridge
            var bridge = new GameObject("Bridge");
            bridge.transform.SetParent(root, false);
            bridge.transform.position = new Vector3(36, 0, 40);
            if (Art.HasModel("RootBridge"))
                for (int i = -1; i <= 1; i++) Prim.Place("RootBridge", bridge.transform, new Vector3(36 + i * 4, 0, 40), 0, 1f, true, Surface.Wood);
            else Prim.Box(bridge.transform, new Vector3(0, -0.25f, 0), new Vector3(12.4f, 0.5f, 2.4f), Art.Mat("Roots"), true);
            bool bridgeOut = s.Flag("rd_bridge");
            bridge.SetActive(bridgeOut);
            if (!bridgeOut)
            {
                EyeSwitch.Create(root, new Vector3(45.7f, 3.2f, 40), 270, "rd_eye2");
                WorldEvents.On("rd_eye2", () => { s.SetFlag("rd_bridge"); Game.Instance.StartCoroutine(RaiseBridge(bridge)); });
            }
            Chest.Create(root, "rd_bosskey", new Vector3(44.2f, 0, 40), 270, new Reward { kind = RewardKind.BossKey }, true);
            foreach (var p in new[] { new Vector3(28, 0, 32), new Vector3(28, 0, 44), new Vector3(44, 0, 32), new Vector3(44, 0, 44) }) Torch.Create(root, p, true);
            Kit.Shaft(root, new Vector3(36, H, 38), new Vector3(0.1f, -1f, 0), 14f, 4f, new Color(0.6f, 0.85f, 0.65f, 0.2f));

            // the corridor and the drop: time your crossing over the spikes
            Torch.Create(root, new Vector3(-28, 0, 24.4f), true);
            SpikeTrap.Create(root, new Vector3(-28, 0, 19), 0f);
            SpikeTrap.Create(root, new Vector3(-28, 0, 21), 1.1f);
            StoryTrigger.Create(root, ArenaC + new Vector3(0, 0.2f, 0), new Vector3(ArenaR * 2, 4, ArenaR * 2), "rd_boss_intro", p => Game.Instance.StartCoroutine(BossIntro(p)),
                () => !Game.Save.Flag("boss_defeated"));
            if (s.Flag("boss_defeated")) SpawnWarp();
            var soft = new GameObject("SoftLanding"); soft.transform.SetParent(root, false);
            soft.transform.position = new Vector3(-34, ArenaY + 4f, 20);
            var sbc = soft.AddComponent<BoxCollider>(); sbc.isTrigger = true; sbc.size = new Vector3(8, 3, 12);
            soft.layer = Layers.Interact;
            soft.AddComponent<FallReset>();
        }

        static void Solved() => AudioManager.Instance.Jingle("jingle_puzzle_solved");

        IEnumerator RaiseBridge(GameObject bridge)
        {
            Solved();
            var g = Game.Instance;
            g.SetMode(GameMode.Cutscene);
            g.Cam.Shot(new Vector3(28.5f, 5, 33), new Vector3(36, 0, 40));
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
            var ceilSock = Kit.Find(geo, "socket_boss_ceiling");
            if (ceilSock) boss.SetCeiling(ceilSock.position.y);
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
            w.transform.position = ArenaC + new Vector3(-4, 0.1f, 0);
            Fx.Glow(w.transform, new Color(0.4f, 0.7f, 1f), 2f, 8f).transform.localPosition = Vector3.up * 1.5f;
            Prim.Mesh(w.transform, new MeshBuilder().Cylinder(Vector3.zero, 1.6f, 0.05f, 32), Art.Mat("SwitchBlue"), "warp_disc");
            Kit.Shaft(w.transform, w.transform.position + Vector3.up * 12f, Vector3.down, 12f, 3f, new Color(0.4f, 0.7f, 1f, 0.4f));
            LoadingZone.Create(root, w.transform.position, new Vector3(2.4f, 3f, 2.4f), 0, "grove", "dungeon_exit");
        }

        /// <summary>Shots for the capture tour.</summary>
        public IEnumerable<(string, Vector3, Vector3)> ShotList()
        {
            yield return ("r1", new Vector3(-8, 4.5f, 8), new Vector3(2, 1, 22));
            yield return ("r2", new Vector3(-12, 4.5f, 12), new Vector3(-20, 1, 24));
            yield return ("r3", new Vector3(12, 4.5f, 12), new Vector3(20, 1, 26));
            yield return ("r7", new Vector3(28, 4.5f, 32), new Vector3(42, 1, 42));
            yield return ("arena", ArenaC + new Vector3(-8, 6, -8), ArenaC + Vector3.up * 2);
        }

        // ------------------------------------------------------------------ map
        readonly HashSet<string> visited = new();
        MapData map;
        static readonly Rect MapWorld = Rect.MinMaxRect(-60, -14, 50, 58);

        public override MapData Minimap()
        {
            map = new MapData { world = MapWorld };
            Repaint();
            var s = Game.Save;
            if (s.Has(ItemId.Compass))
            {
                if (!s.Flag("chest:rd_bosskey")) map.markers.Add((new Vector3(44, 0, 40), UIKit.Gold));
                if (!s.Flag("boss_defeated")) map.markers.Add((new Vector3(ArenaC.x, 0, ArenaC.z), new Color(1f, 0.35f, 0.25f)));
            }
            if (root && !root.GetComponent<RoomTracker>()) root.gameObject.AddComponent<RoomTracker>().region = this;
            return map;
        }

        public void Visit(Vector3 p)
        {
            foreach (var rm in rooms)
                if (rm.r.Contains(new Vector2(p.x, p.z)) && visited.Add(rm.id)) { Repaint(); UIRoot.Instance.Minimap.SetMap(map); }
        }

        void Repaint()
        {
            bool all = Game.Save.Has(ItemId.Map);
            var painted = MapPainter.Paint(MapWorld, 256, (x, z) =>
            {
                var q = new Vector2(x, z);
                foreach (var h in holes) if (h.Contains(q)) return new Color(0.05f, 0.04f, 0.03f, 0.9f);
                foreach (var rm in rooms)
                {
                    if (!rm.r.Contains(q)) continue;
                    if (!all && !visited.Contains(rm.id)) return new Color(0, 0, 0, 0);
                    bool edge = q.x - rm.r.xMin < 0.8f || rm.r.xMax - q.x < 0.8f || q.y - rm.r.yMin < 0.8f || rm.r.yMax - q.y < 0.8f;
                    return visited.Contains(rm.id) ? (edge ? MapPainter.Wall : MapPainter.Floor) : (edge ? MapPainter.Wall * 0.8f : MapPainter.Floor * 0.6f);
                }
                if (all && Vector2.Distance(q, new Vector2(ArenaC.x, ArenaC.z)) < ArenaR) return new Color(0.35f, 0.18f, 0.15f, 0.8f);
                return new Color(0, 0, 0, 0);
            });
            if (map.texture) Object.Destroy(map.texture);
            map.texture = painted.texture;
        }

        public override List<string> MapLines(SaveData s)
        {
            if (!s.Has(ItemId.Map)) return new List<string> { "You don't have this place's map yet.", "", "Somewhere in these chambers, a chest holds one." };
            var l = new List<string>
            {
                "Rootdeep Hollow — chambers beneath the Warden's roots.",
                "• Entry hall → the great root chamber",
                "• West: a chamber with a stone block" + (s.Flag("chest:rd_key1") ? "  ✓" : ""),
                "• East: a chamber of cold braziers" + (s.Flag("chest:rd_compass") ? "  ✓" : ""),
                "• North: the guardian's hall (locked)" + (s.Flag("rd_knight") ? "  ✓" : ""),
                "• North-east: a chamber beyond iron bars, and a chasm",
                "• The thorn-bound door — west, past the block",
            };
            if (s.Has(ItemId.Compass))
                l.Add("<color=#F2C46B>Compass:</color> treasure remains — " + (s.Flag("chest:rd_bosskey") ? "none." : "far east, past the chasm.") + "  The Thornmother sleeps deep below the west.");
            return l;
        }
    }

    /// <summary>Marks dungeon rooms as visited for the minimap.</summary>
    public class RoomTracker : MonoBehaviour
    {
        public RootdeepRegion region;
        float t;
        void Update()
        {
            t -= Time.deltaTime;
            if (t > 0 || Game.Instance == null || !Game.Instance.Player) return;
            t = 0.4f;
            region.Visit(Game.Instance.Player.transform.position);
        }
    }
}
