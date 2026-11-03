using System.Collections.Generic;
using UnityEngine;

namespace Elderglen
{
    /// <summary>Anything the A button can act on: talk, open, check, read, climb, take.</summary>
    public abstract class Interactable : MonoBehaviour
    {
        public static readonly List<Interactable> All = new();
        public float range = 1.6f;
        public float facingCone = 75f;     // degrees either side of the hero's facing
        public int priority = 0;
        public Vector3 focusOffset = new(0, 1f, 0);

        protected virtual void OnEnable() => All.Add(this);
        protected virtual void OnDisable() => All.Remove(this);

        /// <summary>The verb shown on the A button ("Talk", "Open", "Check"...), or null when unavailable.</summary>
        public abstract string Verb(PlayerController p);
        public abstract void Interact(PlayerController p);

        public virtual Vector3 InteractPoint => transform.position;
        public Vector3 Focus => transform.position + focusOffset;

        public static Interactable Find(PlayerController p)
        {
            Interactable best = null;
            float bestScore = float.MaxValue;
            Vector3 pos = p.transform.position;
            Vector3 fwd = p.transform.forward;
            foreach (var i in All)
            {
                if (!i.isActiveAndEnabled) continue;
                Vector3 d = i.InteractPoint - pos;
                float vert = Mathf.Abs(d.y);
                d.y = 0;
                float dist = d.magnitude;
                if (dist > i.range || vert > 2.2f) continue;
                float ang = dist < 0.3f ? 0 : Vector3.Angle(fwd, d);
                if (ang > i.facingCone) continue;
                if (i.Verb(p) == null) continue;
                float score = dist + ang * 0.01f - i.priority * 10f;
                if (score < bestScore) { bestScore = score; best = i; }
            }
            return best;
        }
    }
}
