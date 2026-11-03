using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace Elderglen
{
    public class Hud : MonoBehaviour
    {
        RectTransform root;
        CanvasGroup group;
        readonly List<Image> hearts = new();
        TextMeshProUGUI glimmerText, keyText, areaText, areaSub, toastText, aLabel, seedText, emberText;
        Image keyIcon, reticle, targetArrow, barTop, barBot, fenIcon;
        CanvasGroup areaGroup, toastGroup, keyGroup;
        class Btn { public RectTransform r; public Image ring, icon; public TextMeshProUGUI glyph, label; }
        Btn bA, bB, bX, bY, bR;
        float areaTimer, toastTimer, beepTimer;
        CanvasGroup buttonsGroup;
        int shownGlimmers;
        float glimmerTick;
        bool visible;

        public void Build(Transform canvas)
        {
            root = UIKit.Fill(canvas, "HUD");
            group = root.gameObject.AddComponent<CanvasGroup>();
            group.alpha = 0;

            // letterbox bars (lock-on, dialogue)
            barTop = UIKit.Image(root, "BarTop", null, Color.black);
            var bt = barTop.rectTransform; bt.anchorMin = new Vector2(0, 1); bt.anchorMax = new Vector2(1, 1); bt.pivot = new Vector2(0.5f, 1); bt.sizeDelta = new Vector2(0, 0);
            barBot = UIKit.Image(root, "BarBot", null, Color.black);
            var bb = barBot.rectTransform; bb.anchorMin = new Vector2(0, 0); bb.anchorMax = new Vector2(1, 0); bb.pivot = new Vector2(0.5f, 0); bb.sizeDelta = new Vector2(0, 0);

            // hearts
            var hr = UIKit.Rect(root, "Hearts", new Vector2(0, 1), new Vector2(0, 1), new Vector2(0, 1), new Vector2(48, -40), new Vector2(560, 110));
            for (int i = 0; i < 20; i++)
            {
                var img = UIKit.Image(hr, "Heart" + i, UIKit.Heart(4), Color.white);
                var r = img.rectTransform;
                r.anchorMin = r.anchorMax = new Vector2(0, 1); r.pivot = new Vector2(0, 1);
                r.sizeDelta = new Vector2(46, 46);
                r.anchoredPosition = new Vector2((i % 10) * 50, -(i / 10) * 50);
                UIKit.Shadow(img, 2, 0.45f);
                hearts.Add(img);
            }

            // dungeon keys
            var kr = UIKit.Rect(root, "Keys", new Vector2(0, 1), new Vector2(0, 1), new Vector2(0, 1), new Vector2(48, -150), new Vector2(200, 48));
            keyGroup = kr.gameObject.AddComponent<CanvasGroup>();
            keyIcon = UIKit.Image(kr, "KeyIcon", Art.Sprite("icon_key"), Art.Sprite("icon_key") ? Color.white : UIKit.Gold);
            if (!Art.Sprite("icon_key")) keyIcon.sprite = UIKit.Rounded(8);
            keyIcon.rectTransform.anchorMin = keyIcon.rectTransform.anchorMax = new Vector2(0, 0.5f);
            keyIcon.rectTransform.sizeDelta = new Vector2(40, 40); keyIcon.rectTransform.anchoredPosition = new Vector2(20, 0);
            keyText = UIKit.Text(kr, "KeyText", "×0", 34, UIKit.Cream, true);
            keyText.rectTransform.anchorMin = new Vector2(0, 0); keyText.rectTransform.anchorMax = new Vector2(1, 1);
            keyText.rectTransform.offsetMin = new Vector2(48, 0); keyText.rectTransform.offsetMax = Vector2.zero;
            UIKit.Shadow(keyText);

            // glimmers
            var gr = UIKit.Rect(root, "Glimmers", Vector2.zero, Vector2.zero, Vector2.zero, new Vector2(48, 40), new Vector2(260, 56));
            var gem = UIKit.Image(gr, "Gem", UIKit.Gem(), Art.Sprite("glimmer") ? Color.white : new Color(0.4f, 0.95f, 0.5f));
            gem.rectTransform.anchorMin = gem.rectTransform.anchorMax = new Vector2(0, 0.5f);
            gem.rectTransform.sizeDelta = new Vector2(40, 52); gem.rectTransform.anchoredPosition = new Vector2(20, 0);
            UIKit.Shadow(gem);
            glimmerText = UIKit.Text(gr, "Count", "000", 40, UIKit.Cream, true);
            glimmerText.rectTransform.anchorMin = Vector2.zero; glimmerText.rectTransform.anchorMax = Vector2.one;
            glimmerText.rectTransform.offsetMin = new Vector2(54, 0); glimmerText.rectTransform.offsetMax = Vector2.zero;
            glimmerText.alignment = TextAlignmentOptions.MidlineLeft;
            UIKit.Shadow(glimmerText);

            // button cluster (top right): Y top, X left, B right, A bottom, RB above-right
            var cr = UIKit.Rect(root, "Buttons", new Vector2(1, 1), new Vector2(1, 1), new Vector2(1, 1), new Vector2(-40, -30), new Vector2(330, 300));
            buttonsGroup = cr.gameObject.AddComponent<CanvasGroup>();
            bY = MakeBtn(cr, "Y", new Vector2(-165, -62), 92, new Color(0.95f, 0.8f, 0.3f));
            bX = MakeBtn(cr, "X", new Vector2(-255, -150), 92, new Color(0.35f, 0.6f, 1f));
            bB = MakeBtn(cr, "B", new Vector2(-75, -150), 104, new Color(0.95f, 0.35f, 0.3f));
            bA = MakeBtn(cr, "A", new Vector2(-165, -238), 104, new Color(0.45f, 0.85f, 0.4f));
            bR = MakeBtn(cr, "RB", new Vector2(-50, -42), 70, new Color(0.85f, 0.85f, 0.85f));
            aLabel = bA.label;
            bA.icon.enabled = false;
            seedText = UIKit.Text(cr, "Seeds", "", 26, UIKit.Cream, true, TextAlignmentOptions.Center);
            seedText.rectTransform.sizeDelta = new Vector2(80, 30);
            emberText = UIKit.Text(cr, "Embers", "", 26, UIKit.Cream, true, TextAlignmentOptions.Center);
            emberText.rectTransform.sizeDelta = new Vector2(80, 30);

            // Fen
            fenIcon = UIKit.Image(root, "Fen", UIKit.Circle(64), new Color(1f, 0.95f, 0.7f, 0.0f));
            var fr = fenIcon.rectTransform; fr.anchorMin = fr.anchorMax = new Vector2(1, 1); fr.pivot = new Vector2(1, 1);
            fr.anchoredPosition = new Vector2(-380, -44); fr.sizeDelta = new Vector2(40, 40);
            var fl = UIKit.Text(fenIcon.transform, "Label", "LB  Fen", 22, UIKit.Cream, true, TextAlignmentOptions.Right);
            fl.rectTransform.anchorMin = fl.rectTransform.anchorMax = new Vector2(0, 0.5f); fl.rectTransform.pivot = new Vector2(1, 0.5f);
            fl.rectTransform.anchoredPosition = new Vector2(-8, 0); fl.rectTransform.sizeDelta = new Vector2(160, 30);

            // area name
            var ar = UIKit.Rect(root, "Area", new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -150), new Vector2(1400, 160));
            areaGroup = ar.gameObject.AddComponent<CanvasGroup>(); areaGroup.alpha = 0;
            areaText = UIKit.Text(ar, "Name", "", 76, UIKit.Cream, true, TextAlignmentOptions.Center);
            areaText.rectTransform.anchorMin = new Vector2(0, 0.35f); areaText.rectTransform.anchorMax = Vector2.one; areaText.rectTransform.sizeDelta = Vector2.zero;
            UIKit.Shadow(areaText, 3, 0.7f);
            areaSub = UIKit.Text(ar, "Rule", "", 26, UIKit.Gold, true, TextAlignmentOptions.Center);
            areaSub.rectTransform.anchorMin = Vector2.zero; areaSub.rectTransform.anchorMax = new Vector2(1, 0.35f); areaSub.rectTransform.sizeDelta = Vector2.zero;

            // toast
            var tr = UIKit.Rect(root, "Toast", new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 330), new Vector2(1000, 64));
            toastGroup = tr.gameObject.AddComponent<CanvasGroup>(); toastGroup.alpha = 0;
            var tbg = UIKit.Image(tr, "Bg", UIKit.Rounded(28), UIKit.Ink);
            tbg.rectTransform.anchorMin = Vector2.zero; tbg.rectTransform.anchorMax = Vector2.one; tbg.rectTransform.sizeDelta = Vector2.zero;
            toastText = UIKit.Text(tr, "Text", "", 32, UIKit.Cream, false, TextAlignmentOptions.Center);
            toastText.rectTransform.anchorMin = Vector2.zero; toastText.rectTransform.anchorMax = Vector2.one; toastText.rectTransform.sizeDelta = Vector2.zero;

            // aim reticle + target arrow
            reticle = UIKit.Image(root, "Reticle", UIKit.Circle(64, 4), new Color(1f, 0.95f, 0.8f, 0.9f));
            reticle.rectTransform.sizeDelta = new Vector2(46, 46);
            reticle.enabled = false;
            targetArrow = UIKit.Image(root, "TargetArrow", Art.Sprite("target_arrow") ?? UIKit.Circle(64, 10), UIKit.Gold);
            targetArrow.rectTransform.sizeDelta = new Vector2(44, 44);
            targetArrow.rectTransform.anchorMin = targetArrow.rectTransform.anchorMax = Vector2.zero;
            targetArrow.enabled = false;
        }

        Btn MakeBtn(Transform parent, string glyph, Vector2 pos, float size, Color c)
        {
            var b = new Btn();
            b.r = UIKit.Rect(parent, "Btn" + glyph, new Vector2(1, 1), new Vector2(1, 1), new Vector2(0.5f, 0.5f), pos, new Vector2(size, size));
            var back = UIKit.Image(b.r, "Back", UIKit.Circle(128), new Color(0.05f, 0.05f, 0.04f, 0.55f));
            back.rectTransform.anchorMin = Vector2.zero; back.rectTransform.anchorMax = Vector2.one; back.rectTransform.sizeDelta = Vector2.zero;
            b.ring = UIKit.Image(b.r, "Ring", UIKit.Circle(128, 7), c);
            b.ring.rectTransform.anchorMin = Vector2.zero; b.ring.rectTransform.anchorMax = Vector2.one; b.ring.rectTransform.sizeDelta = Vector2.zero;
            b.icon = UIKit.Image(b.r, "Icon", null, Color.white);
            b.icon.rectTransform.anchorMin = new Vector2(0.15f, 0.15f); b.icon.rectTransform.anchorMax = new Vector2(0.85f, 0.85f); b.icon.rectTransform.sizeDelta = Vector2.zero;
            b.icon.preserveAspect = true;
            b.label = UIKit.Text(b.r, "Label", "", size * 0.22f, UIKit.Cream, true, TextAlignmentOptions.Center);
            b.label.rectTransform.anchorMin = Vector2.zero; b.label.rectTransform.anchorMax = Vector2.one; b.label.rectTransform.sizeDelta = Vector2.zero;
            b.label.textWrappingMode = TextWrappingModes.NoWrap;
            b.label.enableAutoSizing = true; b.label.fontSizeMin = 12; b.label.fontSizeMax = size * 0.24f;
            UIKit.Shadow(b.label);
            var gbg = UIKit.Image(b.r, "GlyphBg", UIKit.Circle(64), c);
            gbg.rectTransform.anchorMin = gbg.rectTransform.anchorMax = new Vector2(0.15f, 0.15f);
            gbg.rectTransform.sizeDelta = new Vector2(30, 30);
            b.glyph = UIKit.Text(gbg.transform, "Glyph", glyph, 18, Color.black, true, TextAlignmentOptions.Center);
            b.glyph.rectTransform.anchorMin = Vector2.zero; b.glyph.rectTransform.anchorMax = Vector2.one; b.glyph.rectTransform.sizeDelta = Vector2.zero;
            b.glyph.textWrappingMode = TextWrappingModes.NoWrap; b.glyph.characterSpacing = 0;
            return b;
        }

        public void Show(bool v) { visible = v; }
        public bool Visible => visible;

        public void ShowAreaName(string name, string sub = null)
        {
            if (string.IsNullOrEmpty(name)) return;
            areaText.text = name;
            areaSub.text = sub ?? "— ✦ —";
            areaTimer = 4f;
        }

        public void Toast(string msg, float seconds = 2.6f)
        {
            toastText.text = msg;
            toastTimer = seconds;
        }

        public void Reticle(bool on) => reticle.enabled = on;

        void LateUpdate()
        {
            var g = Game.Instance;
            if (!g || g.save == null) return;
            bool show = visible && (g.Mode == GameMode.Playing || g.Mode == GameMode.Dialogue || g.Mode == GameMode.Cutscene);
            group.alpha = Mathf.MoveTowards(group.alpha, show ? 1f : 0f, Time.unscaledDeltaTime * 4f);
            var s = g.save;
            float dt = Time.unscaledDeltaTime;

            // hearts
            int maxH = s.maxHealth / 4;
            for (int i = 0; i < hearts.Count; i++)
            {
                bool on = i < maxH;
                hearts[i].enabled = on;
                if (!on) continue;
                int q = Mathf.Clamp(s.health - i * 4, 0, 4);
                hearts[i].sprite = UIKit.Heart(q);
                // the last filled heart beats
                bool last = q > 0 && (s.health - i * 4) <= 4;
                float beat = last ? 1f + Mathf.Max(0, Mathf.Sin(Time.unscaledTime * (s.health <= 4 ? 9f : 4.5f))) * (s.health <= 4 ? 0.16f : 0.07f) : 1f;
                hearts[i].rectTransform.localScale = Vector3.one * beat;
            }
            if (g.Mode == GameMode.Playing && s.health <= 4 && s.health > 0)
            {
                beepTimer -= dt;
                if (beepTimer <= 0) { beepTimer = 1.1f; AudioManager.Sfx("low_health_beep", 0.45f); }
            }

            // glimmers count up/down like a meter
            glimmerTick -= dt;
            if (shownGlimmers != s.glimmers && glimmerTick <= 0)
            {
                shownGlimmers += shownGlimmers < s.glimmers ? 1 : -1;
                glimmerTick = Mathf.Abs(shownGlimmers - s.glimmers) > 20 ? 0.005f : 0.03f;
                if (shownGlimmers % 2 == 0) AudioManager.Sfx("text_blip", 0.25f, 1.6f);
            }
            glimmerText.text = shownGlimmers.ToString("000");
            glimmerText.color = s.glimmers >= s.walletMax ? UIKit.Leaf : UIKit.Cream;

            // keys
            string dungeon = g.CurrentRegion != null ? g.CurrentRegion.DungeonId : null;
            keyGroup.alpha = dungeon != null ? 1 : 0;
            if (dungeon != null) keyText.text = "×" + s.Keys(dungeon);

            // buttons
            var p = g.Player;
            string verb = p ? p.ActionLabel : null;
            aLabel.text = verb ?? "";
            bA.ring.color = new Color(0.45f, 0.85f, 0.4f, verb != null ? 1f : 0.35f);
            bA.r.localScale = Vector3.one * Mathf.Lerp(bA.r.localScale.x, verb != null ? 1f : 0.9f, dt * 10f);
            SetItemBtn(bB, s.Has(ItemId.Wayblade) ? ItemId.Wayblade : ItemId.None, p && p.SwordDrawn ? "" : "");
            SetItemBtn(bX, s.Slot(0), null);
            SetItemBtn(bY, s.Slot(1), null);
            SetItemBtn(bR, s.Slot(2), null);
            Glyph(bA, "A"); Glyph(bB, "B"); Glyph(bX, "X"); Glyph(bY, "Y"); Glyph(bR, "RB");
            UpdateCounter(seedText, ItemId.SeedSling, s.seeds);
            UpdateCounter(emberText, ItemId.EmberBranch, s.emberBranches);

            // on a touch screen the on-screen buttons carry the icons and the A verb
            buttonsGroup.alpha = Mathf.MoveTowards(buttonsGroup.alpha, TouchControls.Active ? 0f : 1f, dt * 6f);
            if (fenIcon.gameObject.activeSelf == TouchControls.Active) fenIcon.gameObject.SetActive(!TouchControls.Active);

            // Fen icon pulses when she has a hint
            bool hint = p && p.Fen && !string.IsNullOrEmpty(p.Fen.PendingHint);
            fenIcon.color = new Color(1f, 0.95f, 0.7f, hint ? 0.5f + 0.5f * Mathf.Sin(Time.unscaledTime * 5f) : 0.25f);

            // letterbox
            float lb = g.Cam ? g.Cam.Letterbox : 0;
            float h = Mathf.SmoothStep(0, 1, lb) * 92f;
            barTop.rectTransform.sizeDelta = new Vector2(0, h);
            barBot.rectTransform.sizeDelta = new Vector2(0, h);

            // area name
            areaTimer -= dt;
            areaGroup.alpha = Mathf.Clamp01(Mathf.Min(areaTimer, 4f - areaTimer) * 1.5f);
            toastTimer -= dt;
            toastGroup.alpha = Mathf.Clamp01(toastTimer * 3f);

            // target arrow
            Targetable t = p ? (p.Target.Current ? p.Target.Current : p.Target.Candidate) : null;
            targetArrow.enabled = t && show && g.Mode == GameMode.Playing;
            if (t && targetArrow.enabled && g.Cam)
            {
                Vector3 sp = g.Cam.Cam.WorldToScreenPoint(t.Point + Vector3.up * 0.55f);
                if (sp.z < 0) targetArrow.enabled = false;
                else
                {
                    var canvasRect = (RectTransform)root.parent;
                    float scale = canvasRect.rect.width / Screen.width;
                    bool locked = p.Target.Current == t;
                    targetArrow.rectTransform.anchoredPosition = new Vector2(sp.x * scale, sp.y * scale + Mathf.Sin(Time.unscaledTime * 6f) * 6f);
                    targetArrow.color = locked ? (t.kind == TargetKind.Enemy ? new Color(1f, 0.35f, 0.25f) : UIKit.Sky) : UIKit.Gold;
                    targetArrow.rectTransform.localRotation = Quaternion.Euler(0, 0, locked ? Time.unscaledTime * 120f : 0);
                    targetArrow.rectTransform.sizeDelta = Vector2.one * (locked ? 40 : 30);
                }
            }
        }

        void Glyph(Btn b, string name)
        {
            var bg = b.glyph.transform.parent.GetComponent<Image>();
            var sprite = GameInput.LastDevice == Device.Gamepad ? Art.Sprite("UI_Btn_" + name) : null;
            if (sprite)
            {
                bg.sprite = sprite; bg.color = Color.white; b.glyph.text = "";
                bg.rectTransform.sizeDelta = new Vector2(38, 38);
            }
            else
            {
                bg.sprite = UIKit.Circle(64); bg.color = b.ring.color; b.glyph.text = GameInput.Glyph(name);
                bg.rectTransform.sizeDelta = new Vector2(GameInput.LastDevice == Device.Keyboard && b.glyph.text.Length > 2 ? 56 : 30, 30);
            }
        }

        void UpdateCounter(TextMeshProUGUI txt, ItemId item, int n)
        {
            var s = Game.Save;
            Btn b = s.Slot(0) == item ? bX : s.Slot(1) == item ? bY : s.Slot(2) == item ? bR : null;
            txt.enabled = b != null;
            if (b == null) return;
            txt.text = n.ToString();
            txt.rectTransform.anchoredPosition = b.r.anchoredPosition + new Vector2(0, -b.r.sizeDelta.y * 0.5f - 6);
            txt.rectTransform.anchorMin = txt.rectTransform.anchorMax = new Vector2(1, 1);
            txt.color = n == 0 ? UIKit.Red : UIKit.Cream;
        }

        void SetItemBtn(Btn b, ItemId item, string label)
        {
            var sprite = item != ItemId.None ? UIKit.ItemIcon(item) : null;
            b.icon.sprite = sprite;
            b.icon.enabled = sprite != null;
            if (b != bA) b.label.text = sprite == null && item != ItemId.None ? UIKit.ItemShort(item) : "";
            b.ring.color = new Color(b.ring.color.r, b.ring.color.g, b.ring.color.b, item != ItemId.None ? 1f : 0.35f);
        }
    }
}
