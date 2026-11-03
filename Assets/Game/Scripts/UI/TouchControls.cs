using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.OnScreen;
using UnityEngine.InputSystem.UI;
using UnityEngine.UI;

namespace Elderglen
{
    /// <summary>On-screen controls for phones and tablets. They feed a virtual gamepad, so the game sees the same actions.
    /// Shown on touch devices; hidden as soon as a real pad or keyboard is used.</summary>
    public class TouchControls : MonoBehaviour
    {
        public static bool Active { get; private set; }
        public static Vector2 LookDelta { get; private set; }
        public static float LastTouchTime = -99f;
        public static bool ForceShow;   // capture tour / testing
        RectTransform root;
        CanvasGroup group;
        int lookFinger = -1;
        Vector2 lookLast;
        float lastTouch = -99;
        readonly List<RectTransform> buttonRects = new();

        public void Build(Transform canvas)
        {
            if (!FindAnyObjectByType<EventSystem>())
            {
                var es = new GameObject("EventSystem");
                es.transform.SetParent(transform, false);
                es.AddComponent<EventSystem>();
                var mod = es.AddComponent<InputSystemUIInputModule>();
                mod.deselectOnBackgroundClick = false;
            }
            root = UIKit.Fill(canvas, "Touch");
            group = root.gameObject.AddComponent<CanvasGroup>();
            group.alpha = 0;
            group.blocksRaycasts = false;

            // left stick
            var stickArea = UIKit.Rect(root, "StickArea", new Vector2(0, 0), new Vector2(0, 0), new Vector2(0.5f, 0.5f), new Vector2(250, 250), new Vector2(300, 300));
            var baseArt = Art.Sprite("UI_Touch_StickBase");
            var ring = UIKit.Image(stickArea, "Ring", baseArt ?? UIKit.Circle(256, 8), baseArt ? Color.white : new Color(1, 1, 1, 0.35f));
            ring.rectTransform.anchorMin = Vector2.zero; ring.rectTransform.anchorMax = Vector2.one; ring.rectTransform.sizeDelta = Vector2.zero;
            var knobArt = Art.Sprite("UI_Touch_StickKnob");
            var knob = UIKit.Image(stickArea, "Knob", knobArt ?? UIKit.Circle(128), knobArt ? Color.white : new Color(1, 1, 1, 0.55f));
            knob.rectTransform.sizeDelta = new Vector2(120, 120);
            knob.raycastTarget = true;
            var st = knob.gameObject.AddComponent<OnScreenStick>();
            st.controlPath = "<Gamepad>/leftStick";
            st.movementRange = 110;
            st.behaviour = OnScreenStick.Behaviour.RelativePositionWithStaticOrigin;
            buttonRects.Add(stickArea);

            // right cluster
            bA = Btn("A", "<Gamepad>/buttonSouth", new Vector2(-230, 120), 140, new Color(0.45f, 0.85f, 0.4f));
            bB = Btn("B", "<Gamepad>/buttonEast", new Vector2(-90, 250), 140, new Color(0.95f, 0.35f, 0.3f));
            bX = Btn("X", "<Gamepad>/buttonWest", new Vector2(-370, 250), 110, new Color(0.35f, 0.6f, 1f));
            bY = Btn("Y", "<Gamepad>/buttonNorth", new Vector2(-230, 380), 110, new Color(0.95f, 0.8f, 0.3f));
            bR = Btn("RB", "<Gamepad>/rightShoulder", new Vector2(-90, 420), 96, new Color(0.85f, 0.85f, 0.85f));
            Btn("LOCK", "<Gamepad>/leftTrigger", new Vector2(-470, 110), 110, new Color(1f, 0.75f, 0.35f));
            Btn("GUARD", "<Gamepad>/rightTrigger", new Vector2(-470, 380), 100, new Color(0.7f, 0.6f, 0.45f));
            BtnTop("II", "<Gamepad>/start", new Vector2(-70, -70));
            BtnTop("Fen", "<Gamepad>/leftShoulder", new Vector2(-190, -70));
        }

        class TB { public Image icon; public TextMeshProUGUI label; }
        TB bA, bB, bX, bY, bR;

        TB Btn(string label, string path, Vector2 pos, float size, Color c)
        {
            var r = UIKit.Rect(root, "Btn" + label, new Vector2(1, 0), new Vector2(1, 0), new Vector2(0.5f, 0.5f), pos, new Vector2(size, size));
            var face = Art.Sprite("UI_Touch_Button");
            var img = UIKit.Image(r, "Bg", face ?? UIKit.Circle(128), face ? Color.Lerp(c, Color.white, 0.35f) : new Color(c.r, c.g, c.b, 0.45f));
            img.rectTransform.anchorMin = Vector2.zero; img.rectTransform.anchorMax = Vector2.one; img.rectTransform.sizeDelta = Vector2.zero;
            img.raycastTarget = true;
            var icon = UIKit.Image(r, "Icon", null, Color.white);
            icon.rectTransform.anchorMin = new Vector2(0.18f, 0.18f); icon.rectTransform.anchorMax = new Vector2(0.82f, 0.82f); icon.rectTransform.sizeDelta = Vector2.zero;
            icon.preserveAspect = true; icon.enabled = false;
            var t = UIKit.Text(r, "L", label, size * (label.Length > 2 ? 0.2f : 0.32f), Color.white, true, TextAlignmentOptions.Center);
            t.rectTransform.anchorMin = Vector2.zero; t.rectTransform.anchorMax = Vector2.one; t.rectTransform.sizeDelta = Vector2.zero;
            t.characterSpacing = 0;
            t.enableAutoSizing = true; t.fontSizeMin = 12; t.fontSizeMax = size * (label.Length > 2 ? 0.2f : 0.32f);
            UIKit.Shadow(t);
            var glyphArt = label switch { "LOCK" => Art.Sprite("UI_Touch_Lock"), "GUARD" => Art.Sprite("UI_Touch_Shield"), _ => null };
            if (glyphArt) { icon.sprite = glyphArt; icon.enabled = true; t.text = ""; }
            var b = img.gameObject.AddComponent<OnScreenButton>();
            b.controlPath = path;
            buttonRects.Add(r);
            return new TB { icon = icon, label = t };
        }

