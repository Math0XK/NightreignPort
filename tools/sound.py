"""Adds to Elden Ring's main sound bank the Nightreign sounds our animations ask for.

  python sound.py "<Elden Ring's Game folder>" "<Nightreign's Game folder>" <project root>

Both games have the same version of the sound engine (Wwise, banks 135). Nightreign keeps each hero's sounds in a separate bank;
here, everything a sound needs (event, actions, containers, settings, recording) is copied into cs_main, which is always loaded.
"""
import struct, sys
from collections import Counter
from pathlib import Path
import analyze as a
import fxr
from convert import read_bnd
from extract import archive, path_hash, read_file
from moveset import Tae

VERSION = 135
LETTERS = "acfopsmvxbiyzegh"         # first letter of a sound's name according to its type (that of the animation event)

def fnv(name):
    """Number Wwise gives to a name."""
    h = 2166136261
    for c in name.lower().encode(): h = h * 16777619 & 0xffffffff ^ c
    return h

class Reader:
    def __init__(self, d, o=0): self.d, self.o = d, o
    def get(self, f): v = struct.unpack_from("<" + f, self.d, self.o); self.o += struct.calcsize("<" + f); return v[0] if len(v) == 1 else v
    def skip(self, n): self.o += n
    def var(self):
        v = self.get("B"); x = v & 127
        while v & 128: v = self.get("B"); x = x << 7 | v & 127
        return x

class Node:
    """Sound object: positions of the numbers it names. `refs`: (position, kind)."""
    def __init__(self, kind, d):
        r, self.refs, self.lists = Reader(d), [], []; self.kind, self.d = kind, d; self.source = None
        ref = lambda what: (self.refs.append((r.o, what)), r.get("I"))[1]
        if kind == 4:
            for _ in range(r.var()): ref("action")
        elif kind == 3:
            self.action = r.get("H"); ref("target"); return
        elif kind in (2, 5, 6, 7, 9):
            if kind == 2:
                plugin = r.get("I"); self.source = r.o; r.get("B")
                if plugin & 15 == 1: r.get("I")
                else: ref("effect")                                     # made-up sound: its settings are a separate object
                r.get("IB")
                if plugin & 15 == 2: r.skip(r.get("I"))
            self.base(r, ref)
            if kind == 5: r.skip(24)
            if kind == 6: r.skip(10)
            if kind != 2: self.children(r, ref)
            if kind == 5:
                self.play = r.o; n = r.get("H")
                for _ in range(n): ref("child"); r.get("i")
            if kind == 6:
                for _ in range(r.get("I")):
                    r.get("I")
                    for _ in range(r.get("I")): ref("child")
                for _ in range(r.get("I")): ref("child"); r.skip(10)
            if kind == 9:
                for _ in range(r.get("I")):
                    r.get("I"); self.curves(r); r.get("IB")
                    for _ in range(r.get("I")): ref("child"); r.skip(12 * r.get("I"))
                r.get("B")
        else: return
        assert r.o == len(d), f"object {kind} misread: {r.o} / {len(d)}"
    def children(self, r, ref):
        self.kids = r.o
        for _ in range(r.get("I")): ref("child")
    def curves(self, r):
        """Settings driven by a game parameter, or by a modulator (kind 2): if it is missing, the game refuses the whole bank."""
        for _ in range(r.get("H")):
            if r.d[r.o + 4] == 2: self.refs.append((r.o, "effect"))
            r.get("IBB"); r.var(); r.get("IB"); r.skip(12 * r.get("H"))
    def base(self, r, ref):
        r.get("B"); n = r.get("B")
        if n: r.get("B")
        for _ in range(n): r.get("B"); ref("effect"); r.get("BB")
        r.get("B"); self.bus = r.o; ref("bus"); self.parent = r.o; ref("parent"); r.get("B")
        n = r.get("B"); ids = [r.get("B") for _ in range(n)]
        for i in ids: ref("attenuation") if i == ATTENUATION else r.get("I")
        n = r.get("B"); r.skip(9 * n)
        bits = r.get("B")
        if bits & 1 and bits & 2:
            r.get("B")
            if bits >> 5 & 3:
                r.get("Bi"); r.skip(16 * r.get("I")); n = r.get("I"); r.skip(20 * n)
        if r.get("B") & 8:
            for _ in range(4): ref("bus")
        ref("bus"); r.get("BBHBB")
        start, self.groups = r.o, []
        for _ in range(r.var()): r.var(); r.get("BB")
        for _ in range(r.var()):
            self.groups.append(r.get("IB")[0])
            for _ in range(r.var()): r.get("I"); ref("state")
        self.states = start, r.o
        self.curves(r)
