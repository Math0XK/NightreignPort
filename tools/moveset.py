"""Adds the attacks of each Nightreign character to Elden Ring.

  python tools/moveset.py "<Elden Ring's Game folder>" <project root>

Nightreign keeps the attacks of each hero's favorite weapon in a category (270 Wylder, 271 Guardian...),
free in Elden Ring. The base weapons point to it with their spAtkcategory field (see classes.py): nothing changes for
the other weapons. The player's skeleton is identical in both games, so the animations are taken as they are.

Reads _work/{er,nr}/chr; writes to mod/chr:
  c0000.behbnd        the animations, declared in the same attack selectors as Nightreign;
  c0000.anibnd        the events of each animation (TAE): hits, sounds, cancels;
  c0000_a9x, _dlc01   the animations themselves.
"""
import re, struct, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import analyze as a
import regulation as reg
from convert import read_bnd, write_bnd, compressor
from tagfile import Tagfile

# Absent: 276 (Recluse), empty in Nightreign, where her staff has the common hits. The shots of Ironeye's bow (272) go
# through states specific to Nightreign, grafted later by skills.py.
HEROES = (270, 271, 272, 273, 274, 275, 277, 279, 280)
CMSG, CLIP = "CustomManualSelectorGenerator", "hkbClipGenerator"
leaf = lambda p: p.replace("\\", "/").rsplit("/", 1)[-1]

# ---------------------------------------------------------------- events (TAE)
FAMILY = {712: 710}      # type of the group when it differs from the event's (otherwise the event is ignored)

