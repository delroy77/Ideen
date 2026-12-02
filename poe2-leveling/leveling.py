"""PoE 2 leveling guide from any Path of Building build.

Usage:
  py leveling.py <build> [--lang de|en] [--out DIR] [--helpers 4] [--order "Notable A,Notable B"]
                 [--tree-version 0_5] [--title "..."]
  <build>  pobb.in / pobarchives.com / maxroll.gg PoB link, pastebin link, a PoB code, or a file (.txt code / .xml)

Writes to out/<slug>/ (or --out):
  guide.html       standalone page (fetches treedata.json next to it): route, gems per act, passive tree with path
  treedata.json    tree positions, edges, route steps, ascendancy
  pob_leveling.txt PoB import code: one tree per act + the original tree
  summary.json     everything the page shows, for checking
Data comes from Path of Building (tree, gems, quest rewards, cached in cache/) plus config.json (acts, trials, uncut gem drops).
"""
import argparse, base64, heapq, json, math, os, re, sys, urllib.request, zlib, xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
UA = {"User-Agent": "Mozilla/5.0"}

# ---------- loading ----------
def fetch(url, binary=False):
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
    return data if binary else data.decode("utf-8", "replace")

def cached(name, url):
    os.makedirs(os.path.join(HERE, "cache"), exist_ok=True)
    p = os.path.join(HERE, "cache", name)
    if not os.path.exists(p):
        open(p, "wb").write(fetch(url, binary=True))
    return open(p, encoding="utf-8").read()

LINKS = [(r"pobb\.in/([\w-]+)", "https://pobb.in/{}/raw"),
         (r"pobarchives\.com/build/([\w-]+)", "https://pobarchives.com/build/{}/raw"),
         (r"maxroll\.gg/poe2?/pob/([\w-]+)", "https://maxroll.gg/poe/api/pob/{}"),
         (r"pastebin\.com/(?:raw/)?(\w+)", "https://pastebin.com/raw/{}")]

def decode(code):
    code = re.sub(r"\s", "", code)
    return zlib.decompress(base64.urlsafe_b64decode(code + "=" * (-len(code) % 4))).decode("utf-8", "replace")

def load_build(src):
    if os.path.exists(src):
        txt = open(src, encoding="utf-8").read()
        return txt if txt.lstrip().startswith("<") else decode(txt)
    for rx, raw in LINKS:
        m = re.search(rx, src)
        if m:
            return decode(fetch(raw.format(m.group(1))).strip())
    return decode(src)

def parse_build(xml):
    root = ET.fromstring(xml)
    b = root.find("Build").attrib
    tree = root.find("Tree")
    specs = tree.findall("Spec")
    spec = specs[int(tree.get("activeSpec", "1")) - 1] if specs else None
    nodes = [int(i) for i in spec.get("nodes", "").split(",") if i]
    ws = {}
    for k in ("WeaponSet1", "WeaponSet2"):
        e = spec.find(k)
        ws[k] = {int(i) for i in (e.get("nodes", "") if e is not None else "").split(",") if i}
    groups = []
    for sk in root.iter("Skill"):
        gems = [g.attrib for g in sk.findall("Gem") if g.get("nameSpec")]
        if gems and sk.get("enabled", "true") == "true":
            groups.append({"slot": sk.get("slot", ""), "label": sk.get("label", ""),
                           "gems": [{"name": g["nameSpec"], "level": g.get("level"), "on": g.get("enabled", "true") == "true"} for g in gems]})
    items = {i.get("id"): [l.strip() for l in (i.text or "").strip().splitlines() if l.strip()] for i in root.iter("Item")}
    gear = []
    for s in root.iter("Slot"):
        it = items.get(s.get("itemId"))
        if it and s.get("itemId") != "0" and "Socket" not in s.get("name", "") and "Jewel" not in s.get("name", ""):
            rar = it[0].replace("Rarity: ", "") if it[0].startswith("Rarity") else ""
            gear.append({"slot": s.get("name"), "rarity": rar.title(), "name": it[1] if len(it) > 1 else "", "base": it[2] if len(it) > 2 else ""})
    return {"class": b.get("className"), "asc": b.get("ascendClassName"), "level": int(b.get("level", 1) or 1),
            "treeVersion": spec.get("treeVersion"), "spec": spec, "nodes": nodes, "ws": ws,
            "main": int(b.get("mainSocketGroup", 1) or 1), "groups": groups, "gear": gear, "root": root}