ATTENUATION, LOOP = 0x46, 0x3A
MIXER, SOUND, EVENT, ACTION = 7, 2, 4, 3
# Mixer shared by the characters: present in every Elden Ring creature bank, it belongs to nobody. Nightreign's is brought along.
APART = {152600961: 1526009610}
HORSE = "/cs_c8000.bnk"                 # horse sounds: Elden Ring loads them itself
# Some Nightreign objects carry a number that another Elden Ring bank gives to an object stored elsewhere: the whole bank is then
# refused. So everything copied changes number, except events, which the game calls by name.
renamed = lambda i: fnv(f"nightfarer_{i}")
SCOPE = {"action", "target", "child"}

class Bank:
    def __init__(self, d):
        self.d, self.parts, o = d, [], 0
        while o < len(d): tag, n = struct.unpack_from("<4sI", d, o); self.parts.append((tag, o + 8, n)); o += 8 + n
        at = {tag: (o, n) for tag, o, n in self.parts}; self.version, self.id = struct.unpack_from("<2I", d, at[b"BKHD"][0])
        assert self.version == VERSION, f"bank version {self.version}"
        self.media, self.nodes = {}, {}
        if b"DIDX" in at:
            for i, o, n in struct.iter_unpack("<3I", d[at[b"DIDX"][0]:sum(at[b"DIDX"])]): self.media[i] = at[b"DATA"][0] + o, n
        if b"HIRC" not in at: return
        o = at[b"HIRC"][0]; count, = struct.unpack_from("<I", d, o); o += 4
        for _ in range(count):
            kind, size, i = struct.unpack_from("<BII", d, o); self.nodes[i] = kind, o + 9, o + 5 + size; o += 5 + size
    def node(self, i): kind, s, e = self.nodes[i]; return Node(kind, self.d[s:e])
    def loops(self, i, seen=()):
        """Does this sound loop forever?"""
        if i not in self.nodes or i in seen: return False
        n = self.node(i)
        if n.kind == SOUND:
            r = Reader(n.d, n.parent + 5); ids = [r.get("B") for _ in range(r.get("B"))]
            if LOOP in ids and u32(n.d, r.o + 4 * ids.index(LOOP)) == 0: return True
        if n.kind == 5 and n.d[n.kids - 1] & 2 and struct.unpack_from("<H", n.d, n.kids - 24)[0] == 0: return True
        return any(self.loops(u32(n.d, o), (*seen, i)) for o, what in n.refs if what in SCOPE)
    def wem(self, i): o, n = self.media[i]; return self.d[o:o + n]

def u32(d, o): return struct.unpack_from("<I", d, o)[0]

def requested(mod, undo):
    """Sounds our animations and visual effects (explosions, projectiles, auras) ask for: {(type, number)}."""
    out = set()
    for q in sorted((mod / "sfx").glob("*.dcx")):
        for _, name, data in read_bnd(a.undcx(undo, q.read_bytes()))[1]:
            if name.lower().endswith(".fxr"): out |= {(LETTERS.index("s"), i) for i in fxr.sounds(data)}
    for q in sorted((mod / "chr").glob("*.anibnd.dcx")):
        for _, name, data in read_bnd(a.undcx(undo, q.read_bytes()))[1]:
            if not name.lower().endswith(".tae"): continue
            t = Tae(data)
            for anim in t.anims:
                for _, kind, p in t.events(anim):
                    if 128 <= kind <= 134: out.add(struct.unpack_from("<2i", t.d, p))
    return {(k, i) for k, i in out if i > 0 and 0 <= k < len(LETTERS)}