class Tae:
    def __init__(self, d):
        assert d[:4] == b"TAE " and struct.unpack_from("<I", d, 12)[0] == len(d)
        self.d = bytearray(d)
        count, table = struct.unpack_from("<i", d, 0x54)[0], struct.unpack_from("<q", d, 0x58)[0]
        self.anims = {k: o for k, o in (struct.unpack_from("<2q", d, table + i * 16) for i in range(count))}

    def events(self, anim):
        """[(position of the header, type, position of the parameters)]"""
        o = self.anims[anim]; first, = struct.unpack_from("<q", self.d, o); n, = struct.unpack_from("<i", self.d, o + 32)
        out = []
        for k in range(n):
            p, = struct.unpack_from("<q", self.d, first + k * 24 + 16)
            kind, _, data = struct.unpack_from("<iiq", self.d, p); out.append((first + k * 24, kind, data))
        return out

    def source(self, anim):
        """(type, original animation or None): 0 = file of another animation, 1 = events of another animation."""
        head, = struct.unpack_from("<q", self.d, self.anims[anim] + 24); kind, p = struct.unpack_from("<2q", self.d, head)
        if kind == 0: return 0, struct.unpack_from("<i", self.d, p + 12)[0] if self.d[p + 9] else None
        return kind, struct.unpack_from("<i", self.d, p + 8)[0]

    def shorten(self, hero):
        """An animation that borrows the file of another one, itself without a file, borrows it straight from the owner: Elden Ring only follows one step."""
        for anim in self.anims:
            kind, other = self.source(anim)
            if kind or not other or other // 1000000 != hero or other % 1000000 not in self.anims: continue
            kind, owner = self.source(other % 1000000)
            if kind == 0 and owner:
                head, = struct.unpack_from("<q", self.d, self.anims[anim] + 24); p, = struct.unpack_from("<q", self.d, head + 8)
                struct.pack_into("<i", self.d, p + 12, owner)

    def remove(self, anim, gone):
        """Removes events (header positions) by compacting the list and the groups in place."""
        d, o, events = self.d, self.anims[anim], self.events(anim)
        if not gone: return
        first, groups = struct.unpack_from("<2q", d, o); _, ng = struct.unpack_from("<2i", d, o + 32)
        keep = [e[0] for e in events if e[0] not in gone]
        moved = {old: first + k * 24 for k, old in enumerate(keep)}
        for old, new in moved.items(): d[new:new + 24] = bytes(d[old:old + 24])   # new <= old: no header to come is overwritten
        rows = []
        for g in range(ng):
            n, list_, kind, zero = struct.unpack_from("<4q", d, groups + g * 32)
            members = [moved[x] for x in struct.unpack_from(f"<{n}i", d, list_) if x in moved]
            if members: struct.pack_into(f"<{len(members)}i", d, list_, *members); rows.append((len(members), list_, kind, zero))
        for g, row in enumerate(rows): struct.pack_into("<4q", d, groups + g * 32, *row)
        struct.pack_into("<2i", d, o + 32, len(keep), len(rows))

    def only(self, keep):
        """Only keeps these animations; groups are runs of consecutive numbers."""
        d = self.d; table, groups = struct.unpack_from("<2q", d, 0x58); _, at = struct.unpack_from("<2q", d, groups)
        self.anims = {k: o for k, o in self.anims.items() if k in keep}; rows = []
        for n, (k, o) in enumerate(sorted(self.anims.items())):
            struct.pack_into("<2q", d, table + 16 * n, k, o)
            if rows and rows[-1][1] == k - 1: rows[-1][1] = k
            else: rows.append([k, k, table + 16 * n])
        for n, row in enumerate(rows): struct.pack_into("<2iq", d, at + 16 * n, *row)
        struct.pack_into("<i", d, 0x54, len(self.anims)); struct.pack_into("<q", d, groups, len(rows))

    def append(self, raw):
        """Adds bytes at the end of the file; returns their position."""
        self.d += bytes(-len(self.d) % 16); at = len(self.d); self.d += raw
        struct.pack_into("<I", self.d, 12, len(self.d)); return at

    def delay(self, entry, seconds):
        """Delays an event (header position given by events)."""
        a, b = (struct.unpack_from("<f", self.d, struct.unpack_from("<q", self.d, entry + k)[0])[0] + seconds for k in (0, 8))
        times = self.append(struct.pack("<2f", a, b)); struct.pack_into("<2q", self.d, entry, times, times + 4)

    def add(self, anim, start, end, kind, params):
        """Adds an event, alone in its group."""
        o = self.anims[anim]; first, groups, times = struct.unpack_from("<3q", self.d, o); n, ng, nt = struct.unpack_from("<3i", self.d, o + 32)
        old, rows = bytes(self.d[first:first + 24 * n]), bytearray(self.d[groups:groups + 32 * ng])
        params = params + bytes(-len(params) % 16)
        times = self.append(struct.pack("<2f", start, end)); body = self.append(struct.pack("<iiq", kind, 0, len(self.d) + -len(self.d) % 16 + 16) + params)
        events = self.append(old + struct.pack("<3q", times, times + 4, body))
        for g in range(ng):          # groups point to their members by position
            count, list_, _, _ = struct.unpack_from("<4q", rows, 32 * g)
            members = struct.unpack_from(f"<{count}i", self.d, list_); struct.pack_into(f"<{count}i", self.d, list_, *(m - first + events for m in members))
        info = self.append(struct.pack("<2q", FAMILY.get(kind, kind), 0)); member = self.append(struct.pack("<i", events + 24 * n))
        groups = self.append(bytes(rows) + struct.pack("<4q", 1, member, info, 0))
        struct.pack_into("<2q", self.d, o, events, groups); struct.pack_into("<3i", self.d, o + 32, n + 1, ng + 1, nt + 2)

    def add_many(self, anim, kind, rows):
        """Adds several events of one kind at once, each alone in its group. rows: [(start, end, parameters)]"""
        o = self.anims[anim]; first, groups, _ = struct.unpack_from("<3q", self.d, o); n, ng, nt = struct.unpack_from("<3i", self.d, o + 32)
        old, table = bytes(self.d[first:first + 24 * n]), bytearray(self.d[groups:groups + 32 * ng]); heads, links = b"", b""
        info = self.append(struct.pack("<2q", FAMILY.get(kind, kind), 0))
        for start, end, params in rows:
            times = self.append(struct.pack("<2f", start, end)); body = self.append(struct.pack("<iiq", kind, 0, len(self.d) + -len(self.d) % 16 + 16) + params)
            heads += struct.pack("<3q", times, times + 4, body)
        events = self.append(old + heads)
        for g in range(ng):
            count, list_, _, _ = struct.unpack_from("<4q", table, 32 * g)
            members = struct.unpack_from(f"<{count}i", self.d, list_); struct.pack_into(f"<{count}i", self.d, list_, *(m - first + events for m in members))
        for k in range(len(rows)): links += struct.pack("<4q", 1, self.append(struct.pack("<i", events + 24 * (n + k))), info, 0)
        groups = self.append(bytes(table) + links)
        struct.pack_into("<2q", self.d, o, events, groups); struct.pack_into("<3i", self.d, o + 32, n + len(rows), ng + len(rows), nt + 2 * len(rows))

    def redirect(self, move):
        """Follows the change of category in the references from one animation to another."""
        for anim, o in self.anims.items():
            head, = struct.unpack_from("<q", self.d, o + 24); kind, p = struct.unpack_from("<2q", self.d, head)
            if kind == 0 and not self.d[p + 9]: continue
            at = p + (12 if kind == 0 else 8)
            struct.pack_into("<i", self.d, at, move(struct.unpack_from("<i", self.d, at)[0]))

