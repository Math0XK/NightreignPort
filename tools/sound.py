"""Ajoute a la banque de sons principale d'Elden Ring les sons de Nightreign que nos animations demandent.

  python sound.py "<Game d'Elden Ring>" "<Game de Nightreign>" <racine du projet>

Les deux jeux ont la meme version du moteur sonore (Wwise, banques 135). Nightreign range les sons de chaque heros dans une banque a part ;
ici, tout ce qu'un son demande (evenement, actions, conteneurs, reglages, enregistrement) est recopie dans cs_main, toujours chargee.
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
LETTERS = "acfopsmvxbiyzegh"         # premiere lettre du nom d'un son selon son type (celui de l'evenement d'animation)

def fnv(name):
    """Numero que Wwise donne a un nom."""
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
    """Objet sonore : positions des numeros qu'il cite. `refs` : (position, sorte)."""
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
                else: ref("effect")                                     # son fabrique : ses reglages sont un objet a part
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
        assert r.o == len(d), f"objet {kind} lu de travers : {r.o} / {len(d)}"
    def children(self, r, ref):
        self.kids = r.o
        for _ in range(r.get("I")): ref("child")
    def curves(self, r):
        """Reglages pilotes par un parametre du jeu, ou par un modulateur (sorte 2) : s'il manque, le jeu refuse toute la banque."""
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
# Melangeur commun aux personnages : present dans chaque banque de creature d'Elden Ring, il n'est a personne. On apporte celui de Nightreign.
APART = {152600961: 1526009610}
HORSE = "/cs_c8000.bnk"                 # sons du cheval : Elden Ring les charge lui-meme
# Des objets de Nightreign portent un numero qu'une autre banque d'Elden Ring donne a un objet range ailleurs : la banque entiere est alors
# refusee. Tout ce qui est copie change donc de numero, sauf les evenements, que le jeu appelle par leur nom.
renamed = lambda i: fnv(f"nightfarer_{i}")
SCOPE = {"action", "target", "child"}

class Bank:
    def __init__(self, d):
        self.d, self.parts, o = d, [], 0
        while o < len(d): tag, n = struct.unpack_from("<4sI", d, o); self.parts.append((tag, o + 8, n)); o += 8 + n
        at = {tag: (o, n) for tag, o, n in self.parts}; self.version, self.id = struct.unpack_from("<2I", d, at[b"BKHD"][0])
        assert self.version == VERSION, f"banque de version {self.version}"
        self.media, self.nodes = {}, {}
        if b"DIDX" in at:
            for i, o, n in struct.iter_unpack("<3I", d[at[b"DIDX"][0]:sum(at[b"DIDX"])]): self.media[i] = at[b"DATA"][0] + o, n
        if b"HIRC" not in at: return
        o = at[b"HIRC"][0]; count, = struct.unpack_from("<I", d, o); o += 4
        for _ in range(count):
            kind, size, i = struct.unpack_from("<BII", d, o); self.nodes[i] = kind, o + 9, o + 5 + size; o += 5 + size
    def node(self, i): kind, s, e = self.nodes[i]; return Node(kind, self.d[s:e])
    def loops(self, i, seen=()):
        """Ce son tourne-t-il sans fin ?"""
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
    """Sons que nos animations et nos effets visuels (explosions, projectiles, auras) demandent : {(type, numero)}."""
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

# Voix des heros. Les deux jeux choisissent la voix d'un personnage avec le meme reglage ; Nightreign lui ajoute une valeur par heros (71 a 80).
VOICES = ("_71_Balance", "_72_Tank", "_73_Shooter", "_74_Speed", "_75_Power", "_76_Necromancer", "_77_Magic", "_78_Technical", "_79_Buffer", "_80_Attacker")

def cases(d, n):
    """Choix d'un aiguillage : {valeur: sons}, puis la position ou ils finissent."""
    r = Reader(d, n.kids); r.skip(4 * r.get("I")); start = r.o
    return {r.get("I"): [r.get("I") for _ in range(r.get("I"))] for _ in range(r.get("I"))}, start, r.o

