using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Elderglen
{
    /// <summary>Small procedural mesh toolkit: boxes, cylinders, spheres, cones, discs, with vertex colours and UVs.
    /// Used for blockout/fallback geometry, terrain and grass.</summary>
    public class MeshBuilder
    {
        public readonly List<Vector3> v = new();
        public readonly List<Vector3> n = new();
        public readonly List<Vector2> uv = new();
        public readonly List<Color> c = new();
        public readonly List<int> t = new();
        public Color color = Color.white;
        public Matrix4x4 matrix = Matrix4x4.identity;

        public int Vert(Vector3 p, Vector3 nrm, Vector2 u)
        {
            v.Add(matrix.MultiplyPoint3x4(p));
            n.Add(matrix.MultiplyVector(nrm).normalized);
            uv.Add(u);
            c.Add(color);
            return v.Count - 1;
        }

        public void Tri(int a, int b, int d) { t.Add(a); t.Add(b); t.Add(d); }
        public void Quad(int a, int b, int d, int e) { Tri(a, b, d); Tri(a, d, e); }

        public MeshBuilder Box(Vector3 center, Vector3 size, float uvScale = 1f)
        {
            Vector3 h = size * 0.5f;
            Vector3[] dirs = { Vector3.right, Vector3.left, Vector3.up, Vector3.down, Vector3.forward, Vector3.back };
            foreach (var d in dirs)
            {
                Vector3 u = Mathf.Abs(d.y) > 0.5f ? Vector3.right : Vector3.Cross(Vector3.up, d).normalized;
                Vector3 w = Vector3.Cross(d, u);
                float su = Mathf.Abs(Vector3.Dot(u, size)), sw = Mathf.Abs(Vector3.Dot(w, size));
                Vector3 o = center + Vector3.Scale(d, h);
                Vector3 hu = u * Mathf.Abs(Vector3.Dot(u, h)), hw = w * Mathf.Abs(Vector3.Dot(w, h));
                int a = Vert(o - hu - hw, d, new Vector2(0, 0) * uvScale);
                int b = Vert(o + hu - hw, d, new Vector2(su, 0) * uvScale);
                int e = Vert(o + hu + hw, d, new Vector2(su, sw) * uvScale);
                int f = Vert(o - hu + hw, d, new Vector2(0, sw) * uvScale);
                Quad(a, f, e, b);
            }
            return this;
        }

        public MeshBuilder Cylinder(Vector3 bottom, float radius, float height, int seg = 16, float radiusTop = -1, bool caps = true)
        {
            if (radiusTop < 0) radiusTop = radius;
            float slope = (radius - radiusTop) / Mathf.Max(height, 1e-4f);
            int start = v.Count;
            for (int i = 0; i <= seg; i++)
            {
                float a = i / (float)seg * Mathf.PI * 2;
                Vector3 d = new(Mathf.Cos(a), 0, Mathf.Sin(a));
                Vector3 nrm = (d + Vector3.up * slope).normalized;
                Vert(bottom + d * radius, nrm, new Vector2(i / (float)seg * 2 * Mathf.PI * radius, 0));
                Vert(bottom + d * radiusTop + Vector3.up * height, nrm, new Vector2(i / (float)seg * 2 * Mathf.PI * radius, height));
            }
            for (int i = 0; i < seg; i++)
            {
                int a = start + i * 2;
                Quad(a, a + 1, a + 3, a + 2);
            }
            if (caps)
            {
                Disc(bottom + Vector3.up * height, radiusTop, Vector3.up, seg);
                if (radius > 0.001f) Disc(bottom, radius, Vector3.down, seg);
            }
            return this;
        }

        public MeshBuilder Disc(Vector3 center, float radius, Vector3 normal, int seg = 16)
        {
            Vector3 u = Vector3.Cross(normal, Mathf.Abs(normal.y) > 0.9f ? Vector3.right : Vector3.up).normalized;
            Vector3 w = Vector3.Cross(normal, u);
            int ci = Vert(center, normal, new Vector2(0.5f, 0.5f));
            int first = v.Count;
            for (int i = 0; i <= seg; i++)
            {
                float a = i / (float)seg * Mathf.PI * 2;
                Vector3 p = center + (u * Mathf.Cos(a) + w * Mathf.Sin(a)) * radius;
                Vert(p, normal, new Vector2(0.5f + Mathf.Cos(a) * 0.5f, 0.5f + Mathf.Sin(a) * 0.5f));
            }
            for (int i = 0; i < seg; i++) Tri(ci, first + i + 1, first + i);
            return this;
        }

        public MeshBuilder Sphere(Vector3 center, Vector3 radii, int seg = 16, int rings = 10)
        {
            int start = v.Count;
            for (int r = 0; r <= rings; r++)
            {
                float phi = r / (float)rings * Mathf.PI;
                for (int s = 0; s <= seg; s++)
                {
                    float th = s / (float)seg * Mathf.PI * 2;
                    Vector3 d = new(Mathf.Sin(phi) * Mathf.Cos(th), Mathf.Cos(phi), Mathf.Sin(phi) * Mathf.Sin(th));
                    Vert(center + Vector3.Scale(d, radii), new Vector3(d.x / radii.x, d.y / radii.y, d.z / radii.z).normalized,
                        new Vector2(s / (float)seg, 1 - r / (float)rings));
                }
            }
            for (int r = 0; r < rings; r++)
                for (int s = 0; s < seg; s++)
                {
                    int a = start + r * (seg + 1) + s;
                    int b = a + seg + 1;
                    Quad(a, a + 1, b + 1, b);
                }
            return this;
        }

        public MeshBuilder Cone(Vector3 bottom, float radius, float height, int seg = 12) => Cylinder(bottom, radius, height, seg, 0.0001f, true);

        public MeshBuilder Append(Mesh m, Matrix4x4 mat, Color col)
        {
            var mv = m.vertices; var mn = m.normals; var mu = m.uv; var mt = m.triangles;
            int start = v.Count;
            for (int i = 0; i < mv.Length; i++)
            {
                v.Add(mat.MultiplyPoint3x4(mv[i]));
                n.Add(mn.Length > i ? mat.MultiplyVector(mn[i]).normalized : Vector3.up);
                uv.Add(mu.Length > i ? mu[i] : Vector2.zero);
                c.Add(col);
            }
            foreach (int i in mt) t.Add(start + i);
            return this;
        }

        public Mesh ToMesh(string name = "proc", bool tangents = true)
        {
            var m = new Mesh { name = name };
            if (v.Count > 65000) m.indexFormat = IndexFormat.UInt32;
            m.SetVertices(v);
            m.SetNormals(n);
            m.SetUVs(0, uv);
            m.SetColors(c);
            m.SetTriangles(t, 0);
            if (tangents) m.RecalculateTangents();
            m.RecalculateBounds();
            return m;
        }

        /// <summary>A tuft of curved grass blades (vertex colour R = height 0..1, G = random).</summary>
        /// <summary>A meadow tuft: three painted cards crossed at 60°, two segments tall so the tops bend in the wind.
        /// Vertex colour R = height (0 root .. 1 tip), G = per-card random. UVs span one atlas cell (the shader offsets them).</summary>
        public static Mesh GrassCardTuft(float width = 0.78f, float height = 0.56f)
        {
            var b = new MeshBuilder();
            for (int k = 0; k < 3; k++)
            {
                float ang = k * Mathf.PI / 3f;
                Vector3 across = new(Mathf.Cos(ang), 0, Mathf.Sin(ang));
                Vector3 nrm = new(-across.z, 0, across.x);
                float rndC = (k + 0.5f) / 3f;
                int prevL = -1, prevR = -1;
                for (int s = 0; s <= 2; s++)
                {
                    float f = s / 2f;
                    Vector3 p = Vector3.up * (-0.04f + (height + 0.04f) * f);
                    b.color = new Color(f, rndC, 0, 1);
                    int l = b.Vert(p - across * width * 0.5f, nrm, new Vector2(0, f));
                    int r = b.Vert(p + across * width * 0.5f, nrm, new Vector2(1, f));
                    if (s > 0) b.Quad(prevL, l, r, prevR);
                    prevL = l; prevR = r;
                }
            }
            var m = b.ToMesh("GrassCardTuft", false);
            m.bounds = new Bounds(new Vector3(0, 0.4f, 0), new Vector3(2, 2, 2));
            return m;
        }

        public static Mesh GrassTuft(int blades = 7, int segments = 4, int seed = 1)
        {
            var b = new MeshBuilder();
            var rnd = new System.Random(seed);
            float R() => (float)rnd.NextDouble();
            for (int k = 0; k < blades; k++)
            {
                float ang = R() * Mathf.PI * 2;
                Vector3 root = new Vector3(Mathf.Cos(ang), 0, Mathf.Sin(ang)) * (Mathf.Sqrt(R()) * 0.36f);
                float h = 0.3f + R() * 0.34f;
                float w = 0.02f + R() * 0.018f;
                float lean = 0.12f + R() * 0.3f;
                float face = R() * Mathf.PI * 2;
                Vector3 across = new(Mathf.Cos(face), 0, Mathf.Sin(face));
                Vector3 leanDir = new(-across.z, 0, across.x);
                if (R() > 0.5f) leanDir = -leanDir;
                float rndC = R();
                int prevL = -1, prevR = -1;
                for (int s = 0; s <= segments; s++)
                {
                    float f = s / (float)segments;
                    float width = w * (1 - f * f * 0.95f);
                    Vector3 p = root + Vector3.up * (h * f) + leanDir * (lean * h * f * f);
                    Vector3 tangent = (Vector3.up * h + leanDir * (2 * lean * h * f)).normalized;
                    Vector3 nrm = Vector3.Cross(across, tangent).normalized;
                    b.color = new Color(f, rndC, 0, 1);
                    int l = b.Vert(p - across * width, nrm, new Vector2(0, f));
                    int r = b.Vert(p + across * width, nrm, new Vector2(1, f));
                    if (s > 0) b.Quad(prevL, l, r, prevR);
                    prevL = l; prevR = r;
                }
            }
            var m = b.ToMesh("GrassTuft", false);
            m.bounds = new Bounds(new Vector3(0, 0.5f, 0), new Vector3(2, 2, 2));
            return m;
        }
    }
}