SOURCE = {1: 13, 2: 19}
BOW, ARROW = 58, 600       # bow shot; Nightreign's shots 0..199 take numbers 600..799 (free for arrows)

# Status effects that carry the same number in both games and have nothing in common: 102000, an instant of sprint in Nightreign,
# gives 300 s of perfect parries in Elden Ring. Nightreign's are copied under another number (skilldata.markers).
SHARED = {102000: 9700540, 102010: 9700541, 102022: 9700542, 102150: 9700543, 102300: 9700544}

GLOW = 8883011, 8883012, 8883013          # shine of a fully drawn bow; brought by skilldata.Port.arrows
FEINT = 708200                             # the Scholar's thrusts may be cut short by a step back (nightfarer.lua); brought by skilldata.Port.markers
DRAWN, BLADE = 609, 8200    # state of the Executor whose cursed sword is out of its sheath; its strikes: number of the katana's + 8200
NIGHT = 627          # state Nightreign gives during the fights that end a night
SAFE = 2400          # state (stateInfo) the script gives the hero if the ultimate_invincibility option is on; free in both games

STEPS = {100001000: 1001, 100002000: 2001, 100003000: 3001, 100003100: 3101}        # walk, run, landing and dodge

# How much of the hero's own standing posture shows during an animation: event 10150 of Nightreign (channel 1 body, 2 left leg, 3 right leg) becomes
# the one that drives a variable of the graph in Elden Ring, on its three free variables, TimeActEditor_13 to 15 (read by nightfarer.lua)
POSTURE, DRIVE, FREE = 10150, 605, 12

def posture(t, anim):
    """[(start, end, parameters of the Elden Ring event)]"""
    out = []
    for at, kind, p in t.events(anim):
        if kind != POSTURE or t.d[p + 13] not in (1, 2, 3): continue
        start, end = (struct.unpack_from("<f", t.d, q)[0] for q in struct.unpack_from("<2q", t.d, at))
        out.append((start, end, struct.pack("<2i2f", 0, FREE + t.d[p + 13], *struct.unpack_from("<2f", t.d, p + 4))))
    return out

