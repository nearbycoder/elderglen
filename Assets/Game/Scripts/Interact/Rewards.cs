using System;
using System.Collections;
using UnityEngine;

namespace Elderglen
{
    public enum RewardKind { Item, Glimmers, SmallKey, BossKey, Map, Compass, HeartPiece, HeartContainer, Seeds, EmberBranches, Song }

    [Serializable]
    public struct Reward
    {
        public RewardKind kind;
        public ItemId item;
        public int amount;
        public string song;

        public static Reward Of(ItemId i) => new() { kind = RewardKind.Item, item = i };
        public static Reward Glim(int n) => new() { kind = RewardKind.Glimmers, amount = n };

        public bool IsBig => kind == RewardKind.Item || kind == RewardKind.BossKey || kind == RewardKind.HeartContainer || kind == RewardKind.Song;

        public string Model => kind switch
        {
            RewardKind.Item => item.ToString(),
            RewardKind.Glimmers => amount >= 50 ? "GlimmerViolet" : amount >= 20 ? "GlimmerRed" : amount >= 5 ? "GlimmerBlue" : "GlimmerGreen",
            RewardKind.SmallKey => "SmallKey", RewardKind.BossKey => "BossKey", RewardKind.Map => "MapScroll", RewardKind.Compass => "Compass",
            RewardKind.HeartPiece => "HeartPiece", RewardKind.HeartContainer => "HeartContainer", RewardKind.Seeds => "SeedBag",
            RewardKind.EmberBranches => "EmberBranch", _ => null
        };

        public string Text => kind switch
        {
            RewardKind.Item => item switch
            {
                ItemId.Wayblade => "You found the {Wayblade}!|A short, keen blade, forged long ago for a Warden's squire. Press @B to swing it. Press it again and again for a flurry, or hold @B and let go for a {spin attack}.",
                ItemId.BarkShield => "You got the {Bark Shield}!|Ironbark, lacquered and banded. Hold @RT to raise it and stop attacks from the front. Some things it can even send flying back.",
                ItemId.SeedSling => "You got the {Seed Sling}!|Equip it to @X, @Y or @RB from the pause menu. Press the button to aim, then again to loose a seed. Lock on with @LT to shoot straight at a target.",
                ItemId.ReedPipe => "You got the {Reed Pipe}!|Tamsin's own pipe, cut from the brook reeds. Equip it, then play notes with @A and the d-pad.",
                ItemId.EmberBranch => "You got an {Ember Branch}!|Equip it and touch it to a flame to carry the fire.",
                _ => "You got something."
            },
            RewardKind.Glimmers => $"You got {(amount == 1 ? "a [green]green[/] glimmer" : amount == 5 ? "a [blue]blue[/] glimmer" : amount == 20 ? "a [red]red[/] glimmer" : $"{amount} glimmers")}!" + (amount >= 20 ? " That's worth a lot!" : ""),
            RewardKind.SmallKey => "You found a {small key}!|It opens one locked door in this place.",
            RewardKind.BossKey => "You found the {Thorn Key}!|Its thorns twist like the vines round the great door below. Whatever waits there...",
            RewardKind.Map => "You found the {Dungeon Map}!|Open it with the map button to see every chamber of this place.",
            RewardKind.Compass => "You found the {Compass}!|Its needle trembles toward treasures still hidden here, and toward something that sleeps.",
            RewardKind.HeartPiece => "You found a {Piece of Heart}!|Gather four to grow stronger.",
            RewardKind.HeartContainer => "You got a {Heart Container}!|Your life energy grows, and is fully restored.",
            RewardKind.Seeds => $"You got {amount} {{sling seeds}}!",
            RewardKind.EmberBranches => amount > 1 ? $"You got {amount} {{Ember Branches}}!" : "You got an {Ember Branch}!",
            RewardKind.Song => $"You learned the {{{Songbook.Title(song)}}}!",
            _ => ""
        };