        void Refresh(TB b, ItemId item, string fallback)
        {
            var sp = item != ItemId.None ? UIKit.ItemIcon(item) : null;
            b.icon.sprite = sp; b.icon.enabled = sp;
            b.label.text = sp ? "" : fallback;
        }

        void BtnTop(string label, string path, Vector2 pos)
        {
            var r = UIKit.Rect(root, "Btn" + label, new Vector2(1, 1), new Vector2(1, 1), new Vector2(0.5f, 0.5f), pos, new Vector2(96, 70));
            var img = UIKit.Image(r, "Bg", UIKit.Rounded(24), new Color(0, 0, 0, 0.4f));
            img.type = Image.Type.Sliced;
            img.rectTransform.anchorMin = Vector2.zero; img.rectTransform.anchorMax = Vector2.one; img.rectTransform.sizeDelta = Vector2.zero;
            img.raycastTarget = true;
            var t = UIKit.Text(r, "L", label, 28, Color.white, true, TextAlignmentOptions.Center);
            t.rectTransform.anchorMin = Vector2.zero; t.rectTransform.anchorMax = Vector2.one; t.rectTransform.sizeDelta = Vector2.zero;
            var topArt = label == "II" ? Art.Sprite("UI_Touch_Pause") : label == "Fen" ? Art.Sprite("UI_Icon_Fen") : null;
            if (topArt)
            {
                var ic = UIKit.Image(r, "Icon", topArt, Color.white);
                ic.preserveAspect = true;
                ic.rectTransform.anchorMin = new Vector2(0.2f, 0.12f); ic.rectTransform.anchorMax = new Vector2(0.8f, 0.88f); ic.rectTransform.sizeDelta = Vector2.zero;
                t.text = "";
            }
            img.gameObject.AddComponent<OnScreenButton>().controlPath = path;
            buttonRects.Add(r);
        }

        void Update()
        {
            var ts = Touchscreen.current;
            bool touching = false;
            Vector2 look = Vector2.zero;
            if (ts != null)
            {
                foreach (var t in ts.touches)
                {
                    if (!t.press.isPressed) { if (t.touchId.ReadValue() == lookFinger) lookFinger = -1; continue; }
                    touching = true;
                    Vector2 p = t.position.ReadValue();
                    int id = t.touchId.ReadValue();
                    if (t.press.wasPressedThisFrame && lookFinger < 0 && p.x > Screen.width * 0.42f && !OverButton(p) && Game.Instance && Game.Instance.Mode == GameMode.Playing)
                    {
                        lookFinger = id; lookLast = p;
                    }
                    if (id == lookFinger)
                    {
                        Vector2 d = p - lookLast;
                        look = d / Mathf.Max(Screen.dpi > 0 ? Screen.dpi : 200f, 100f) * 6f;
                        lookLast = p;
                    }
                }
            }
            if (touching) { lastTouch = Time.unscaledTime; LastTouchTime = lastTouch; GameInput.LastDevice = Device.Touch; }
            LookDelta = look * Settings.CameraSpeed;

            bool want = ForceShow || (Application.isMobilePlatform || Time.unscaledTime - lastTouch < 10f) && GameInput.LastDevice == Device.Touch;
            if (Application.isMobilePlatform && Gamepad.all.Count <= 1 && GameInput.LastDevice != Device.Keyboard) want = true;
            var g = Game.Instance;
            bool inGame = g && g.Mode == GameMode.Playing && !UIRoot.Instance.Dialogue.Open;
            Active = want;
            if (want && inGame && Game.Save != null)
            {
                var s = Game.Save;
                Refresh(bX, s.Slot(0), "X"); Refresh(bY, s.Slot(1), "Y"); Refresh(bR, s.Slot(2), "RB");
                Refresh(bB, s.Has(ItemId.Wayblade) ? ItemId.Wayblade : ItemId.None, "B");
                var verb = g.Player ? g.Player.ActionLabel : null;
                bA.label.text = string.IsNullOrEmpty(verb) ? "A" : verb;
                bA.label.fontSizeMax = string.IsNullOrEmpty(verb) ? 45 : 30;
            }
            group.alpha = Mathf.MoveTowards(group.alpha, want && inGame ? 1f : 0f, Time.unscaledDeltaTime * 4f);
            group.blocksRaycasts = want && inGame;
            group.interactable = want && inGame;
        }

        bool OverButton(Vector2 screen)
        {
            foreach (var r in buttonRects)
                if (RectTransformUtility.RectangleContainsScreenPoint(r, screen, null)) return true;
            return false;
        }
    }
}