def convert_tae(raw, version, kinds, effects, port=None):
    """Events Elden Ring can read: the ones it does not know are removed (controller vibrations, relic
    passives, projectiles and effects whose data does not exist). `port` (skilldata.Port) brings that data."""
    t = Tae(raw); t.d[0x30:0x38] = version
    dropped = 0
    for anim in t.anims:
        gone, poses = set(), posture(t, anim)
        for at, kind, p in t.events(anim):
            if kind not in kinds: gone.add(at)
            # weapon the attack comes from: 3 and 4 ("hero's weapon") only exist in Nightreign, the hit would be bare-handed
            elif kind in SOURCE and t.d[p + SOURCE[kind]] in (3, 4):
                t.d[p + SOURCE[kind]] = 0
                # the Executor's strikes with his cursed sword drawn: their own numbers, that of the blade (skilldata.Port.blade), not of the katana left at the hip
                if kind == 1 and struct.unpack_from("<h", t.d, p + 14)[0] == DRAWN: struct.pack_into("<i", t.d, p + 8, BLADE + struct.unpack_from("<i", t.d, p + 8)[0])
            if kind not in kinds: continue
            # recovery of stamina while sprinting: a quarter, or none "at night" (627), a condition Elden Ring does not read here. None where the script gives
            # the quarter (moves with effect 100002), a quarter elsewhere
            if kind == 225 and struct.unpack_from("<H", t.d, p + 2)[0] == NIGHT:
                if any(k in (66, 67) and struct.unpack_from("<i", t.d, q)[0] == 100002 for _, k, q in t.events(anim)):
                    struct.pack_into("<i", t.d, p, 0)
                    gone |= {o for o, k, q in t.events(anim) if k == 225 and q != p and struct.unpack_from("<i", t.d, q)[0] == 25}
                else: gone.add(at)
            # footsteps: same moments, other numbers (measured on the moves both games share)
            if kind == 129 and struct.unpack_from("<i", t.d, p)[0] == 15 and struct.unpack_from("<i", t.d, p + 4)[0] in STEPS:
                struct.pack_into("<2i", t.d, p, 8, STEPS[struct.unpack_from("<i", t.d, p + 4)[0]])
            # invulnerable while the move lasts: the flag of Nightreign's ultimate arts becomes that of dodges, under a condition
            if kind == 0 and struct.unpack_from("<i", t.d, p)[0] == 146: struct.pack_into("<i", t.d, p, 8); struct.pack_into("<I", t.d, p + 12, SAFE << 16 | 6)
            if kind in (66, 67) and struct.unpack_from("<i", t.d, p)[0] in SHARED:
                struct.pack_into("<i", t.d, p, SHARED[struct.unpack_from("<i", t.d, p)[0]]); continue
            if port:
                value = lambda o: struct.unpack_from("<i", t.d, p + o)[0]
                if kind in (1, 2):
                    new = port.behaviour(value(8))
                    if new is None: gone.add(at)
                    else: struct.pack_into("<i", t.d, p + 8, new)
                elif kind in (66, 67):
                    if not port.effect(value(0)): gone.add(at)
                elif kind in port.sfx_events:
                    if not port.effect_file(value(0)): gone.add(at)
                    elif kind == 96: struct.pack_into("<i", t.d, p + 4, port.point(value(4)))
            elif kind in (66, 67) and struct.unpack_from("<i", t.d, p)[0] not in effects: gone.add(at)
            elif kind == 2 and struct.unpack_from("<i", t.d, p)[0] == BOW and struct.unpack_from("<i", t.d, p + 8)[0] < 200:
                # arrow: same event as Elden Ring's bows; trajectory and power by skilldata.Port.arrows
                struct.pack_into("<6i", t.d, p, BOW, 0, ARROW + struct.unpack_from("<i", t.d, p + 8)[0], 2, 0xFF0000, 0)
            elif kind == 2: gone.add(at)      # projectiles: all tied to Nightreign's relics and passives
        t.remove(anim, gone); dropped += len(gone) - len(poses)
        if poses: t.add_many(anim, DRIVE, poses)
    return t, dropped

# ---------------------------------------------------------------- behavior graph
def selectors(t):
    """{name: (object, animation, hand choice, {declared animation: (object, mode)})}"""
    s, c, out = t.offsets(CMSG), t.offsets(CLIP), {}
    clips = {i: (t.text(t.pointer(t.at(i, c["animationName"]))), t.data[t.at(i, c["mode"])]) for i in t.objects(CLIP)}
    for i in t.objects(CMSG):
        name = t.text(t.pointer(t.at(i, s["name"])))
        assert name not in out
        out[name] = (i, struct.unpack_from("<i", t.data, t.at(i, s["animId"]))[0], t.data[t.at(i, s["offsetType"])],
                     {clips[g][0]: (g, clips[g][1]) for g in t.pointers(t.pointer(t.at(i, s["generators"]))) if g in clips})
    return out