def parse_gems():
    s = cached("Gems.lua", CFG["pob_repo"] + "/Data/Gems.lua")
    out = {}
    for blk in re.findall(r'\["Metadata/Items/Gems?/[^"]+"\] = \{(.*?)\n\t\},', s, re.S):
        name = re.search(r'\bname = "([^"]+)"', blk)
        if not name:
            continue
        tags = set(re.findall(r"(\w+) = true", blk.split("tags = {", 1)[1].split("}", 1)[0])) if "tags = {" in blk else set()
        g = lambda k: (re.search(r'\b%s = "?([^",\n]+)"?' % k, blk) or [None, ""])[1]
        out.setdefault(name.group(1), {"tier": int(g("Tier") or 0), "type": g("gemType"), "tags": tags,
                                       "weapon": g("weaponRequirements"), "str": int(g("reqStr") or 0),
                                       "dex": int(g("reqDex") or 0), "int": int(g("reqInt") or 0)})
    return out

def parse_quests():
    s = cached("QuestRewards.lua", CFG["pob_repo"] + "/Data/QuestRewards.lua")
    q = []
    for blk in re.findall(r"\{(.*?)\}", s, re.S):
        kv = dict(re.findall(r'\["(\w+)"\]\s*=\s*"?([^",\n]*)"?', blk))
        if kv.get("AreaLevel"):
            q.append({"act": kv.get("Act"), "area": int(kv["AreaLevel"]), "info": kv.get("Info"), "stat": kv.get("Stat", ""),
                      "ws": int(kv.get("questPoints") or 0)})
    return q

# ---------- tree ----------
class Tree:
    def __init__(self, version):
        t = json.loads(cached(f"tree_{version}.json", CFG["pob_repo"] + f"/TreeData/{version}/tree.json"))
        self.N = {int(k): v for k, v in t["nodes"].items() if "group" in v}
        G, C = t["groups"], t["constants"]
        self.pos = {}
        for k, v in self.N.items():
            g = G[v["group"] - 1]
            r = C["orbitRadii"][v["orbit"]]
            a = C["orbitAnglesByOrbit"][v["orbit"]][v["orbitIndex"]]
            self.pos[k] = (round(g["x"] + math.sin(a) * r), round(g["y"] - math.cos(a) * r))
        self.main = {k for k, v in self.N.items() if not v.get("ascendancyName") and not v.get("isMastery") and not v.get("isOnlyImage")}
        self.adj = {}
        for k in self.N:
            for c in self.N[k].get("connections", []):
                if c["id"] in self.N:
                    self.adj.setdefault(k, set()).add(c["id"]); self.adj.setdefault(c["id"], set()).add(k)
        self.starts = {k for k in self.main if "classesStart" in self.N[k]}
        self.classes = t["classes"]

    def name(self, k): return self.N[k].get("name", "")
    def stats(self, k): return self.N[k].get("stats", [])
    def kind(self, k):
        v = self.N[k]
        if "classesStart" in v or v.get("isAscendancyStart"): return "s"
        if v.get("isKeystone"): return "k"
        if v.get("isNotable"): return "n"
        if v.get("isJewelSocket"): return "j"
        return "o"

    def dijkstra(self, have, allowed, prefer):
        dist = {h: 0.0 for h in have}; par = {h: None for h in have}
        pq = [(0.0, h) for h in have]
        while pq:
            du, u = heapq.heappop(pq)
            if du > dist[u]: continue
            for v in self.adj.get(u, ()):
                if v not in allowed or (v in self.starts and v not in have): continue
                c = du + (1.0 if v in prefer else 1.1)
                if c < dist.get(v, 1e9):
                    dist[v] = c; par[v] = u; heapq.heappush(pq, (c, v))
        return dist, par

    @staticmethod
    def path(par, have, t):
        p = []
        while t not in have:
            p.append(t); t = par[t]
        return p[::-1]

# ---------- scoring ----------
TWO_HANDED = re.compile(r"crossbow|bow|quarterstaff|staff|two hand", re.I)
WEAPON_WORDS = ["Crossbow", "Bow", "Spear", "Quarterstaff", "Mace", "Sword", "Axe", "Dagger", "Claw", "Flail", "Wand", "Staff", "Sceptre", "Talisman", "Shield"]

