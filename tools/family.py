"""Famille de la Revenante : Helen, Frederick et Sebastian, avec les corps et les gestes de Nightreign.

Leurs modeles viennent de convert.py (c3709, c4349, c4961). Elden Ring lit les animations d'une creature cXXXY dans celles de
cXXX0 : les gestes propres a la famille (series a002 ou a004, inutilisees par Elden Ring) sont ajoutes a ces fichiers, sans
rien changer aux ennemis qui s'en servent. Leur intelligence est aussi celle de Nightreign, sous un numero a elle : celle d'Elden Ring ignore l'ordre « esprit d'un joueur » et laissait
Sebastian immobile. Appele par skills.py.
"""
import re, struct
from convert import write_bnd
from mind import patch
from moveset import Tae, convert_tae, leaf

# creature d'origine, numero ici, jumelle d'Elden Ring, parente, archive des animations, serie de gestes, script d'action
MEMBERS = (("c3703", "c3709", "c3703", "c3700", "c3700_div02", 4),
           ("c4340", "c4349", "c4340", "c4340", "c4340_div01", 2),
           ("c4961", "c4961", "c4960", "c4960", "c4960", 4))
# intelligence : numero de Nightreign, numero ici, nom du but
MINDS = {"c3709": (370300, 370390, "FootPage_370300"), "c4349": (434010, 434090, "PumpkinHead4Hummer434010"),
         "c4961": (496000, 496090, "Nightking_Kennzoku_Skeleton496000")}
SPECIAL, STRIKE = 705100, 9700680                              # effets donnes a l'esprit present : son attaque speciale (technique ultime), un coup sur place

def quoted(raw):
    """Chaine Lua contenant exactement ces octets."""
    escape = {10: "\\n", 13: "\\r", 34: '\\"', 92: "\\\\", 0: "\\000", 26: "\\026"}
    return '"' + "".join(escape.get(c) or chr(c) for c in raw) + '"'

def mind(load, store, src, mod, er):
    """Script d'intelligence de Nightreign, renumerote : celui des ennemis d'Elden Ring reste intact."""
    old, new, goal = MINDS[er]; a, b = str(old), str(new); assert len(a) == len(b)
    head, files = load(src / f"nr/script/{old}_battle.luabnd.dcx"); out = []
    for i, name, d in files:
        d = bytes(d)
        if name.endswith(".lua"):
            d = patch(d, {}, {f"GOAL_{goal}_Battle": new, f"GOAL_{goal}_AfterAttackAct": new + 1}).replace(a.encode(), b.encode())
        else: d = d.replace(a.encode("utf-16-le"), b.encode("utf-16-le"))
        out.append([i, name.replace(a, b), d])
    dest = mod / f"script/{new}_battle.luabnd.dcx"; dest.parent.mkdir(parents=True, exist_ok=True)
    store(dest, src / f"er/script/{old}_battle.luabnd.dcx", write_bnd(head, out))

def action(script, chain):
    """Script d'action : celui de la jumelle, plus deux ordres donnes par un effet : l'attaque speciale, et frapper sur place pour relever un heros a
    terre. `chain` : l'intelligence de Helen n'enchaine sa frenesie que sur un bruit qu'Elden Ring n'a pas ; son script le fait. Le script commun
    (c9997) peut venir avant ou apres."""
    return (b"local f = loadstring(" + quoted(script).encode("latin1") + b', "family"); f()\n' + f'''local had, step, left = {{}}, 0, 0
local function new(id) local now, was = env(1116, id) == TRUE, had[id]; had[id] = now; return now and not was end
local function orders(old)
  return function(...)
    if new({SPECIAL}) then ResetRequest(); Fire("W_Event20005"); step, left = 1, {900 if chain else 0} end
    if new({STRIKE}) and left <= 0 then ResetRequest(); Fire("W_Attack3000") end
    if left > 0 then
      left = left - 1
      if env(1116, 5029 + step) == TRUE then Fire("W_Event" .. (20005 + step)); step = step + 1; if step > 3 then left = 0 end end
    end
    return old(...)
  end
end
local common = rawget(_G, "Update")
if common then Update = orders(common)
else setmetatable(_G, {{__newindex = function(t, k, v) if k == "Update" then v = orders(v) end; rawset(t, k, v) end}}) end
'''.encode())

