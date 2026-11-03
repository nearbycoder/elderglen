using UnityEngine;
using UnityEngine.Rendering;

namespace Elderglen
{
    /// <summary>One moment of the sky. Keyed over the day; regions tint and override.</summary>
    public struct SkyKey
    {
        public float t;
        public Color zenith, horizon, sun, ambSky, ambEquator, ambGround, fog;
        public float sunIntensity, fogDensity;
        public SkyKey(float t, string zen, string hor, string sun, float sunI, string aSky, string aEq, string aGr, string fog, float fogD)
        {
            this.t = t; zenith = C(zen); horizon = C(hor); this.sun = C(sun); sunIntensity = sunI;
            ambSky = C(aSky); ambEquator = C(aEq); ambGround = C(aGr); this.fog = C(fog); fogDensity = fogD;
        }
        static Color C(string h) { ColorUtility.TryParseHtmlString(h, out var c); return c; }

        public static SkyKey Lerp(SkyKey a, SkyKey b, float k)
        {
            return new SkyKey
            {
                t = Mathf.Lerp(a.t, b.t, k),
                zenith = Color.Lerp(a.zenith, b.zenith, k), horizon = Color.Lerp(a.horizon, b.horizon, k),
                sun = Color.Lerp(a.sun, b.sun, k), sunIntensity = Mathf.Lerp(a.sunIntensity, b.sunIntensity, k),
                ambSky = Color.Lerp(a.ambSky, b.ambSky, k), ambEquator = Color.Lerp(a.ambEquator, b.ambEquator, k),
                ambGround = Color.Lerp(a.ambGround, b.ambGround, k), fog = Color.Lerp(a.fog, b.fog, k),
                fogDensity = Mathf.Lerp(a.fogDensity, b.fogDensity, k),
            };
        }
    }

    /// <summary>Region lighting mood.</summary>
    public class LightingMood
    {
        public bool outdoor = true;
        public bool timeFlows;              // only the field advances the clock
        public float fixedTime = -1;        // >= 0 pins the time of day in this region
        public float fogMul = 1f, fogHeight = 0f, fogFalloff = 0.08f, fogStart = 8f, fogMax = 0.92f;
        public Color tint = Color.white;    // multiplies the sun and ambient
        public Color fogTint = Color.white;
        public float ambientMul = 1f, sunMul = 1f, shadowStrength = 0.92f;
        public float cloudCover = 0.45f;
        public float wind = 1f;
        public float bloom = 0.65f, saturation = 8f, contrast = 12f, exposure = 0.15f, vignette = 0.24f;
        public float clouds = 0.32f;        // cloud shadow strength on the land (outdoors)
        // colour grading: shadows (lift) and highlights (gain) tints, 1 = neutral
        public Color lift = new(1.0f, 0.99f, 1.02f), gain = new(1.02f, 1.0f, 0.97f);
        // indoor
        public Color indoorAmbientSky = new(0.32f, 0.3f, 0.26f), indoorAmbientGround = new(0.12f, 0.1f, 0.08f), indoorFog = new(0.08f, 0.07f, 0.06f);
        public float indoorFogDensity = 0.02f;
        public Vector3 indoorKeyDir = new(40, -30, 0);
        public Color indoorKey = new(0.35f, 0.3f, 0.25f);
    }

    public class WorldLighting : MonoBehaviour
    {
        public static WorldLighting Instance { get; private set; }
        public Light Sun { get; private set; }
        public float TimeOfDay => Game.Save != null ? Game.Save.timeOfDay : 0.4f;
        public bool IsNight => TimeOfDay < 0.23f || TimeOfDay > 0.79f;
        public float DayMinutes = 12f;      // real minutes per game day
        public LightingMood Mood { get; private set; } = new LightingMood();

        Material sky;
        ReflectionProbe probe;
        float probeTimer;
        Vector2 windDir = new(0.8f, 0.6f);
        bool wasNight;

        static readonly int ID_Wind = Shader.PropertyToID("_EGWind"), ID_Player = Shader.PropertyToID("_EGPlayerPos"),
            ID_FogColor = Shader.PropertyToID("_EGFogColor"), ID_FogParams = Shader.PropertyToID("_EGFogParams"),
            ID_SunDir = Shader.PropertyToID("_EGSunDir"), ID_SunColor = Shader.PropertyToID("_EGSunColor"), ID_Clouds = Shader.PropertyToID("_EGClouds");

