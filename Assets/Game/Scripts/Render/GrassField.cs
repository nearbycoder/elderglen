using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Elderglen
{
    /// <summary>GPU-instanced meadow grass over a height field: painted card tufts (grass, seed heads, daisies, pink
    /// flowers from the GrassCards atlas). Cells of instances are frustum-culled and thinned with distance.</summary>
    public class GrassField : MonoBehaviour
    {
        struct Inst { public Vector4 posScale; public Vector4 data; public Vector4 extra; }

        class Cell
        {
            public Bounds bounds;
            public GraphicsBuffer buffer;
            public int count;
            public MaterialPropertyBlock mpb;
        }

        readonly List<Cell> cells = new();
        Mesh tuft;
        Material mat;
        readonly Plane[] planes = new Plane[6];
        public float cellSize = 16f;
        static readonly int ID_Instances = Shader.PropertyToID("_Instances"), ID_Fade = Shader.PropertyToID("_GrassFade");

        /// <param name="density">tufts per m² at full quality, as a function of (x, z) → 0..1 multiplier</param>
        /// <param name="heightMul">tuft height multiplier at (x, z)</param>
        /// <param name="dryness">0 lush .. 1 dry at (x, z)</param>
        /// <param name="flowers">how many tufts carry flowers (1 = a summer meadow, 0 = none)</param>
        public static GrassField Create(Transform parent, HeightField hf, Rect area, float tuftsPerM2,
            Func<float, float, float> density, Func<float, float, float> heightMul, Func<float, float, float> dryness,
            Material material, int seed = 7, float flowers = 1f)
        {
            // the grass reads its instances from a buffer in the vertex shader; older mobile GPUs can't
            if (!SystemInfo.supportsComputeShaders || SystemInfo.maxComputeBufferInputsVertex < 1 || material == null) return null;
            var go = new GameObject("Grass");
            go.transform.SetParent(parent, false);
            var g = go.AddComponent<GrassField>();
            g.mat = material;
            g.tuft = MeshBuilder.GrassCardTuft();
            g.Generate(hf, area, tuftsPerM2 * Settings.GrassDensity, density, heightMul, dryness, seed, flowers);
            return g;
        }

        void Generate(HeightField hf, Rect area, float perM2, Func<float, float, float> density, Func<float, float, float> heightMul,
            Func<float, float, float> dryness, int seed, float flowers)
        {
            var rnd = new System.Random(seed);
            float R() => (float)rnd.NextDouble();
            int nx = Mathf.CeilToInt(area.width / cellSize), nz = Mathf.CeilToInt(area.height / cellSize);
            var list = new List<Inst>(4096);
            // nothing grows through rocks, walls, bridges, logs or floors placed before the grass
            Physics.SyncTransforms();
            var hits = new Collider[8];
            bool Blocked(float x, float y, float z)
            {
                int n = Physics.OverlapSphereNonAlloc(new Vector3(x, y + 0.35f, z), 0.3f, hits, Layers.WorldMask, QueryTriggerInteraction.Ignore);
                for (int k = 0; k < n; k++) if (!hits[k].name.StartsWith("Chunk_")) return true;
                return false;
            }
            for (int cx = 0; cx < nx; cx++)
                for (int cz = 0; cz < nz; cz++)
                {
                    list.Clear();
                    float x0 = area.xMin + cx * cellSize, z0 = area.yMin + cz * cellSize;
                    int tries = Mathf.RoundToInt(cellSize * cellSize * perM2);
                    float minY = float.MaxValue, maxY = float.MinValue;
                    for (int i = 0; i < tries; i++)
                    {
                        float x = x0 + R() * cellSize, z = z0 + R() * cellSize;
                        float d = density(x, z);
                        if (d <= 0 || R() > d) continue;
                        var nrm = hf.Normal(x, z);
                        if (nrm.y < 0.8f) continue;
                        float y = hf.H(x, z);
                        float hm = heightMul(x, z) * (0.75f + R() * 0.5f);
                        if (hm < 0.05f) continue;
                        if (Blocked(x, y, z)) continue;
                        // flowers gather in drifts, seed heads where the grass stands tall
                        float drift = Mathf.Clamp01(0.25f + HeightField.Noise(x, z, 0.03f, 2, 13f) * 1.6f) * flowers;
                        float k = R();
                        int card = k < 0.14f * drift ? 2 : k < 0.22f * drift ? 3 : k < 0.3f + 0.05f * hm && k > 0.23f ? 1 : 0;
                        list.Add(new Inst
                        {
                            posScale = new Vector4(x, y - 0.02f, z, hm),
                            data = new Vector4(R() * Mathf.PI * 2, R(), 0.85f + R() * 0.45f, Mathf.Clamp01(dryness(x, z) + (R() - 0.5f) * 0.25f)),
                            extra = new Vector4(card, R(), 0, card >= 2 ? 1 : 0),
                        });
                        minY = Mathf.Min(minY, y); maxY = Mathf.Max(maxY, y);
                    }
                    if (list.Count == 0) continue;
                    // shuffle so drawing the first N thins the cell evenly
                    for (int i = list.Count - 1; i > 0; i--) { int j = rnd.Next(i + 1); (list[i], list[j]) = (list[j], list[i]); }
                    var cell = new Cell
                    {
                        bounds = new Bounds(new Vector3(x0 + cellSize / 2, (minY + maxY) / 2 + 0.6f, z0 + cellSize / 2),
                            new Vector3(cellSize + 2, maxY - minY + 3f, cellSize + 2)),
                        buffer = new GraphicsBuffer(GraphicsBuffer.Target.Structured, list.Count, 48),
                        count = list.Count,
                        mpb = new MaterialPropertyBlock(),
                    };
                    cell.buffer.SetData(list);
                    cell.mpb.SetBuffer(ID_Instances, cell.buffer);
                    cells.Add(cell);
                }
        }

        void LateUpdate()
        {
            var cam = Camera.main;
            if (!cam || cells.Count == 0) return;
            GeometryUtility.CalculateFrustumPlanes(cam, planes);
            float maxD = Settings.GrassDistance;
            Vector3 cp = cam.transform.position;
            Shader.SetGlobalVector(ID_Fade, new Vector4(maxD * 0.7f, maxD, 0, 0));
            var rp = new RenderParams(mat)
            {
                shadowCastingMode = ShadowCastingMode.Off,
                receiveShadows = true,
                layer = gameObject.layer,
            };
            foreach (var c in cells)
            {
                float d = Mathf.Sqrt(c.bounds.SqrDistance(cp));
                if (d > maxD) continue;
                if (!GeometryUtility.TestPlanesAABB(planes, c.bounds)) continue;
                float lod = d < maxD * 0.35f ? 1f : Mathf.Lerp(1f, 0.25f, (d - maxD * 0.35f) / (maxD * 0.65f));
                int n = Mathf.Max(1, Mathf.RoundToInt(c.count * lod));
                rp.worldBounds = c.bounds;
                rp.matProps = c.mpb;
                Graphics.RenderMeshPrimitives(rp, tuft, 0, n);
            }
        }

        void OnDestroy()
        {
            foreach (var c in cells) c.buffer?.Release();
            cells.Clear();
            if (tuft) Destroy(tuft);
        }
    }
}
