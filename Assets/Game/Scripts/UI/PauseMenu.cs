using System;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace Elderglen
{
    /// <summary>The pause screen: Items (assign to X / Y / RB), Quest, Map, Options. LB/RB switch pages.</summary>
    public class PauseMenu : MonoBehaviour
    {
        RectTransform root, page;
        CanvasGroup group;
        TextMeshProUGUI[] tabs;
        TextMeshProUGUI hint, header;
        readonly List<TextMeshProUGUI> rows = new();
        readonly List<Action<int>> rowActions = new();   // dir: 0 = select, -1/+1 = left/right
        readonly List<Image> itemCells = new();
        readonly List<ItemId> itemIds = new();
        public bool IsOpen { get; private set; }
        int tab, sel;
        float repeatV, repeatH;
        bool fromTitle;
        static readonly string[] TabNames = { "Items", "Quest", "Map", "Options" };
        bool parchment;
        float RowPitch => parchment ? 46f : 60f;
        Color cText, cDim, cSel, cHint;
        string kGold, kGreen;
        Image tabLine, cursor;
        static readonly ItemId[] Usable = { ItemId.SeedSling, ItemId.ReedPipe, ItemId.EmberBranch };

        public void Build(Transform canvas)
        {
            root = UIKit.Fill(canvas, "Pause");
            group = root.gameObject.AddComponent<CanvasGroup>();
            var dim = UIKit.Image(root, "Dim", null, new Color(0.02f, 0.02f, 0.02f, 0.62f));
            dim.rectTransform.anchorMin = Vector2.zero; dim.rectTransform.anchorMax = Vector2.one; dim.rectTransform.sizeDelta = Vector2.zero;
            var panelArt = Art.Sprite("UI_Panel_Menu") ?? Art.Sprite("menu_panel");
            parchment = panelArt != null;
            cText = parchment ? new Color(0.2f, 0.14f, 0.08f) : UIKit.Cream;
            cDim = parchment ? new Color(0.2f, 0.14f, 0.08f, 0.45f) : new Color(1, 1, 1, 0.5f);
            cSel = parchment ? new Color(0.55f, 0.2f, 0.05f) : UIKit.Gold;
            cHint = parchment ? new Color(0.3f, 0.22f, 0.14f, 0.8f) : new Color(1, 1, 1, 0.7f);
            kGold = parchment ? "#8A2E0C" : "#F2C46B"; kGreen = parchment ? "#2E6B22" : "#8EE07A";
            var panel = UIKit.Image(root, "Panel", panelArt ?? UIKit.Rounded(36, 4), panelArt ? Color.white : new Color(0.09f, 0.08f, 0.07f, 0.96f));
            panel.type = Image.Type.Sliced;
            panel.rectTransform.anchorMin = panel.rectTransform.anchorMax = new Vector2(0.5f, 0.5f);
            panel.rectTransform.sizeDelta = new Vector2(1500, 860);
            var lineArt = Art.Sprite("UI_Tab_Underline");
            if (lineArt)
            {
                tabLine = UIKit.Image(panel.transform, "TabLine", lineArt, Color.white);
                tabLine.preserveAspect = true;
                tabLine.rectTransform.anchorMin = tabLine.rectTransform.anchorMax = new Vector2(0.5f, 1);
                tabLine.rectTransform.sizeDelta = new Vector2(260, 18);
            }
            var cursorArt = Art.Sprite("UI_Cursor_Leaf");
            if (cursorArt)
            {
                cursor = UIKit.Image(panel.transform, "Cursor", cursorArt, Color.white);
                cursor.preserveAspect = true;
                cursor.rectTransform.anchorMin = cursor.rectTransform.anchorMax = new Vector2(0, 1); cursor.rectTransform.pivot = new Vector2(1, 0.5f);
                cursor.rectTransform.sizeDelta = new Vector2(40, 40);
                cursor.enabled = false;
            }
            tabs = new TextMeshProUGUI[TabNames.Length];
            for (int i = 0; i < TabNames.Length; i++)
            {
                var t = UIKit.Text(panel.transform, "Tab" + i, TabNames[i], 44, cText, true, TextAlignmentOptions.Center);
                t.rectTransform.anchorMin = t.rectTransform.anchorMax = new Vector2(0.5f, 1);
                t.rectTransform.anchoredPosition = new Vector2((i - 1.5f) * (parchment ? 250 : 300), parchment ? -138 : -60);
                t.rectTransform.sizeDelta = new Vector2(280, 70);
                tabs[i] = t;
            }
            var lb = UIKit.Text(panel.transform, "LB", "◄ LB", 26, cSel, true, TextAlignmentOptions.Center);
            lb.rectTransform.anchorMin = lb.rectTransform.anchorMax = new Vector2(0, 1); lb.rectTransform.anchoredPosition = new Vector2(parchment ? 150 : 90, parchment ? -138 : -60); lb.rectTransform.sizeDelta = new Vector2(140, 50);
            var rb = UIKit.Text(panel.transform, "RB", "RB ►", 26, cSel, true, TextAlignmentOptions.Center);
            rb.rectTransform.anchorMin = rb.rectTransform.anchorMax = new Vector2(1, 1); rb.rectTransform.anchoredPosition = new Vector2(parchment ? -150 : -90, parchment ? -138 : -60); rb.rectTransform.sizeDelta = new Vector2(140, 50);
            header = UIKit.Text(panel.transform, "Header", "", 34, cSel, true, TextAlignmentOptions.Center);
            header.rectTransform.anchorMin = header.rectTransform.anchorMax = new Vector2(0.5f, 1);
            header.rectTransform.anchoredPosition = new Vector2(0, parchment ? -218 : -130); header.rectTransform.sizeDelta = new Vector2(1300, 50);
            page = parchment
                ? UIKit.Rect(panel.transform, "Page", Vector2.zero, Vector2.one, new Vector2(0.5f, 0.5f), new Vector2(0, -75), new Vector2(-220, -380))
                : UIKit.Rect(panel.transform, "Page", Vector2.zero, Vector2.one, new Vector2(0.5f, 0.5f), new Vector2(0, -40), new Vector2(-120, -260));
            hint = UIKit.Text(panel.transform, "Hint", "", parchment ? 23 : 26, cHint, false, TextAlignmentOptions.Center);
            hint.rectTransform.anchorMin = hint.rectTransform.anchorMax = new Vector2(0.5f, 0);
            hint.rectTransform.anchoredPosition = new Vector2(0, parchment ? 96 : 46); hint.rectTransform.sizeDelta = new Vector2(1400, 40);
            for (int i = 0; i < 10; i++)
            {
                var t = UIKit.Text(page, "Row" + i, "", 36, cText, false, TextAlignmentOptions.Left);
                t.rectTransform.anchorMin = new Vector2(0, 1); t.rectTransform.anchorMax = new Vector2(1, 1); t.rectTransform.pivot = new Vector2(0.5f, 1);
                t.rectTransform.anchoredPosition = new Vector2(0, -i * 56); t.rectTransform.sizeDelta = new Vector2(-200, 54);
                rows.Add(t);
            }
            root.gameObject.SetActive(false);
        }

        public void Open(int startTab = 0)
        {
            if (IsOpen) return;
            fromTitle = false;
            IsOpen = true;
            tab = startTab; sel = 0;
            Game.Instance.SetMode(GameMode.Paused);
            root.gameObject.SetActive(true);
            AudioManager.Sfx("ui_open_menu");
            BuildPage();
        }

        public void OpenOptionsFromTitle()
        {
            IsOpen = true; fromTitle = true;
            UIRoot.Instance.Title.Show(false);
            tab = 3; sel = 0;
            root.gameObject.SetActive(true);
            BuildPage();
        }

        void Close()
        {
            IsOpen = false;
            root.gameObject.SetActive(false);
            AudioManager.Sfx("ui_close_menu");
            PlayerPrefs.Save();
            if (!fromTitle) Game.Instance.SetMode(GameMode.Playing);
            else UIRoot.Instance.Title.Show(true);
        }

        void BuildPage()
        {
            for (int i = 0; i < tabs.Length; i++)
            {
                tabs[i].gameObject.SetActive(!fromTitle || i == 3);
                tabs[i].color = i == tab ? cSel : cDim;
                tabs[i].rectTransform.localScale = Vector3.one * (i == tab ? 1.1f : 1f);
            }
            if (tabLine) { tabLine.enabled = !fromTitle; tabLine.rectTransform.anchoredPosition = tabs[tab].rectTransform.anchoredPosition + new Vector2(0, -40); }
            if (cursor) cursor.enabled = false;
            foreach (var c in itemCells) Destroy(c.gameObject);
            itemCells.Clear(); itemIds.Clear();
            rowActions.Clear();
            foreach (var r in rows) r.gameObject.SetActive(false);
            var s = Game.Save ?? new SaveData();
            header.text = "";
            switch (tab)
            {
                case 0:
                    header.text = "Choose an item, then press X, Y or RB to equip it";
                    int k = 0;
                    foreach (var id in Usable)
                    {
                        bool has = s.Has(id);
                        var cellArt = parchment ? (Art.Sprite("UI_Panel_Parchment") ?? Art.Sprite("small_panel")) : null;
                        var cell = UIKit.Image(page, "Cell", cellArt ?? UIKit.Rounded(24, 3), cellArt ? (has ? Color.white : new Color(1, 1, 1, 0.45f)) : has ? new Color(0.2f, 0.17f, 0.13f, 0.95f) : new Color(0.1f, 0.1f, 0.1f, 0.6f));
                        cell.type = Image.Type.Sliced;
                        cell.rectTransform.anchorMin = cell.rectTransform.anchorMax = new Vector2(0.5f, 0.6f);
                        cell.rectTransform.sizeDelta = new Vector2(220, 220);
                        cell.rectTransform.anchoredPosition = new Vector2((k - 1) * 280, 0);
                        var icon = UIKit.Image(cell.transform, "Icon", has ? UIKit.ItemIcon(id) : null, Color.white);
                        if (parchment) { icon.rectTransform.anchorMin = new Vector2(0.18f, 0.18f); icon.rectTransform.anchorMax = new Vector2(0.82f, 0.82f); }
                        else { icon.rectTransform.anchorMin = new Vector2(0.12f, 0.2f); icon.rectTransform.anchorMax = new Vector2(0.88f, 0.92f); }
                        icon.rectTransform.sizeDelta = Vector2.zero;
                        icon.preserveAspect = true; icon.enabled = icon.sprite;
                        var name = UIKit.Text(cell.transform, "Name", has ? UIKit.ItemName(id) : "—", 28, has ? cText : cDim, true, TextAlignmentOptions.Center);
                        if (parchment) { name.rectTransform.anchorMin = new Vector2(-0.2f, -0.3f); name.rectTransform.anchorMax = new Vector2(1.2f, -0.02f); }
                        else { name.rectTransform.anchorMin = new Vector2(0, 0); name.rectTransform.anchorMax = new Vector2(1, 0.25f); }
                        name.rectTransform.sizeDelta = Vector2.zero;
                        string slot = s.Slot(0) == id ? "X" : s.Slot(1) == id ? "Y" : s.Slot(2) == id ? "RB" : "";
                        var sl = UIKit.Text(cell.transform, "Slot", slot, 30, cSel, true, TextAlignmentOptions.TopRight);
                        sl.rectTransform.anchorMin = Vector2.zero; sl.rectTransform.anchorMax = Vector2.one; sl.rectTransform.offsetMin = new Vector2(10, 10); sl.rectTransform.offsetMax = parchment ? new Vector2(-30, -26) : new Vector2(-14, -10);
                        itemCells.Add(cell); itemIds.Add(id);
                        k++;
                    }
                    var desc = Row(0, "", false);
                    desc.rectTransform.anchoredPosition = new Vector2(0, parchment ? -400 : -470);
                    desc.alignment = TextAlignmentOptions.Center;
                    hint.text = "◄ ► choose   ·   X / Y / RB equip   ·   Start close";
                    break;
                case 1:
                    header.text = "Quest Status";
                    Row(0, $"Hearts  <color={kGold}>{s.maxHealth / 4}</color>     Heart pieces  <color={kGold}>{s.heartPieces % 4}/4</color>", false);
                    Row(1, $"Glimmers  <color={kGreen}>{s.glimmers}</color> / {s.walletMax}", false);
                    Row(2, "Gear  " + string.Join("  ·  ", Owned(s, ItemId.Wayblade, ItemId.BarkShield)), false);
                    Row(3, "Songs  " + (s.songs.Count == 0 ? "<color=#888>none yet</color>" : string.Join("  ·  ", s.songs.ConvertAll(Songbook.Title))), false);
                    string dun = Game.Instance && Game.Instance.CurrentRegion != null ? Game.Instance.CurrentRegion.DungeonId : null;
                    if (dun != null)
                        Row(4, $"Rootdeep Hollow  ·  keys {s.Keys(dun)}  " + string.Join("  ", Owned(s, ItemId.Map, ItemId.Compass, ItemId.BossKey)), false);
                    int mins = Mathf.FloorToInt(s.playSeconds / 60f);
                    Row(5, $"Journey time  {mins / 60}h {mins % 60:00}m", false);
                    Row(6, "", false);
                    Row(7, parchment ? Story.QuestLine().Replace("#F2C46B", kGold) : Story.QuestLine(), false);
                    hint.text = "Start close";
                    break;
                case 2:
                    header.text = "Map";
                    var region = Game.Instance ? Game.Instance.CurrentRegion : null;
                    Row(0, region != null ? $"You are in <color={kGold}>{region.DisplayName}</color>." : "", false);
                    var lines = region != null ? region.MapLines(s) : new List<string>();
                    for (int i = 0; i < lines.Count && i < 8; i++) Row(i + 1, lines[i], false);
                    hint.text = "Start close";
                    break;
                case 3:
                    header.text = "Options";
                    Opt(0, () => $"Graphics      ◄ {Settings.QualityNames[Settings.Quality]} ►", d => { if (d != 0) Settings.Quality = Mathf.Clamp(Settings.Quality + d, 0, 3); });
                    Opt(1, () => $"Music volume      ◄ {Mathf.RoundToInt(Settings.MusicVolume * 10)} ►", d => Settings.MusicVolume = Mathf.Clamp01(Settings.MusicVolume + d * 0.1f));
                    Opt(2, () => $"Sound volume      ◄ {Mathf.RoundToInt(Settings.SfxVolume * 10)} ►", d => Settings.SfxVolume = Mathf.Clamp01(Settings.SfxVolume + d * 0.1f));
                    Opt(3, () => $"Camera speed      ◄ {Settings.CameraSpeed:0.0} ►", d => Settings.CameraSpeed = Mathf.Clamp(Settings.CameraSpeed + d * 0.1f, 0.3f, 2.5f));
                    Opt(4, () => $"Invert camera Y      {(Settings.InvertY ? "On" : "Off")}", d => Settings.InvertY = !Settings.InvertY);
                    Opt(5, () => $"Lock-on      {(Settings.HoldTarget ? "Hold" : "Toggle")}", d => Settings.HoldTarget = !Settings.HoldTarget);
                    Opt(6, () => $"Rumble      {(Settings.Rumble ? "On" : "Off")}", d => Settings.Rumble = !Settings.Rumble);
                    int row = 7;
                    if (!Application.isMobilePlatform)
                        Opt(row++, () => $"Display      {(Screen.fullScreen ? "Fullscreen" : "Windowed")}", d =>
                        {
                            if (Screen.fullScreen) Screen.SetResolution(1600, 900, FullScreenMode.Windowed);
                            else Screen.SetResolution(Display.main.systemWidth, Display.main.systemHeight, FullScreenMode.FullScreenWindow);
                        });
                    if (!fromTitle)
                    {
                        Opt(row++, () => "Save", d => { if (d == 0) { Game.Instance.SaveGame(); AudioManager.Sfx("save"); UIRoot.Instance.Hud.Toast("Your journey has been saved."); } });
                        Opt(row++, () => "Save and return to title", d => { if (d == 0) { Game.Instance.SaveGame(); Close(); ReturnToTitle(); } });
                    }
                    hint.text = "▲ ▼ choose   ·   ◄ ► change   ·   A select   ·   B back";
                    break;
            }
            sel = Mathf.Clamp(sel, 0, Mathf.Max(0, (tab == 0 ? itemCells.Count : rowActions.Count) - 1));
        }

        static void ReturnToTitle()
        {
            var g = Game.Instance;
            if (g.Player) Destroy(g.Player.gameObject);
            if (g.Player && g.Player.Fen) Destroy(g.Player.Fen.gameObject);
            Destroy(g.gameObject);
            UnityEngine.SceneManagement.SceneManager.LoadScene(0);
        }

        static List<string> Owned(SaveData s, params ItemId[] ids)
        {
            var l = new List<string>();
            foreach (var i in ids) if (s.Has(i)) l.Add(UIKit.ItemName(i));
            if (l.Count == 0) l.Add("<color=#888>—</color>");
            return l;
        }

        TextMeshProUGUI Row(int i, string text, bool selectable)
        {
            var r = rows[i];
            r.gameObject.SetActive(true);
            r.text = parchment ? text.Replace("<color=#888>", "<color=#7a6a58>") : text;
            r.color = cText;
            r.alignment = TextAlignmentOptions.Left;
            r.rectTransform.anchoredPosition = new Vector2(0, -i * RowPitch);
            return r;
        }

        readonly List<Func<string>> rowLabels = new();
        void Opt(int i, Func<string> label, Action<int> act)
        {
            var r = Row(i, label(), true);
            while (rowLabels.Count <= i) rowLabels.Add(null);
            rowLabels[i] = label;
            rowActions.Add(act);
        }

        void Update()
        {
            if (!IsOpen) return;
            float dt = Time.unscaledDeltaTime;
            group.alpha = Mathf.MoveTowards(group.alpha, 1, dt * 8f);
            if (GameInput.Pause.WasPressedThisFrame() || (GameInput.Cancel.WasPressedThisFrame() && (tab != 3 || true)))
            {
                if (GameInput.Pause.WasPressedThisFrame() || !fromTitle || tab == 3) { Close(); return; }
            }
            if (!fromTitle)
            {
                if (GameInput.TabLeft.WasPressedThisFrame()) { tab = (tab + 3) % 4; sel = 0; AudioManager.Sfx("ui_move"); BuildPage(); return; }
                if (GameInput.TabRight.WasPressedThisFrame() && tab != 0) { tab = (tab + 1) % 4; sel = 0; AudioManager.Sfx("ui_move"); BuildPage(); return; }
                if (GameInput.TabRight.WasPressedThisFrame() && tab == 0 && itemCells.Count == 0) { tab = 1; BuildPage(); return; }
            }
            Vector2 nav = GameInput.Navigate.ReadValue<Vector2>();
            repeatV -= dt; repeatH -= dt;
            int vdir = 0, hdir = 0;
            if (Mathf.Abs(nav.y) > 0.5f && repeatV <= 0) { vdir = nav.y < 0 ? 1 : -1; repeatV = 0.2f; }
            if (Mathf.Abs(nav.y) < 0.3f) repeatV = 0;
            if (Mathf.Abs(nav.x) > 0.5f && repeatH <= 0) { hdir = nav.x > 0 ? 1 : -1; repeatH = 0.2f; }
            if (Mathf.Abs(nav.x) < 0.3f) repeatH = 0;

            if (tab == 0)
            {
                if (hdir != 0 && itemCells.Count > 0) { sel = (sel + hdir + itemCells.Count) % itemCells.Count; AudioManager.Sfx("ui_move", 0.6f); }
                var s = Game.Save;
                for (int i = 0; i < itemCells.Count; i++)
                    itemCells[i].rectTransform.localScale = Vector3.one * (i == sel ? 1.08f + Mathf.Sin(Time.unscaledTime * 4) * 0.02f : 0.95f);
                if (itemCells.Count > 0)
                {
                    var id = itemIds[sel];
                    rows[0].text = s.Has(id) ? Description(id) : "";
                    if (s.Has(id))
                    {
                        int slot = GameInput.ItemX.WasPressedThisFrame() ? 0 : GameInput.ItemY.WasPressedThisFrame() ? 1 : GameInput.ItemR.WasPressedThisFrame() ? 2 : -1;
                        if (slot >= 0) { s.SetSlot(slot, id); AudioManager.Sfx("ui_select"); BuildPage(); }
                    }
                }
                return;
            }
            if (tab == 3 && rowActions.Count > 0)
            {
                if (vdir != 0) { sel = (sel + vdir + rowActions.Count) % rowActions.Count; AudioManager.Sfx("ui_move", 0.6f); }
                if (hdir != 0) { rowActions[sel](hdir); AudioManager.Sfx("ui_move", 0.6f); }
                if (GameInput.Submit.WasPressedThisFrame()) { rowActions[sel](0); AudioManager.Sfx("ui_select", 0.7f); }
                for (int i = 0; i < rowActions.Count; i++)
                {
                    rows[i].text = rowLabels[i]();
                    rows[i].color = i == sel ? cSel : cText;
                    rows[i].rectTransform.anchoredPosition = new Vector2(i == sel ? 24 : 0, -i * RowPitch);
                }
                if (cursor)
                {
                    cursor.enabled = true;
                    var rr = rows[sel].rectTransform;
                    cursor.rectTransform.position = rr.TransformPoint(new Vector3(rr.rect.xMin - 6f + Mathf.Sin(Time.unscaledTime * 5f) * 3f, rr.rect.center.y, 0));
                }
                if (UIInput.TapIndex(rows, rowActions.Count, out int tapped)) { sel = tapped; rowActions[sel](0); }
            }
        }

        static string Description(ItemId id) => id switch
        {
            ItemId.SeedSling => "A forked sling of supple yew. Fire hard seeds — aim freely, or lock on to fire straight at a target.",
            ItemId.ReedPipe => "Tamsin's pipe of river reeds. Five notes: A and the d-pad. Some melodies carry old power.",
            ItemId.EmberBranch => "A resinous branch. Light it at a flame and carry the fire. It won't burn forever.",
            _ => ""
        };
    }
}