        // keys over the day (t: 0 midnight, 0.25 sunrise, 0.5 noon, 0.75 sunset)
        static readonly SkyKey[] Keys =
        {
            new(0.00f, "#07102a", "#1d2c4e", "#b4c2ee", 0.62f, "#46598e", "#374672", "#262e48", "#1d2b48", 0.010f),
            new(0.20f, "#0d1838", "#30395c", "#aeb8e2", 0.5f, "#445282", "#344066", "#222a3c", "#2e3858", 0.012f),
            new(0.25f, "#3a5a92", "#f2a36b", "#ffb888", 1.05f, "#6d7fa6", "#b08e7c", "#3e3630", "#e8a57a", 0.014f),
            new(0.32f, "#4f86cf", "#cfe0ee", "#ffe2b8", 2.20f, "#8fb2dd", "#a9b9b8", "#4f4a38", "#b9cde0", 0.010f),
            new(0.50f, "#3f7fd6", "#bcd8f0", "#fff3dd", 2.70f, "#9cc0ec", "#b9c7c4", "#575238", "#b8d0e6", 0.008f),
            new(0.68f, "#477ccc", "#e8d6b8", "#ffdcaa", 2.30f, "#93b0d8", "#c0b49a", "#554a35", "#d6cdb6", 0.010f),
            new(0.75f, "#36477e", "#ffa472", "#ffc49a", 0.9f, "#7878a8", "#ac8e80", "#4a3c3e", "#f0a878", 0.014f),
            new(0.80f, "#18204a", "#5a4068", "#a8a8dc", 0.46f, "#464f7e", "#423c5e", "#22202e", "#40385c", 0.012f),
            new(1.00f, "#07102a", "#1d2c4e", "#b4c2ee", 0.62f, "#46598e", "#374672", "#262e48", "#1d2b48", 0.010f),
        };

        void Awake()
        {
            Instance = this;
            var sunGo = new GameObject("Sun");
            sunGo.transform.SetParent(transform);
            Sun = sunGo.AddComponent<Light>();
            Sun.type = LightType.Directional;
            Sun.shadows = LightShadows.Soft;
            Sun.shadowStrength = 0.92f;
            Sun.shadowBias = 0.04f;
            Sun.shadowNormalBias = 0.35f;
            RenderSettings.sun = Sun;

            sky = Art.Mat("Sky");
            if (sky) RenderSettings.skybox = sky;
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.fog = false;
            RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom;

            var pgo = new GameObject("SkyProbe");
            pgo.transform.SetParent(transform);
            probe = pgo.AddComponent<ReflectionProbe>();
            probe.mode = ReflectionProbeMode.Realtime;
            probe.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
            probe.timeSlicingMode = ReflectionProbeTimeSlicingMode.IndividualFaces;
            probe.size = new Vector3(4000, 4000, 4000);
            probe.resolution = Application.isMobilePlatform ? 64 : 128;
            probe.clearFlags = ReflectionProbeClearFlags.Skybox;
            probe.cullingMask = 0; // sky only: cheap, still gives the water and metal a sky to reflect
            probe.importance = 0;
        }

        public void ApplyRegion(Region r)
        {
            Mood = r != null ? r.Mood : new LightingMood();
            if (Mood.fixedTime >= 0 && Game.Save != null) Game.Save.timeOfDay = Mood.fixedTime;
            PostFX.Instance?.ApplyMood(Mood);
            Apply(true);
            // indoors the reflections must not be of a bright sky (it glows on wet stone at grazing angles)
            probe.clearFlags = Mood.outdoor ? ReflectionProbeClearFlags.Skybox : ReflectionProbeClearFlags.SolidColor;
            probe.backgroundColor = Mood.indoorFog * 1.4f;
            probe.RenderProbe();
        }

        void Update()
        {
            if (Game.Instance && Game.Instance.Mode == GameMode.Playing && Mood.timeFlows && Game.Save != null)
            {
                Game.Save.timeOfDay = Mathf.Repeat(Game.Save.timeOfDay + Time.deltaTime / (DayMinutes * 60f), 1f);
            }
            Apply(false);
            probeTimer -= Time.unscaledDeltaTime;
            if (probeTimer <= 0 && Mood.outdoor) { probeTimer = 2f; probe.RenderProbe(); }

            bool n = IsNight;
            if (n != wasNight && Mood.outdoor) { wasNight = n; Game.Instance?.CurrentRegion?.OnDayNightChanged(n); }
        }

        public static SkyKey Sample(float t)
        {
            for (int i = 0; i < Keys.Length - 1; i++)
            {
                if (t >= Keys[i].t && t <= Keys[i + 1].t)
                    return SkyKey.Lerp(Keys[i], Keys[i + 1], Mathf.SmoothStep(0, 1, Mathf.InverseLerp(Keys[i].t, Keys[i + 1].t, t)));
            }
            return Keys[0];
        }