def keywords(gem, weapon):
    tags = gem["tags"] if gem else set()
    kw = [(r"\bdamage\b", .3), (r"critical", .5), (r"maximum life", 1.0), (r"\blife\b", .4), (r"regenerat", .4),
          (r"resistance", .4), (r"armour|evasion|energy shield", .3), (r"stun threshold", .2)]
    m = {"attack": r"\battack", "spell": r"\bspell|cast speed", "projectile": r"projectile", "minion": r"minion",
         "area": r"area of effect", "melee": r"melee", "physical": r"physical", "fire": r"\bfire", "cold": r"\bcold",
         "lightning": r"lightning", "chaos": r"\bchaos", "ammunition": r"bolt|crossbow|reload", "grenade": r"grenade",
         "totem": r"totem", "herald": r"herald", "bow": r"\bbow|arrow", "strike": r"strike|melee"}
    kw += [(rx, 1.0) for t, rx in m.items() if t in tags]
    if weapon:
        kw.append((weapon.lower(), 1.2))
        if TWO_HANDED.search(weapon): kw.append((r"two handed", 1.0))
    if "attack" in tags: kw.append((r"attack speed", .6))
    if "spell" in tags: kw.append((r"cast speed", .6))
    return kw

def penalty(text, weapon):
    t = text.lower()
    if weapon:
        for w in WEAPON_WORDS:
            if w.lower() in t and w.lower() not in weapon.lower() and not (w == "Bow" and "crossbow" in weapon.lower()):
                if not (w == "Bow" and "crossbow" in t): return 0.15
        if TWO_HANDED.search(weapon) and re.search(r"one handed|dual wield", t): return 0.15
    if re.search(r"while (on )?low life|while surrounded|parry|parried", t): return 0.5
    return 1.0

def value(lines, kw, weapon):
    v = 0.0
    for line in lines:
        best = max([w for rx, w in kw if re.search(rx, line, re.I)] or [0])
        v += best * penalty(line, weapon)
    return v

