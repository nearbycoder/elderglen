using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace Elderglen
{
    /// <summary>Automated screenshot tours for checking the game without a person at the controls.
    /// Player args: -egShots &lt;dir&gt; [-egTour name[,name]] [-egQuality 0..3] [-egNight]</summary>
    public partial class Capture : MonoBehaviour
    {
        public static bool Active { get; private set; }
        public static bool SkipTitle { get; private set; }
        public static Vector2 FakeMove;          // simulated stick for the tour
        static string dir;
        static List<string> tours = new();
        int shot;

        void Awake()
        {
            var args = Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length; i++)
            {
                if (args[i] == "-egShots" && i + 1 < args.Length) { dir = args[i + 1]; Active = true; }
                if (args[i] == "-egTour" && i + 1 < args.Length) tours = new List<string>(args[i + 1].Split(','));
                if (args[i] == "-egQuality" && i + 1 < args.Length && int.TryParse(args[i + 1], out int q)) { PlayerPrefs.SetInt("eg.quality", q); Settings.Apply(); }
                if (args[i] == "-egTouch") { TouchControls.ForceShow = true; GameInput.LastDevice = Device.Touch; }
            }
            if (!Active) { enabled = false; return; }
            if (tours.Count == 0) tours.Add("all");
            SkipTitle = !tours.Contains("title") && !tours.Contains("all") && !tours.Contains("trailer") && !tours.Contains("ui");
            Directory.CreateDirectory(dir);
        }

        void Start() { if (Active) StartCoroutine(Run()); }

        static RenderTexture offscreenRT;
        public static bool Offscreen => Application.isBatchMode;

        IEnumerator Snap(string name)
        {
            yield return new WaitForEndOfFrame();
            Texture2D tex;
            if (Offscreen)
            {
                // no display: render the game camera (and the UI, switched to that camera) into a texture
                var cam = Game.Instance.Cam.Cam;
                if (!offscreenRT) offscreenRT = new RenderTexture(1920, 1080, 24, RenderTextureFormat.ARGB32) { antiAliasing = 1 };
                var prev = cam.targetTexture;
                var canvases = FindObjectsByType<Canvas>(FindObjectsSortMode.None);
                foreach (var c in canvases) { c.renderMode = RenderMode.ScreenSpaceCamera; c.worldCamera = cam; c.planeDistance = 0.5f; }
                cam.targetTexture = offscreenRT;
                cam.Render();
                cam.targetTexture = prev;
                foreach (var c in canvases) c.renderMode = RenderMode.ScreenSpaceOverlay;
                var active = RenderTexture.active;
                RenderTexture.active = offscreenRT;
                tex = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
                tex.ReadPixels(new Rect(0, 0, 1920, 1080), 0, 0);
                tex.Apply();
                RenderTexture.active = active;
            }
            else tex = ScreenCapture.CaptureScreenshotAsTexture();
            var bytes = tex.EncodeToJPG(88);
            Destroy(tex);
            shot++;
            string path = Path.Combine(dir, $"{shot:00}_{name}.jpg");
            File.WriteAllBytes(path, bytes);
            Debug.Log("[EG] shot " + path);
        }

        IEnumerator Wait(float s) { float t = 0; while (t < s) { t += Time.unscaledDeltaTime; yield return null; } }

        bool Want(string t) => tours.Contains("all") || tours.Contains(t);

        IEnumerator Run()
        {
            var g = Game.Instance;
            float fps = 0; int frames = 0;
            if (tours.Contains("probe"))
            {
                yield return ProbeTour();
                Debug.Log("[EG] capture tour done");
                yield return Wait(0.5f);
                Application.Quit();
                yield break;
            }
            if (tours.Contains("extras"))
            {
                yield return Extras();
                Debug.Log("[EG] capture tour done");
                yield return Wait(0.5f);
                Application.Quit();
                yield break;
            }
            if (tours.Contains("ui"))
            {
                yield return UiTour();
                Debug.Log("[EG] capture tour done");
                yield return Wait(0.5f);
                Application.Quit();
                yield break;
            }
            if (tours.Contains("trailer"))
            {
                trailerDry = tours.Contains("trailercheck");
                yield return Trailer();
                Debug.Log("[EG] capture tour done");
                yield return Wait(0.5f);
                Application.Quit();
                yield break;
            }
            if (Want("title"))
            {
                yield return Wait(4f);
                yield return Snap("title");
                g.NewGame();
            }
            // wait until the game is playing
            while (g.Mode == GameMode.Title || g.Mode == GameMode.Boot || g.Loading || !g.Player) yield return null;
            yield return Wait(1.5f);
            // skip the opening chatter
            for (int i = 0; i < 40 && g.Mode != GameMode.Playing; i++) { PressSubmit(); yield return Wait(0.25f); }

            if (tours.Contains("portraits"))
            {
                yield return Portraits();
                Debug.Log("[EG] capture tour done");
                yield return Wait(0.5f);
                Application.Quit();
                yield break;
            }
            if (tours.Contains("combattest"))
            {
                yield return CombatTest();
                Debug.Log("[EG] capture tour done");
                yield return Wait(0.5f);
                Application.Quit();
                yield break;
            }
            if (tours.Contains("progress"))
            {
                yield return Progress();
                Debug.Log("[EG] capture tour done");
                yield return Wait(0.5f);
                Application.Quit();
                yield break;
            }
            var p = g.Player;
            var s = Game.Save;
            s.Give(ItemId.Wayblade); s.Give(ItemId.BarkShield); s.Give(ItemId.SeedSling); s.Give(ItemId.ReedPipe);
            s.seeds = 30; s.SetSlot(0, ItemId.SeedSling); s.SetSlot(1, ItemId.ReedPipe);
            s.maxHealth = 20; s.health = 17; s.glimmers = 87;
            p.Vis.RefreshProps();

            if (Want("village"))
            {
                yield return Travel("mossbrook", "wren_house", 0.36f);
                yield return Snap("village_start");
                yield return Walk(new Vector2(0.3f, 1f), 2.0f);
                yield return Snap("village_run");
                yield return Fixed(new Vector3(-6, 10, -30), new Vector3(4, 2, 4), "village_wide");
                yield return Fixed(new Vector3(18, 4, 4), new Vector3(30, 3, 24), "village_ysolde");
                yield return Fixed(new Vector3(26, 6, 30), new Vector3(40, 0, 54), "village_grove");
                yield return Fixed(new Vector3(6, 3, -40), new Vector3(15, 3, -60), "village_gate");
                yield return Fixed(new Vector3(-12, 3, -2), new Vector3(1, 1.5f, -10), "village_wheel");
                // dialogue
                var ys = FindNpc("Ysolde");
                if (ys)
                {
                    p.Teleport(ys.transform.position + ys.transform.forward * 1.8f, Quaternion.LookRotation(-ys.transform.forward));
                    yield return Wait(0.4f);
                    ys.Interact(p);
                    yield return Wait(2.2f);
                    yield return Snap("dialogue");
                    for (int i = 0; i < 40 && UIRoot.Instance.Dialogue.Open; i++) { PressSubmit(); yield return Wait(0.15f); }
                }
            }
            if (Want("field"))
            {
                yield return Travel("greenreach", "from_mossbrook", 0.4f);
                yield return Snap("field_start");
                yield return Walk(new Vector2(0f, 1f), 2.5f);
                yield return Snap("field_run");
                yield return Fixed(new Vector3(-40, 25, 60), new Vector3(40, 0, 0), "field_wide");
                s.timeOfDay = 0.74f;
                yield return Wait(1f);
                yield return Snap("field_sunset");
                s.timeOfDay = 0.95f;
                yield return Wait(1.5f);
                yield return Snap("field_night");
                s.timeOfDay = 0.4f;
            }
            if (Want("grove"))
            {
                yield return Travel("grove", "entry", 0.3f);
                yield return Snap("grove_start");
                yield return Fixed(new Vector3(0, 6, -26), new Vector3(0, 10, 28), "grove_warden");
                yield return Fixed(new Vector3(0, 3, 4), new Vector3(0, 9, 34), "grove_warden_close");
                yield return Fixed(new Vector3(22, 14, 12), new Vector3(0, 8, 34), "grove_warden_side");
            }
            if (Want("dungeon"))
            {
                yield return Travel("rootdeep", "entry", 0.5f);
                yield return Snap("dungeon_entry");
                yield return Walk(new Vector2(0f, 1f), 2.0f);
                yield return Snap("dungeon_walk");
                if (g.CurrentRegion is RootdeepRegion rd)
                    foreach (var (name, pos, look) in rd.ShotList())
                        yield return Fixed(pos, look, "dungeon_" + name);
            }
            if (Want("combat"))
            {
                yield return Travel("greenreach", "from_mossbrook", 0.42f);
                Vector3 c = p.transform.position + p.transform.forward * 6f;
                Enemies.Spawn("Snapvine", g.RegionRoot, c + p.transform.right * 2.5f);
                Enemies.Spawn("Twigling", g.RegionRoot, c - p.transform.right * 2f);
                Enemies.Spawn("Podspitter", g.RegionRoot, c + p.transform.forward * 5f);
                yield return Wait(1.2f);
                yield return Snap("combat_enemies");
                Targeting.ForceTarget = true;
                yield return Wait(0.6f);
                yield return Snap("combat_lockon");
                Targeting.ForceTarget = false;
                Targeting.ForceTarget = true;
                ForceAttack = true;
                yield return Wait(0.18f);
                yield return Snap("combat_slash");
                ForceAttack = false;
                Targeting.ForceTarget = false;
            }
            if (Want("menu"))
            {
                UIRoot.Instance.PauseMenu.Open(0);
                yield return Wait(0.8f);
                yield return Snap("menu_items");
                UIRoot.Instance.PauseMenu.SendMessage("Close", SendMessageOptions.DontRequireReceiver);
            }
            if (Want("perf"))
            {
                yield return Travel("greenreach", "from_mossbrook", 0.4f);
                var cam = g.Cam.Cam;
                RenderTexture rt = null;
                if (Offscreen) { rt = new RenderTexture(1920, 1080, 24); cam.targetTexture = rt; }
                if (!Offscreen) QualitySettings.vSyncCount = 0;
                Application.targetFrameRate = -1;
                yield return Wait(1f);
                float t = 0; frames = 0;
                float worst = 0;
                while (t < 6f) { float dt = Time.unscaledDeltaTime; t += dt; frames++; worst = Mathf.Max(worst, dt); FakeMove = new Vector2(Mathf.Sin(t), 1); yield return null; }
                FakeMove = Vector2.zero;
                if (rt) { cam.targetTexture = null; rt.Release(); }
                Debug.Log($"[EG] perf: worst frame {worst * 1000f:0.0} ms");
                fps = frames / t;
                Debug.Log($"[EG] perf: {fps:0.0} fps average over 6 s in Greenreach at quality {Settings.Quality}");
            }
            Debug.Log("[EG] capture tour done");
            yield return Wait(0.5f);
            Application.Quit();
        }

        public static bool ForceAttack;

        NPC FindNpc(string id) { foreach (var n in FindObjectsByType<NPC>(FindObjectsSortMode.None)) if (n.id == id) return n; return null; }

        IEnumerator Travel(string region, string spawn, float time)
        {
            var g = Game.Instance;
            g.TravelTo(region, spawn);
            yield return Wait(0.2f);
            while (g.Loading) yield return null;
            Game.Save.timeOfDay = time;
            g.Cam.SnapBehind();
            yield return Wait(1.6f);
        }

        IEnumerator Walk(Vector2 dir, float seconds)
        {
            float t = 0;
            while (t < seconds) { t += Time.deltaTime; FakeMove = dir; yield return null; }
            FakeMove = Vector2.zero;
        }

        IEnumerator Fixed(Vector3 pos, Vector3 look, string name)
        {
            var cam = Game.Instance.Cam;
            cam.Shot(pos, look);
            yield return Wait(1.6f);
            yield return Snap(name);
            cam.EndShot();
            yield return Wait(0.3f);
        }

        static void PressSubmit() => pendingSubmit = true;
        public static bool pendingSubmit;
        public static bool ConsumeSubmit() { bool b = pendingSubmit; pendingSubmit = false; return b; }
    }
}
