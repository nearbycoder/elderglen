using UnityEngine;

namespace Elderglen
{
    public class NPC : Interactable
    {
        public string id;          // Ysolde, Tamsin, Pell, Kit, Bram, Lia
        public string displayName;
        public string loopAnim;    // personality loop
        AnimDriver anim;
        Quaternion homeRot;
        float facePlayer;
        float idleSwap;
        Transform model;
        Transform placeholderHead;
        public bool talking;

        public static NPC Create(Transform parent, string id, string displayName, Vector3 pos, float yaw, string loop = null, Color? tint = null)
        {
            var root = new GameObject("NPC_" + id);
            root.transform.SetParent(parent, false);
            root.transform.SetPositionAndRotation(pos, Quaternion.Euler(0, yaw, 0));
            var n = root.AddComponent<NPC>();
            n.id = id; n.displayName = displayName; n.loopAnim = loop;
            n.homeRot = root.transform.rotation;
            n.range = 2.2f;
            n.priority = 1;
            n.focusOffset = new Vector3(0, 1.5f, 0);
            var m = Art.Spawn(id, root.transform);
            if (m)
            {
                n.model = m.transform;
                foreach (var c in m.GetComponentsInChildren<Collider>()) Destroy(c);
                var animator = m.GetComponentInChildren<Animator>() ?? m.AddComponent<Animator>();
                animator.applyRootMotion = false;
                n.anim = new AnimDriver(animator, Art.Clips(id), id);
                n.anim.Play(loop != null && n.anim.Has(loop) ? loop : "idle", 0f);
                // personal props: staff, axe, practice sword
                string prop = id switch { "Ysolde" => "YsoldeStaff", "Bram" => "BramAxe", "Kit" => "PracticeSword", _ => null };
                string sockName = id == "Kit" ? "socket_back" : "socket_weapon";
                var sock = prop != null ? Kit.Find(m.transform, sockName) : null;
                if (sock)
                {
                    var pg = Art.Spawn(prop, sock);
                    if (pg)
                    {
                        pg.transform.localPosition = Vector3.zero;   // keep the import rotation: it carries the prop's axis conversion
                        foreach (var c in pg.GetComponentsInChildren<Collider>()) Destroy(c);
                        if (id == "Ysolde")
                        {
                            var sl = Kit.Find(pg.transform, "socket_light");
                            if (sl) { var lg = Fx.Glow(sl, new Color(0.6f, 1f, 0.6f), 0.25f, 3f); }
                        }
                    }
                }
                foreach (var smr in m.GetComponentsInChildren<SkinnedMeshRenderer>()) smr.updateWhenOffscreen = true;
            }
            else n.BuildPlaceholder(tint ?? new Color(0.6f, 0.4f, 0.3f));
            var col = root.AddComponent<CapsuleCollider>();
            col.radius = 0.35f; col.height = 1.7f; col.center = new Vector3(0, 0.85f, 0);
            var tg = root.AddComponent<Targetable>();
            tg.kind = TargetKind.Person; tg.offset = new Vector3(0, 1.55f, 0); tg.range = 10f;
            return n;
        }

        void BuildPlaceholder(Color tint)
        {
            var mat = Art.Mat("Cloth");
            var root = new GameObject("Placeholder").transform;
            root.SetParent(transform, false);
            model = root;
            var mpb = new MaterialPropertyBlock();
            var body = Prim.Mesh(root, new MeshBuilder().Cylinder(Vector3.zero, 0.3f, 1.15f, 16, 0.2f), Art.Mat("Cloth"));
            mpb.SetColor("_BaseColor", tint);
            body.GetComponent<Renderer>().SetPropertyBlock(mpb);
            var head = new GameObject("head").transform; head.SetParent(root, false); head.localPosition = new Vector3(0, 1.38f, 0);
            Prim.Sphere(head, Vector3.zero, 0.19f, Art.Mat("Skin"));
            Prim.Mesh(head, new MeshBuilder().Sphere(new Vector3(0, 0.06f, -0.02f), new Vector3(0.2f, 0.17f, 0.2f)), Art.Mat("Hair"));
            placeholderHead = head;
        }

