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
            var ring = UIKit.Image(stickArea, "Ring", UIKit.Circle(256, 8), new Color(1, 1, 1, 0.35f));
            ring.rectTransform.anchorMin = Vector2.zero; ring.rectTransform.anchorMax = Vector2.one; ring.rectTransform.sizeDelta = Vector2.zero;
            var knob = UIKit.Image(stickArea, "Knob", UIKit.Circle(128), new Color(1, 1, 1, 0.55f));
            knob.rectTransform.sizeDelta = new Vector2(120, 120);
            knob.raycastTarget = true;
            var st = knob.gameObject.AddComponent<OnScreenStick>();
            st.controlPath = "<Gamepad>/leftStick";
            st.movementRange = 110;
            st.behaviour = OnScreenStick.Behaviour.RelativePositionWithStaticOrigin;
            buttonRects.Add(stickArea);

            // right cluster
            Btn("A", "<Gamepad>/buttonSouth", new Vector2(-230, 120), 140, new Color(0.45f, 0.85f, 0.4f));
            Btn("B", "<Gamepad>/buttonEast", new Vector2(-90, 250), 140, new Color(0.95f, 0.35f, 0.3f));
            Btn("X", "<Gamepad>/buttonWest", new Vector2(-370, 250), 110, new Color(0.35f, 0.6f, 1f));
            Btn("Y", "<Gamepad>/buttonNorth", new Vector2(-230, 380), 110, new Color(0.95f, 0.8f, 0.3f));
            Btn("RB", "<Gamepad>/rightShoulder", new Vector2(-90, 420), 96, new Color(0.85f, 0.85f, 0.85f));
            Btn("◎", "<Gamepad>/leftTrigger", new Vector2(-470, 110), 110, new Color(1f, 0.75f, 0.35f));   // target
            Btn("⛨", "<Gamepad>/rightTrigger", new Vector2(-470, 380), 100, new Color(0.7f, 0.6f, 0.45f)); // shield
            BtnTop("II", "<Gamepad>/start", new Vector2(-70, -70));
            BtnTop("Fen", "<Gamepad>/leftShoulder", new Vector2(-190, -70));
        }

        void Btn(string label, string path, Vector2 pos, float size, Color c)
        {
            var r = UIKit.Rect(root, "Btn" + label, new Vector2(1, 0), new Vector2(1, 0), new Vector2(0.5f, 0.5f), pos, new Vector2(size, size));
            var img = UIKit.Image(r, "Bg", UIKit.Circle(128), new Color(c.r, c.g, c.b, 0.45f));
            img.rectTransform.anchorMin = Vector2.zero; img.rectTransform.anchorMax = Vector2.one; img.rectTransform.sizeDelta = Vector2.zero;
            img.raycastTarget = true;
            var t = UIKit.Text(r, "L", label, size * 0.32f, Color.white, true, TextAlignmentOptions.Center);
            t.rectTransform.anchorMin = Vector2.zero; t.rectTransform.anchorMax = Vector2.one; t.rectTransform.sizeDelta = Vector2.zero;
            t.characterSpacing = 0;
            var b = img.gameObject.AddComponent<OnScreenButton>();
            b.controlPath = path;
            buttonRects.Add(r);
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
            bool inGame = g && (g.Mode == GameMode.Playing || g.Mode == GameMode.Dialogue);
            Active = want;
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
