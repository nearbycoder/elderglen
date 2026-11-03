using System;
using System.Collections;
using System.IO;
using UnityEngine;

namespace Elderglen
{
    /// <summary>The "trailer" tour: records numbered frames at a locked 30 fps (Tools/make-trailer.sh turns them into a video).</summary>
    public partial class Capture
    {
        int frame;
        string trailerDir;
        bool trailerDry;   // -egTour trailercheck: run the paths and report clipping without writing frames
        readonly Collider[] clipHits = new Collider[4];

        IEnumerator Rec(float seconds, Action<float> perFrame = null)
        {
            int n = Mathf.RoundToInt(seconds * 30f);
            for (int i = 0; i < n; i++)
            {
                perFrame?.Invoke(i / 30f);
                yield return null;
                // report any frame whose lens sits inside world geometry (a camera path through a roof, wall or rock)
                var cp = Game.Instance.Cam.Cam.transform.position;
                int hits = Physics.OverlapSphereNonAlloc(cp, 0.3f, clipHits, Layers.WorldMask, QueryTriggerInteraction.Ignore);
                if (hits > 0) Debug.Log($"[EG] trailer-clip f{frame:00000} cam {cp} inside {Named(clipHits[0].transform)}");
                if (trailerDry) { frame++; continue; }
                yield return SnapTo(Path.Combine(trailerDir, $"f{frame++:00000}.jpg"));
            }
        }

        IEnumerator SnapTo(string path)
        {
            yield return new WaitForEndOfFrame();
            var cam = Game.Instance.Cam.Cam;
            if (!offscreenRT) offscreenRT = new RenderTexture(1920, 1080, 24, RenderTextureFormat.ARGB32);
            Texture2D tex;
            if (Offscreen)
            {
                var canvases = FindObjectsByType<Canvas>(FindObjectsSortMode.None);
                foreach (var c in canvases) { c.renderMode = RenderMode.ScreenSpaceCamera; c.worldCamera = cam; c.planeDistance = 0.5f; }
                cam.targetTexture = offscreenRT;
                cam.Render();
                cam.targetTexture = null;
                foreach (var c in canvases) c.renderMode = RenderMode.ScreenSpaceOverlay;
                var active = RenderTexture.active;
                RenderTexture.active = offscreenRT;
                tex = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
                tex.ReadPixels(new Rect(0, 0, 1920, 1080), 0, 0);
                tex.Apply();
                RenderTexture.active = active;
            }
            else tex = ScreenCapture.CaptureScreenshotAsTexture();
            File.WriteAllBytes(path, tex.EncodeToJPG(90));
            Destroy(tex);
        }

        static string Named(Transform t)
        {
            string n = t.name; int depth = 0;
            while (t.parent && depth++ < 3) { t = t.parent; n = t.name + "/" + n; }
            return n;
        }

        /// <summary>A flyover frame: the first frame cuts (no swoop from the gameplay camera through a house), then it follows.</summary>
        static void Fly(float t, Vector3 pos, Vector3 look)
        {
            if (t <= 0f) Game.Instance.Cam.TitleShot(pos, look); else Game.Instance.Cam.Shot(pos, look);
        }

        static Vector3 Ease(Vector3 a, Vector3 b, float t) => Vector3.Lerp(a, b, Mathf.SmoothStep(0, 1, t));