        void Apply(bool snap)
        {
            var m = Mood;
            float t = TimeOfDay;
            var k = Sample(t);
            Vector3 toSun, sunDirWorld;
            float night = 0;

            if (m.outdoor)
            {
                // sun arcs east -> west; at night the light becomes moonlight from the opposite arc
                float ang = (t - 0.25f) * 360f;
                sunDirWorld = Quaternion.Euler(0, -35, 0) * new Vector3(0.0f, Mathf.Sin(ang * Mathf.Deg2Rad), -Mathf.Cos(ang * Mathf.Deg2Rad));
                sunDirWorld = (sunDirWorld + new Vector3(0.25f, 0, 0.1f)).normalized;
                night = Mathf.Clamp01(Mathf.InverseLerp(0.02f, -0.12f, sunDirWorld.y));
                Vector3 lightTo = night > 0.5f ? new Vector3(-sunDirWorld.x, Mathf.Max(0.35f, -sunDirWorld.y), -sunDirWorld.z).normalized : sunDirWorld;
                // keep the light a little above the horizon so shadows never get absurdly long
                if (lightTo.y < 0.12f) { lightTo.y = 0.12f; lightTo.Normalize(); }
                toSun = lightTo;
                Sun.transform.rotation = Quaternion.LookRotation(-toSun);
                Sun.color = k.sun * m.tint;
                Sun.intensity = k.sunIntensity * m.sunMul;
                Sun.shadowStrength = m.shadowStrength * Mathf.Lerp(1f, 0.45f, night);
                Sun.enabled = true;
                Sun.shadows = LightShadows.Soft;
                RenderSettings.ambientMode = AmbientMode.Trilight;
                RenderSettings.ambientSkyColor = k.ambSky * m.tint * m.ambientMul;
                RenderSettings.ambientEquatorColor = k.ambEquator * m.tint * m.ambientMul;
                RenderSettings.ambientGroundColor = k.ambGround * m.tint * m.ambientMul;
                if (sky)
                {
                    sky.SetVector("_SkyZenith", k.zenith);
                    sky.SetVector("_SkyHorizon", k.horizon);
                    sky.SetVector("_SkyGround", k.ambGround * 0.6f);
                    sky.SetVector("_SkyMoonDir", new Vector4(-sunDirWorld.x, Mathf.Abs(sunDirWorld.y) * 0.8f + 0.25f, -sunDirWorld.z, night));
                    sky.SetVector("_SkyClouds", new Vector4(m.cloudCover, Mathf.Lerp(1.0f, 0.25f, night), 0.006f, 2.2f));
                    sky.SetVector("_SkyCloudColor", Color.Lerp(Color.Lerp(Color.white, k.sun, 0.35f), new Color(0.3f, 0.34f, 0.45f), night));
                    sky.SetVector("_SkyCloudShade", Color.Lerp(k.horizon * 0.75f + new Color(0.1f, 0.1f, 0.12f), new Color(0.08f, 0.1f, 0.16f), night));
                    RenderSettings.skybox = sky;
                }
                Shader.SetGlobalVector(ID_SunDir, new Vector4(sunDirWorld.x, sunDirWorld.y, sunDirWorld.z, 0.75f * (1 - night)));
                Shader.SetGlobalVector(ID_SunColor, (Vector4)(k.sun * 1.1f));
                Color fog = k.fog * m.fogTint;
                fog.a = m.fogMax;
                Shader.SetGlobalVector(ID_FogColor, fog);
                Shader.SetGlobalVector(ID_FogParams, new Vector4(k.fogDensity * m.fogMul, m.fogFalloff, m.fogHeight, m.fogStart));
                // drifting cloud shadows: more cover, more shadow; none at night (the moon is too faint to cast them)
                Shader.SetGlobalVector(ID_Clouds, new Vector4(m.clouds * Mathf.Clamp01(m.cloudCover * 1.6f) * (1 - night), 0.0045f, 0.5f, 0.56f - m.cloudCover * 0.12f));
            }
            else
            {
                toSun = -(Quaternion.Euler(m.indoorKeyDir) * Vector3.forward);
                Sun.transform.rotation = Quaternion.Euler(m.indoorKeyDir);
                Sun.color = m.indoorKey;
                Sun.intensity = 1f;
                Sun.shadowStrength = 0.75f;
                Sun.shadows = LightShadows.None;
                RenderSettings.ambientMode = AmbientMode.Trilight;
                RenderSettings.ambientSkyColor = m.indoorAmbientSky;
                RenderSettings.ambientEquatorColor = Color.Lerp(m.indoorAmbientSky, m.indoorAmbientGround, 0.5f);
                RenderSettings.ambientGroundColor = m.indoorAmbientGround;
                Color fog = m.indoorFog; fog.a = m.fogMax;
                Shader.SetGlobalVector(ID_FogColor, fog);
                Shader.SetGlobalVector(ID_FogParams, new Vector4(m.indoorFogDensity, 0.02f, -50f, m.fogStart));
                Shader.SetGlobalVector(ID_SunDir, new Vector4(0, -1, 0, 0));
                Shader.SetGlobalVector(ID_SunColor, Color.black);
                Shader.SetGlobalVector(ID_Clouds, Vector4.zero);
            }

            // wind wanders slowly
            float wt = Time.time * 0.05f;
            windDir = new Vector2(Mathf.Cos(0.6f + Mathf.Sin(wt) * 0.5f), Mathf.Sin(0.6f + Mathf.Sin(wt) * 0.5f));
            Shader.SetGlobalVector(ID_Wind, new Vector4(windDir.x, windDir.y, 0.55f * m.wind, 1.6f));

            var p = Game.Instance && Game.Instance.Player ? Game.Instance.Player.transform.position : new Vector3(0, -999, 0);
            Shader.SetGlobalVector(ID_Player, new Vector4(p.x, p.y, p.z, 1.1f));
        }
    }
}