# Heroes' voices. Both games choose a character's voice with the same setting; Nightreign adds one value per hero (71 to 80).
VOICES = ("_71_Balance", "_72_Tank", "_73_Shooter", "_74_Speed", "_75_Power", "_76_Necromancer", "_77_Magic", "_78_Technical", "_79_Buffer", "_80_Attacker")

def cases(d, n):
    """Choices of a switch: {value: sounds}, then the position where they end."""
    r = Reader(d, n.kids); r.skip(4 * r.get("I")); start = r.o
    return {r.get("I"): [r.get("I") for _ in range(r.get("I"))] for _ in range(r.get("I"))}, start, r.o

def voices(er, night):
    """For each voice switch of both games: {switch: {value: Nightreign sounds}}."""
    out = {}; heroes = {fnv(v) for v in VOICES}
    for i, (kind, s, e) in night.nodes.items():
        if kind == 6 and i in er.nodes:
            found = {v: k for v, k in cases(night.d[s:e], night.node(i))[0].items() if v in heroes and k}
            if found: out[i] = found
    return out

def merge(er, others, banks, streamed, wanted, choices={}):
    """`er`: Elden Ring's cs_main; `others`: its banks that are always loaded; `banks`: Nightreign's; `streamed(id)`: recording
    outside the bank, or None. `choices`: sounds to add to the switches of `er` (see voices). Returns (bank, report)."""
    report = Counter(); known = set(er.nodes).union(*(b.nodes for b in others)); home = {}
    for b in banks:
        for i, (kind, _, _) in b.nodes.items():
            if kind not in (10, 11, 12, 13): home.setdefault(i, b)       # without the music
    for i, new in APART.items():
        if new in home or i not in home: continue                        # already done for the other bank
        assert new not in known; home[new] = home[i]; home[i].nodes[new] = home[i].nodes[i]
    full, mixers, order, stack = set(), set(), [], [i for i in sorted(wanted) if i not in known and i in home]
    events = list(stack); stack += sorted({k for c in choices.values() for l in c.values() for k in l} - known); nodes, copies = {}, {}
    declared = next(b.d[o:o + n] for b in others for tag, o, n in b.parts if tag == b"STMG")
    def get(i):
        if i not in nodes:
            n = home[i].node(i)
            # a sound that follows a game state unknown to Elden Ring gets the whole bank refused: it no longer follows any
            if n.kind in (2, 5, 6, 7, 9) and any(struct.pack("<I", g) not in declared for g in n.groups):
                n = Node(n.kind, n.d[:n.states[0]] + bytes(2) + n.d[n.states[1]:]); report["without state"] += 1
            nodes[i] = n
        return nodes[i]
    parent = lambda n: APART.get(u32(n.d, n.parent), u32(n.d, n.parent)) if n.kind in (2, 5, 6, 7, 9) else 0
    while stack:
        i = stack.pop()
        if i in full: continue
        full.add(i); n = get(i); up = parent(n)
        while up and up not in known and up in home:                    # the chain of parents carries volume, bus and distances
            if get(up).kind != MIXER: stack.append(up); break
            mixers.add(up); up = parent(get(up))
        for o, what in n.refs:
            v = u32(n.d, o)
            if what in SCOPE and v in home and v not in known: stack.append(v)
    mixers -= full; chosen = full | mixers
    for i in list(chosen):                                              # settings named: distances, effects, states, modulators
        for o, what in get(i).refs:
            v = u32(nodes[i].d, o)
            if what in ("attenuation", "effect", "state") and v and v not in known and v in home: chosen.add(v); get(v)
    pilots = {i for i in home if home[i].nodes[i][0] in (19, 20, 22)} - known
    for i in list(chosen):                                              # a setting may itself follow a modulator
        if nodes[i].kind in (14, 16, 17): assert not pilots & {u32(nodes[i].d, o) for o in range(len(nodes[i].d) - 3)}, "modulator in a setting"
    new, media, adopt, below = {}, {}, {}, {}
    for i in chosen: below.setdefault(parent(nodes[i]), set()).add(i)
    for i in chosen:
        n = nodes[i]; d = bytearray(n.d); report[n.kind] += 1
        for o, what in n.refs:
            v = u32(d, o)
            if v and v not in chosen and v not in known and what in ("bus", "attenuation", "effect", "state"): struct.pack_into("<I", d, o, 0); report["without " + what] += 1
            if what == "child" and v in known: report["shared child"] += 1
        if n.kind == MIXER:                                             # only what is copied, from all the heroes' banks
            kids = sorted(below.get(i, ()))
            d[n.kids:] = struct.pack(f"<{len(kids) + 1}I", len(kids), *kids)
        up = parent(n)
        if up: struct.pack_into("<I", d, n.parent, up)
        if up in er.nodes: adopt.setdefault(up, set()).add(i)
        elif up and up not in chosen: struct.pack_into("<I", d, n.parent, 0); report["without parent"] += 1
        if n.kind == ACTION and n.action == 0x403:                      # "play" ends with the bank number
            assert any(u32(d, len(d) - 4) == b.id for b in banks); struct.pack_into("<I", d, len(d) - 4, er.id)
        if n.kind == SOUND and u32(d, 0) & 15 == 1:
            stream, wem = struct.unpack_from("<BI", d, n.source)
            if wem not in er.media and wem not in media:
                data = streamed(wem) if stream else home[i].wem(wem) if wem in home[i].media else next((b.wem(wem) for b in banks if wem in b.media), None) or streamed(wem)
                if data: media[wem] = data
                else: report["recording missing"] += 1
            if wem in media: struct.pack_into("<BII", d, n.source, 0, wem, len(media[wem]))
        new[i] = n.kind, bytes(d)
    name = {i: i if n[0] == EVENT else renamed(i) for i, n in new.items()}; assert len(set(name.values()) | known) == len(name) + len(known)
    for i, (kind, d) in new.items():
        d, n = bytearray(d), Node(kind, d)
        for o, _ in n.refs:
            if u32(d, o) in name: struct.pack_into("<I", d, o, name[u32(d, o)])
        if kind in (5, 6, 7, 9): count = u32(d, n.kids); d[n.kids + 4:n.kids + 4 + 4 * count] = struct.pack(f"<{count}I", *sorted(struct.unpack_from(f"<{count}I", d, n.kids + 4)))
        new[i] = kind, bytes(d)
    adopt = {up: {name[i] for i in kids} for up, kids in adopt.items()}
    # file order: settings, sounds and containers (children before their parent), then what exists, then actions and events
    depth = lambda i: 1 + depth(parent(nodes[i])) if parent(nodes[i]) in new else 0
    first = [i for i in new if new[i][0] not in (2, 3, 4, 5, 6, 7, 9)] + sorted((i for i in new if new[i][0] in (2, 5, 6, 7, 9)), key=lambda i: (-depth(i), i))
    last = sorted((i for i in new if new[i][0] in (ACTION, EVENT)), key=lambda i: (new[i][0], i))
    pack = lambda i, kind, d: struct.pack("<BII", kind, len(d) + 4, i) + d
    body = [pack(name[i], *new[i]) for i in first]; settings = (1, 8, 14, 16, 17, 18, 19, 22); done = False; out = []
    for i, (kind, s, e) in er.nodes.items():
        d = er.d[s:e]
        if i in adopt:
            n = er.node(i); kids = list(struct.unpack_from(f"<{u32(d, n.kids)}I", d, n.kids + 4)); end = n.kids + 4 + 4 * len(kids)
            kids = sorted(adopt[i] | set(kids)); d = d[:n.kids] + struct.pack(f"<{len(kids) + 1}I", len(kids), *kids) + d[end:]
        if i in choices:                                                # each hero's voice, then the setting of each added sound
            now, start, end = cases(d, n); assert not set(now) & set(choices[i]) or not any(now[v] for v in choices[i] if v in now)
            now |= {v: [name.get(k, k) for k in l] for v, l in choices[i].items()}; source = next(b for b in banks if i in b.nodes and all(k in b.nodes for l in choices[i].values() for k in l))
            _, s2, e2 = source.nodes[i]; other = source.d[s2:e2]; at = cases(other, source.node(i))[2]
            set_ = lambda d, o: {u32(d, o + 4 + 14 * k): d[o + 8 + 14 * k:o + 18 + 14 * k] for k in range(u32(d, o))}
            assert len(d) == end + 4 + 14 * u32(d, end) and len(other) == at + 4 + 14 * u32(other, at)
            tuned = set_(d, end) | {name.get(k, k): set_(other, at)[k] for l in choices[i].values() for k in l if k in set_(other, at)}
            d = d[:start] + struct.pack("<I", len(now)) + b"".join(struct.pack(f"<{len(l) + 2}I", v, len(l), *l) for v, l in now.items()) + struct.pack("<I", len(tuned)) + b"".join(struct.pack("<I", k) + v for k, v in sorted(tuned.items()))
        if not done and kind not in settings: out += body; done = True
        out.append(pack(i, kind, d))
    out += [pack(name[i], *new[i]) for i in last]; hirc = struct.pack("<I", len(er.nodes) + len(new)) + b"".join(out)
    chunks = {tag: er.d[o:o + n] for tag, o, n in er.parts}
    index, data = [list(x) for x in struct.iter_unpack("<3I", chunks[b"DIDX"])], bytearray(chunks[b"DATA"])
    for i in sorted(media): data += bytes(-len(data) % 16); index.append([i, len(data), len(media[i])]); data += media[i]
    if [x[0] for x in index[:len(er.media)]] == sorted(er.media): index.sort()
    chunks[b"HIRC"], chunks[b"DATA"], chunks[b"DIDX"] = hirc, bytes(data), b"".join(struct.pack("<3I", *x) for x in index)
    head = chunks[b"BKHD"][:20]; chunks[b"BKHD"] = head + bytes(-(8 + 20 + 8 + len(chunks[b"DIDX"]) + 8) % 16)     # recordings aligned on 16 bytes
    report["events"], report["sound bytes"] = len(events), sum(map(len, media.values()))
    return b"".join(struct.pack("<4sI", tag, len(chunks[tag])) + chunks[tag] for tag, _, _ in er.parts), report

