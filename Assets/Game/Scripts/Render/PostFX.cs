using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Elderglen
{
    /// <summary>The global post-processing volume, built in code and tuned per region mood.</summary>
    public class PostFX : MonoBehaviour
    {
        public static PostFX Instance { get; private set; }
        Volume volume;
        VolumeProfile profile;
        Bloom bloom;
        ColorAdjustments color;
        Vignette vignette;
        DepthOfField dof;
        Tonemapping tone;
        WhiteBalance white;
        LiftGammaGain lgg;
        ChromaticAberration chroma;
        float dofTarget, dofAmount, hurtPulse;

        void Awake()
        {
            Instance = this;
            var go = new GameObject("PostFX");
            go.transform.SetParent(transform);
            volume = go.AddComponent<Volume>();
            volume.isGlobal = true;
            volume.priority = 10;
            profile = ScriptableObject.CreateInstance<VolumeProfile>();
            volume.sharedProfile = profile;

            tone = profile.Add<Tonemapping>(true);
            tone.mode.Override(TonemappingMode.ACES);

            bloom = profile.Add<Bloom>(true);
            bloom.threshold.Override(0.95f);
            bloom.intensity.Override(0.65f);
            bloom.scatter.Override(0.72f);
            bloom.tint.Override(new Color(1f, 0.93f, 0.82f));
            bloom.highQualityFiltering.Override(!Application.isMobilePlatform);

            color = profile.Add<ColorAdjustments>(true);
            color.postExposure.Override(0.15f);
            color.contrast.Override(12f);
            color.saturation.Override(8f);

            white = profile.Add<WhiteBalance>(true);
            white.temperature.Override(4f);

            lgg = profile.Add<LiftGammaGain>(true);
            lgg.lift.Override(new Vector4(1.0f, 0.99f, 1.02f, 0.0f));
            lgg.gain.Override(new Vector4(1.02f, 1.0f, 0.97f, 0.0f));

            vignette = profile.Add<Vignette>(true);
            vignette.intensity.Override(0.24f);
            vignette.smoothness.Override(0.45f);
            vignette.color.Override(new Color(0.08f, 0.05f, 0.03f));

            dof = profile.Add<DepthOfField>(true);
            dof.mode.Override(DepthOfFieldMode.Gaussian);
            dof.gaussianStart.Override(8f);
            dof.gaussianEnd.Override(30f);
            dof.gaussianMaxRadius.Override(1.2f);
            dof.highQualitySampling.Override(true);
            dof.active = false;

            chroma = profile.Add<ChromaticAberration>(true);
            chroma.intensity.Override(0f);
        }

        public void ApplyMood(LightingMood m)
        {
            bloom.intensity.Override(m.bloom);
            color.saturation.Override(m.saturation);
            color.contrast.Override(m.contrast);
            color.postExposure.Override(m.exposure);
            vignette.intensity.Override(m.vignette);
            lgg.lift.Override(new Vector4(m.lift.r, m.lift.g, m.lift.b, 0f));
            lgg.gain.Override(new Vector4(m.gain.r, m.gain.g, m.gain.b, 0f));
        }

        /// <summary>Soft background blur for dialogue close-ups and menus. focus: distance in metres kept sharp.</summary>
        public void Focus(bool on, float focus = 4f)
        {
            dofTarget = on ? 1f : 0f;
            dof.gaussianStart.Override(focus + 1.5f);
            dof.gaussianEnd.Override(focus + 14f);
        }

        public void HurtPulse() => hurtPulse = 1f;

        void Update()
        {
            dofAmount = Mathf.MoveTowards(dofAmount, dofTarget, Time.unscaledDeltaTime * 3f);
            dof.active = dofAmount > 0.01f && Settings.Quality >= 1;
            dof.gaussianMaxRadius.Override(Mathf.Lerp(0.1f, 1.3f, dofAmount));
            hurtPulse = Mathf.MoveTowards(hurtPulse, 0, Time.unscaledDeltaTime * 2.5f);
            chroma.intensity.Override(hurtPulse * 0.6f);
            float low = 0;
            if (Game.Save != null && Game.Instance.Mode == GameMode.Playing && Game.Save.health <= 4)
                low = 0.08f + 0.06f * Mathf.Sin(Time.unscaledTime * 6f);
            vignette.color.Override(Color.Lerp(new Color(0.08f, 0.05f, 0.03f), new Color(0.5f, 0.02f, 0.02f), hurtPulse * 0.7f + low * 4f));
            vignette.intensity.Override(Mathf.Max(WorldLighting.Instance ? WorldLighting.Instance.Mood.vignette : 0.24f, 0.24f + hurtPulse * 0.2f + low));
        }
    }
}