# ---------- main ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build"); ap.add_argument("--lang", default="de"); ap.add_argument("--out")
    ap.add_argument("--helpers", type=int, default=4); ap.add_argument("--order", default="")
    ap.add_argument("--tree-version"); ap.add_argument("--title")
    a = ap.parse_args()
    lang = a.lang
    xml = load_build(a.build)
    B = parse_build(xml)
    T = Tree(a.tree_version or B["treeVersion"])
    gems, quests = parse_gems(), parse_quests()

    # main skill and weapon
    grp = B["groups"][min(B["main"], len(B["groups"])) - 1] if B["groups"] else {"gems": []}
    actives = [g for g in grp["gems"] if gems.get(g["name"], {}).get("type") != "Support"]
    main_name = actives[0]["name"] if actives else ""
    main_gem = gems.get(main_name)
    weapon = (main_gem or {}).get("weapon", "")
    if not weapon or "Any" in weapon:
        wp = next((g for g in B["gear"] if g["slot"].startswith("Weapon 1") and g["base"]), None)
        weapon = next((w for w in WEAPON_WORDS if wp and w.lower() in wp["base"].lower()), "")
    kw = keywords(main_gem, weapon)

    # points available per level: level-1 + weapon set points from quests (one weapon set while leveling)
    def points_at(level): return (level - 1) + sum(q["ws"] for q in quests if q["area"] <= level)
    def level_for(p):
        L = 1
        while points_at(L) < p and L < 100: L += 1
        return L

    # start node of the class
    start = next(k for k in T.starts if B["class"] in T.N[k]["classesStart"])
    build_main = {k for k in B["nodes"] if k in T.main}
    reach, _ = T.dijkstra({start}, build_main, build_main)  # what the build connects (rest = jewel-granted)
    targets = {k for k in build_main if k in reach and T.kind(k) in "nk"}
    jewel_only = sorted(T.name(k) for k in build_main if k not in reach and T.kind(k) in "nk")
    # helper notables near the start
    d0, _ = T.dijkstra({start}, T.main, build_main)
    helpers = sorted((k for k in T.main if T.kind(k) == "n" and k not in build_main and d0.get(k, 99) <= 12),
                     key=lambda k: -value(T.stats(k), kw, weapon) / d0[k])
    helpers = [k for k in helpers if value(T.stats(k), kw, weapon) >= 1.0][:a.helpers]
    targets |= set(helpers)
    forced = [s.strip() for s in a.order.split(",") if s.strip()]

    have, step, seq, route = {start}, {start: 0}, [], []
    remaining = set(targets)
    while remaining:
        remaining -= have  # already allocated on the way to an earlier pick
        if not remaining: break
        dist, par = T.dijkstra(have, T.main, build_main)
        pick = None
        for nm in forced:
            c = [k for k in remaining if T.name(k) == nm and k in dist]
            if c: pick = c[0]; break
        if pick is None:
            def score(k):
                if k not in dist: return -1
                v = value(T.stats(k), kw, weapon) + (0.6 if k in build_main else 0)
                if T.kind(k) == "k": v = 0.05
                return v / (dist[k] ** 0.85)
            pick = max(remaining, key=score)
            if score(pick) < 0: break
        p = T.path(par, have, pick)
        for k in p:
            have.add(k); seq.append(k); step[k] = len(seq)
        remaining.discard(pick)
        smalls = {}
        for k in p[:-1]:
            smalls[T.name(k)] = smalls.get(T.name(k), 0) + 1
        route.append({"points": len(seq), "level": level_for(len(seq)), "name": T.name(pick), "kind": T.kind(pick),
                      "stats": T.stats(pick), "inBuild": pick in build_main, "helper": pick in helpers, "via": smalls})

    # ascendancy
    asc_nodes = [k for k in B["nodes"] if k in T.N and T.N[k].get("ascendancyName") == B["asc"]]
    asc_start = next((k for k in asc_nodes if T.N[k].get("isAscendancyStart")), None)
    asc_steps = []
    if asc_start:
        ahave, aset, pts = {asc_start}, set(asc_nodes), 0
        left = {k for k in asc_nodes if T.kind(k) == "n"}
        while left:
            dist, par = T.dijkstra(ahave, aset, aset)
            pick = min((k for k in left if k in dist), key=lambda k: (dist[k], T.name(k)), default=None)
            if pick is None: break
            p = T.path(par, ahave, pick); ahave |= set(p); pts += len(p); left.discard(pick)
            trial = min(4, math.ceil(pts / 2))
            asc_steps.append({"name": T.name(pick), "stats": T.stats(pick), "trial": trial, "path": [T.name(k) for k in p],
                              "ids": p, "trialText": CFG["trials"][trial - 1][lang], "level": CFG["trials"][trial - 1]["level"]})

    # gems timeline
    def area_for(g):
        if not g or g["tier"] == 0 or "lineage" in g["tags"]: return None
        if g["type"] == "Support":
            return next((ar for ar, lv in CFG["uncut_support_level_by_area"] if lv >= g["tier"]), None)
        ar = next((ar for ar, lv in CFG["uncut_skill_level_by_area"] if lv >= g["tier"]), None)
        if g["type"] == "Buff" and ar is not None: ar = max(ar, CFG["uncut_spirit_min_area"])
        return ar
    gem_rows = []
    for gi, gr in enumerate(B["groups"], 1):
        for g in gr["gems"]:
            d = gems.get(g["name"])
            gem_rows.append({"group": gi, "main": gi == B["main"], "name": g["name"], "item": bool(gr["slot"]),
                             "support": (d or {}).get("type") == "Support", "tier": (d or {}).get("tier"),
                             "type": (d or {}).get("type", "?"), "area": None if gr["slot"] else area_for(d),
                             "lineage": "lineage" in (d or {}).get("tags", set())})
    alts = []
    if main_gem and (area_for(main_gem) or 99) > 4:
        mt = main_gem["tags"] & {"attack", "spell", "projectile", "minion", "physical", "fire", "cold", "lightning", "chaos", "melee"}
        alts = [n for n, d in gems.items() if d["type"] not in ("Support", "Buff") and d["tier"] == 1 and
                (d["weapon"] or "") == (main_gem["weapon"] or "") and d["tags"] & mt][:3]
    spirit = [{"area": q["area"], "info": q["info"], "stat": q["stat"]} for q in quests if "Spirit" in q["stat"]]

    # PoB code with one tree per act
    cuts = [(ac["name"][lang], points_at(ac["to"]), ac["to"]) for ac in CFG["acts"]]
    root = B["root"]; tree = root.find("Tree")
    orig = B["spec"]; orig.set("title", ("Endgame (Original)" if lang == "en" else "Endgame (Original)"))
    for s in list(tree.findall("Spec")): tree.remove(s)
    for title, p, lvl in cuts:
        nodes = [start] + seq[:p]
        an = [x for st in asc_steps if st["level"] <= lvl for x in st["ids"]]
        if an: nodes += [asc_start] + an
        e = ET.SubElement(tree, "Spec", {"title": f"Leveling: {title} (lvl ~{lvl})", "masteryEffects": "", "treeVersion": T_version(a, B),
                                         "nodes": ",".join(map(str, nodes)), "classId": orig.get("classId", ""),
                                         "ascendClassId": orig.get("ascendClassId", ""), "classInternalId": orig.get("classInternalId", ""),
                                         "ascendancyInternalId": orig.get("ascendancyInternalId", ""), "secondaryAscendClassId": "nil"})
        ET.SubElement(e, "Sockets")
        attrs = [k for k in seq[:p] if T.N[k].get("isAttribute") or T.name(k) == "Attribute"]
        if attrs:
            ov = ET.SubElement(e, "Overrides")
            ET.SubElement(ov, "AttributeOverride", {"dexNodes": ",".join(map(str, attrs[0::2])), "strNodes": ",".join(map(str, attrs[1::2])), "intNodes": ""})
    tree.append(orig); tree.set("activeSpec", "1")
    pob = base64.urlsafe_b64encode(zlib.compress(ET.tostring(root, encoding="utf-8"), 9)).decode()

    # tree data for the page
    ids = sorted(T.main); idx = {k: i for i, k in enumerate(ids)}
    tnodes = [[*T.pos[k], T.kind(k), T.name(k), step.get(k, -1), "; ".join(T.stats(k))[:180] if (T.kind(k) in "nkj" or k in step) else ""] for k in ids]
    edges = sorted({tuple(sorted((idx[k], idx[v]))) for k in ids for v in T.adj.get(k, ()) if v in idx})
    an_all = sorted(k for k, v in T.N.items() if v.get("ascendancyName") == B["asc"])
    aidx = {k: i for i, k in enumerate(an_all)}
    aorder = {asc_start: 0} if asc_start else {}
    for st in asc_steps:
        for k in st["ids"]: aorder[k] = st["trial"]
    anodes = [[*T.pos[k], T.kind(k), T.name(k), aorder.get(k, -1), "; ".join(T.stats(k))[:180]] for k in an_all]
    aedges = sorted({tuple(sorted((aidx[k], aidx[v]))) for k in an_all for v in T.adj.get(k, ()) if v in aidx})

    slug = re.sub(r"\W+", "-", f"{B['asc'] or B['class']}-{main_name}".lower()).strip("-")
    out = a.out or os.path.join(HERE, "out", slug)
    os.makedirs(out, exist_ok=True)
    summary = {"lang": lang, "title": a.title or f"{B['asc'] or B['class']}: {main_name}", "source": a.build if a.build.startswith("http") else "",
               "class": B["class"], "asc": B["asc"], "level": B["level"], "treeVersion": T_version(a, B), "mainSkill": main_name,
               "weapon": weapon, "acts": [{"name": ac["name"][lang], "from": ac["from"], "to": ac["to"], "points": points_at(ac["to"])} for ac in CFG["acts"]],
               "route": route, "helpers": [T.name(k) for k in helpers], "jewelOnly": jewel_only, "asc_steps": [{k: v for k, v in s.items() if k != "ids"} for s in asc_steps],
               "gems": gem_rows, "alternatives": alts, "spirit": spirit, "gear": B["gear"], "pob": pob, "totalPoints": len(seq)}
    json.dump({"nodes": tnodes, "edges": edges, "asc": {"nodes": anodes, "edges": aedges}}, open(os.path.join(out, "treedata.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(summary, open(os.path.join(out, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "pob_leveling.txt"), "w").write(pob)
    tpl = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
    strings = json.load(open(os.path.join(HERE, "strings.json"), encoding="utf-8"))[lang]
    page = tpl.replace("__DATA__", json.dumps(summary, ensure_ascii=False).replace("</", "<\\/")).replace("__S__", json.dumps(strings, ensure_ascii=False)) \
              .replace("__TITLE__", summary["title"]).replace("__LANG__", lang)
    open(os.path.join(out, "guide.html"), "w", encoding="utf-8").write(page)
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"{summary['title']} · main skill {main_name} · weapon {weapon or '-'} · {len(seq)} points · {len(asc_steps)} ascendancy steps")
    for r in route:
        print(f"  {r['points']:>3} pts  lvl ~{r['level']:<3} {r['name']}{'  (helper)' if r['helper'] else ''}")
    if jewel_only: print("  jewel-granted (not routed):", ", ".join(jewel_only))
    print("->", out)

def T_version(a, B): return a.tree_version or B["treeVersion"]

if __name__ == "__main__":
    main()
