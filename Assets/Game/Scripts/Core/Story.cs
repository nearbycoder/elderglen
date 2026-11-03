using System;
using System.Collections;
using UnityEngine;

namespace Elderglen
{
    /// <summary>All the writing: NPC conversations by story state, quest prompts, Fen's hints, and story beats.</summary>
    public static class Story
    {
        static SaveData S => Game.Save;
        static DialogueUI D => UIRoot.Instance.Dialogue;

        public static void OnNewGame()
        {
            Game.Instance.StartCoroutine(Opening());
        }

        static IEnumerator Opening()
        {
            var g = Game.Instance;
            var p = g.Player;
            g.SetMode(GameMode.Cutscene);
            p.StartBusy(99f, "sit", 0.01f);
            yield return new WaitForSeconds(0.8f);
            AudioManager.Sfx("fen_hey");
            yield return new WaitForSeconds(0.6f);
            p.EndBusy();
            yield return D.SayRoutine("Fen", "Hey! Hey, you! Wake up!|...Finally. You're Wren, aren't you? The one the old stag dreams about.|I'm {Fen}. The {Antlered Warden} sent me. Something is wrong in the vale, and he asked for you by name.");
            yield return D.SayRoutine("Fen", "Go and find {Elder Ysolde}. Her house is the big hollow stump across the brook. She'll know what the Warden wants.|Oh, and if you ever need me, press @LB. I'm always listening. Well... mostly.");
            S.SetFlag("met_fen");
            p.Fen.PendingHint = "Elder Ysolde lives in the great stump across the brook. Let's go and see her!";
            g.SetMode(GameMode.Playing);
        }

        public static string FenIdleLine()
        {
            if (!S.Flag("talked_ysolde")) return "Let's find Elder Ysolde. Her house is the big hollow stump across the brook.";
            if (!S.Has(ItemId.Wayblade)) return "Ysolde said there's a blade hidden in the {Training Grove}, past the stepping stones in the north-east of the village.";
            if (!S.Has(ItemId.BarkShield)) return "We need a shield too. Pell's shop sells one for {40 glimmers}. Cut grass and break pots to find some!";
            if (!S.Flag("gate_open")) return "You've got a blade and a shield! Show Kit at the {village gate}.";
            if (!S.Has(ItemId.ReedPipe)) return "Tamsin was looking for you. She's usually by the water-wheel.";
            if (!S.Flag("entered_rootdeep")) return "The Warden's Grove is east of here, past the field. The way into {Rootdeep Hollow} is between his roots.";
            if (!S.Flag("boss_defeated")) return "Gorrath the Thornmother is somewhere below. Remember: lock on with @LT, and look for weak spots!";
            return "You did it, Wren. The vale can breathe again. But the Warden spoke of something beyond the hills...";
        }

        public static string QuestLine()
        {
            string q = FenIdleLine();
            return "<color=#F2C46B>Fen says:</color> " + q;
        }

        // ------------------------------------------------------------------ conversations
        public static void Talk(NPC n, PlayerController p, Action done)
        {
            Game.Instance.StartCoroutine(TalkRoutine(n, p, done));
        }

        static IEnumerator Say(NPC n, string text) => n ? D.SayRoutine(n.displayName, text, n.transform, "voice_" + n.id.ToLower()) : D.SayRoutine("", text);

