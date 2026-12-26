"""The Revenant's family: Helen, Frederick and Sebastian, with Nightreign's bodies and moves.

Their models come from convert.py (c3709, c4349, c4961). Elden Ring reads the animations of a creature cXXXY in those of
cXXX0: the family's own moves (series a002 or a004, unused by Elden Ring) are added to these files, without
changing anything for the enemies that use them. Their minds are Nightreign's too, under a number of their own: Elden Ring's ignores the "a player's spirit" order and left
Sebastian motionless. Called by skills.py.
"""
import re, struct
import hkx
from convert import write_bnd
from mind import patch
from moveset import Tae, convert_tae, leaf

# original creature, number here, Elden Ring twin, parent, animation archive, move series, action script
MEMBERS = (("c3703", "c3709", "c3703", "c3700", "c3700_div02", 4),
           ("c4340", "c4349", "c4340", "c4340", "c4340_div01", 2),
           ("c4961", "c4961", "c4960", "c4960", "c4960", 4))
# mind: Nightreign's number, number here, name of the goal
MINDS = {"c3709": (370300, 370390, "FootPage_370300"), "c4349": (434010, 434090, "PumpkinHead4Hummer434010"),
         "c4961": (496000, 496090, "Nightking_Kennzoku_Skeleton496000")}
SPECIAL, STRIKE = 705100, 9700680                              # effects given to the present spirit: its special attack (ultimate art), a hit on the spot

def quoted(raw):
    """Lua string holding exactly these bytes."""
    escape = {10: "\\n", 13: "\\r", 34: '\\"', 92: "\\\\", 0: "\\000", 26: "\\026"}
    return '"' + "".join(escape.get(c) or chr(c) for c in raw) + '"'

def mind(load, store, src, mod, er):
    """Nightreign's mind script, renumbered: the one of Elden Ring's enemies stays intact."""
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
    """Action script: the twin's, plus two orders given by an effect: the special attack, and striking on the spot to revive a downed
    hero. `chain`: Helen's mind only chains her frenzy on a noise Elden Ring does not have; her script does it. The common script
    (c9997) may come before or after."""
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
    """Block of animation `anim` of `src`, whose bytes were copied `delta` further at the end of `t`, where it takes number `new`."""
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
    """Adds to `t` the animations of `src`; `anims`: {number in src: number in t}."""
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
    """Events of a creature: almost all its attacks exist in Elden Ring, under the same variant."""
    def __init__(self, port, *variants):
        self.known = {j for v, j in port.moves if v in variants}; self.port, self.variants = port, variants
        self.sfx_events, self.effect, self.effect_file, self.lost = port.sfx_events, port.effect, port.effect_file, set()
    def behaviour(self, j):
        if j in self.known or any(self.port.assault(v, j) for v in self.variants): self.known.add(j); return j
        self.lost.add(j)
    def point(self, code): return code

def build(load, save, port, src, mod):
    """Completes the files of the parent creatures and writes the action scripts."""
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
        order = lambda g: [b[0] for b in hkx.bones(next(f[2] for f in packs[g][1] if leaf(f[1]).lower() == "skeleton.hkx"))]
        theirs, ours = order("nr"), order("er")                    # Nightreign added bones in the middle of Frederick's skeleton
        for f in motions: target[1].append([f[0], f"{folder}\\{leaf(f[1])}", f[2] if theirs == ours else hkx.renumber(f[2], theirs, ours)])
        target[1].sort(key=lambda f: f[0]); assert len({f[0] for f in target[1]}) == len(target[1])
        for name, b in {parent: packs["er"], box: target}.items(): save(mod / f"chr/{name}.anibnd.dcx", src / f"er/chr/{name}.anibnd.dcx", write_bnd(*b))
        (mod / f"action/script/{er}.hks").write_bytes(action((src / f"er/action/script/{twin}.hks").read_bytes(), er == "c3709")); mind(load, save, src, mod, er)
        print(f"{er}: {len(wanted)} moves, {len(motions)} animations, {dropped} events removed, unknown attacks {sorted(body.lost)}")