def behaviour(er, nr, taes, lost):
    """Declares the heroes' animations in the attack selectors of the same name."""
    ours, theirs = selectors(er), selectors(nr)
    added, missing = {}, set()
    for name, (_, anim, hand, clips) in theirs.items():
        new = [k for k in clips if int(k[1:4]) in HEROES and int(k[5:]) == anim and anim in taes[int(k[1:4])].anims
               and (int(k[1:4]), anim) not in lost]
        if not new: continue
        if name not in ours or ours[name][1:3] != (anim, hand) or not ours[name][3]: missing.add((name, anim)); continue
        added[name] = {k: clips[k][1] for k in new}
    # Elden Ring's selectors that Nightreign renamed, or reads with the other hand: the bow's aimed shots, some jump attacks. As soon as the events
    # of an animation exist for a weapon, the game looks for it there, and plays nothing if it is missing: no arrow, arms spread
    modes = {k: v[1] for _, _, _, clips in theirs.values() for k, v in clips.items()}
    for name, (_, anim, _, clips) in ours.items():
        if not clips: continue
        for h in HEROES:
            k = f"a{h}_{anim:06}"
            if k in modes and anim in taes[h].anims and (h, anim) not in lost and k not in clips and ("AttackArrow" not in name or h == 272):
                added.setdefault(name, {}).setdefault(k, modes[k])
    missing = {(n, anim) for n, anim in missing if n not in added}
    declare(er, ours, added)
    return added, missing

def declare(er, ours, wanted):
    """Adds animations to existing selectors. wanted: {selector: {animation: play mode}}"""
    c, s = er.offsets(CLIP), er.offsets(CMSG)
    strings = er.objects("hkbBehaviorGraphStringData")[0]
    field = er.at(strings, er.offsets("hkbBehaviorGraphStringData")["animationNames"])
    files = [er.text(p) for p in er.pointers(er.pointer(field))]
    number, model = {leaf(n)[:-4].lower(): k for k, n in enumerate(files)}, er.pointers(er.pointer(field))[0]
    folder = files[0][:files[0].index("a000\\")]
    names = []
    for name, new in wanted.items():
        target, _, _, existing = ours[name]
        assert not set(new) & set(existing)
        copies = []
        for k in new:
            if k not in number:
                number[k] = len(files) + len(names); names.append(er.string(f"{folder}{k[:4]}\\{k}.hkx", model))
            source = next(iter(existing.values()))[0]
            clip = er.clone(source); o = er.at(clip)
            for f, text in (("name", f"{k}.hkx"), ("animationName", k)): struct.pack_into("<Q", er.data, o + c[f], er.string(text, model))
            struct.pack_into("<h", er.data, o + c["animationInternalId"], number[k]); er.data[o + c["mode"]] = new[k]
            copies.append(clip)
        er.extend(er.at(target, s["generators"]), copies)
    assert len(files) + len(names) < 1 << 15
    er.extend(field, names)

