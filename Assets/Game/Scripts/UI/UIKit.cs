using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.TextCore.LowLevel;
using UnityEngine.UI;

namespace Elderglen
{
    /// <summary>Helpers for building uGUI in code, plus procedural fallback sprites.</summary>
    public static class UIKit
    {
        public static readonly Color Gold = new(0.95f, 0.8f, 0.45f), Ink = new(0.07f, 0.06f, 0.05f, 0.86f), Cream = new(0.98f, 0.95f, 0.86f),
            Leaf = new(0.55f, 0.85f, 0.35f), Red = new(0.9f, 0.25f, 0.2f), Sky = new(0.45f, 0.75f, 1f);

        static readonly Dictionary<string, TMP_FontAsset> fonts = new();
        static readonly Dictionary<string, Sprite> sprites = new();

        public static TMP_FontAsset Font(bool display)
        {
            string key = display ? "display" : "text";
            if (fonts.TryGetValue(key, out var fa) && fa) return fa;
            Font f = null;
            foreach (var cand in display ? new[] { "Cinzel-Bold", "CinzelDecorative-Bold", "Cinzel-Regular", "Cinzel" } : new[] { "Alegreya-Medium", "Alegreya-Regular", "CrimsonPro-Medium", "CrimsonPro-Regular", "Alegreya" })
            {
                f = Art.Font(cand);
                if (f) break;
            }
            if (f)
            {
                fa = TMP_FontAsset.CreateFontAsset(f, 90, 9, GlyphRenderMode.SDFAA, 1024, 1024, AtlasPopulationMode.Dynamic, true);
                if (fa) fa.name = f.name + " SDF";
            }
            if (!fa) fa = TMP_Settings.defaultFontAsset;
            else if (TMP_Settings.defaultFontAsset && fa != TMP_Settings.defaultFontAsset)
            {
                // symbols (▲ ▼ ◄ ► ■ ◎ ✦ ♪) come from the default font
                fa.fallbackFontAssetTable ??= new List<TMP_FontAsset>();
                if (!fa.fallbackFontAssetTable.Contains(TMP_Settings.defaultFontAsset)) fa.fallbackFontAssetTable.Add(TMP_Settings.defaultFontAsset);
            }
            fonts[key] = fa;
            return fa;
        }

        public static Canvas Canvas(string name, int order, Transform parent)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            var c = go.AddComponent<Canvas>();
            c.renderMode = RenderMode.ScreenSpaceOverlay;
            c.sortingOrder = order;
            var s = go.AddComponent<CanvasScaler>();
            s.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            s.referenceResolution = new Vector2(1920, 1080);
            s.matchWidthOrHeight = 0.6f;
            go.AddComponent<GraphicRaycaster>();
            return c;
        }

        public static RectTransform Rect(Transform parent, string name, Vector2 anchorMin, Vector2 anchorMax, Vector2 pivot, Vector2 pos, Vector2 size)
        {
            var go = new GameObject(name, typeof(RectTransform));
            go.transform.SetParent(parent, false);
            var r = (RectTransform)go.transform;
            r.anchorMin = anchorMin; r.anchorMax = anchorMax; r.pivot = pivot;
            r.anchoredPosition = pos; r.sizeDelta = size;
            return r;
        }

        public static RectTransform Fill(Transform parent, string name)
        {
            var r = Rect(parent, name, Vector2.zero, Vector2.one, new Vector2(0.5f, 0.5f), Vector2.zero, Vector2.zero);
            return r;
        }

        public static Image Image(Transform parent, string name, Sprite sprite, Color color)
        {
            var go = new GameObject(name, typeof(RectTransform));
            go.transform.SetParent(parent, false);
            var img = go.AddComponent<Image>();
            img.sprite = sprite;
            img.color = color;
            img.raycastTarget = false;
            if (sprite && sprite.border != Vector4.zero) img.type = UnityEngine.UI.Image.Type.Sliced;
            return img;
        }

        public static TextMeshProUGUI Text(Transform parent, string name, string text, float size, Color color, bool display = false,
            TextAlignmentOptions align = TextAlignmentOptions.Left)
        {
            var go = new GameObject(name, typeof(RectTransform));
            go.transform.SetParent(parent, false);
            var t = go.AddComponent<TextMeshProUGUI>();
            t.font = Font(display);
            t.fontSize = size;
            t.color = color;
            t.text = text;
            t.alignment = align;
            t.raycastTarget = false;
            t.textWrappingMode = TextWrappingModes.Normal;
            if (display) t.characterSpacing = 4;
            return t;
        }

        public static void Shadow(Graphic g, float d = 2f, float a = 0.6f)
        {
            var s = g.gameObject.AddComponent<Shadow>();
            s.effectColor = new Color(0, 0, 0, a);
            s.effectDistance = new Vector2(d, -d);
        }