        public override string Verb(PlayerController p) => talking ? null : "Talk";

        public override void Interact(PlayerController p)
        {
            talking = true;
            p.FaceTowards(transform.position);
            facePlayer = 1f;
            if (anim != null && anim.Has("talk")) anim.Play("talk", 0.2f);
            Story.Talk(this, p, () =>
            {
                talking = false;
                if (anim != null) anim.Play(loopAnim != null && anim.Has(loopAnim) ? loopAnim : "idle", 0.3f);
            });
        }

        void Update()
        {
            anim?.Update(Time.deltaTime);
            var p = Game.Instance ? Game.Instance.Player : null;
            bool near = p && Vector3.Distance(p.transform.position, transform.position) < 4f;
            facePlayer = Mathf.MoveTowards(facePlayer, talking || near ? 1f : 0f, Time.deltaTime * 1.5f);
            if (p)
            {
                Vector3 d = p.transform.position - transform.position; d.y = 0;
                var look = d.sqrMagnitude > 0.01f ? Quaternion.LookRotation(d) : homeRot;
                transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.Slerp(homeRot, look, talking ? 1f : facePlayer * 0.85f), Time.deltaTime * 4f);
            }
            if (placeholderHead) placeholderHead.localPosition = new Vector3(0, 1.38f + Mathf.Sin(Time.time * 2f + id.Length) * 0.01f, 0);
            if (anim != null && !talking)
            {
                idleSwap -= Time.deltaTime;
                if (idleSwap <= 0)
                {
                    idleSwap = Random.Range(6f, 12f);
                    if (anim.Has("idle_2") && Random.value < 0.4f && anim.CurrentName != "idle_2") anim.Play("idle_2", 0.4f);
                    else anim.Play(loopAnim != null && anim.Has(loopAnim) ? loopAnim : "idle", 0.4f, 1f, false);
                }
            }
        }

        void OnDestroy() => anim?.Destroy();
    }

    /// <summary>The Reed Pipe's songs and what they do.</summary>
    public static class Songbook
    {
        public static string Title(string id) => id switch { "song_dawn" => "Song of Dawn", "song_warden_lullaby" => "Warden's Lullaby", _ => id };

        public static void Perform(string song, PlayerController p)
        {
            Game.Instance.StartCoroutine(PerformRoutine(song, p));
        }

        static System.Collections.IEnumerator PerformRoutine(string song, PlayerController p)
        {
            var g = Game.Instance;
            g.SetMode(GameMode.Cutscene);
            p.StartBusy(99f, "play_pipe");
            AudioManager.Instance.Jingle(song);
            float wait = Mathf.Max(2.5f, AudioManager.Instance.JingleRemaining);
            yield return new WaitForSeconds(Mathf.Min(wait, 8f));
            p.EndBusy();
            g.SetMode(GameMode.Playing);
            switch (song)
            {
                case "song_dawn":
                    if (g.CurrentRegion != null && g.CurrentRegion.Mood.outdoor && g.CurrentRegion.Mood.fixedTime < 0)
                    {
                        yield return UIRoot.Instance.Fade(1f, 0.8f, Color.white);
                        var s = Game.Save;
                        s.timeOfDay = WorldLighting.Instance.IsNight ? 0.27f : 0.79f;
                        yield return new WaitForSeconds(0.3f);
                        yield return UIRoot.Instance.Fade(0f, 1.2f, Color.white);
                        UIRoot.Instance.Hud.Toast(WorldLighting.Instance.IsNight ? "Night falls over the land." : "A new day dawns.");
                    }
                    else UIRoot.Instance.Hud.Toast("The notes echo... but nothing changes here.");
                    break;
                case "song_warden_lullaby":
                    g.CurrentRegion?.OnSong(song, p);
                    break;
            }
        }
    }
}