# Title screen music (event play_m100000000, the same in both games): playlist, then its only segment, then the segment's track.
TITLE, TITLE_TRACKS = (1052091937, 534166703), (547411112, 294511973)      # tracks: Elden Ring's, Nightreign's

def title_music(er, night):
    """Elden Ring's music bank with Nightreign's title music: its length and loop. Returns (bank, recording)."""
    ours, theirs = TITLE_TRACKS; new = {ours: theirs, **{i: i for i in TITLE}}; body = {}
    for i, j in new.items():
        (kind, _, _), (kind2, s, e) = er.nodes[i], night.nodes[j]; assert kind == kind2, f"music object {i}"
        body[i] = night.d[s:e]
    # Nightreign plays it 4 dB lower than Elden Ring plays its own: same level here
    quiet = struct.pack("<2Bf", 1, 0, -4); assert body[TITLE[0]].count(quiet) == 1; body[TITLE[0]] = body[TITLE[0]].replace(quiet, struct.pack("<2Bf", 1, 0, 0))
    old = struct.pack("<2I", 1, theirs); assert body[TITLE[1]].count(old) == 1; body[TITLE[1]] = body[TITLE[1]].replace(old, struct.pack("<2I", 1, ours))
    count, plugin, stream, wem = struct.unpack_from("<2IBI", body[ours], 1); assert (count, plugin, stream) == (1, 0x40001, 1), "title recording"
    hirc = b"".join(struct.pack("<BII", kind, len(d) + 4, i) + d for i, (kind, s, e) in er.nodes.items() for d in (body.get(i, er.d[s:e]),))
    hirc = struct.pack("<I", len(er.nodes)) + hirc
    return b"".join(struct.pack("<4sI", tag, len(d)) + d for tag, o, n in er.parts for d in (hirc if tag == b"HIRC" else er.d[o:o + n],)), wem