        // ------------------------------------------------------------------ procedural sprites
        /// <summary>Rounded rectangle, 9-sliced, with a soft inner edge and an optional rim.</summary>
        public static Sprite Rounded(int radius = 24, float rim = 0f)
        {
            string key = $"rr{radius}_{rim}";
            if (sprites.TryGetValue(key, out var s)) return s;
            int size = radius * 2 + 4;
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            var px = new Color[size * size];
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float cx = Mathf.Clamp(x + 0.5f, radius, size - radius), cy = Mathf.Clamp(y + 0.5f, radius, size - radius);
                    float d = Vector2.Distance(new Vector2(x + 0.5f, y + 0.5f), new Vector2(cx, cy));
                    float a = Mathf.Clamp01(radius - d);
                    float c = 1f;
                    if (rim > 0) c = d > radius - rim ? 1f : 0.86f;
                    px[y * size + x] = new Color(c, c, c, a);
                }
            tex.SetPixels(px);
            tex.Apply();
            s = Sprite.Create(tex, new Rect(0, 0, size, size), new Vector2(0.5f, 0.5f), 100, 0, SpriteMeshType.FullRect, new Vector4(radius + 1, radius + 1, radius + 1, radius + 1));
            sprites[key] = s;
            return s;
        }

        public static Sprite Circle(int size = 128, float ring = 0f)
        {
            string key = $"circle{size}_{ring}";
            if (sprites.TryGetValue(key, out var s)) return s;
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            float r = size / 2f;
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float d = Vector2.Distance(new Vector2(x + 0.5f, y + 0.5f), new Vector2(r, r));
                    float a = Mathf.Clamp01(r - 1 - d);
                    if (ring > 0) a *= Mathf.Clamp01(d - (r - 1 - ring));
                    tex.SetPixel(x, y, new Color(1, 1, 1, a));
                }
            tex.Apply();
            s = Sprite.Create(tex, new Rect(0, 0, size, size), new Vector2(0.5f, 0.5f));
            sprites[key] = s;
            return s;
        }

        /// <summary>A heart, filled to quarters (0..4).</summary>
        public static Sprite Heart(int quarters)
        {
            var art = Art.Sprite(quarters switch { 4 => "heart_full", 3 => "heart_3q", 2 => "heart_half", 1 => "heart_1q", _ => "heart_empty" });
            if (art) return art;
            string key = "heart" + quarters;
            if (sprites.TryGetValue(key, out var s)) return s;
            int size = 96;
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float u = (x + 0.5f) / size * 2.6f - 1.3f, v = (y + 0.5f) / size * 2.6f - 1.45f;
                    float f = Mathf.Pow(u * u + v * v - 1, 3) - u * u * v * v * v;      // heart curve
                    float inside = f < 0 ? 1 : 0;
                    float edge = Mathf.Clamp01(-f * 40f);
                    float angle = Mathf.Atan2(u, v) / (Mathf.PI * 2) + 0.5f;           // 0..1 around the centre
                    bool filled = angle * 4f < quarters;
                    Color fill = filled ? Color.Lerp(new Color(0.75f, 0.05f, 0.1f), new Color(1f, 0.35f, 0.35f), (v + 1.2f) * 0.4f) : new Color(0.12f, 0.08f, 0.08f, 0.6f);
                    float border = Mathf.Clamp01(-f * 6f);
                    Color c = Color.Lerp(new Color(0.98f, 0.92f, 0.8f), fill, border);
                    // glossy highlight
                    if (filled && Vector2.Distance(new Vector2(u, v), new Vector2(-0.45f, 0.45f)) < 0.22f) c = Color.Lerp(c, Color.white, 0.6f);
                    c.a *= inside > 0 ? edge : 0;
                    tex.SetPixel(x, y, c);
                }
            tex.Apply();
            s = Sprite.Create(tex, new Rect(0, 0, size, size), new Vector2(0.5f, 0.5f));
            sprites[key] = s;
            return s;
        }

        public static Sprite Gem()
        {
            var art = Art.Sprite("glimmer");
            if (art) return art;
            if (sprites.TryGetValue("gem", out var s)) return s;
            int size = 64;
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float u = Mathf.Abs((x + 0.5f) / size - 0.5f) * 2, v = (y + 0.5f) / size * 2 - 1;
                    float d = u * 1.6f + Mathf.Abs(v);
                    float a = Mathf.Clamp01((1 - d) * 20);
                    float shade = 0.65f + 0.35f * (x < size / 2 ? 1 : 0.6f) * (v > 0 ? 1 : 0.8f);
                    tex.SetPixel(x, y, new Color(shade, shade, shade, a));
                }
            tex.Apply();
            s = Sprite.Create(tex, new Rect(0, 0, size, size), new Vector2(0.5f, 0.5f));
            sprites["gem"] = s;
            return s;
        }

        /// <summary>A soft vertical gradient (for letterbox bars and vignettes).</summary>
        public static Sprite Gradient()
        {
            if (sprites.TryGetValue("grad", out var s)) return s;
            var tex = new Texture2D(4, 64, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            for (int y = 0; y < 64; y++) for (int x = 0; x < 4; x++) tex.SetPixel(x, y, new Color(1, 1, 1, y / 63f));
            tex.Apply();
            s = Sprite.Create(tex, new Rect(0, 0, 4, 64), new Vector2(0.5f, 0.5f));
            sprites["grad"] = s;
            return s;
        }

        public static Sprite ItemIcon(ItemId id)
        {
            string n = id switch
            {
                ItemId.Wayblade => "icon_sword", ItemId.BarkShield => "icon_shield", ItemId.SeedSling => "icon_sling", ItemId.ReedPipe => "icon_pipe",
                ItemId.EmberBranch => "icon_ember", ItemId.Map => "icon_map", ItemId.Compass => "icon_compass", ItemId.BossKey => "icon_bosskey", _ => null
            };
            return n != null ? Art.Sprite(n) : null;
        }

        public static string ItemName(ItemId id) => id switch
        {
            ItemId.Wayblade => "Wayblade", ItemId.BarkShield => "Bark Shield", ItemId.SeedSling => "Seed Sling", ItemId.ReedPipe => "Reed Pipe",
            ItemId.EmberBranch => "Ember Branch", ItemId.Map => "Dungeon Map", ItemId.Compass => "Compass", ItemId.BossKey => "Thorn Key", _ => ""
        };

        public static string ItemShort(ItemId id) => id switch
        {
            ItemId.SeedSling => "Sling", ItemId.ReedPipe => "Pipe", ItemId.EmberBranch => "Ember", _ => ItemName(id)
        };
    }
}
