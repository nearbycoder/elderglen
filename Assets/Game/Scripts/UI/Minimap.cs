using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace Elderglen
{
    /// <summary>Data a region gives the minimap: a painted texture of an area of the world, plus markers.</summary>
    public class MapData
    {
        public Texture2D texture;
        public Rect world;                     // xz rectangle the texture covers
        public readonly List<(Vector3 pos, Color color)> markers = new();
        public System.Func<Vector3, bool> visible;   // dungeon: only rooms you've seen
    }

    /// <summary>Paints minimap textures.</summary>
    public static class MapPainter
    {
        public static readonly Color Grass = new(0.32f, 0.52f, 0.24f), Path = new(0.78f, 0.66f, 0.42f), Water = new(0.28f, 0.55f, 0.82f),
            Rock = new(0.45f, 0.43f, 0.4f), Forest = new(0.16f, 0.32f, 0.16f), Building = new(0.6f, 0.36f, 0.2f), Floor = new(0.55f, 0.5f, 0.42f),
            Wall = new(0.22f, 0.18f, 0.14f);

        static readonly Dictionary<string, Texture2D> cache = new();

        /// <summary>Paint once per key and reuse (outdoor maps never change).</summary>
        public static MapData PaintCached(string key, Rect world, int size, System.Func<float, float, Color> colourFn)
        {
            if (cache.TryGetValue(key, out var tex) && tex) return new MapData { texture = tex, world = world };
            var d = Paint(world, size, colourFn);
            cache[key] = d.texture;
            return d;
        }

        /// <summary>Paint a height-field region: colourFn(x, z) gives the colour at each texel.</summary>
        public static MapData Paint(Rect world, int size, System.Func<float, float, Color> colourFn)
        {
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            var px = new Color[size * size];
            for (int j = 0; j < size; j++)
                for (int i = 0; i < size; i++)
                {
                    float x = world.xMin + (i + 0.5f) / size * world.width, z = world.yMin + (j + 0.5f) / size * world.height;
                    px[j * size + i] = colourFn(x, z);
                }
            // a soft dark outline where colours change (reads like a hand-drawn map)
            var outp = (Color[])px.Clone();
            for (int j = 1; j < size - 1; j++)
                for (int i = 1; i < size - 1; i++)
                {
                    Color c = px[j * size + i];
                    float d = Diff(c, px[j * size + i + 1]) + Diff(c, px[(j + 1) * size + i]);
                    if (d > 0.25f) outp[j * size + i] = Color.Lerp(c, new Color(0.1f, 0.08f, 0.06f, c.a), 0.45f);
                }
            tex.SetPixels(outp);
            tex.Apply();
            return new MapData { texture = tex, world = world };
        }

        static float Diff(Color a, Color b) => Mathf.Abs(a.r - b.r) + Mathf.Abs(a.g - b.g) + Mathf.Abs(a.b - b.b) + Mathf.Abs(a.a - b.a);

        /// <summary>Terrain colour from a height field's layer weights (R forest, G path, B rock, A sand/stone) plus water.</summary>
        public static Color FromSplat(HeightField hf, float x, float z, float waterBelow = -999f)
        {
            float y = hf.H(x, z);
            if (y < waterBelow) return Water;
            Color s = hf.splat(x, z, y, hf.Normal(x, z));
            Color c = Grass;
            c = Color.Lerp(c, Forest, s.r * 0.8f);
            c = Color.Lerp(c, Path, Mathf.Clamp01(s.g * 1.6f - 0.3f));
            c = Color.Lerp(c, Rock, Mathf.Clamp01(s.b * 1.5f));
            c = Color.Lerp(c, new Color(0.7f, 0.66f, 0.55f), s.a * 0.6f);
            c *= 0.9f + Mathf.Clamp01((y + 4f) / 30f) * 0.25f;   // higher ground is a touch lighter
            c.a = 1;
            return c;
        }
    }

    /// <summary>The HUD minimap (bottom right): north-up, with the hero's arrow and markers.</summary>
    public class Minimap : MonoBehaviour
    {
        RectTransform root, content;
        RawImage map;
        Image arrow, frame;
        CanvasGroup group;
        MapData data;
        readonly List<Image> markers = new();
        const float Size = 230f;
        public float zoomMetres = 90f;     // width of the world shown

        public void Build(Transform canvas)
        {
            root = UIKit.Rect(canvas, "Minimap", new Vector2(1, 0), new Vector2(1, 0), new Vector2(1, 0), new Vector2(-40, 36), new Vector2(Size, Size));
            group = root.gameObject.AddComponent<CanvasGroup>();
            var back = UIKit.Image(root, "Back", UIKit.Circle(256), new Color(0.05f, 0.05f, 0.04f, 0.65f));
            back.rectTransform.anchorMin = Vector2.zero; back.rectTransform.anchorMax = Vector2.one; back.rectTransform.sizeDelta = new Vector2(10, 10);
            var maskGo = UIKit.Image(root, "Mask", UIKit.Circle(256), Color.white);
            maskGo.rectTransform.anchorMin = Vector2.zero; maskGo.rectTransform.anchorMax = Vector2.one; maskGo.rectTransform.sizeDelta = Vector2.zero;
            maskGo.gameObject.AddComponent<Mask>().showMaskGraphic = false;
            content = UIKit.Rect(maskGo.transform, "Content", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(Size, Size));
            var mgo = new GameObject("Map", typeof(RectTransform));
            mgo.transform.SetParent(content, false);
            map = mgo.AddComponent<RawImage>();
            map.raycastTarget = false;
            var frameArt = Art.Sprite("UI_Minimap_Frame");
            frame = UIKit.Image(root, "Frame", frameArt ?? UIKit.Circle(256, 6), frameArt ? Color.white : new Color(0.95f, 0.8f, 0.45f, 0.9f));
            frame.rectTransform.anchorMin = Vector2.zero; frame.rectTransform.anchorMax = Vector2.one;
            // the painted frame ring spans radius 200..256 of a 512 texture: the map disc is 200/256 of its size
            frame.rectTransform.sizeDelta = frameArt ? new Vector2(Size * 256f / 200f - Size, Size * 256f / 200f - Size) : new Vector2(10, 10);
            if (!frameArt)
            {
                var n = UIKit.Text(root, "N", "N", 22, UIKit.Gold, true, TextAlignmentOptions_Center());
                n.rectTransform.anchorMin = n.rectTransform.anchorMax = new Vector2(0.5f, 1f);
                n.rectTransform.anchoredPosition = new Vector2(0, 8); n.rectTransform.sizeDelta = new Vector2(30, 30);
                UIKit.Shadow(n);
            }
            var heroArt = Art.Sprite("UI_Minimap_Hero");
            arrow = UIKit.Image(root, "Arrow", heroArt ?? ArrowSprite(), heroArt ? Color.white : new Color(1f, 0.95f, 0.5f));
            arrow.rectTransform.sizeDelta = heroArt ? new Vector2(30, 30) : new Vector2(22, 26);
            group.alpha = 0;
        }

        static TMPro.TextAlignmentOptions TextAlignmentOptions_Center() => TMPro.TextAlignmentOptions.Center;

        static Sprite arrowSprite;
        static Sprite ArrowSprite()
        {
            if (arrowSprite) return arrowSprite;
            int w = 32, h = 40;
            var tex = new Texture2D(w, h, TextureFormat.RGBA32, false);
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    float u = (x + 0.5f) / w - 0.5f, v = (y + 0.5f) / h;
                    float half = (1 - v) * 0.5f;             // triangle pointing up
                    bool inside = Mathf.Abs(u) < half * (v > 0.2f ? 1f : 0.4f + v * 3f) && v < 0.98f;
                    bool notch = v < 0.25f && Mathf.Abs(u) < (0.25f - v) * 1.4f;
                    float a = inside && !notch ? 1 : 0;
                    tex.SetPixel(x, y, new Color(1, 1, 1, a));
                }
            tex.Apply();
            arrowSprite = Sprite.Create(tex, new Rect(0, 0, w, h), new Vector2(0.5f, 0.5f));
            return arrowSprite;
        }

        public void SetMap(MapData d)
        {
            data = d;
            foreach (var m in markers) Destroy(m.gameObject);
            markers.Clear();
            if (d == null || !d.texture) { map.texture = null; return; }
            map.texture = d.texture;
            foreach (var mk in d.markers)
            {
                var pin = Art.Sprite("UI_Minimap_Pin");
                var img = UIKit.Image(content, "Marker", pin ?? UIKit.Circle(32), pin ? Color.white : mk.color);
                img.rectTransform.sizeDelta = pin ? new Vector2(18, 18) : new Vector2(12, 12);
                markers.Add(img);
            }
        }

        void LateUpdate()
        {
            var g = Game.Instance;
            var p = g ? g.Player : null;
            bool show = data != null && data.texture && p && (g.Mode == GameMode.Playing) && UIRoot.Instance.Hud.Visible;
            group.alpha = Mathf.MoveTowards(group.alpha, show ? 0.95f : 0f, Time.unscaledDeltaTime * 4f);
            if (!show) return;
            // on a touch screen the corner belongs to the buttons: sit under the hearts instead
            bool touch = TouchControls.Active;
            root.anchorMin = root.anchorMax = root.pivot = touch ? new Vector2(0, 1) : new Vector2(1, 0);
            root.anchoredPosition = touch ? new Vector2(40, -150) : new Vector2(-40, 36);
            root.localScale = Vector3.one * (touch ? 0.8f : 1f);
            // the map texture spans data.world; scale so zoomMetres fills the circle, offset so the hero sits in the middle
            float pxPerM = Size / zoomMetres;
            var r = map.rectTransform;
            r.sizeDelta = new Vector2(data.world.width * pxPerM, data.world.height * pxPerM);
            Vector3 pp = p.transform.position;
            float u = (pp.x - data.world.xMin) / data.world.width, v = (pp.z - data.world.yMin) / data.world.height;
            r.anchoredPosition = new Vector2((0.5f - u) * r.sizeDelta.x, (0.5f - v) * r.sizeDelta.y);
            arrow.rectTransform.anchoredPosition = Vector2.zero;
            arrow.rectTransform.localRotation = Quaternion.Euler(0, 0, -p.transform.eulerAngles.y);
            for (int i = 0; i < markers.Count && i < data.markers.Count; i++)
            {
                Vector3 mp = data.markers[i].pos;
                bool vis = data.visible == null || data.visible(mp);
                markers[i].enabled = vis;
                markers[i].rectTransform.anchoredPosition = new Vector2((mp.x - pp.x) * pxPerM, (mp.z - pp.z) * pxPerM);
                markers[i].rectTransform.localScale = Vector3.one * (1f + Mathf.Sin(Time.unscaledTime * 4f) * 0.15f);
            }
        }
    }
}