        static IEnumerator TalkRoutine(NPC n, PlayerController p, Action done)
        {
            switch (n.id)
            {
                case "Ysolde": yield return Ysolde(n, p); break;
                case "Tamsin": yield return Tamsin(n, p); break;
                case "Pell": yield return Pell(n, p); break;
                case "Kit": yield return Kit(n, p); break;
                case "Bram":
                    yield return Say(n, S.Flag("boss_defeated")
                        ? "The trees are singing again, Wren. Can you hear it? No? You need older ears, I suppose. Ha!"
                        : "Those thorns are creeping up out of the ground by the grove. Tough as iron. Even my axe just bounces off.|Fire, though... A good dry branch, lit from a flame, would make short work of them.");
                    break;
                case "Lia":
                    yield return Say(n, S.Has(ItemId.Wayblade)
                        ? "A blade! At your age! ...Well, mind you don't go cutting my laundry line.|If you're short on glimmers, cut the tall grass. People drop all sorts in there."
                        : "Good morning, Wren! The little ones say you've been dreaming of a giant stag again.|Ysolde was asking after you. Off you go.");
                    break;
                default:
                    yield return Say(n, "...");
                    break;
            }
            done?.Invoke();
        }

        static IEnumerator Ysolde(NPC n, PlayerController p)
        {
            if (!S.Flag("talked_ysolde"))
            {
                yield return Say(n, "Ah. Wren. And with a sprite at your shoulder... So the Warden has chosen.|Listen well, child. A blight has woken under {Rootdeep Hollow}, the old shrine beneath the Warden's roots. Thorns are choking the vale's heart.");
                yield return Say(n, "The Warden is stone and moss and very old. He cannot fight it himself. He has asked for a pair of young legs, and you have the youngest and most restless pair in Mossbrook.|But you'll not go down there with bare hands.");
                yield return Say(n, "Long ago a squire of the Warden hid a blade in the {Training Grove}, the little maze past the stepping stones to the north-east. Bring it out.|And Pell sells a fine {Bark Shield}. Forty glimmers, the old miser. Cut the tall grass, break the pots. The vale provides.");
                S.SetFlag("talked_ysolde");
                p.Fen.PendingHint = "The Training Grove is north-east, past the stepping stones. Let's find that blade!";
                yield break;
            }
            if (S.Flag("boss_defeated"))
            {
                yield return Say(n, "You've done it. I felt it in the roots of this old stump, the moment the blight broke.|Go to the Warden, child. He will want to thank you himself... and I fear he will ask more of you yet.");
                yield break;
            }
            if (!S.Has(ItemId.Wayblade)) { yield return Say(n, "The {Training Grove} is past the stepping stones, north-east. Kit and the others play swords there. The real one is hidden deeper in."); yield break; }
            if (!S.Has(ItemId.BarkShield)) { yield return Say(n, "A blade and no shield is half a warrior. Pell's shop is the one with the striped awning. {Forty glimmers}."); yield break; }
            yield return Say(n, "Blade and shield both. Then go, with the vale's blessing. The Warden's Grove is east across {Greenreach}. Follow the old road.|And Wren... lock your eyes on your foe (@LT) before you strike. Courage is good. Courage that watches is better.");
        }

        static IEnumerator Tamsin(NPC n, PlayerController p)
        {
            if (!S.Has(ItemId.ReedPipe))
            {
                if (!S.Flag("gate_open"))
                {
                    yield return Say(n, "Wren! You're really going out there? Past the gate?|...Then come and see me before you leave. I've been making you something.");
                    yield break;
                }
                yield return Say(n, "So you're going. I knew you would. You always looked past the trees.|Here. I cut it from the brook reeds myself. Don't laugh!");
                yield return ItemGet.Present(p, Reward.Of(ItemId.ReedPipe));
                yield return Say(n, "Let me teach you the tune my grandmother used to play to wake the sun. Watch my fingers...");
                yield return TeachSong(p, "song_dawn");
                yield return Say(n, "If you ever miss home, play it, and I'll... well, I won't hear it. But you'll think of me. Probably.|Come back, all right?");
                yield break;
            }
            yield return Say(n, S.Flag("boss_defeated") ? "You came back! And the thorns are gone! ...I wasn't worried. Not even a little bit." : "Have you been practising? Play the {Song of Dawn} out in the field and the day will turn.");
        }

