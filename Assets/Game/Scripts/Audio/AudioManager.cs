using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    /// <summary>Music (crossfaded), jingles (duck the music), ambience beds and pooled SFX.</summary>
    public class AudioManager : MonoBehaviour
    {
        public static AudioManager Instance { get; private set; }

        AudioSource musicA, musicB, jingle, ambA, ambB;
        bool musicOnA = true, ambOnA = true;
        string musicId, ambId;
        float duck = 1f, duckTarget = 1f;
        readonly List<AudioSource> pool = new();
        int poolNext;
        float musicFade = 1f;

        void Awake()
        {
            Instance = this;
            musicA = Src("MusicA", true); musicB = Src("MusicB", true);
            ambA = Src("AmbA", true); ambB = Src("AmbB", true);
            jingle = Src("Jingle", false);
            for (int i = 0; i < 24; i++) pool.Add(Src("Sfx" + i, false));
            gameObject.AddComponent<AudioListener>().enabled = false; // the camera owns the listener
        }

        AudioSource Src(string n, bool loop)
        {
            var go = new GameObject(n);
            go.transform.SetParent(transform);
            var s = go.AddComponent<AudioSource>();
            s.loop = loop;
            s.playOnAwake = false;
            s.spatialBlend = 0;
            return s;
        }

        void Update()
        {
            duck = Mathf.MoveTowards(duck, duckTarget, Time.unscaledDeltaTime * (duckTarget < duck ? 6f : 0.8f));
            if (duckTarget < 1f && !jingle.isPlaying) duckTarget = 1f;
            float mv = Settings.MusicVolume * duck;
            float k = Time.unscaledDeltaTime / Mathf.Max(0.05f, musicFade);
            Fade(musicA, musicOnA ? mv : 0f, k);
            Fade(musicB, musicOnA ? 0f : mv, k);
            float av = Settings.SfxVolume * 0.7f;
            Fade(ambA, ambOnA ? av : 0f, Time.unscaledDeltaTime * 0.5f);
            Fade(ambB, ambOnA ? 0f : av, Time.unscaledDeltaTime * 0.5f);
            jingle.volume = Settings.MusicVolume;
        }

        static void Fade(AudioSource s, float target, float k)
        {
            s.volume = Mathf.MoveTowards(s.volume, target, k);
            if (s.volume <= 0.001f && target <= 0f && s.isPlaying) s.Stop();
        }

        public void PlayMusic(string id, float fade = 1.2f)
        {
            if (id == musicId) return;
            musicId = id;
            musicFade = fade;
            musicOnA = !musicOnA;
            var s = musicOnA ? musicA : musicB;
            var clip = string.IsNullOrEmpty(id) ? null : Art.Sound(id);
            s.Stop();
            if (clip)
            {
                s.clip = clip;
                s.volume = 0;
                s.Play();
            }
        }

        public void PlayAmbience(string id)
        {
            if (id == ambId) return;
            ambId = id;
            ambOnA = !ambOnA;
            var s = ambOnA ? ambA : ambB;
            var clip = string.IsNullOrEmpty(id) ? null : Art.Sound(id);
            s.Stop();
            if (clip) { s.clip = clip; s.volume = 0; s.Play(); }
        }

        /// <summary>A jingle: ducks the music under it, then the music swells back.</summary>
        public void Jingle(string id, bool duckMusic = true)
        {
            var c = Art.Sound(id);
            if (!c) return;
            jingle.Stop();
            jingle.clip = c;
            jingle.Play();
            if (duckMusic) duckTarget = 0.0f;
        }

        public float JingleRemaining => jingle.isPlaying && jingle.clip ? jingle.clip.length - jingle.time : 0f;

        /// <summary>A 2D sound effect.</summary>
        public AudioSource Play(string id, float volume = 1f, float pitch = 1f, float pitchJitter = 0.04f)
        {
            var c = Art.Sound(id);
            if (!c) return null;
            var s = Next();
            s.transform.position = Vector3.zero;
            s.spatialBlend = 0;
            s.clip = c;
            s.volume = volume * Settings.SfxVolume;
            s.pitch = pitch * (1 + Random.Range(-pitchJitter, pitchJitter));
            s.loop = false;
            s.Play();
            return s;
        }

        /// <summary>A positional sound effect.</summary>
        public AudioSource PlayAt(string id, Vector3 pos, float volume = 1f, float pitch = 1f, float maxDistance = 40f)
        {
            var c = Art.Sound(id);
            if (!c) return null;
            var s = Next();
            s.transform.position = pos;
            s.spatialBlend = 0.85f;
            s.rolloffMode = AudioRolloffMode.Linear;
            s.minDistance = 3f;
            s.maxDistance = maxDistance;
            s.dopplerLevel = 0;
            s.clip = c;
            s.volume = volume * Settings.SfxVolume;
            s.pitch = pitch * (1 + Random.Range(-0.05f, 0.05f));
            s.loop = false;
            s.Play();
            return s;
        }

        /// <summary>Fade a playing source out (pipe notes released).</summary>
        public void FadeOut(AudioSource s, float seconds = 0.15f) { if (s && s.isPlaying) StartCoroutine(FadeRoutine(s, seconds)); }

        System.Collections.IEnumerator FadeRoutine(AudioSource s, float seconds)
        {
            float v0 = s.volume, t = 0;
            var clip = s.clip;
            while (t < seconds && s && s.clip == clip) { t += Time.unscaledDeltaTime; s.volume = v0 * (1 - t / seconds); yield return null; }
            if (s && s.clip == clip) s.Stop();
        }

        AudioSource Next()
        {
            for (int i = 0; i < pool.Count; i++)
            {
                var s = pool[(poolNext + i) % pool.Count];
                if (!s.isPlaying) { poolNext = (poolNext + i + 1) % pool.Count; return s; }
            }
            var r = pool[poolNext];
            poolNext = (poolNext + 1) % pool.Count;
            return r;
        }

        public static void Sfx(string id, float volume = 1f, float pitch = 1f) => Instance?.Play(id, volume, pitch);
        public static void SfxAt(string id, Vector3 p, float volume = 1f, float pitch = 1f) => Instance?.PlayAt(id, p, volume, pitch);
    }
}