def main():
    er_dir, nr_dir, root = map(Path, sys.argv[1:4]); undo = a.oodle(er_dir)
    asked = requested(root / "mod", undo); wanted = {fnv(f"play_{LETTERS[k]}{i:09}") for k, i in asked}
    bhd, entries, file = archive(er_dir, "sd/sd"); load = lambda p: Bank(read_file(file, bhd, entries[path_hash(p)]))
    er, others = load("/enus/cs_main.bnk"), [load(p) for p in ("/cs_smain.bnk", "/init.bnk", "/enus/vcmain.bnk")]
    banks, stores = [], []
    for name in ("sd/sd", "sd/sd_dlc01"):
        bhd2, entries2, file2 = archive(nr_dir, name); stores.append((bhd2, entries2, file2))
        for e in sorted(entries2.values(), key=lambda e: e[2]):
            file2.seek(e[2]); d = file2.read(4) if not e[3] else b""
            if e[3] or d == b"BKHD":
                d = read_file(file2, bhd2, e)
                if d[:4] == b"BKHD": banks.append(Bank(d))
    def streamed(i):
        for bhd2, entries2, file2 in stores:
            for folder in ("", "/enus"):
                e = entries2.get(path_hash(f"{folder}/wem/{str(i)[:2]}/{i}.wem"))
                if e: return read_file(file2, bhd2, e)
    # the heroes' banks and the main one first: the same object may be found, trimmed, in a creature bank
    banks.sort(key=lambda b: (b.id != er.id, -len(b.nodes)))
    # the game cuts a looping sound with the "stop_" event of the same name: without it, the sound never stops
    copied = {n for n in (f"{LETTERS[k]}{i:09}" for k, i in asked) if fnv("play_" + n) not in er.nodes and not any(fnv("play_" + n) in b.nodes for b in others)}
    wanted |= {fnv("stop_" + n) for n in copied}
    wanted -= set(load(HORSE).nodes)
    if "--without" in sys.argv: wanted -= set(map(int, Path(sys.argv[sys.argv.index("--without") + 1]).read_text().split()))   # to look for a faulty sound
    out, report = merge(er, others, banks, streamed, wanted)
    missing = [x for x in sorted(asked) if not any(fnv(f"play_{LETTERS[x[0]]}{x[1]:09}") in b.nodes for b in (er, *others, *banks))]
    dest = root / "mod/sd/enus/cs_main.bnk"; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(out); check = Bank(out)
    for i, (kind, _, _) in check.nodes.items(): check.node(i)
    assert all(e in check.nodes or not any(e in b.nodes for b in banks) or any(e in b.nodes for b in others) for e in wanted)
    talk = others[2]; night = max((b for b in banks if b.id == talk.id), key=lambda b: len(b.nodes)); picks = voices(talk, night)
    spoken, told = merge(talk, [er, *others[:2]], [night, *(b for b in banks if b is not night)], streamed, set(), picks); (dest.parent / "vcmain.bnk").write_bytes(spoken)
    check2 = Bank(spoken)
    for i in check2.nodes: check2.node(i)
    assert picks and not told["recording missing"], told
    print(f"voices: {len(picks)} switches, {told['sound bytes'] / 1e6:.1f} MB; {dict(told)}")
    # kept apart from the rest: launch.ps1 only gives this folder to the game when nightfarer.ini asks for it
    apart = root / "mod/title_music/sd"; score = others[0]
    music, wem = title_music(score, next(b for b in banks if b.id == score.id)); assert Bank(music).nodes.keys() == score.nodes.keys()
    assert path_hash(f"/wem/{str(wem)[:2]}/{wem}.wem") not in entries, "recording number already used by Elden Ring"
    (apart / f"wem/{str(wem)[:2]}").mkdir(parents=True, exist_ok=True)
    (apart / "cs_smain.bnk").write_bytes(music); (apart / f"wem/{str(wem)[:2]}/{wem}.wem").write_bytes(streamed(wem))
    endless = [n for n in sorted(copied) if fnv("play_" + n) in check.nodes and check.loops(fnv("play_" + n)) and fnv("stop_" + n) not in check.nodes]
    print("loops without a stop:", endless)
    print(f"{len(asked)} sounds requested, {len(missing)} unknown to both games; {dict(report)}; {len(out) / 1e6:.1f} MB (original {len(er.d) / 1e6:.1f})")
    print("unknown:", missing[:40])

if __name__ == "__main__": main()