def main():
    game, root = Path(sys.argv[1]), Path(sys.argv[2])
    undo, dcx, src, mod = a.oodle(game), compressor(game), root / "_work", root / "mod/chr"
    raw = {}
    def load(g, n):
        raw[g, n] = (src / f"{g}/chr/{n}.dcx").read_bytes(); plain = a.undcx(undo, raw[g, n])
        head, files = read_bnd(plain)
        assert write_bnd(head, files) == plain, f"{n} not reproduced identically"
        return head, files
    names = ("c0000.behbnd", "c0000.anibnd", "c0000_a9x.anibnd", "c0000_dlc01.anibnd")
    with ThreadPoolExecutor(4) as pool:
        er, nr = (dict(zip(names, pool.map(lambda n: load(g, n), names))) for g in ("er", "nr"))

    params = reg.read(game / "regulation.bin", "er")[2]
    rows = lambda k: reg.Param(next(f[2] for f in params if leaf(f[1]) == k + ".param")).rows
    effects = set(rows("SpEffectParam")) | set(GLOW) | {FEINT}

    # events
    head, files = er["c0000.anibnd"]
    known = {leaf(f[1]).lower(): f[2] for f in files}
    kinds = {k for n, d in known.items() if n.endswith(".tae") for t in [Tae(d)] for anim in t.anims for _, k, _ in t.events(anim)}
    version = known["a00.tae"][0x30:0x38]
    folder = next(f[1] for f in files if leaf(f[1]) == "a00.tae").rsplit("\\", 1)[0]
    theirs = {leaf(f[1]).lower(): f for f in nr["c0000.anibnd"][1]}
    taes, dropped = {}, 0
    for h in HEROES:
        fid, _, d = theirs[f"a{h}.tae"]
        assert f"a{h}.tae" not in known and all(f[0] != fid for f in files), f"category {h} already taken"
        taes[h], n = convert_tae(d, version, kinds, effects); dropped += n; taes[h].shorten(h)
        files.append([fid, f"{folder}\\a{h}.tae", bytes(taes[h].d)])
    # standing, moving and guarding, with any weapon (the attacks of Elden Ring's weapons stay as they are)
    stood = 0
    for n in sorted(set(known) & set(theirs)):
        if not re.fullmatch(r"a\d+\.tae", n): continue
        own, src_t = Tae(known[n]), Tae(theirs[n][2]); wanted = {x: posture(src_t, x) for x in own.anims if x in src_t.anims and (x < 30000 or 60000 <= x < 70000) and own.source(x)[0] == 0}
        if not any(wanted.values()): continue
        for x, rows in wanted.items():
            if rows: own.add_many(x, DRIVE, rows); stood += 1
        next(f for f in files if leaf(f[1]).lower() == n)[2] = known[n] = bytes(own.d)
    files.sort(key=lambda f: f[0])
    # an animation that reuses another must find it in Elden Ring or among the additions
    motions = {leaf(f[1])[:-4].lower() for n in Path(src / "er/chr").glob("c0000_*.dcx") for f in read_bnd(a.undcx(undo, n.read_bytes()))[1] if f[1].endswith(".hkx")}
    tables = {int(n[1:-4]): set(Tae(d).anims) for n, d in known.items() if n.endswith(".tae")} | {h: set(t.anims) for h, t in taes.items()}
    count = {}
    for n in names[2:]:
        head, files = er[n]
        kit = lambda fs: next(f[2] for f in fs if f[1].endswith("compendium"))
        assert kit(files) == kit(nr[n][1]), "different Havok types"
        folder = files[-1][1].rsplit("\\", 1)[0]
        new = [[f[0], f"{folder}\\{leaf(f[1])}", f[2]] for f in nr[n][1] if re.match(r"a(\d{3})_\d{6}\.hkx", leaf(f[1])) and int(leaf(f[1])[1:4]) in HEROES]
        assert not {f[0] for f in new} & {f[0] for f in files}
        files += new; files.sort(key=lambda f: f[0]); count[n] = len(new); motions |= {leaf(f[1])[:-4] for f in new}
    lost = {}
    for h, t in taes.items():
        for anim in t.anims:
            kind, other = t.source(anim); other = other or h * 1000000 + anim
            ok = f"a{other // 1000000:03}_{other % 1000000:06}" in motions if kind == 0 else other % 1000000 in tables.get(other // 1000000, ())
            if not ok: lost[h, anim] = f"a{other // 1000000:03}_{other % 1000000:06}"
    # two references are already broken in Nightreign; the attack then keeps Elden Ring's common animation
    there = {leaf(f[1])[:-4].lower() for n in names[2:] for f in nr[n][1]}
    assert len(lost) <= 2 and not set(lost.values()) & there, f"reference animations missing: {lost}"

    # graph
    head, files = er["c0000.behbnd"]
    graph = lambda fs: next(f for f in fs if f[0] == 7000500)
    tag = Tagfile(graph(files)[2])
    added, missing = behaviour(tag, Tagfile(graph(nr["c0000.behbnd"][1])[2]), taes, lost)
    graph(files)[2] = tag.pack(); Tagfile(graph(files)[2])

    mod.mkdir(exist_ok=True)
    def save(n):
        head, files = er[n]; plain = write_bnd(head, files); packed = dcx(raw["er", n], plain)
        assert a.undcx(undo, packed) == plain
        (mod / f"{n}.dcx").write_bytes(packed)
        return f"{n:22} {len(packed) / 1e6:6.1f} Mo"
    with ThreadPoolExecutor(4) as pool: print(*pool.map(save, names), sep="\n")
    print(f"{stood} animations of Elden Ring carry the heroes' standing posture")
    print(f"{sum(map(len, added.values()))} animations declared in {len(added)} selectors; {count}; {dropped} events removed")
    print("chains without an equivalent in Elden Ring:", ", ".join(sorted({f"{n} ({i})" for n, i in missing})))

if __name__ == "__main__":
    main()