        public static IEnumerator TeachSong(PlayerController p, string song)
        {
            var g = Game.Instance;
            g.SetMode(GameMode.Cutscene);
            AudioManager.Instance.Jingle(song);
            yield return new WaitForSeconds(Mathf.Clamp(AudioManager.Instance.JingleRemaining, 1.5f, 8f));
            g.SetMode(GameMode.Playing);
            yield return ItemGet.Present(p, new Reward { kind = RewardKind.Song, song = song });
            string notes = song == "song_dawn" ? "A  ►  ▼  ◄  ►  ▲" : "▲  ◄  ▼  ►  ◄  A  ▼";
            yield return D.SayRoutine("", $"Equip the Reed Pipe and play  <color=#F2C46B>{notes}</color>  to perform the {{{Songbook.Title(song)}}}.");
        }

        static IEnumerator Pell(NPC n, PlayerController p)
        {
            if (!S.Has(ItemId.BarkShield))
            {
                bool done = false; int pick = 1;
                D.Ask(n.displayName, "Welcome, welcome! Ironbark {Bark Shield}, finest in the vale. Stops a snapvine bite, stops a falling acorn, stops your mother's scolding.|Forty glimmers. Yours?", new[] { "Buy (40)", "Not now" }, i => { pick = i; done = true; }, n.transform, "voice_pell");
                while (!done) yield return null;
                if (pick == 0)
                {
                    if (S.glimmers >= 40)
                    {
                        S.glimmers -= 40;
                        yield return ItemGet.Present(p, Reward.Of(ItemId.BarkShield));
                        yield return Say(n, "Pleasure doing business! Mind you keep it facing the pointy end of things.");
                    }
                    else yield return Say(n, $"Forty, lad. You've got {S.glimmers}. Go and cut some grass. Glimmers grow in grass, everyone knows that.");
                }
                yield break;
            }
            if (S.Has(ItemId.SeedSling))
            {
                bool done = false; int pick = 1;
                D.Ask(n.displayName, "Sling seeds! Twenty for ten glimmers. Hard as pebbles, twice as tasty.", new[] { "Buy (10)", "No thanks" }, i => { pick = i; done = true; }, n.transform, "voice_pell");
                while (!done) yield return null;
                if (pick == 0)
                {
                    if (S.glimmers >= 10) { S.glimmers -= 10; S.seeds = Mathf.Min(50, S.seeds + 20); AudioManager.Sfx("glimmer_pickup"); yield return Say(n, "There you go!"); }
                    else yield return Say(n, "Ten glimmers, friend. I don't do credit.");
                }
                yield break;
            }
            yield return Say(n, "How's the shield? Not a scratch? That's ironbark for you. Come back any time. I'll have more stock... eventually.");
        }

        static IEnumerator Kit(NPC n, PlayerController p)
        {
            if (S.Flag("gate_open"))
            {
                yield return Say(n, S.Flag("boss_defeated") ? "Fine. FINE. You're a hero. I'm still better at swords, though." : "Go on then, hero. Don't get eaten.");
                yield break;
            }
            bool sword = S.Has(ItemId.Wayblade), shield = S.Has(ItemId.BarkShield);
            if (!sword || !shield)
            {
                yield return Say(n, "Hold it! Where do you think you're going?|Ysolde says nobody leaves Mossbrook without a {blade} and a {shield}. And you've got " +
                    (sword ? "a blade, but no shield!" : shield ? "a shield, but no blade!" : "...a stick. Is that a stick?") + "|Come back when you're properly kitted out. Ha! Kitted. Like my name.");
                yield break;
            }
            yield return Say(n, "...A real blade. And Pell's shield. Where'd you get the money for that?|Fine. A deal's a deal. Gate's open. But if a snapvine eats you, I'm having your room.");
            S.SetFlag("gate_open");
            Game.Instance.CurrentRegion?.OnStoryFlag("gate_open");
            p.Fen.PendingHint = "Tamsin wanted to see you before you left! She's by the water-wheel.";
        }
    }
}
