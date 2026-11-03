using UnityEngine;
using UnityEngine.InputSystem;

namespace Elderglen
{
    public enum Device { Gamepad, Keyboard, Touch }

    /// <summary>All input, built in code. Controller first; keyboard/mouse and the on-screen touch controls
    /// (which drive a virtual gamepad) map onto the same actions.</summary>
    public static class GameInput
    {
        public static InputActionAsset Asset { get; private set; }
        public static InputAction Move, Look, Target, Shield, Action, Attack, ItemX, ItemY, ItemR, Pause, Map, Fen,
            Dpad, Submit, Cancel, Navigate, TabLeft, TabRight;

        public static Device LastDevice = Device.Gamepad;
        public static bool PlayerLocked;   // dialogue, menus, cutscenes
        public static float LookSensitivity = 1f;
        public static bool InvertY;

        public static void Init()
        {
            if (Asset != null) return;
            Asset = ScriptableObject.CreateInstance<InputActionAsset>();
            var m = Asset.AddActionMap("Game");

            Move = m.AddAction("Move", InputActionType.Value, expectedControlLayout: "Vector2");
            Move.AddBinding("<Gamepad>/leftStick");
            Move.AddCompositeBinding("2DVector").With("Up", "<Keyboard>/w").With("Down", "<Keyboard>/s")
                .With("Left", "<Keyboard>/a").With("Right", "<Keyboard>/d");

            Look = m.AddAction("Look", InputActionType.Value, expectedControlLayout: "Vector2");
            Look.AddBinding("<Gamepad>/rightStick");
            Look.AddBinding("<Pointer>/delta").WithProcessor("scaleVector2(x=0.06,y=0.06)").WithGroup("Mouse");

            Target = Button(m, "Target", "<Gamepad>/leftTrigger", "<Keyboard>/q", "<Mouse>/middleButton");
            Shield = Button(m, "Shield", "<Gamepad>/rightTrigger", "<Mouse>/rightButton", "<Keyboard>/leftShift");
            Action = Button(m, "Action", "<Gamepad>/buttonSouth", "<Keyboard>/space", "<Keyboard>/e");
            Attack = Button(m, "Attack", "<Gamepad>/buttonEast", "<Mouse>/leftButton", "<Keyboard>/j");
            ItemX = Button(m, "ItemX", "<Gamepad>/buttonWest", "<Keyboard>/1");
            ItemY = Button(m, "ItemY", "<Gamepad>/buttonNorth", "<Keyboard>/2");
            ItemR = Button(m, "ItemR", "<Gamepad>/rightShoulder", "<Keyboard>/3");
            Pause = Button(m, "Pause", "<Gamepad>/start", "<Keyboard>/escape");
            Map = Button(m, "Map", "<Gamepad>/select", "<Keyboard>/m");
            Fen = Button(m, "Fen", "<Gamepad>/leftShoulder", "<Keyboard>/tab", "<Keyboard>/f");
            TabLeft = Button(m, "TabLeft", "<Gamepad>/leftShoulder", "<Keyboard>/z");
            TabRight = Button(m, "TabRight", "<Gamepad>/rightShoulder", "<Keyboard>/c");

            Dpad = m.AddAction("Dpad", InputActionType.Value, expectedControlLayout: "Vector2");
            Dpad.AddBinding("<Gamepad>/dpad");
            Dpad.AddCompositeBinding("2DVector").With("Up", "<Keyboard>/upArrow").With("Down", "<Keyboard>/downArrow")
                .With("Left", "<Keyboard>/leftArrow").With("Right", "<Keyboard>/rightArrow");

            Navigate = m.AddAction("Navigate", InputActionType.Value, expectedControlLayout: "Vector2");
            Navigate.AddBinding("<Gamepad>/leftStick");
            Navigate.AddBinding("<Gamepad>/dpad");
            Navigate.AddCompositeBinding("2DVector").With("Up", "<Keyboard>/w").With("Down", "<Keyboard>/s")
                .With("Left", "<Keyboard>/a").With("Right", "<Keyboard>/d");
            Navigate.AddCompositeBinding("2DVector").With("Up", "<Keyboard>/upArrow").With("Down", "<Keyboard>/downArrow")
                .With("Left", "<Keyboard>/leftArrow").With("Right", "<Keyboard>/rightArrow");

            Submit = Button(m, "Submit", "<Gamepad>/buttonSouth", "<Keyboard>/enter", "<Keyboard>/space", "<Keyboard>/e");
            Cancel = Button(m, "Cancel", "<Gamepad>/buttonEast", "<Keyboard>/backspace", "<Keyboard>/escape");

            Asset.Enable();
            InputSystem.onActionChange += OnActionChange;
        }

