using System;
using UnityEngine;

namespace Elderglen
{
    /// <summary>A terrain described by functions: height and layer weights. Built into chunked meshes with colliders.</summary>
    public class HeightField
    {
        public Rect bounds;               // xz rectangle in world space
        public float cell = 1f;           // vertex spacing (m)
        public int chunk = 32;            // cells per chunk side
        public Func<float, float, float> height;
        /// <summary>Layer weights as a colour: R forest floor, G dirt, B rock, A stone/sand. Base is grass.</summary>
        public Func<float, float, float, Vector3, Color> splat;

        public float H(float x, float z) => height(x, z);

        public Vector3 Normal(float x, float z, float e = 0.5f)
        {
            float hx = H(x + e, z) - H(x - e, z);
            float hz = H(x, z + e) - H(x, z - e);
            return new Vector3(-hx, 2 * e, -hz).normalized;
        }

        public Transform Build(Transform parent, Material mat, string name = "Terrain")
        {
            var root = new GameObject(name).transform;
            root.SetParent(parent, false);
            int nx = Mathf.CeilToInt(bounds.width / (cell * chunk));
            int nz = Mathf.CeilToInt(bounds.height / (cell * chunk));
            for (int cx = 0; cx < nx; cx++)
                for (int cz = 0; cz < nz; cz++)
                {
                    var m = BuildChunk(cx, cz);
                    var go = new GameObject($"Chunk_{cx}_{cz}");
                    go.transform.SetParent(root, false);
                    go.AddComponent<MeshFilter>().sharedMesh = m;
                    var mr = go.AddComponent<MeshRenderer>();
                    mr.sharedMaterial = mat;
                    go.AddComponent<MeshCollider>().sharedMesh = m;
                    go.AddComponent<SurfaceTag>().surface = Surface.Grass;
                    go.isStatic = true;
                }
            return root;
        }

        Mesh BuildChunk(int cx, int cz)
        {
            int n = chunk + 1;
            var verts = new Vector3[n * n];
            var norms = new Vector3[n * n];
            var cols = new Color[n * n];
            var uvs = new Vector2[n * n];
            float x0 = bounds.xMin + cx * chunk * cell, z0 = bounds.yMin + cz * chunk * cell;
            for (int j = 0; j < n; j++)
                for (int i = 0; i < n; i++)
                {
                    float x = x0 + i * cell, z = z0 + j * cell;
                    float y = H(x, z);
                    int k = j * n + i;
                    verts[k] = new Vector3(x, y, z);
                    var nrm = Normal(x, z, cell * 0.5f);
                    norms[k] = nrm;
                    cols[k] = splat != null ? splat(x, z, y, nrm) : Color.clear;
                    uvs[k] = new Vector2(x, z);
                }
            var tris = new int[chunk * chunk * 6];
            int t = 0;
            for (int j = 0; j < chunk; j++)
                for (int i = 0; i < chunk; i++)
                {
                    int a = j * n + i, b = a + 1, c = a + n, d = c + 1;
                    // alternate the diagonal to follow the slope better
                    if (Mathf.Abs(verts[a].y - verts[d].y) < Mathf.Abs(verts[b].y - verts[c].y))
                    { tris[t++] = a; tris[t++] = c; tris[t++] = d; tris[t++] = a; tris[t++] = d; tris[t++] = b; }
                    else
                    { tris[t++] = a; tris[t++] = c; tris[t++] = b; tris[t++] = b; tris[t++] = c; tris[t++] = d; }
                }
            var m = new Mesh { name = $"terrain_{cx}_{cz}" };
            m.vertices = verts; m.normals = norms; m.colors = cols; m.uv = uvs; m.triangles = tris;
            m.RecalculateBounds();
            return m;
        }

        // ---------------------------------------------------------------- helpers for shaping
        public static float Noise(float x, float z, float scale, int oct = 4, float seed = 0)
        {
            float a = 1, s = 0, norm = 0;
            for (int i = 0; i < oct; i++)
            {
                s += a * (Mathf.PerlinNoise(x * scale + seed + i * 31.7f, z * scale - seed + i * 17.3f) - 0.5f);
                norm += a;
                a *= 0.5f; scale *= 2.03f;
            }
            return s / norm * 2f;
        }

        /// <summary>Distance from p to a polyline (xz).</summary>
        public static float DistToPath(Vector2 p, Vector2[] path, out float along)
        {
            float best = float.MaxValue; along = 0; float acc = 0;
            for (int i = 0; i < path.Length - 1; i++)
            {
                Vector2 a = path[i], b = path[i + 1], ab = b - a;
                float len = ab.magnitude;
                float k = Mathf.Clamp01(Vector2.Dot(p - a, ab) / Mathf.Max(len * len, 1e-5f));
                float d = Vector2.Distance(p, a + ab * k);
                if (d < best) { best = d; along = acc + k * len; }
                acc += len;
            }
            return best;
        }

        public static float SmoothMin(float a, float b, float k)
        {
            float h = Mathf.Clamp01(0.5f + 0.5f * (b - a) / k);
            return Mathf.Lerp(b, a, h) - k * h * (1 - h);
        }
    }

    public enum Surface { Grass, Stone, Wood, Dirt, Water }

    /// <summary>What a collider is made of (footsteps, sword sparks).</summary>
    public class SurfaceTag : MonoBehaviour { public Surface surface = Surface.Grass; }
}
