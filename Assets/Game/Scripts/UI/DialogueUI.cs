using System;
using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace Elderglen
{
    /// <summary>Dialogue box: pages ("|" splits), typewriter text with voice babble, {keywords} in colour, choices.</summary>
    public class DialogueUI : MonoBehaviour
    {
        RectTransform box, nameTag, choiceBox;
        CanvasGroup group;
        TextMeshProUGUI body, nameText, nextMark;
        readonly List<TextMeshProUGUI> choiceTexts = new();
        Image choiceCursor;
        public bool Open { get; private set; }
        readonly Queue<Action> queue = new();
        Transform speakerT;

        public void Build(Transform canvas)
        {
            var root = UIKit.Fill(canvas, "Dialogue");
            group = root.gameObject.AddComponent<CanvasGroup>();
            group.alpha = 0;
            box = UIKit.Rect(root, "Box", new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 48), new Vector2(1240, 250));
            var panelSprite = Art.Sprite("dialogue_panel");
            var bg = UIKit.Image(box, "Bg", panelSprite ?? UIKit.Rounded(30, 4), panelSprite ? Color.white : new Color(0.08f, 0.07f, 0.06f, 0.9f));
            bg.type = Image.Type.Sliced;
            bg.rectTransform.anchorMin = Vector2.zero; bg.rectTransform.anchorMax = Vector2.one; bg.rectTransform.sizeDelta = Vector2.zero;
            if (!panelSprite)
            {
                var rim = UIKit.Image(box, "Rim", UIKit.Rounded(30, 3), new Color(0.95f, 0.8f, 0.45f, 0.55f));
                rim.type = Image.Type.Sliced;
                rim.rectTransform.anchorMin = Vector2.zero; rim.rectTransform.anchorMax = Vector2.one; rim.rectTransform.sizeDelta = new Vector2(-14, -14);
                var inner = UIKit.Image(box, "Inner", UIKit.Rounded(26), new Color(0.07f, 0.065f, 0.055f, 0.95f));
                inner.type = Image.Type.Sliced;
                inner.rectTransform.anchorMin = Vector2.zero; inner.rectTransform.anchorMax = Vector2.one; inner.rectTransform.sizeDelta = new Vector2(-20, -20);
            }
            body = UIKit.Text(box, "Body", "", 40, panelSprite ? new Color(0.17f, 0.12f, 0.08f) : UIKit.Cream);
            body.rectTransform.anchorMin = Vector2.zero; body.rectTransform.anchorMax = Vector2.one;
            body.rectTransform.offsetMin = new Vector2(64, 40); body.rectTransform.offsetMax = new Vector2(-64, -46);
            body.lineSpacing = 6;
            nameTag = UIKit.Rect(box, "NameTag", new Vector2(0, 1), new Vector2(0, 1), new Vector2(0, 0.5f), new Vector2(50, 0), new Vector2(300, 56));
            var nb = UIKit.Image(nameTag, "Bg", UIKit.Rounded(24), new Color(0.32f, 0.2f, 0.1f, 0.97f));
            nb.type = Image.Type.Sliced;
            nb.rectTransform.anchorMin = Vector2.zero; nb.rectTransform.anchorMax = Vector2.one; nb.rectTransform.sizeDelta = Vector2.zero;
            nameText = UIKit.Text(nameTag, "Name", "", 30, UIKit.Gold, true, TextAlignmentOptions.Center);
            nameText.rectTransform.anchorMin = Vector2.zero; nameText.rectTransform.anchorMax = Vector2.one; nameText.rectTransform.sizeDelta = Vector2.zero;
            nextMark = UIKit.Text(box, "Next", "▼", 30, UIKit.Gold, false, TextAlignmentOptions.Center);
            nextMark.rectTransform.anchorMin = nextMark.rectTransform.anchorMax = new Vector2(1, 0);
            nextMark.rectTransform.anchoredPosition = new Vector2(-50, 36); nextMark.rectTransform.sizeDelta = new Vector2(40, 40);

            choiceBox = UIKit.Rect(root, "Choices", new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 0), new Vector2(330, 320), new Vector2(330, 160));
            var cb = UIKit.Image(choiceBox, "Bg", UIKit.Rounded(24, 3), new Color(0.08f, 0.07f, 0.06f, 0.95f));
            cb.type = Image.Type.Sliced;
            cb.rectTransform.anchorMin = Vector2.zero; cb.rectTransform.anchorMax = Vector2.one; cb.rectTransform.sizeDelta = Vector2.zero;
            choiceCursor = UIKit.Image(choiceBox, "Cursor", UIKit.Rounded(16), new Color(0.95f, 0.8f, 0.45f, 0.25f));
            choiceCursor.type = Image.Type.Sliced;
            for (int i = 0; i < 4; i++)
            {
                var t = UIKit.Text(choiceBox, "C" + i, "", 34, UIKit.Cream);
                t.rectTransform.anchorMin = new Vector2(0, 1); t.rectTransform.anchorMax = new Vector2(1, 1); t.rectTransform.pivot = new Vector2(0.5f, 1);
                t.rectTransform.anchoredPosition = new Vector2(10, -18 - i * 50); t.rectTransform.sizeDelta = new Vector2(-50, 48);
                choiceTexts.Add(t);
            }
            choiceBox.gameObject.SetActive(false);
        }

        /// <summary>Show lines from a speaker. Pages split on "|". onDone runs after the last page is dismissed.</summary>
        public void Say(string speaker, string text, Action onDone, Transform speakerTransform = null, string voice = null)
        {
            StartCoroutine(Run(speaker, text, null, i => onDone?.Invoke(), speakerTransform, voice));
        }

        /// <summary>Show a question and choices; onChoice gets the picked index.</summary>
        public void Ask(string speaker, string text, string[] choices, Action<int> onChoice, Transform speakerTransform = null, string voice = null)
        {
            StartCoroutine(Run(speaker, text, choices, onChoice, speakerTransform, voice));
        }

        public IEnumerator SayRoutine(string speaker, string text, Transform speakerTransform = null, string voice = null)
        {
            yield return Run(speaker, text, null, null, speakerTransform, voice);
        }

        IEnumerator Run(string speaker, string text, string[] choices, Action<int> done, Transform speakerTransform, string voice)
        {
            while (Open) yield return null;
            Open = true;
            var g = Game.Instance;
            var prevMode = g.Mode;
            g.SetMode(GameMode.Dialogue);
            speakerT = speakerTransform;
            if (speakerT && g.Player) { g.Cam.DialogueFocus(speakerT, g.Player.transform); PostFX.Instance?.Focus(true, 3f); }
            nameTag.gameObject.SetActive(!string.IsNullOrEmpty(speaker));
            nameText.text = speaker;
            nameText.textWrappingMode = TextWrappingModes.NoWrap;
            nameTag.sizeDelta = new Vector2(Mathf.Max(220f, nameText.GetPreferredValues(speaker ?? "").x + 60f), 56);
            if (voice == null && !string.IsNullOrEmpty(speaker)) voice = "voice_" + speaker.ToLower();
            float a = 0;
            while (a < 1) { a = Mathf.MoveTowards(a, 1, Time.unscaledDeltaTime * 6f); group.alpha = a; box.localScale = Vector3.one * Mathf.Lerp(0.96f, 1f, a); yield return null; }

            string[] pages = Format(text).Split('|');
            int result = -1;
            for (int p = 0; p < pages.Length; p++)
            {
                body.text = pages[p];
                body.maxVisibleCharacters = 0;
                body.ForceMeshUpdate();
                int total = body.textInfo.characterCount;
                nextMark.enabled = false;
                float shown = 0;
                float blip = 0;
                yield return null;
                while (shown < total)
                {
                    float speed = (GameInput.Submit.IsPressed() || GameInput.Cancel.IsPressed()) ? 160f : 48f;
                    shown += Time.unscaledDeltaTime * speed;
                    int vis = Mathf.Min(total, Mathf.FloorToInt(shown));
                    if (vis > body.maxVisibleCharacters)
                    {
                        char c = body.textInfo.characterInfo[Mathf.Max(0, vis - 1)].character;
                        body.maxVisibleCharacters = vis;
                        blip -= 1;
                        if (blip <= 0 && char.IsLetter(c))
                        {
                            blip = 3;
                            if (Art.Sound(voice) != null) AudioManager.Sfx(voice, 0.55f, UnityEngine.Random.Range(0.95f, 1.08f));
                            else AudioManager.Sfx("text_blip", 0.35f, 1f);
                        }
                    }
                    if (GameInput.SubmitDown() && shown > 2) shown = total;
                    yield return null;
                }
                body.maxVisibleCharacters = total;
                bool last = p == pages.Length - 1;
                if (last && choices != null)
                {
                    yield return Choose(choices, i => result = i);
                }
                else
                {
                    nextMark.enabled = true;
                    nextMark.text = last ? "■" : "▼";
                    yield return null;
                    while (!GameInput.SubmitDown() && !GameInput.Cancel.WasPressedThisFrame())
                    {
                        nextMark.rectTransform.anchoredPosition = new Vector2(-50, 36 + Mathf.Abs(Mathf.Sin(Time.unscaledTime * 5f)) * 6f);
                        yield return null;
                    }
                    AudioManager.Sfx("text_next", 0.6f);
                }
            }
            while (a > 0) { a = Mathf.MoveTowards(a, 0, Time.unscaledDeltaTime * 8f); group.alpha = a; yield return null; }
            g.Cam.EndDialogueFocus();
            PostFX.Instance?.Focus(false);
            Open = false;
            if (g.Mode == GameMode.Dialogue) g.SetMode(prevMode == GameMode.Dialogue ? GameMode.Playing : prevMode);
            yield return null;
            done?.Invoke(result);
        }

        IEnumerator Choose(string[] choices, Action<int> pick)
        {
            choiceBox.gameObject.SetActive(true);
            choiceBox.sizeDelta = new Vector2(360, 36 + choices.Length * 50);
            for (int i = 0; i < choiceTexts.Count; i++)
            {
                choiceTexts[i].gameObject.SetActive(i < choices.Length);
                if (i < choices.Length) choiceTexts[i].text = choices[i];
            }
            int sel = 0;
            float repeat = 0;
            yield return null;
            while (true)
            {
                Vector2 nav = GameInput.Navigate.ReadValue<Vector2>();
                repeat -= Time.unscaledDeltaTime;
                if (Mathf.Abs(nav.y) > 0.5f && repeat <= 0)
                {
                    sel = (sel + (nav.y < 0 ? 1 : -1) + choices.Length) % choices.Length;
                    repeat = 0.22f;
                    AudioManager.Sfx("ui_move", 0.6f);
                }
                if (Mathf.Abs(nav.y) < 0.3f) repeat = 0;
                var cr = choiceCursor.rectTransform;
                cr.anchorMin = new Vector2(0, 1); cr.anchorMax = new Vector2(1, 1); cr.pivot = new Vector2(0.5f, 1);
                cr.sizeDelta = new Vector2(-24, 48);
                cr.anchoredPosition = Vector2.Lerp(cr.anchoredPosition, new Vector2(0, -18 - sel * 50), Time.unscaledDeltaTime * 20f);
                for (int i = 0; i < choices.Length; i++) choiceTexts[i].color = i == sel ? UIKit.Gold : UIKit.Cream;
                if (GameInput.SubmitDown()) { AudioManager.Sfx("ui_select", 0.7f); break; }
                if (GameInput.Cancel.WasPressedThisFrame() && choices.Length > 1) { sel = choices.Length - 1; AudioManager.Sfx("ui_back", 0.7f); break; }
                yield return null;
            }
            choiceBox.gameObject.SetActive(false);
            pick(sel);
        }

        /// <summary>{word} → highlighted keyword; [red]...[/] etc. On the parchment panel the highlights are inks.</summary>
        string Format(string s)
        {
            bool parchment = Art.Sprite("dialogue_panel") != null;
            string key = parchment ? "#8A2E0C" : "#F2C46B", red = parchment ? "#B3261E" : "#FF6A5A", blue = parchment ? "#1F4E9A" : "#78B8FF", green = parchment ? "#2E6B22" : "#8EE07A";
            s = s.Replace("{", $"<color={key}>").Replace("}", "</color>");
            if (parchment) s = s.Replace("#F2C46B", key);
            s = s.Replace("[red]", $"<color={red}>").Replace("[blue]", $"<color={blue}>").Replace("[green]", $"<color={green}>").Replace("[/]", "</color>");
            s = s.Replace("@A", GameInput.Glyph("A")).Replace("@B", GameInput.Glyph("B")).Replace("@LT", GameInput.Glyph("LT")).Replace("@RT", GameInput.Glyph("RT"))
                 .Replace("@X", GameInput.Glyph("X")).Replace("@Y", GameInput.Glyph("Y")).Replace("@RB", GameInput.Glyph("RB")).Replace("@LB", GameInput.Glyph("LB"))
                 .Replace("@START", GameInput.Glyph("Start"));
            return s;
        }
    }
}