        static InputAction Button(InputActionMap m, string name, params string[] paths)
        {
            var a = m.AddAction(name, InputActionType.Button);
            foreach (var p in paths) a.AddBinding(p);
            return a;
        }

        static void OnActionChange(object obj, InputActionChange change)
        {
            if (change != InputActionChange.ActionPerformed || obj is not InputAction a || a.activeControl == null) return;
            var dev = a.activeControl.device;
            if (dev is Gamepad) LastDevice = Time.unscaledTime - TouchControls.LastTouchTime < 0.5f ? Device.Touch : Device.Gamepad;
            else if (dev is Keyboard || dev is Mouse) LastDevice = Device.Keyboard;
            else if (dev is Touchscreen) LastDevice = Device.Touch;
        }

        // ---- convenience reads that respect PlayerLocked
        public static Vector2 MoveVec => PlayerLocked ? Vector2.zero : Vector2.ClampMagnitude(Move.ReadValue<Vector2>() + Capture.FakeMove, 1f);

        /// <summary>Submit pressed this frame (also the capture tour's simulated presses).</summary>
        public static bool SubmitDown() => Submit.WasPressedThisFrame() || Capture.ConsumeSubmit();

        /// <summary>True when the current look input is a mouse (a per-frame delta, not a rate).</summary>
        public static bool LookIsMouse => Look != null && Look.activeControl != null && Look.activeControl.device is Mouse;

        public static Vector2 LookVec
        {
            get
            {
                if (PlayerLocked) return Vector2.zero;
                var v = Look.ReadValue<Vector2>();
                bool mouse = Look.activeControl != null && Look.activeControl.device is Pointer;
                if (mouse && Cursor.lockState != CursorLockMode.Locked) return Vector2.zero;
                if (mouse && Look.activeControl.device is Touchscreen) return Vector2.zero; // touch look is handled by TouchControls
                v *= LookSensitivity;
                if (InvertY) v.y = -v.y;
                return v;
            }
        }

        public static bool Pressed(InputAction a) => !PlayerLocked && a.WasPressedThisFrame();
        public static bool Held(InputAction a) => !PlayerLocked && a.IsPressed();
        public static bool Released(InputAction a) => !PlayerLocked && a.WasReleasedThisFrame();

        /// <summary>Rumble the active gamepad briefly (no-op without one).</summary>
        public static void Rumble(float low, float high, float seconds)
        {
            var pad = Gamepad.current;
            if (pad == null || LastDevice != Device.Gamepad || !Settings.Rumble) return;
            pad.SetMotorSpeeds(low, high);
            Game.Instance?.Delay(seconds, () => { if (Gamepad.current == pad) pad.SetMotorSpeeds(0, 0); });
        }

        /// <summary>The label for a button in the current device's terms.</summary>
        public static string Glyph(string action)
        {
            switch (LastDevice)
            {
                case Device.Keyboard:
                    return action switch
                    {
                        "A" => "Space", "B" => "LMB", "X" => "1", "Y" => "2", "RB" => "3", "LT" => "Q", "RT" => "RMB",
                        "Start" => "Esc", "LB" => "Tab", "Dpad" => "Arrows", _ => action
                    };
                case Device.Touch:
                    return action switch { "LT" => "◎", "RT" => "⛨", _ => action };
                default:
                    return action;
            }
        }
    }
}