        public void Grant()
        {
            var s = Game.Save;
            string dun = Game.Instance.CurrentRegion?.DungeonId ?? "none";
            switch (kind)
            {
                case RewardKind.Item:
                    s.Give(item);
                    if (item == ItemId.EmberBranch) s.emberBranches = Mathf.Max(s.emberBranches, 1);
                    if (item == ItemId.SeedSling) s.seeds = Mathf.Max(s.seeds, 30);
                    // auto-equip usable items into a free slot
                    if (item == ItemId.SeedSling || item == ItemId.ReedPipe || item == ItemId.EmberBranch)
                        for (int i = 0; i < 3; i++) if (s.Slot(i) == ItemId.None) { s.SetSlot(i, item); break; }
                    Game.Instance.Player?.Vis.RefreshProps();
                    break;
                case RewardKind.Glimmers: s.glimmers = Mathf.Min(s.walletMax, s.glimmers + amount); break;
                case RewardKind.SmallKey: s.AddKeys(dun, 1); break;
                case RewardKind.BossKey: s.Give(ItemId.BossKey); break;
                case RewardKind.Map: s.Give(ItemId.Map); break;
                case RewardKind.Compass: s.Give(ItemId.Compass); break;
                case RewardKind.HeartPiece:
                    s.heartPieces++;
                    if (Capture.Active) Debug.Log($"[EG] heart piece granted -> {s.heartPieces}\n{System.Environment.StackTrace}");
                    if (s.heartPieces % 4 == 0) { s.maxHealth += 4; s.health = s.maxHealth; }
                    break;
                case RewardKind.HeartContainer: s.maxHealth += 4; s.health = s.maxHealth; break;
                case RewardKind.Seeds: s.seeds = Mathf.Min(50, s.seeds + amount); break;
                case RewardKind.EmberBranches: s.emberBranches = Mathf.Min(10, s.emberBranches + amount); if (!s.Has(ItemId.EmberBranch)) { s.Give(ItemId.EmberBranch); for (int i = 0; i < 3; i++) if (s.Slot(i) == ItemId.None) { s.SetSlot(i, ItemId.EmberBranch); break; } } break;
                case RewardKind.Song: if (!s.songs.Contains(song)) s.songs.Add(song); break;
            }
        }
    }

    /// <summary>The "hold it up high" moment: jingle, pose, item above the head, then the text.</summary>
    public static class ItemGet
    {
        public static IEnumerator Present(PlayerController p, Reward r, Action after = null)
        {
            var g = Game.Instance;
            g.SetMode(GameMode.Cutscene);
            bool big = r.IsBig;
            p.StartBusy(999f, big ? "item_get" : "item_get", 0.1f);
            // the hero turns to face the camera, which stands on the open side (away from the chest or person)
            Vector3 away = -p.transform.forward;
            Vector3 front = p.transform.position + away * 2.7f + Vector3.up * 1.55f + Vector3.Cross(Vector3.up, away) * 0.6f;
            if (Physics.Linecast(p.transform.position + Vector3.up * 1.4f, front, Layers.CameraMask, QueryTriggerInteraction.Ignore))
                front = p.transform.position + p.transform.right * 2.7f + Vector3.up * 1.55f;
            p.FaceTowards(front);
            g.Cam.Shot(front, p.transform.position + Vector3.up * 1.5f);
            PostFX.Instance?.Focus(true, 2.6f);
            // a warm fill from the camera side so the moment reads even in shade or at night
            var fill = new GameObject("ItemGetFill").AddComponent<Light>();
            fill.type = LightType.Point; fill.color = new Color(1f, 0.88f, 0.7f); fill.range = 5f; fill.intensity = 1.6f; fill.shadows = LightShadows.None;
            fill.transform.position = Vector3.Lerp(p.transform.position + Vector3.up * 1.6f, front, 0.6f) + Vector3.up * 0.4f;
            AudioManager.Instance.Jingle(big ? (r.kind == RewardKind.HeartContainer ? "jingle_heart_container" : r.kind == RewardKind.Song ? "jingle_song_learned" : "jingle_item_get") : "jingle_small_item");

            GameObject model = r.Model != null ? Art.Spawn(r.Model) : null;
            if (model) Pickup.Skin(model, r); else model = Pickup.FallbackModel(r);
            foreach (var c in model.GetComponentsInChildren<Collider>()) UnityEngine.Object.Destroy(c);
            Vector3 above = p.transform.position + Vector3.up * 2.05f;
            model.transform.position = above;
            model.transform.localScale = Vector3.one * (big ? 1.2f : 1f);
            var glow = Fx.Glow(model.transform, new Color(1f, 0.85f, 0.55f) * 0.6f, big ? 1.1f : 0.7f, 4f);
            Fx.Sparkle(above, new Color(1f, 0.9f, 0.6f), big ? 30 : 12, 0.5f);
            float t = 0;
            while (t < (big ? 1.4f : 0.6f)) { t += Time.unscaledDeltaTime; model.transform.Rotate(0, 90f * Time.unscaledDeltaTime, 0); yield return null; }
            r.Grant();
            bool done = false;
            UIRoot.Instance.Dialogue.Say("", r.Text, () => done = true);
            while (!done) { model.transform.Rotate(0, 60f * Time.unscaledDeltaTime, 0); yield return null; }
            UnityEngine.Object.Destroy(model);
            if (fill) UnityEngine.Object.Destroy(fill.gameObject);
            g.Cam.EndShot();
            PostFX.Instance?.Focus(false);
            p.EndBusy();
            g.SetMode(GameMode.Playing);
            after?.Invoke();
        }
    }
}
