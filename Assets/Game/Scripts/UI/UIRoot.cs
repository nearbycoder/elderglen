using System;
using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace Elderglen
{
    /// <summary>Owns the canvases: HUD, dialogue, menus, pipe staff, touch controls and the fader.</summary>
    public class UIRoot : MonoBehaviour
    {
        public static UIRoot Instance { get; private set; }
        public Hud Hud { get; private set; }
        public DialogueUI Dialogue { get; private set; }
        public PipeUI Pipe { get; private set; }
        public PauseMenu PauseMenu { get; private set; }
        public TitleScreen Title { get; private set; }
        public Minimap Minimap { get; private set; }
        Image fader;
        Canvas menuCanvas, dialogueCanvas;

        void Awake()
        {
            Instance = this;
            var hudC = UIKit.Canvas("HUDCanvas", 10, transform);
            Hud = gameObject.AddComponent<Hud>();
            Hud.Build(hudC.transform);
            Pipe = gameObject.AddComponent<PipeUI>();
            Pipe.Build(hudC.transform);
            Minimap = gameObject.AddComponent<Minimap>();
            Minimap.Build(hudC.transform);
            var dlgC = UIKit.Canvas("DialogueCanvas", 20, transform);
            dialogueCanvas = dlgC;
            Dialogue = gameObject.AddComponent<DialogueUI>();
            Dialogue.Build(dlgC.transform);
            menuCanvas = UIKit.Canvas("MenuCanvas", 30, transform);
            PauseMenu = gameObject.AddComponent<PauseMenu>();
            PauseMenu.Build(menuCanvas.transform);
            Title = gameObject.AddComponent<TitleScreen>();
            Title.Build(menuCanvas.transform);
            var touchC = UIKit.Canvas("TouchCanvas", 40, transform);
            gameObject.AddComponent<TouchControls>().Build(touchC.transform);
            var fadeC = UIKit.Canvas("FadeCanvas", 100, transform);
            fader = UIKit.Image(fadeC.transform, "Fader", null, Color.black);
            fader.rectTransform.anchorMin = Vector2.zero; fader.rectTransform.anchorMax = Vector2.one; fader.rectTransform.sizeDelta = Vector2.zero;
            fader.raycastTarget = false;
        }

        public IEnumerator Fade(float to, float seconds, Color? color = null)
        {
            if (color.HasValue) fader.color = new Color(color.Value.r, color.Value.g, color.Value.b, fader.color.a);
            float from = fader.color.a;
            float t = 0;
            while (t < seconds)
            {
                t += Time.unscaledDeltaTime;
                var c = fader.color; c.a = Mathf.Lerp(from, to, Mathf.SmoothStep(0, 1, t / seconds)); fader.color = c;
                yield return null;
            }
            var cc = fader.color; cc.a = to; fader.color = cc;
            if (to <= 0) fader.color = new Color(0, 0, 0, 0);
        }

        public void ShowTitle() => Title.Show(true);
        public void HideTitle() => Title.Show(false);

        void Update()
        {
            var g = Game.Instance;
            if (!g) return;
            if (g.Mode == GameMode.Playing && GameInput.Pause.WasPressedThisFrame() && !Dialogue.Open && !g.Loading) PauseMenu.Open();
            else if (g.Mode == GameMode.Playing && GameInput.Map.WasPressedThisFrame() && !Dialogue.Open && !g.Loading) PauseMenu.Open(2);
        }

        public IEnumerator GameOverMenu(Action<bool> result)
        {
            bool done = false;
            dialogueCanvas.sortingOrder = 110;   // above the black
            Dialogue.Ask("", "The light fades...|Will you rise again?", new[] { "Continue", "Save and quit" }, i => { result(i == 0); done = true; });
            yield return new WaitUntil(() => done);
            dialogueCanvas.sortingOrder = 20;
        }
    }

    // ====================================================================== Title
    public class TitleScreen : MonoBehaviour
    {
        RectTransform root;
        CanvasGroup group;
        TextMeshProUGUI press;
        readonly List<TextMeshProUGUI> items = new();
        readonly List<Action> actions = new();
        int sel;
        bool menu, shown;
        float repeat;
        Image logo, cursor;
        TextMeshProUGUI titleText, subText, buildText;

        public void Build(Transform canvas)
        {
            root = UIKit.Fill(canvas, "Title");
            group = root.gameObject.AddComponent<CanvasGroup>();
            var vg = UIKit.Image(root, "Vignette", UIKit.Gradient(), new Color(0, 0, 0, 0.55f));
            vg.rectTransform.anchorMin = new Vector2(0, 0); vg.rectTransform.anchorMax = new Vector2(1, 0.5f); vg.rectTransform.sizeDelta = Vector2.zero;
            vg.rectTransform.localRotation = Quaternion.Euler(0, 0, 180);
            var ls = Art.Sprite("title_logo");
            if (ls)
            {
                logo = UIKit.Image(root, "Logo", ls, Color.white);
                logo.preserveAspect = true;
                logo.rectTransform.anchorMin = logo.rectTransform.anchorMax = new Vector2(0.5f, 0.68f);
                logo.rectTransform.sizeDelta = new Vector2(1250, 420);
            }
            else
            {
                titleText = UIKit.Text(root, "Title", "ELDERGLEN", 150, UIKit.Gold, true, TextAlignmentOptions.Center);
                titleText.rectTransform.anchorMin = titleText.rectTransform.anchorMax = new Vector2(0.5f, 0.7f);
                titleText.rectTransform.sizeDelta = new Vector2(1600, 200);
                titleText.characterSpacing = 18;
                UIKit.Shadow(titleText, 5, 0.75f);
                subText = UIKit.Text(root, "Sub", "THE  VERDANT  OATH", 44, UIKit.Cream, true, TextAlignmentOptions.Center);
                subText.rectTransform.anchorMin = subText.rectTransform.anchorMax = new Vector2(0.5f, 0.6f);
                subText.rectTransform.sizeDelta = new Vector2(1200, 80);
                UIKit.Shadow(subText, 3, 0.7f);
            }
            var divider = Art.Sprite("UI_Divider");
            if (divider)
            {
                var dv = UIKit.Image(root, "Divider", divider, new Color(1, 1, 1, 0.9f));
                dv.preserveAspect = true;
                dv.rectTransform.anchorMin = dv.rectTransform.anchorMax = new Vector2(0.5f, 0.5f);
                dv.rectTransform.sizeDelta = new Vector2(620, 40);
            }
            var cursorArt = Art.Sprite("UI_Cursor_Leaf");
            if (cursorArt)
            {
                cursor = UIKit.Image(root, "Cursor", cursorArt, Color.white);
                cursor.preserveAspect = true;
                cursor.rectTransform.anchorMin = cursor.rectTransform.anchorMax = new Vector2(0.5f, 0.34f); cursor.rectTransform.pivot = new Vector2(1, 0.5f);
                cursor.rectTransform.sizeDelta = new Vector2(44, 44);
                cursor.enabled = false;
            }
            press = UIKit.Text(root, "Press", "", 40, UIKit.Cream, true, TextAlignmentOptions.Center);
            press.rectTransform.anchorMin = press.rectTransform.anchorMax = new Vector2(0.5f, 0.22f);
            press.rectTransform.sizeDelta = new Vector2(1000, 70);
            UIKit.Shadow(press, 3, 0.7f);
            for (int i = 0; i < 6; i++)
            {
                var t = UIKit.Text(root, "Item" + i, "", 42, UIKit.Cream, true, TextAlignmentOptions.Center);
                t.rectTransform.anchorMin = t.rectTransform.anchorMax = new Vector2(0.5f, 0.34f);
                t.rectTransform.anchoredPosition = new Vector2(0, -i * 60);
                t.rectTransform.sizeDelta = new Vector2(800, 64);
                UIKit.Shadow(t, 3, 0.7f);
                items.Add(t);
            }
            buildText = UIKit.Text(root, "Build", "v0.1  ·  an original adventure", 22, new Color(1, 1, 1, 0.5f), false, TextAlignmentOptions.BottomRight);
            buildText.rectTransform.anchorMin = buildText.rectTransform.anchorMax = new Vector2(1, 0);
            buildText.rectTransform.pivot = new Vector2(1, 0);
            buildText.rectTransform.anchoredPosition = new Vector2(-30, 24);
            buildText.rectTransform.sizeDelta = new Vector2(800, 40);
            var bi = Resources.Load<TextAsset>("BuildInfo");
            if (bi) buildText.text = "v0.1 · " + bi.text.Trim();
            Show(false);
        }

        const string Credits =
            "<color=#F2C46B>ELDERGLEN — The Verdant Oath</color>|An original adventure. Every model, texture, animation, melody and sound was made for this game by script (Blender, Python, Unity).|" +
            "<color=#F2C46B>Fonts</color>: Cinzel, Cinzel Decorative and Alegreya, SIL Open Font License.|" +
            "<color=#F2C46B>Music</color> rendered with the MuseScore_General soundfont (MIT): FluidR3 by Frank Wen, FluidR3Mono by Michael Cowgill, adapted by S. Christian Collins.|" +
            "Made with Unity and Blender. Thank you for playing.";

        public void Show(bool on)
        {
            shown = on;
            root.gameObject.SetActive(on);
            menu = false;
            sel = 0;
            if (on) AudioManager.Instance?.PlayMusic("title", 2f);
            Refresh();
        }

        void Refresh()
        {
            actions.Clear();
            var labels = new List<string>();
            if (menu)
            {
                if (SaveData.Exists()) { labels.Add("Continue"); actions.Add(() => Game.Instance.Continue()); }
                labels.Add("New Journey"); actions.Add(() =>
                {
                    if (SaveData.Exists())
                        UIRoot.Instance.Dialogue.Ask("", "Begin a new journey? Your saved journey will be overwritten when you next save.", new[] { "Begin anew", "Go back" },
                            i => { if (i == 0) Game.Instance.NewGame(); else Show(true); });
                    else Game.Instance.NewGame();
                });
                labels.Add("Options"); actions.Add(() => UIRoot.Instance.PauseMenu.OpenOptionsFromTitle());
                labels.Add("Credits"); actions.Add(() => UIRoot.Instance.Dialogue.Say("", Credits, null));
                if (!Application.isMobilePlatform && Application.platform != RuntimePlatform.WebGLPlayer) { labels.Add("Quit"); actions.Add(Application.Quit); }
            }
            for (int i = 0; i < items.Count; i++)
            {
                items[i].gameObject.SetActive(i < labels.Count);
                if (i < labels.Count) items[i].text = labels[i];
            }
            press.gameObject.SetActive(!menu);
            if (cursor) cursor.enabled = menu;
        }

        void Update()
        {
            if (!shown || Game.Instance.Mode != GameMode.Title || UIRoot.Instance.Dialogue.Open || UIRoot.Instance.PauseMenu.IsOpen) return;
            float t = Time.unscaledTime;
            if (logo) logo.rectTransform.anchoredPosition = new Vector2(0, Mathf.Sin(t * 0.6f) * 6f);
            if (!menu)
            {
                press.text = GameInput.LastDevice == Device.Touch ? "Tap to begin" : GameInput.LastDevice == Device.Keyboard ? "Press Enter" : "Press Start";
                press.alpha = 0.55f + 0.45f * Mathf.Sin(t * 2.5f);
                bool any = GameInput.SubmitDown() || GameInput.Pause.WasPressedThisFrame() ||
                           (UnityEngine.InputSystem.Touchscreen.current != null && UnityEngine.InputSystem.Touchscreen.current.primaryTouch.press.wasPressedThisFrame) ||
                           (UnityEngine.InputSystem.Mouse.current != null && UnityEngine.InputSystem.Mouse.current.leftButton.wasPressedThisFrame);
                if (any) { menu = true; AudioManager.Sfx("ui_select"); Refresh(); }
                return;
            }
            int n = actions.Count;
            Vector2 nav = GameInput.Navigate.ReadValue<Vector2>();
            repeat -= Time.unscaledDeltaTime;
            if (Mathf.Abs(nav.y) > 0.5f && repeat <= 0) { sel = (sel + (nav.y < 0 ? 1 : -1) + n) % n; repeat = 0.22f; AudioManager.Sfx("ui_move", 0.6f); }
            if (Mathf.Abs(nav.y) < 0.3f) repeat = 0;
            // touch / mouse: tap an item
            if (UIInput.TapIndex(items, n, out int tapped)) { sel = tapped; actions[sel](); AudioManager.Sfx("ui_select"); return; }
            for (int i = 0; i < n; i++)
            {
                items[i].color = i == sel ? UIKit.Gold : UIKit.Cream;
                items[i].rectTransform.localScale = Vector3.one * (i == sel ? 1.08f + Mathf.Sin(t * 4) * 0.02f : 1f);
            }
            if (cursor)
            {
                float w = items[sel].GetPreferredValues(items[sel].text).x * 1.08f;
                cursor.rectTransform.anchoredPosition = new Vector2(-w * 0.5f - 18f + Mathf.Sin(t * 5f) * 3f, -sel * 60);
            }
            if (GameInput.SubmitDown()) { AudioManager.Sfx("ui_select"); actions[sel](); }
            if (GameInput.Cancel.WasPressedThisFrame()) { menu = false; Refresh(); AudioManager.Sfx("ui_back"); }
        }
    }

    /// <summary>Pointer helpers for menus (tap / click on a text item).</summary>
    public static class UIInput
    {
        public static bool TapIndex(List<TextMeshProUGUI> items, int count, out int index)
        {
            index = -1;
            Vector2? p = null;
            var ts = UnityEngine.InputSystem.Touchscreen.current;
            if (ts != null && ts.primaryTouch.press.wasPressedThisFrame) p = ts.primaryTouch.position.ReadValue();
            var m = UnityEngine.InputSystem.Mouse.current;
            if (p == null && m != null && m.leftButton.wasPressedThisFrame && Cursor.lockState != CursorLockMode.Locked) p = m.position.ReadValue();
            if (p == null) return false;
            for (int i = 0; i < count; i++)
                if (RectTransformUtility.RectangleContainsScreenPoint(items[i].rectTransform, p.Value, null)) { index = i; return true; }
            return false;
        }
    }

    // ====================================================================== Pipe staff
    public class PipeUI : MonoBehaviour
    {
        RectTransform root;
        CanvasGroup group;
        readonly List<Image> noteImgs = new();
        readonly List<int> shown = new();
        TextMeshProUGUI caption;
        bool open;
        static readonly string[] Glyphs = { "A", "▼", "►", "◄", "▲" };
        static readonly Color[] Colors = { new(0.45f, 0.85f, 0.4f), new(0.95f, 0.8f, 0.3f), new(0.95f, 0.8f, 0.3f), new(0.95f, 0.8f, 0.3f), new(0.95f, 0.8f, 0.3f) };

        public void Build(Transform canvas)
        {
            root = UIKit.Rect(canvas, "Pipe", new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 60), new Vector2(1100, 220));
            group = root.gameObject.AddComponent<CanvasGroup>();
            group.alpha = 0;
            var bg = UIKit.Image(root, "Bg", UIKit.Rounded(30), new Color(0.06f, 0.05f, 0.05f, 0.82f));
            bg.rectTransform.anchorMin = Vector2.zero; bg.rectTransform.anchorMax = Vector2.one; bg.rectTransform.sizeDelta = Vector2.zero;
            for (int i = 0; i < 5; i++)
            {
                var line = UIKit.Image(root, "Line" + i, null, new Color(0.95f, 0.8f, 0.45f, 0.45f));
                line.rectTransform.anchorMin = new Vector2(0.04f, 0); line.rectTransform.anchorMax = new Vector2(0.96f, 0);
                line.rectTransform.sizeDelta = new Vector2(0, 3); line.rectTransform.anchoredPosition = new Vector2(0, 50 + i * 30);
            }
            caption = UIKit.Text(root, "Caption", "", 28, UIKit.Cream, true, TextAlignmentOptions.Center);
            caption.rectTransform.anchorMin = new Vector2(0, 1); caption.rectTransform.anchorMax = new Vector2(1, 1);
            caption.rectTransform.anchoredPosition = new Vector2(0, 26); caption.rectTransform.sizeDelta = new Vector2(0, 40);
            UIKit.Shadow(caption);
        }

        public void Open()
        {
            open = true;
            shown.Clear();
            foreach (var i in noteImgs) Destroy(i.gameObject);
            noteImgs.Clear();
            caption.text = $"{GameInput.Glyph("A")} and the d-pad (or right stick) play notes  ·  {GameInput.Glyph("B")} to stop";
        }

        public void Close() => open = false;

        public void Note(int n)
        {
            if (noteImgs.Count >= 8)
            {
                Destroy(noteImgs[0].gameObject); noteImgs.RemoveAt(0);
            }
            var img = UIKit.Image(root, "Note", UIKit.Circle(64), Colors[n]);
            img.rectTransform.anchorMin = img.rectTransform.anchorMax = new Vector2(0, 0);
            img.rectTransform.sizeDelta = new Vector2(54, 54);
            var t = UIKit.Text(img.transform, "G", Glyphs[n], 26, Color.black, true, TextAlignmentOptions.Center);
            t.rectTransform.anchorMin = Vector2.zero; t.rectTransform.anchorMax = Vector2.one; t.rectTransform.sizeDelta = Vector2.zero;
            t.characterSpacing = 0;
            noteImgs.Add(img);
            float[] heights = { 50, 80, 110, 140, 170 };
            img.rectTransform.anchoredPosition = new Vector2(0, heights[n]);
            img.rectTransform.localScale = Vector3.one * 1.4f;
        }

        public void Success(string song, bool known)
        {
            caption.text = known ? Songbook.Title(song) : "♪ ? ♪";
            foreach (var i in noteImgs) i.color = known ? UIKit.Sky : UIKit.Gold;
            AudioManager.Sfx("jingle_puzzle_solved", 0.5f);
        }

        void Update()
        {
            group.alpha = Mathf.MoveTowards(group.alpha, open ? 1 : 0, Time.unscaledDeltaTime * 5f);
            for (int i = 0; i < noteImgs.Count; i++)
            {
                var r = noteImgs[i].rectTransform;
                r.anchoredPosition = new Vector2(Mathf.Lerp(r.anchoredPosition.x, 120 + i * 120, Time.unscaledDeltaTime * 12f), r.anchoredPosition.y);
                r.localScale = Vector3.Lerp(r.localScale, Vector3.one, Time.unscaledDeltaTime * 8f);
            }
        }
    }
}