        IEnumerator Trailer()
        {
            var g = Game.Instance;
            trailerDir = Path.Combine(dir, "trailer");
            Directory.CreateDirectory(trailerDir);
            Time.captureFramerate = 30;
            GodMode = true;

            // 1. title over the village at dawn
            yield return Rec(4.5f);
            g.NewGame();
            while (g.Mode == GameMode.Title || g.Loading || !g.Player) yield return null;
            yield return Drain(30f);
            var s = Game.Save; var p = g.Player;
            s.Give(ItemId.Wayblade); s.Give(ItemId.BarkShield); s.Give(ItemId.SeedSling); s.seeds = 30; s.SetSlot(0, ItemId.SeedSling);
            s.maxHealth = 16; s.health = 16; s.glimmers = 42;
            p.Vis.RefreshProps();
            var hud = UIRoot.Instance.Hud;

            // 2. a flyover of Mossbrook
            hud.Show(false);
            yield return Travel("mossbrook", "wren_house", 0.33f);
            yield return Rec(6f, t => Fly(t, Ease(new Vector3(-30, 14, -38), new Vector3(8, 7, -10), t / 6f), Ease(new Vector3(0, 2, 6), new Vector3(28, 4, 24), t / 6f)));
            g.Cam.EndShot();

            // 3. Wren runs through the grass
            hud.Show(true);
            p.Teleport(new Vector3(-14, 0.5f, -14), Quaternion.Euler(0, 40, 0));
            g.Cam.SnapBehind();
            yield return Rec(4f, t => FakeMove = new Vector2(Mathf.Sin(t * 1.3f) * 0.5f, 1f));
            FakeMove = Vector2.zero;

            // 4. the sword
            Chest wb = null; foreach (var c in FindObjectsByType<Chest>(FindObjectsSortMode.None)) if (c.id == "wayblade") wb = c;
            if (wb)
            {
                s.flags.Remove("chest:wayblade"); s.items.Remove("Wayblade");
                p.Teleport(wb.transform.position + wb.transform.forward * 1.3f, Quaternion.LookRotation(-wb.transform.forward));
                yield return Wait(0.2f);
                wb.Interact(p);
                yield return Rec(5.5f);
                for (int i = 0; i < 30 && UIRoot.Instance.Dialogue.Open; i++) { PressSubmit(); yield return Wait(0.1f); }
                yield return Wait(0.5f);
            }

            // 5. Greenreach at sunrise, then a run along the road
            hud.Show(false);
            yield return Travel("greenreach", "from_mossbrook", 0.26f);
            yield return Rec(5f, t => { s.timeOfDay = 0.26f + t * 0.006f; Fly(t, Ease(new Vector3(-20, 18, 70), new Vector3(10, 10, 40), t / 5f), new Vector3(60, 2, 0)); });
            g.Cam.EndShot();
            hud.Show(true);
            s.timeOfDay = 0.4f;
            p.Teleport(Ground(new Vector3(-30, 5, 52)), Quaternion.LookRotation(new Vector3(1, 0, -0.7f)));
            g.Cam.SnapBehind();
            yield return Rec(4f, t => FakeMove = new Vector2(0.2f, 1f));
            FakeMove = Vector2.zero;

            // 6. night: the dead wood walks
            s.timeOfDay = 0.93f;
            p.Teleport(Ground(new Vector3(70, 20, 22)), Quaternion.LookRotation(Vector3.right));
            g.Cam.SnapBehind();
            var tw = Enemies.Spawn("Twigling", g.RegionRoot, p.transform.position + Vector3.right * 4.5f);
            yield return Wait(1.4f);
            Targeting.ForceTarget = true;
            yield return Rec(5f, t => { if (Mathf.Repeat(t, 0.5f) < 0.04f) ForceAttack = true; });
            Targeting.ForceTarget = false;
            if (tw) Destroy(tw.gameObject);

            // 7. the Warden's Grove
            hud.Show(false);
            yield return Travel("grove", "entry", 0.63f);
            yield return Rec(6f, t => Fly(t, Ease(new Vector3(0, 2, -14), new Vector3(9, 9, 10), t / 6f), Ease(new Vector3(0, 6, 34), new Vector3(0, 11, 34), t / 6f)));
            g.Cam.EndShot();

            // 8. Rootdeep Hollow
            yield return Travel("rootdeep", "entry", 0.5f);
            yield return Rec(4.5f, t => Fly(t, Ease(new Vector3(-8, 4.5f, 8), new Vector3(7, 3.5f, 9), t / 4.5f), new Vector3(0, 2, 22)));
            g.Cam.EndShot();
            hud.Show(true);
            p.Teleport(new Vector3(0, 0.1f, 32f), Quaternion.identity);
            yield return Wait(0.2f);
            p.Teleport(new Vector3(0, 0.1f, 34.2f), Quaternion.identity);
            yield return Wait(2.2f);
            Targeting.ForceTarget = true;
            yield return Rec(5f, t => { if (Mathf.Repeat(t, 0.6f) < 0.04f) ForceAttack = true; });
            Targeting.ForceTarget = false;
            var kn = FindAnyObjectByType<Barkknight>(); if (kn) Destroy(kn.gameObject);

            // 9. the Thornmother
            p.Teleport(new Vector3(-34f, 0.2f, 20f), Quaternion.LookRotation(Vector3.left));
            g.Cam.SnapBehind();
            yield return Rec(9f);
            var boss = FindAnyObjectByType<Gorrath>();
            Targeting.ForceTarget = true;
            yield return Rec(5f, t => { if (Mathf.Repeat(t, 0.7f) < 0.04f) ForceAttack = true; });
            Targeting.ForceTarget = false;

            // 10. the end card: back to the title backdrop look
            hud.Show(false);
            yield return Travel("grove", "entry", 0.63f);
            UIRoot.Instance.Title.Show(true);
            yield return Rec(4.5f, t => Fly(t, Ease(new Vector3(-10, 6, 4), new Vector3(-6, 12, 10), t / 4.5f), new Vector3(0, 12, 34)));
            Time.captureFramerate = 0;
            GodMode = false;
            Debug.Log($"[EG] trailer: {frame} frames");
        }
    }
}