def relocate(t, anim, src, delta, new):
    """Bloc de l'animation `anim` de `src`, dont les octets ont ete copies `delta` plus loin a la fin de `t`, ou elle prend le numero `new`."""
    d, o = t.d, src.anims[anim] + delta; q = lambda p: struct.unpack_from("<q", d, p)[0]
    def shift(p):
        if q(p) > 0: struct.pack_into("<q", d, p, q(p) + delta)
    for k in range(4): shift(o + 8 * k)
    first, groups, _, head = struct.unpack_from("<4q", d, o); n, ng = struct.unpack_from("<2i", d, o + 32)
    for k in range(n):
        for j in range(3): shift(first + 24 * k + 8 * j)
        shift(q(first + 24 * k + 16) + 8)
    for k in range(ng):
        count, = struct.unpack_from("<q", d, groups + 32 * k); shift(groups + 32 * k + 8); shift(groups + 32 * k + 16)
        members = q(groups + 32 * k + 8); struct.pack_into(f"<{count}i", d, members, *(m + delta for m in struct.unpack_from(f"<{count}i", d, members)))
        info = q(groups + 32 * k + 16)
        if info > 0: shift(info + 8)
    shift(head + 8); body = q(head + 8); shift(body)
    t.anims[new] = o

def merge(t, src, anims):
    """Ajoute a `t` les animations de `src` ; `anims` : {numero dans src: numero dans t}."""
    assert not set(anims.values()) & set(t.anims) and len(set(anims.values())) == len(anims)
    delta = t.append(bytes(src.d))
    for anim, new in anims.items(): relocate(t, anim, src, delta, new)
    ids, rows = sorted(t.anims), []
    table = t.append(b"".join(struct.pack("<2q", k, t.anims[k]) for k in ids))
    for n, k in enumerate(ids):
        if rows and rows[-1][1] == k - 1: rows[-1][1] = k
        else: rows.append([k, k, table + 16 * n])
    at = t.append(b"".join(struct.pack("<2iq", *r) for r in rows)); head = t.append(struct.pack("<2q", len(rows), at))
    struct.pack_into("<i", t.d, 0x54, len(ids)); struct.pack_into("<2q", t.d, 0x58, table, head)
    again = Tae(bytes(t.d)); assert again.anims == t.anims
    times = lambda x, a: [(k, [struct.unpack_from("<f", x.d, p)[0] for p in struct.unpack_from("<2q", x.d, at)]) for at, k, _ in x.events(a)]
    for anim, new in anims.items(): assert times(again, new) == times(src, anim) and again.source(new) == src.source(anim), anim

class Body:
    """Evenements d'une creature : ses attaques existent presque toutes dans Elden Ring, sous la meme variante."""
    def __init__(self, port, *variants):
        self.known = {j for v, j in port.moves if v in variants}; self.port, self.variants = port, variants
        self.sfx_events, self.effect, self.effect_file, self.lost = port.sfx_events, port.effect, port.effect_file, set()
    def behaviour(self, j):
        if j in self.known or any(self.port.assault(v, j) for v in self.variants): self.known.add(j); return j
        self.lost.add(j)
    def point(self, code): return code

def build(load, save, port, src, mod):
    """Complete les fichiers des creatures parentes et ecrit les scripts d'action."""
    for nr, er, twin, parent, box, group in MEMBERS:
        tae = lambda g: next(f for f in packs[g][1] if f[1].endswith(".tae"))
        packs = {g: load(src / f"{g}/chr/{parent}.anibnd.dcx") for g in ("er", "nr")}
        t, other = Tae(tae("er")[2]), Tae(tae("nr")[2]); kinds = {k for a in t.anims for _, k, _ in t.events(a)}
        wanted = [a for a in other.anims if a // 1000000 == group]; other.only(set(wanted)); body = Body(port, int(parent[1:]) * 10, int(twin[1:]) * 10)
        other, dropped = convert_tae(bytes(other.d), bytes(t.d[0x30:0x38]), kinds, None, body)
        merge(t, other, {a: a for a in wanted}); tae("er")[2] = bytes(t.d)
        same = box == parent; target = packs["er"] if same else load(src / f"er/chr/{box}.anibnd.dcx")
        extra = packs["nr"] if same else load(src / f"nr/chr/{box}.anibnd.dcx")
        kit = lambda b: next(f[2] for f in b[1] if f[1].endswith("compendium")); assert kit(target) == kit(extra), box
        motions = [f for f in extra[1] if re.fullmatch(rf"a{group:03}_\d{{6}}\.hkx", leaf(f[1]).lower())]
        folder = next(f[1] for f in target[1] if leaf(f[1]).lower().startswith("a0")).rsplit("\\", 1)[0]; have = {f[0] for f in target[1]}
        assert motions and not have & {f[0] for f in motions}
        for f in motions: target[1].append([f[0], f"{folder}\\{leaf(f[1])}", f[2]])
        target[1].sort(key=lambda f: f[0]); assert len({f[0] for f in target[1]}) == len(target[1])
        for name, b in {parent: packs["er"], box: target}.items(): save(mod / f"chr/{name}.anibnd.dcx", src / f"er/chr/{name}.anibnd.dcx", write_bnd(*b))
        (mod / f"action/script/{er}.hks").write_bytes(action((src / f"er/action/script/{twin}.hks").read_bytes(), er == "c3709")); mind(load, save, src, mod, er)
        print(f"{er} : {len(wanted)} gestes, {len(motions)} animations, {dropped} evenements retires, attaques inconnues {sorted(body.lost)}")