def voices(er, night):
    """Pour chaque aiguillage de voix des deux jeux : {aiguillage: {valeur: sons de Nightreign}}."""
    out = {}; heroes = {fnv(v) for v in VOICES}
    for i, (kind, s, e) in night.nodes.items():
        if kind == 6 and i in er.nodes:
            found = {v: k for v, k in cases(night.d[s:e], night.node(i))[0].items() if v in heroes and k}
            if found: out[i] = found
    return out

def merge(er, others, banks, streamed, wanted, choices={}):
    """`er` : cs_main d'Elden Ring ; `others` : ses banques toujours chargees ; `banks` : celles de Nightreign ; `streamed(id)` : enregistrement
    hors banque, ou None. `choices` : sons a ajouter aux aiguillages de `er` (voir voices). Rend (banque, compte rendu)."""
    report = Counter(); known = set(er.nodes).union(*(b.nodes for b in others)); home = {}
    for b in banks:
        for i, (kind, _, _) in b.nodes.items():
            if kind not in (10, 11, 12, 13): home.setdefault(i, b)       # sans la musique
    for i, new in APART.items():
        if new in home or i not in home: continue                        # deja fait pour l'autre banque
        assert new not in known; home[new] = home[i]; home[i].nodes[new] = home[i].nodes[i]
    full, mixers, order, stack = set(), set(), [], [i for i in sorted(wanted) if i not in known and i in home]
    events = list(stack); stack += sorted({k for c in choices.values() for l in c.values() for k in l} - known); nodes, copies = {}, {}
    declared = next(b.d[o:o + n] for b in others for tag, o, n in b.parts if tag == b"STMG")
    def get(i):
        if i not in nodes:
            n = home[i].node(i)
            # un son qui suit un etat du jeu inconnu d'Elden Ring fait refuser toute la banque : il n'en suit plus aucun
            if n.kind in (2, 5, 6, 7, 9) and any(struct.pack("<I", g) not in declared for g in n.groups):
                n = Node(n.kind, n.d[:n.states[0]] + bytes(2) + n.d[n.states[1]:]); report["sans etat"] += 1
            nodes[i] = n
        return nodes[i]
    parent = lambda n: APART.get(u32(n.d, n.parent), u32(n.d, n.parent)) if n.kind in (2, 5, 6, 7, 9) else 0
    while stack:
        i = stack.pop()
        if i in full: continue
        full.add(i); n = get(i); up = parent(n)
        while up and up not in known and up in home:                    # la chaine des parents porte volume, bus et distances
            if get(up).kind != MIXER: stack.append(up); break
            mixers.add(up); up = parent(get(up))
        for o, what in n.refs:
            v = u32(n.d, o)
            if what in SCOPE and v in home and v not in known: stack.append(v)
    mixers -= full; chosen = full | mixers
    for i in list(chosen):                                              # reglages cites : distances, effets, etats, modulateurs
        for o, what in get(i).refs:
            v = u32(nodes[i].d, o)
            if what in ("attenuation", "effect", "state") and v and v not in known and v in home: chosen.add(v); get(v)
    pilots = {i for i in home if home[i].nodes[i][0] in (19, 20, 22)} - known
    for i in list(chosen):                                              # un reglage peut lui-meme suivre un modulateur
        if nodes[i].kind in (14, 16, 17): assert not pilots & {u32(nodes[i].d, o) for o in range(len(nodes[i].d) - 3)}, "modulateur dans un reglage"
    new, media, adopt, below = {}, {}, {}, {}
    for i in chosen: below.setdefault(parent(nodes[i]), set()).add(i)
    for i in chosen:
        n = nodes[i]; d = bytearray(n.d); report[n.kind] += 1
        for o, what in n.refs:
            v = u32(d, o)
            if v and v not in chosen and v not in known and what in ("bus", "attenuation", "effect", "state"): struct.pack_into("<I", d, o, 0); report["sans " + what] += 1
            if what == "child" and v in known: report["enfant commun"] += 1
        if n.kind == MIXER:                                             # seulement ce qui est recopie, de toutes les banques des heros
            kids = sorted(below.get(i, ()))
            d[n.kids:] = struct.pack(f"<{len(kids) + 1}I", len(kids), *kids)
        up = parent(n)
        if up: struct.pack_into("<I", d, n.parent, up)
        if up in er.nodes: adopt.setdefault(up, set()).add(i)
        elif up and up not in chosen: struct.pack_into("<I", d, n.parent, 0); report["sans parent"] += 1
        if n.kind == ACTION and n.action == 0x403:                      # « jouer » finit par le numero de la banque
            assert any(u32(d, len(d) - 4) == b.id for b in banks); struct.pack_into("<I", d, len(d) - 4, er.id)
        if n.kind == SOUND and u32(d, 0) & 15 == 1:
            stream, wem = struct.unpack_from("<BI", d, n.source)
            if wem not in er.media and wem not in media:
                data = streamed(wem) if stream else home[i].wem(wem) if wem in home[i].media else next((b.wem(wem) for b in banks if wem in b.media), None) or streamed(wem)
                if data: media[wem] = data
                else: report["enregistrement absent"] += 1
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
    # ordre du fichier : reglages, sons et conteneurs (les enfants avant leur parent), puis ce qui existe, puis actions et evenements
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
        if i in choices:                                                # la voix de chaque heros, puis le reglage de chaque son ajoute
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
    head = chunks[b"BKHD"][:20]; chunks[b"BKHD"] = head + bytes(-(8 + 20 + 8 + len(chunks[b"DIDX"]) + 8) % 16)     # enregistrements alignes sur 16 octets
    report["evenements"], report["octets de son"] = len(events), sum(map(len, media.values()))
    return b"".join(struct.pack("<4sI", tag, len(chunks[tag])) + chunks[tag] for tag, _, _ in er.parts), report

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
    # les banques des heros et la principale d'abord : le meme objet peut se trouver, allege, dans une banque de creature
    banks.sort(key=lambda b: (b.id != er.id, -len(b.nodes)))
    # le jeu coupe un son en boucle par l'evenement « stop_ » du meme nom : sans lui, le son ne s'arrete plus jamais
    copied = {n for n in (f"{LETTERS[k]}{i:09}" for k, i in asked) if fnv("play_" + n) not in er.nodes and not any(fnv("play_" + n) in b.nodes for b in others)}
    wanted |= {fnv("stop_" + n) for n in copied}
    wanted -= set(load(HORSE).nodes)
    if "--sans" in sys.argv: wanted -= set(map(int, Path(sys.argv[sys.argv.index("--sans") + 1]).read_text().split()))   # pour chercher un son fautif
    out, report = merge(er, others, banks, streamed, wanted)
    missing = [x for x in sorted(asked) if not any(fnv(f"play_{LETTERS[x[0]]}{x[1]:09}") in b.nodes for b in (er, *others, *banks))]
    dest = root / "mod/sd/enus/cs_main.bnk"; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(out); check = Bank(out)
    for i, (kind, _, _) in check.nodes.items(): check.node(i)
    assert all(e in check.nodes or not any(e in b.nodes for b in banks) or any(e in b.nodes for b in others) for e in wanted)
    talk = others[2]; night = max((b for b in banks if b.id == talk.id), key=lambda b: len(b.nodes)); picks = voices(talk, night)
    spoken, told = merge(talk, [er, *others[:2]], [night, *(b for b in banks if b is not night)], streamed, set(), picks); (dest.parent / "vcmain.bnk").write_bytes(spoken)
    check2 = Bank(spoken)
    for i in check2.nodes: check2.node(i)
    assert picks and not told["enregistrement absent"], told
    print(f"voix : {len(picks)} aiguillages, {told['octets de son'] / 1e6:.1f} Mo ; {dict(told)}")
    endless = [n for n in sorted(copied) if fnv("play_" + n) in check.nodes and check.loops(fnv("play_" + n)) and fnv("stop_" + n) not in check.nodes]
    print("boucles sans arret :", endless)
    print(f"{len(asked)} sons demandes, {len(missing)} inconnus des deux jeux ; {dict(report)} ; {len(out) / 1e6:.1f} Mo (origine {len(er.d) / 1e6:.1f})")
    print("inconnus :", missing[:40])

if __name__ == "__main__": main()
