using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;

namespace Elderglen
{
    /// <summary>Crossfading clip player built on Playables: no Animator Controller assets needed.
    /// Clips come from the model's FBX (registered by name).</summary>
    public class AnimDriver
    {
        class Slot { public AnimationClipPlayable p; public string name; public float weight, target, speed; public bool loop; }

        PlayableGraph graph;
        AnimationMixerPlayable mixer;
        readonly Dictionary<string, AnimationClip> clips = new();
        Slot current;
        public string CurrentName => current?.name;
        public bool Valid => graph.IsValid();

        const int Ports = 6;
        readonly Slot[] ports = new Slot[Ports];

        public AnimDriver(Animator animator, IEnumerable<AnimationClip> clipList, string name)
        {
            foreach (var c in clipList) if (c) clips[c.name] = c;
            graph = PlayableGraph.Create(name);
            graph.SetTimeUpdateMode(DirectorUpdateMode.GameTime);
            mixer = AnimationMixerPlayable.Create(graph, Ports);
            var output = AnimationPlayableOutput.Create(graph, "out", animator);
            output.SetSourcePlayable(mixer);
            graph.Play();
        }

        public bool Has(string n) => clips.ContainsKey(n);
        public float Length(string n) => clips.TryGetValue(n, out var c) ? c.length : 0f;

        /// <summary>Crossfade to a clip. Restarts it unless restart is false and it's already the current clip.</summary>
        public bool Play(string n, float fade = 0.15f, float speed = 1f, bool restart = true)
        {
            if (!clips.TryGetValue(n, out var clip)) return false;
            if (current != null && current.name == n && !restart)
            {
                current.speed = speed;
                current.p.SetSpeed(speed);
                return true;
            }
            // a free port, or the weakest one
            int port = -1; float weakest = float.MaxValue;
            for (int i = 0; i < Ports; i++)
            {
                if (ports[i] == null) { port = i; break; }
                if (ports[i] != current && ports[i].weight < weakest) { weakest = ports[i].weight; port = i; }
            }
            if (port < 0) port = 0;
            Free(port);
            var s = new Slot { name = n, p = AnimationClipPlayable.Create(graph, clip), speed = speed, loop = clip.isLooping, target = 1f };
            s.p.SetSpeed(speed);
            s.p.SetApplyFootIK(false);
            if (!clip.isLooping) s.p.SetDuration(clip.length);
            graph.Connect(s.p, 0, mixer, port);
            foreach (var o in ports) if (o != null) o.target = 0f;
            s.target = 1f;
            bool first = current == null;
            s.weight = fade <= 0.001f || first ? 1f : 0f;
            if (fade <= 0.001f) foreach (var o in ports) if (o != null) o.weight = 0f;
            ports[port] = s;
            fadeRate = fade <= 0.001f ? 1000f : 1f / fade;
            current = s;
            return true;
        }
        float fadeRate = 6f;

        void Free(int port)
        {
            var o = ports[port];
            if (o == null) return;
            graph.Disconnect(mixer, port);
            if (o.p.IsValid()) o.p.Destroy();
            ports[port] = null;
        }

        public void SetSpeed(float speed) { if (current != null) { current.speed = speed; current.p.SetSpeed(speed); } }

        /// <summary>0..1 through the current clip (wraps for loops).</summary>
        public float Normalized
        {
            get
            {
                if (current == null) return 0;
                var c = current.p.GetAnimationClip();
                if (!c || c.length <= 0) return 0;
                float t = (float)current.p.GetTime() / c.length;
                return current.loop ? t - Mathf.Floor(t) : Mathf.Clamp01(t);
            }
        }

        public bool Finished => current != null && !current.loop && Normalized >= 0.999f;

        public void Update(float dt)
        {
            if (!graph.IsValid()) return;
            float total = 0;
            for (int i = 0; i < Ports; i++)
            {
                var s = ports[i];
                if (s == null) continue;
                s.weight = Mathf.MoveTowards(s.weight, s.target, fadeRate * dt);
                if (s.weight <= 0.0001f && s.target <= 0f && s != current) { Free(i); continue; }
                total += s.weight;
            }
            for (int i = 0; i < Ports; i++)
                mixer.SetInputWeight(i, ports[i] != null && total > 0 ? ports[i].weight / total : 0f);
        }

        public void Destroy() { if (graph.IsValid()) graph.Destroy(); }

        public string Debug()
        {
            if (!graph.IsValid()) return "graph invalid";
            var sb = new System.Text.StringBuilder();
            sb.Append($"playing={graph.IsPlaying()} outputs={graph.GetOutputCount()} inputs={mixer.GetInputCount()} clips={clips.Count} cur={current?.name}");
            for (int i = 0; i < Ports; i++)
            {
                var ip = mixer.GetInput(i);
                sb.Append($" [{i}: valid={ip.IsValid()} w={mixer.GetInputWeight(i):0.00} t={(ip.IsValid() ? ip.GetTime() : -1):0.00}]");
            }
            var o = graph.GetOutput(0);
            sb.Append($" outTarget={((AnimationPlayableOutput)o).GetTarget()}");
            return sb.ToString();
        }
    }
}
