using UnityEngine;

namespace Elderglen
{
    /// <summary>GameObject helpers for procedural geometry and kit placement.</summary>
    public static class Prim
    {
        public static GameObject Mesh(Transform parent, MeshBuilder mb, Material mat, string name = "mesh", bool collider = false, bool shadows = true)
        {
            var go = new GameObject(name);
            if (parent) go.transform.SetParent(parent, false);
            var m = mb.ToMesh(name);
            go.AddComponent<MeshFilter>().sharedMesh = m;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = shadows ? UnityEngine.Rendering.ShadowCastingMode.On : UnityEngine.Rendering.ShadowCastingMode.Off;
            if (collider) go.AddComponent<MeshCollider>().sharedMesh = m;
            return go;
        }

        public static GameObject Sphere(Transform parent, Vector3 pos, float r, Material mat, bool collider = false)
        {
            var go = Mesh(parent, new MeshBuilder().Sphere(Vector3.zero, Vector3.one * r), mat, "sphere");
            go.transform.localPosition = pos;
            if (collider) go.AddComponent<SphereCollider>().radius = r;
            return go;
        }

        public static GameObject Cylinder(Transform parent, Vector3 pos, float r, float h, Material mat, bool collider = false)
        {
            var go = Mesh(parent, new MeshBuilder().Cylinder(Vector3.zero, r, h, 14), mat, "cylinder");
            go.transform.localPosition = pos;
            if (collider) { var c = go.AddComponent<CapsuleCollider>(); c.radius = r; c.height = h; c.center = new Vector3(0, h / 2, 0); }
            return go;
        }

        public static GameObject Box(Transform parent, Vector3 pos, Vector3 size, Material mat, bool collider = true, string name = "box", float uvScale = 0.5f)
        {
            var go = Mesh(parent, new MeshBuilder().Box(Vector3.zero, size, uvScale), mat, name);
            go.transform.localPosition = pos;
            if (collider) go.AddComponent<BoxCollider>().size = size;
            return go;
        }

        /// <summary>Place a kit model by id (or a fallback), at a world pose. collide: add a mesh collider
        /// from the model's `collider` mesh or its render meshes.</summary>
        public static GameObject Place(string id, Transform parent, Vector3 pos, float yaw = 0, float scale = 1f, bool collide = true,
            Surface surface = Surface.Stone, System.Func<Transform, GameObject> fallback = null)
        {
            var go = Art.Spawn(id, parent);
            if (!go)
            {
                if (fallback == null) return null;
                go = new GameObject(id + "_ph");
                go.transform.SetParent(parent, false);
                var inner = fallback(go.transform);
                if (inner && inner.transform.parent != go.transform) inner.transform.SetParent(go.transform, false);
            }
            go.transform.position = pos;
            go.transform.rotation = Quaternion.Euler(0, yaw, 0);
            go.transform.localScale = Vector3.one * scale;
            if (collide) AddColliders(go, surface);
            return go;
        }

        public static void AddColliders(GameObject go, Surface surface)
        {
            if (go.GetComponentInChildren<Collider>()) { Tag(go, surface); return; }
            bool hasCollisionMesh = false;
            foreach (var mf in go.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.name.StartsWith("collider")) { hasCollisionMesh = true; break; }
            }
            foreach (var mf in go.GetComponentsInChildren<MeshFilter>(true))
            {
                if (!mf.sharedMesh) continue;
                bool isCol = mf.name.StartsWith("collider");
                if (hasCollisionMesh && !isCol) continue;
                if (mf.name.Contains("_LOD") && !mf.name.EndsWith("_LOD0")) continue;
                if (IsFoliage(mf.GetComponent<Renderer>())) continue;
                mf.gameObject.AddComponent<MeshCollider>().sharedMesh = mf.sharedMesh;
                if (isCol) { var r = mf.GetComponent<Renderer>(); if (r) r.enabled = false; }
            }
            Tag(go, surface);
        }

        static bool IsFoliage(Renderer r)
        {
            if (!r || !r.sharedMaterial) return false;
            return r.sharedMaterial.IsKeywordEnabled("_WIND") && r.sharedMaterial.IsKeywordEnabled("_ALPHATEST_ON");
        }

        static void Tag(GameObject go, Surface s)
        {
            var t = go.GetComponent<SurfaceTag>() ?? go.AddComponent<SurfaceTag>();
            t.surface = s;
        }

        public static void SetLayer(GameObject go, int layer)
        {
            foreach (var t in go.GetComponentsInChildren<Transform>(true)) t.gameObject.layer = layer;
        }
    }
}
