using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    public enum GameMode { Boot, Title, Playing, Paused, Dialogue, Cutscene, GameOver }

    /// <summary>The game's root: owns the managers, the save, the region loader and global timing.</summary>
    public class Game : MonoBehaviour
    {
        public static Game Instance { get; private set; }
        public static SaveData Save => Instance ? Instance.save : null;

        public SaveData save = new SaveData();
        public GameMode Mode = GameMode.Boot;
        public PlayerController Player { get; private set; }
        public GameCamera Cam { get; private set; }
        public Region CurrentRegion { get; private set; }
        public Transform RegionRoot { get; private set; }
        public bool Loading { get; private set; }

        public event Action<Region> RegionLoaded;

        float hitstopUntil;
        readonly List<(float t, Action a)> timers = new();

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Boot()
        {
            if (Instance != null) return;
            var go = new GameObject("Game");
            DontDestroyOnLoad(go);
            go.AddComponent<Game>();
        }

        void Awake()
        {
            Instance = this;
            Application.runInBackground = true;
            Settings.Apply();
            GameInput.Init();
            Physics.queriesHitTriggers = false;
            Layers.Setup();

            gameObject.AddComponent<AudioManager>();
            gameObject.AddComponent<WorldLighting>();
            gameObject.AddComponent<PostFX>();
            Cam = new GameObject("CameraRig").AddComponent<GameCamera>();
            Cam.transform.SetParent(transform);
            gameObject.AddComponent<UIRoot>();
            gameObject.AddComponent<Capture>();
        }

        void Start()
        {
            if (Capture.Active && Capture.SkipTitle) { NewGame(); return; }
            Mode = GameMode.Title;
            UIRoot.Instance.ShowTitle();
            Regions.LoadTitleBackdrop();
            StartCoroutine(UIRoot.Instance.Fade(0f, 1.6f));
        }

        void Update()
        {
            // hitstop: freeze time for a few frames on big hits
            if (Mode == GameMode.Playing || Mode == GameMode.Dialogue)
                Time.timeScale = Time.unscaledTime < hitstopUntil ? 0.02f : (Mode == GameMode.Playing ? 1f : 1f);
            else if (Mode == GameMode.Paused) Time.timeScale = 0f;
            else Time.timeScale = 1f;

            for (int i = timers.Count - 1; i >= 0; i--)
            {
                if (Time.unscaledTime >= timers[i].t)
                {
                    var a = timers[i].a;
                    timers.RemoveAt(i);
                    try { a(); } catch (Exception e) { Debug.LogException(e); }
                }
            }
            if (Mode == GameMode.Playing) save.playSeconds += Time.unscaledDeltaTime;
            UpdateCursor();
        }

        /// <summary>Desktop: capture the mouse for camera control while playing; free it in menus, dialogue and the title.</summary>
        void UpdateCursor()
        {
            if (Application.isMobilePlatform || Capture.Active) return;
            bool capture = Mode == GameMode.Playing && Application.isFocused;
            var want = capture ? CursorLockMode.Locked : CursorLockMode.None;
            if (Cursor.lockState != want) Cursor.lockState = want;
            bool visible = !capture && GameInput.LastDevice == Device.Keyboard;
            if (Cursor.visible != visible) Cursor.visible = visible;
        }

        public void Delay(float seconds, Action a) => timers.Add((Time.unscaledTime + seconds, a));
        public void Hitstop(float seconds) => hitstopUntil = Mathf.Max(hitstopUntil, Time.unscaledTime + seconds);

        // ------------------------------------------------------------------ flow
        public void NewGame()
        {
            save = new SaveData();
            save.SetFlag("new_game");
            StartCoroutine(EnterGame(save.region, save.spawn, true));
        }

        public void Continue()
        {
            var s = SaveData.Read();
            if (s == null) { NewGame(); return; }
            save = s;
            save.health = Mathf.Max(save.health, Mathf.Min(12, save.maxHealth));
            StartCoroutine(EnterGame(save.region, save.spawn, false));
        }

        IEnumerator EnterGame(string region, string spawn, bool fresh)
        {
            yield return UIRoot.Instance.Fade(1f, 0.6f);
            UIRoot.Instance.HideTitle();
            EnsurePlayer();
            yield return LoadRegionRoutine(region, spawn);
            Mode = GameMode.Playing;
            UIRoot.Instance.Hud.Show(true);
            yield return UIRoot.Instance.Fade(0f, 0.8f);
            if (fresh) Story.OnNewGame();
        }

        void EnsurePlayer()
        {
            if (Player) return;
            var go = new GameObject("Wren");
            DontDestroyOnLoad(go);
            Player = go.AddComponent<PlayerController>();
            Cam.SetTarget(Player);
        }

        public void TravelTo(string region, string spawn) { if (!Loading) StartCoroutine(Travel(region, spawn)); }

        IEnumerator Travel(string region, string spawn)
        {
            Loading = true;
            var prev = Mode;
            Mode = GameMode.Cutscene;
            GameInput.PlayerLocked = true;
            yield return UIRoot.Instance.Fade(1f, 0.45f);
            yield return LoadRegionRoutine(region, spawn);
            save.region = region;
            save.spawn = spawn;
            Mode = GameMode.Playing;
            GameInput.PlayerLocked = false;
            yield return UIRoot.Instance.Fade(0f, 0.55f);
            Loading = false;
        }

        IEnumerator LoadRegionRoutine(string region, string spawn)
        {
            Loading = true;
            if (RegionRoot) Destroy(RegionRoot.gameObject);
            yield return null;
            RegionRoot = new GameObject("Region:" + region).transform;
            CurrentRegion = Regions.Create(region);
            var sw = System.Diagnostics.Stopwatch.StartNew();
            CurrentRegion.Build(RegionRoot);
            Debug.Log($"[EG] built {region} in {sw.ElapsedMilliseconds} ms");
            yield return null;
            var sp = CurrentRegion.GetSpawn(spawn);
            if (Player)
            {
                Player.Teleport(sp.position, sp.rotation);
                Cam.SnapBehind();
            }
            WorldLighting.Instance.ApplyRegion(CurrentRegion);
            AudioManager.Instance.PlayMusic(CurrentRegion.MusicNow());
            AudioManager.Instance.PlayAmbience(CurrentRegion.AmbienceNow());
            UIRoot.Instance.Hud.ShowAreaName(CurrentRegion.DisplayName);
            sw.Restart();
            try { UIRoot.Instance.Minimap.SetMap(CurrentRegion.Minimap()); } catch (Exception e) { Debug.LogException(e); }
            Debug.Log($"[EG] minimap {region} in {sw.ElapsedMilliseconds} ms");
            if (Mode != GameMode.Boot && Mode != GameMode.Title)
            {
                // autosave on every area change, resuming at the way in
                save.region = region;
                save.spawn = spawn;
                save.Write();
            }
            RegionLoaded?.Invoke(CurrentRegion);
            CurrentRegion.OnEnter();
            Loading = false;
            yield return null;
        }

        public void SaveGame()
        {
            if (CurrentRegion != null && CurrentRegion.SaveSpawn != null) save.spawn = CurrentRegion.SaveSpawn;
            save.region = CurrentRegion != null ? CurrentRegion.Id : save.region;
            save.Write();
        }

        public void GameOver() { if (Mode != GameMode.GameOver) StartCoroutine(GameOverRoutine()); }

        IEnumerator GameOverRoutine()
        {
            Mode = GameMode.GameOver;
            GameInput.PlayerLocked = true;
            AudioManager.Instance.PlayMusic(null);
            AudioManager.Instance.Jingle("jingle_game_over");
            yield return new WaitForSecondsRealtime(2.2f);
            yield return UIRoot.Instance.Fade(1f, 1f);
            bool retry = true;
            yield return UIRoot.Instance.GameOverMenu(r => retry = r);
            save.health = Mathf.Min(save.maxHealth, 12);
            if (retry)
            {
                yield return LoadRegionRoutine(CurrentRegion.Id, CurrentRegion.RespawnSpawn ?? save.spawn);
                Player.Revive();
                Mode = GameMode.Playing;
                GameInput.PlayerLocked = false;
                yield return UIRoot.Instance.Fade(0f, 0.8f);
            }
            else
            {
                SaveGame();
                UnityEngine.SceneManagement.SceneManager.LoadScene(0);
                Destroy(Player ? Player.gameObject : null);
                Destroy(gameObject);
                Instance = null;
            }
        }

        public void SetMode(GameMode m)
        {
            Mode = m;
            GameInput.PlayerLocked = m != GameMode.Playing;
        }
    }

    /// <summary>Physics layers by number (set up in ProjectSetup; names are for the editor).</summary>
    public static class Layers
    {
        public const int Default = 0, Player = 8, Enemy = 9, Hitbox = 10, Interact = 11, Pickup = 12, Projectile = 13, Climb = 14, Water = 4, NoCam = 15;
        public static int WorldMask => (1 << Default) | (1 << Climb);
        public static int GroundMask => (1 << Default) | (1 << Climb);
        public static int CameraMask => (1 << Default) | (1 << Climb);

        public static void Setup()
        {
            Physics.IgnoreLayerCollision(Player, Pickup, true);
            Physics.IgnoreLayerCollision(Enemy, Pickup, true);
            Physics.IgnoreLayerCollision(Hitbox, Default, true);
            Physics.IgnoreLayerCollision(Hitbox, Hitbox, true);
            Physics.IgnoreLayerCollision(Projectile, Projectile, true);
            Physics.IgnoreLayerCollision(Interact, Interact, true);
            Physics.IgnoreLayerCollision(Enemy, Interact, true);
        }
    }
}
