using UnityEngine;

namespace Elderglen
{
    /// <summary>The far horizon: rings of mountains beyond the playable land, seen through the haze. Built from
    /// noise (or from the Far_Mountain kit models when they exist) so every outdoor region has a skyline.</summary>
    public static class Horizon
    {
        public static bool UseKitPeaks = false;
        /// <param name="radius">distance of the nearer ring (m); a second, taller ring sits 1.45× further out</param>
        /// <param name="gapFrom">angle (deg) of an opening where the ring stays low (a valley to walk toward), -1 for none</param>
        public static void Build(Transform parent, float radius, int seed, float gapFrom = -1f, float gapWidth = 40f)
        {
            var root = new GameObject("Horizon").transform;
            root.SetParent(parent, false);
            var mat = Art.Mat("FarMountain") ?? Art.Mat("Rock");
            Ring(root, radius, 70f, 150f, seed, mat, gapFrom, gapWidth);
            Ring(root, radius * 1.4f, 150f, 300f, seed + 17, mat, gapFrom, gapWidth * 0.7f);
            // the kit peaks are broad domes at this distance; the ridged noise rings make the better skyline
            if (UseKitPeaks && Art.HasModel("Far_Mountain_A"))
            {
                // the artist's peaks in front of the noise ridge, where the skyline deserves a real silhouette
                var rnd = new System.Random(seed);
                string[] ids = { "Far_Mountain_A", "Far_Mountain_B", "Far_Mountain_C", "Far_Ridge_A" };
                for (int i = 0; i < 9; i++)
                {
                    float a = i / 9f * 360f + (float)rnd.NextDouble() * 20f;
                    if (gapFrom >= 0 && Mathf.Abs(Mathf.DeltaAngle(a, gapFrom)) < gapWidth * 0.5f) continue;
                    float r = radius * (1.0f + (float)rnd.NextDouble() * 0.25f);
                    Vector3 p = new(Mathf.Cos(a * Mathf.Deg2Rad) * r, -12f, Mathf.Sin(a * Mathf.Deg2Rad) * r);
                    var go = Prim.Place(ids[rnd.Next(ids.Length)], root, p, (float)rnd.NextDouble() * 360f, 0.8f + (float)rnd.NextDouble() * 0.3f, false, Surface.Stone);
                    if (!go) continue;
                    // the kit peaks are lit models; draw them with the horizon shader so they take the painted haze too
                    var tint = new MaterialPropertyBlock();
                    tint.SetColor("_BaseColor", new Color(0.52f, 0.57f, 0.68f));
                    foreach (var r2 in go.GetComponentsInChildren<Renderer>())
                    {
                        r2.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                        r2.receiveShadows = false;
                        var mats = r2.sharedMaterials;
                        for (int k = 0; k < mats.Length; k++) mats[k] = mat;
                        r2.sharedMaterials = mats;
                        r2.SetPropertyBlock(tint);
                    }
                }
            }
        }

        static void Ring(Transform root, float radius, float minH, float maxH, int seed, Material mat, float gapFrom, float gapWidth)
        {
            const int segs = 256, rows = 9;
            float inner = radius * 0.8f, outer = radius * 1.25f;
            var mb = new MeshBuilder();
            var idx = new int[rows, segs];
            for (int i = 0; i < segs; i++)
            {
                float a = i / (float)segs * Mathf.PI * 2;
                float deg = a * Mathf.Rad2Deg;
                // the ridge line: broad swells with sharper peaks on top
                float swell = HeightField.Noise(Mathf.Cos(a) * 3f + seed, Mathf.Sin(a) * 3f, 1f, 2, seed);
                // ridged noise: sharp crests and saddles rather than soft humps
                float peaks = 1f - Mathf.Abs(HeightField.Noise(Mathf.Cos(a) * 14f, Mathf.Sin(a) * 14f + seed, 1f, 4, seed + 3)) * 2.2f;
                float spikes = Mathf.Abs(HeightField.Noise(Mathf.Cos(a) * 40f, Mathf.Sin(a) * 40f + seed, 1f, 2, seed + 5)) * 0.5f;
                float ridge = Mathf.Lerp(minH, maxH, Mathf.Clamp01(0.3f + swell * 1.1f + peaks * 0.55f + spikes));
                if (gapFrom >= 0)
                {
                    float gd = Mathf.Abs(Mathf.DeltaAngle(deg, gapFrom));
                    ridge *= Mathf.SmoothStep(0.25f, 1f, Mathf.InverseLerp(gapWidth * 0.3f, gapWidth * 0.75f, gd));
                }
                for (int j = 0; j < rows; j++)
                {
                    float t = j / (rows - 1f);
                    float r = Mathf.Lerp(inner, outer, t);
                    float profile = Mathf.Pow(Mathf.Max(0f, Mathf.Sin(t * Mathf.PI)), 1.6f);   // sin(π) is a hair negative in float: pow would give NaN
                    float x = Mathf.Cos(a) * r, z = Mathf.Sin(a) * r;
                    float h = ridge * profile + HeightField.Noise(x * 0.02f, z * 0.02f, 1f, 3, seed + 7) * 22f * profile - 30f;
                    h += (HeightField.Noise(x * 0.07f, z * 0.07f, 1f, 2, seed + 9)) * 7f * profile;
                    float snow = Mathf.Clamp01((h - (ridge * 0.58f + 10f)) / 35f);
                    float slope = Mathf.Abs(HeightField.Noise(x * 0.05f, z * 0.05f, 1f, 2, seed + 11));
                    Color rock = Color.Lerp(new Color(0.42f, 0.47f, 0.58f), new Color(0.62f, 0.64f, 0.7f), slope * 1.5f);
                    mb.color = Color.Lerp(rock, new Color(0.95f, 0.96f, 1f), snow * (0.6f + slope));
                    idx[j, i] = mb.Vert(new Vector3(x, h, z), Vector3.up, new Vector2(x * 0.01f, z * 0.01f));
                }
            }
            for (int i = 0; i < segs; i++)
            {
                int i1 = (i + 1) % segs;
                for (int j = 0; j < rows - 1; j++)
                    mb.Quad(idx[j, i], idx[j + 1, i], idx[j + 1, i1], idx[j, i1]);
            }
            var go = Prim.Mesh(root, mb, mat, "ridge", false, false);
            var mf = go.GetComponent<MeshFilter>();
            mf.sharedMesh.RecalculateNormals();
            mf.sharedMesh.RecalculateBounds();
            var r2 = go.GetComponent<Renderer>();
            r2.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            r2.receiveShadows = false;
        }
    }
}
