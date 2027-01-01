"""Rewrites a Nightreign FLVER model (0x20021) in Elden Ring's layout (0x2001A).

Nightreign: one buffer per vertex attribute, no color 1, 32-bit indices beyond 65,535 vertices.
Elden Ring: a single interleaved buffer (three for cloth), mandatory color 1, same index sizes.
The number and order of meshes and vertices are preserved: the cloth simulation depends on them.
"""
import struct
from analyze import wstr

POS, WEIGHT, BONE, NORMAL, UV, TANGENT, COLOR = 0, 1, 2, 3, 5, 6, 10
UBYTE4N = 19
DEFAULT_COLOR1 = bytes.fromhex("ff0000ff")  # constant value of Elden Ring's armor
MOTION_BLUR = 0x80000000

def _pad(buf, n=16):
    buf.extend(b"\0" * (-len(buf) % n))

def tables(d):
    """Positions of the tables: (count, start) of each section."""
    dm, mt, bn, ms, vb = struct.unpack_from("<5i", d, 0x14)
    fs, bl, tx = struct.unpack_from("<3i", d, 0x50)
    out, pos = {}, 0x80
    for name, count, size in (("dummy", dm, 64), ("material", mt, 32), ("bone", bn, 128), ("mesh", ms, 48),
                              ("faceset", fs, 32), ("buffer", vb, 32), ("layout", bl, 16), ("texture", tx, 32)):
        out[name] = (count, pos); pos += count * size
    out["end"] = (0, pos)
    return out

def shift_skeleton(buf, at, delta):
    """The bone hierarchy follows the tables, with no address in the header, and holds two absolute addresses (+4 and +8).
    If they are wrong, the game reads random bone numbers there and writes -1 anywhere in memory: it crashes later, elsewhere."""
    struct.pack_into("<2i", buf, at + 4, *(v + delta for v in struct.unpack_from("<2i", buf, at + 4)))

NOWHERE = 998

def bone_names(d):
    out = []; count, at = tables(d)["bone"]
    for i in range(count):
        p, = struct.unpack_from("<i", d, at + 128 * i + 12); e = p
        while d[e:e + 2] != b"\0\0": e += 2
        out.append(d[p:e].decode("utf-16le"))
    return out

def own_space(d):
    """Expresses each attachment point in the frame of the bone that carries it, instead of its reference bone at rest."""
    import hkx
    out, (count, at), world = bytearray(d), tables(d)["dummy"], []
    turn = lambda q, v: tuple(v[i] + 2 * (q[3] * c[i] + e[i]) for c in [cross(q, v)] for e in [cross(q, c)] for i in range(3))
    cross = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    mul = lambda p, q: tuple(p[3] * q[i] + q[3] * p[i] + c[i] for c in [cross(p, q)] for i in range(3)) + (p[3] * q[3] - sum(p[i] * q[i] for i in range(3)),)
    for _, up, move, q, _ in hkx.pose(d):
        world.append((tuple(a + b for a, b in zip(world[up][0], turn(world[up][1], move))), mul(world[up][1], q)) if up >= 0 else (tuple(move), tuple(q)))
    for i in range(count):
        p = at + 64 * i; ref, = struct.unpack_from("<h", d, p + 30); bone, = struct.unpack_from("<h", d, p + 44)
        a, b = (world[k] if k >= 0 else ((0, 0, 0), (0, 0, 0, 1)) for k in (ref, bone)); back = tuple(-x for x in b[1][:3]) + (b[1][3],)
        for o in (0, 16, 32):                     # position, forward, up
            v = turn(a[1], struct.unpack_from("<3f", d, p + o))
            if o == 0: v = tuple(x + y - z for x, y, z in zip(v, a[0], b[0]))
            struct.pack_into("<3f", out, p + o, *turn(back, v))
        struct.pack_into("<h", out, p + 30, bone)
    return bytes(out)

def hold_place(d, code):
    """Attachment point `code` of a skeleton: (bone that carries it, position, quaternion) in that bone's frame."""
    import numpy as np
    d = own_space(d); count, at = tables(d)["dummy"]
    p = next(at + 64 * i for i in range(count) if struct.unpack_from("<h", d, at + 64 * i + 28)[0] == code)
    move, z, y = (np.array(struct.unpack_from("<3f", d, p + o)) for o in (0, 16, 32)); z, y = z / np.linalg.norm(z), y / np.linalg.norm(y)
    x = np.cross(y, z); x /= np.linalg.norm(x); y = np.cross(z, x)
    return bone_names(d)[struct.unpack_from("<h", d, p + 44)[0]], move, np.column_stack((x, y, z))

def points_of(d):
    """Attachment points of a model: [(number, name of the bone that carries it, position, forward, up)], in that bone's frame."""
    d = own_space(d); count, at = tables(d)["dummy"]; names = bone_names(d)
    return [(struct.unpack_from("<h", d, p + 28)[0], names[struct.unpack_from("<h", d, p + 44)[0]], *(struct.unpack_from("<3f", d, p + o) for o in (0, 16, 32))) for p in range(at, at + 64 * count, 64)]

def points_only(model, frame, points):
    """Model without mesh: the bones `frame` [(name, parent, translation, quaternion, scale)] and the points `points` (see points_of). `model`, one of the same kind, gives the headers."""
    import numpy as np
    t = tables(model); assert not t["mesh"][0] and not t["material"][0]; names = [b[0] for b in frame]
    out = bytearray(model[:0x80]); at = 0x80 + 64 * len(points); end = at + 128 * len(frame)
    for ref, bone, *axes in points:
        r = bytearray(model[t["dummy"][1]:t["dummy"][1] + 64]); i = names.index(bone)
        for o, v in zip((0, 16, 32), axes): struct.pack_into("<3f", r, o, *v)
        struct.pack_into("<2h", r, 28, ref, i); struct.pack_into("<h", r, 44, i); out += r
    ups = [b[1] for b in frame]; links = []
    for i, (_, up, move, (x, y, z, w), scale) in enumerate(frame):
        family = [k for k, v in enumerate(ups) if v == up]; j = family.index(i); child = next((k for k, v in enumerate(ups) if v == i), -1)
        after, before = family[j + 1] if j + 1 < len(family) else -1, family[j - 1] if j else -1
        m10, m11, m12, m20, m00 = 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 1 - 2 * (y * y + z * z)
        r = bytearray(model[t["bone"][1]:t["bone"][1] + 128])                                       # rotation X, then Z, then Y
        struct.pack_into("<3f", r, 0, *move); struct.pack_into("<3f", r, 16, np.arctan2(-m12, m11), np.arctan2(-m20, m00), np.arcsin(np.clip(m10, -1, 1))); struct.pack_into("<2h", r, 28, up, child)
        struct.pack_into("<3f", r, 32, *scale); struct.pack_into("<2h", r, 44, after, before); out += r; links.append((up, child, after, before, i, 0))
    table = b"".join(struct.pack("<4h2i", *x) for x in links); first = end + 32
    out += struct.pack("<2h2i", len(frame), len(frame), first, first + len(table)) + bytes(20) + table * 2
    for i, name in enumerate(names):
        struct.pack_into("<i", out, at + 128 * i + 12, len(out)); out += name.encode("utf-16le") + b"\0\0"
    out += bytes(-len(out) % 16)
    for o, v in ((8, 0x2001A), (12, len(out)), (0x14, len(points)), (0x1C, len(frame)), (0x68, 4), (0x74, 0)): struct.pack_into("<i", out, o, v)      # see to_elden_ring
    return bytes(out)

def hang(d, last, bone, move, turn):
    """Hangs from bone `bone` of the character a model attached to a weapon "welded to the skeleton" (WepAbsorpPosParam, isSkeletonBind). For these weapons
    the game ignores attachment points: each bone follows the character's bone of the same name, and a model that has none stays at their feet.
    Two bones nothing uses, right after bones 0 to `last`, become the first ones: `bone`, then NF_Hold, which carries the position in the hand."""
    import numpy as np
    out, t, names = bytearray(d), tables(d), bone_names(d); count, at = t["bone"]; new = {i: i + 2 for i in range(last + 1)} | {last + 1: 0, last + 2: 1}
    assert not any(struct.unpack_from("<h", d, at + 128 * i + 28)[0] in (last + 1, last + 2) for i in range(count))
    moved = lambda v: new.get(v, v)
    for i, j in new.items(): out[at + 128 * j:at + 128 * j + 128] = d[at + 128 * i:at + 128 * i + 128]
    def rest(i, move, m):                                    # rotation X, then Z, then Y
        z = np.arcsin(np.clip(m[1, 0], -1, 1)); angles = np.arctan2(-m[1, 2], m[1, 1]), np.arctan2(-m[2, 0], m[0, 0]), z
        struct.pack_into("<3f", out, at + 128 * i, *move); struct.pack_into("<3f", out, at + 128 * i + 16, *angles); struct.pack_into("<3f", out, at + 128 * i + 32, 1, 1, 1)
    rest(0, -turn.T @ move, turn.T); rest(1, move, turn)     # at rest, the two cancel out: the model does not move
    for i, name in enumerate((bone, "NF_Hold")):
        p, = struct.unpack_from("<i", out, at + 128 * i + 12); room = len(names[last + 1 + i]); assert len(name) <= room
        out[p:p + 2 * room] = name.encode("utf-16le").ljust(2 * room, b"\0")
    links = []
    for i in range(count):
        p = at + 128 * i; up, child = struct.unpack_from("<2h", out, p + 28); after, before = struct.unpack_from("<2h", out, p + 44)
        up, child, after, before = (moved(v) if v >= 0 else -1 for v in (up, child, after, before))
        if i == 0: up, child, after, before = -1, 1, -1, -1
        elif i == 1: up, child, after, before = 0, 2, -1, -1
        elif i == 2: up, after, before = 1, -1, -1
        struct.pack_into("<2h", out, p + 28, up, child); struct.pack_into("<2h", out, p + 44, after, before); links.append((up, child, after, before, i, 0))
    end = t["end"][1]; a, b = struct.unpack_from("<2h", out, end); assert a == b == count
    for start in struct.unpack_from("<2i", out, end + 4):
        for i, x in enumerate(links): struct.pack_into("<4h2i", out, start + 16 * i, *x)
    for i in range(t["dummy"][0]):
        for o in (30, 44):
            v, = struct.unpack_from("<h", out, t["dummy"][1] + 64 * i + o); struct.pack_into("<h", out, t["dummy"][1] + 64 * i + o, moved(v))
    data, = struct.unpack_from("<i", d, 12)
    for m in range(t["mesh"][0]):
        q = t["mesh"][1] + 48 * m; struct.pack_into("<i", out, q + 16, moved(struct.unpack_from("<i", d, q + 16)[0])); n, ids = struct.unpack_from("<2i", d, q + 40)
        for k in struct.unpack_from(f"<{n}i", d, ids):
            _, layout, stride, size, _, _, _, off = struct.unpack_from("<8i", d, t["buffer"][1] + 32 * k); members, _, _, mo = struct.unpack_from("<4i", d, t["layout"][1] + 16 * layout)
            start = next(x[1] for x in (struct.unpack_from("<5i", d, mo + 20 * j) for j in range(members)) if x[3] == BONE and x[2] == 17)
            for b in range(4):
                s = slice(data + off + start + b, data + off + size * stride, stride); out[s] = bytes(map(moved, d[s]))
    return bytes(out)

def add_points(d, other, points=None, carry={}):
    """Adds to skeleton `d` (without mesh) the attachment points `other` has on top, on the bones of the same name.
    With `points`, `other` is another creature: {point: number to give it} (under 1000: beyond, it is a weapon), and `carry` gives the bone that carries each one."""
    t, bones, theirs = tables(d), bone_names(d), bone_names(other); assert not t["mesh"][0] and not t["material"][0]
    count, at = t["dummy"]; have = {struct.unpack_from("<h", d, at + 64 * i + 28)[0] for i in range(count)}; new, ids = bytearray(), []
    if points: other, theirs = own_space(other), [carry.get(n, n) for n in theirs]; at_other = tables(other)["dummy"][1]
    else: at_other = at
    where = lambda i: bones.index(theirs[i]) if 0 <= i < len(theirs) and theirs[i] in bones else -1
    for i in range(tables(other)["dummy"][0]):
        r = bytearray(other[at_other + 64 * i:at_other + 64 * i + 64]); ref, parent = struct.unpack_from("<2h", r, 28); attach, = struct.unpack_from("<h", r, 44)
        if points:
            if ref not in points: continue
            ref = points[ref]; struct.pack_into("<h", r, 28, ref)
        assert not points or ref not in have
        if ref in have: continue
        struct.pack_into("<h", r, 30, where(parent)); struct.pack_into("<h", r, 44, where(attach)); assert attach < 0 or where(attach) >= 0
        new += r; ids.append(ref)
    if NOWHERE not in have:                       # where to put a model that must not be seen
        r = bytearray(d[at:at + 64]); struct.pack_into("<3f", r, 0, 0, -300, 0); struct.pack_into("<2h", r, 28, NOWHERE, 0); struct.pack_into("<h", r, 44, 0)
        new += r; ids.append(NOWHERE)
    out, end = bytearray(d), at + 64 * count
    for i in range(t["bone"][0]):
        q = t["bone"][1] + 128 * i + 12; struct.pack_into("<i", out, q, struct.unpack_from("<i", d, q)[0] + len(new))
    shift_skeleton(out, t["end"][1], len(new))
    struct.pack_into("<i", out, 12, struct.unpack_from("<i", d, 12)[0] + len(new)); struct.pack_into("<i", out, 0x14, count + len(ids))
    return bytes(out[:end] + new + out[end:]), ids

def true_size(d):
    """Effect model sized and turned by its first bone only: the bone goes into the vertices. Elden Ring does not read it there: the shine of the Executor's
    cursed sword, a hundredth of its size enlarged two hundred times by the effect, filled the screen, then stood at a right angle to the blade."""
    from math import cos, sin
    t, out = tables(d), bytearray(d); data, = struct.unpack_from("<i", d, 12); bone = t["bone"][1]; scale, turn = (struct.unpack_from("<3f", d, bone + o) for o in (32, 16))
    if all(abs(s - 1) < 0.01 for s in scale) and all(abs(a) < 0.001 for a in turn): return d
    assert all(d[t["mesh"][1] + 48 * m] == 0 and struct.unpack_from("<i", d, t["mesh"][1] + 48 * m + 16)[0] == 0 for m in range(t["mesh"][0])), "moved bone under a moving mesh"
    assert not any(struct.unpack_from("<3f", d, bone)) and abs(turn[1]) < 0.001 and abs(turn[2]) < 0.001, "only a turn around X is known"
    c, s = round(cos(turn[0]), 6), round(sin(turn[0]), 6); spin = lambda v: (v[0], v[1] * c - v[2] * s, v[1] * s + v[2] * c)
    for k in range(t["buffer"][0]):
        _, layout, stride, count, _, _, _, off = struct.unpack_from("<8i", d, t["buffer"][1] + k * 32); members, _, _, mo = struct.unpack_from("<4i", d, t["layout"][1] + layout * 16)
        for _, start, kind, sem, _ in (struct.unpack_from("<5i", d, mo + j * 20) for j in range(members)):
            if sem not in (POS, 3, 6): continue                        # position, normal, tangent
            assert kind == (2 if sem == POS else 17)
            for v in range(data + off + start, data + off + start + count * stride, stride):
                if sem == POS: struct.pack_into("<3f", out, v, *spin([x * m for x, m in zip(struct.unpack_from("<3f", d, v), scale)]))
                else: out[v:v + 3] = bytes(min(max(round(x) + 127, 0), 255) for x in spin([b - 127 for b in d[v:v + 3]]))
    low, high = (spin([x * m for x, m in zip(struct.unpack_from("<3f", d, bone + o), scale)]) for o in (48, 64))
    for o, pick in ((48, min), (64, max)): struct.pack_into("<3f", out, bone + o, *map(pick, low, high))
    struct.pack_into("<3f", out, bone + 16, 0, 0, 0); struct.pack_into("<3f", out, bone + 32, 1, 1, 1); return bytes(out)

def streams(d, t, mesh):
    """Attributes of a mesh: list of (semantic, index, type, size, data)."""
    data, = struct.unpack_from("<i", d, 12)
    n, ids = struct.unpack_from("<2i", d, t["mesh"][1] + mesh * 48 + 40)
    out = []
    for k in struct.unpack_from(f"<{n}i", d, ids):
        _, layout, stride, count, _, _, _, off = struct.unpack_from("<8i", d, t["buffer"][1] + k * 32)
        members, _, _, mo = struct.unpack_from("<4i", d, t["layout"][1] + layout * 16)
        m = [struct.unpack_from("<5i", d, mo + j * 20) for j in range(members)]
        for j, (_, start, kind, sem, idx) in enumerate(m):
            size = (m[j + 1][1] if j + 1 < members else stride) - start
            raw = bytearray(size * count)
            for b in range(size): raw[b::size] = d[data + off + start + b: data + off + count * stride: stride]
            out.append((sem, idx, kind, size, bytes(raw)))
    return out

def bone_count(by, count):
    """Number of distinct bones named by a mesh. Elden Ring sizes its bone table with this value, written in
    each face set; Nightreign leaves it at 0. At 0, the game writes outside the table and crashes later, anywhere.
    Bone 0 when it only fills zero-weight slots is not counted (2,972 original meshes out of 3,157):
    counting it leaves a -1 slot in that table."""
    if (BONE, 0) not in by:
        return len(set(by[NORMAL, 0][4][3::4])) if by[NORMAL, 0][3] == 4 else 1
    if (WEIGHT, 0) not in by: return 1  # drawn without weights
    _, _, _, size, ids = by[BONE, 0]
    bones = ids if size == 4 else struct.unpack(f"<{count * 4}H", ids)
    weights = by[WEIGHT, 0][4] if by[WEIGHT, 0][3] == 4 else struct.unpack(f"<{count * 4}h", by[WEIGHT, 0][4])
    used = set(bones)
    if 0 in used and len(used) > 1 and not any(b == 0 and w for b, w in zip(bones, weights)): used.discard(0)
    return len(used)

def without_bones(members, group):
    """Twin layout, without bones nor weights. No mesh names it, but Elden Ring looks for it for each layout
    with bones (1,218 cases out of 1,233 in its models). Absent from Nightreign: without it, the game corrupts its memory."""
    out, offset = [], 0
    for sem, idx, kind, size, _ in members:
        if sem in (WEIGHT, BONE): continue
        out.append((group, offset, kind, sem, idx)); offset += size
    return out

def with_bones(members, group):
    """The opposite, for rigid meshes: Elden Ring's weapons all have the layout with bones and weights too."""
    at = next(i for i, x in enumerate(members) if x[0] == TANGENT) + 1
    out, offset = [], 0
    for sem, idx, kind, size, *_ in members[:at] + [(BONE, 0, 17, 4), (WEIGHT, 0, UBYTE4N, 4)] + members[at:]:
        out.append((group, offset, kind, sem, idx)); offset += size
    return out

def known_formats(src, count):
    """Brings texture coordinates back to the formats Elden Ring's outfits use."""
    out = []
    for sem, idx, kind, size, raw in src:
        if (sem, idx, kind) == (UV, 0, 21):  # a single pair: doubled, as on the other meshes
            wide = bytearray(8 * count)
            for b in range(8): wide[b::8] = raw[b % 4::4]
            kind, size, raw = 22, 8, bytes(wide)
        out.append((sem, idx, kind, size, raw))
    return out

FACE = ("Jaw", "Lips_Lower", "L_eyeA", "L_eyeB", "R_eyeA", "R_eyeB")

def face_rest(d, player):
    """Gives the face bones the rest position of the player's skeleton. The game always places them there: with the model's own (up to 26 mm
    apart), the eyelids cover the eyes and the mouth is distorted."""
    mine, theirs = bone_names(d), bone_names(player); at, ref = tables(d)["bone"][1], tables(player)["bone"][1]
    out, up = bytearray(d), lambda b, names, i: names[k] if (k := struct.unpack_from("<h", b, i + 28)[0]) >= 0 else None
    for n in FACE if all(n in mine for n in FACE) else ():
        i, j = at + 128 * mine.index(n), ref + 128 * theirs.index(n)
        if up(d, mine, i) != up(player, theirs, j): continue      # bone detached from the skeleton: no vertex follows it
        out[i:i + 12] = player[j:j + 12]; out[i + 16:i + 28] = player[j + 16:j + 28]
    return bytes(out)

def eye_centres(points):
    """Center of each vertex's eyeball, as 4 half floats. The eye shader draws the iris around it; some Nightreign
    models leave it at zero. Those that give it (5020, 5040, 5060) confirm this computation: the radius is half the mesh's height."""
    xyz = list(struct.iter_unpack("<3f", points)); x, y, z = zip(*xyz)
    r = (max(y) - min(y)) / 2; side, up, front = max(map(abs, x)) - r, (max(y) + min(y)) / 2, min(z) + r
    return b"".join(struct.pack("<4e", side if v[0] > 0 else -side, up, front, 0) for v in xyz)

def to_elden_ring(d, unread=lambda material: ()):
    """unread(material) -> the (semantic, index) of the vertices its Elden Ring shader does not know, left out."""
    assert d[:8] == b"FLVER\0L\0" and struct.unpack_from("<i", d, 8)[0] == 0x20021, "Nightreign FLVER expected"
    t = tables(d)
    data, = struct.unpack_from("<i", d, 12)
    layouts, buffers, facesets, meshes, blob = [], [], [], [], bytearray()

    for m in range(t["mesh"][0]):
        fields = list(struct.unpack_from("<12i", d, t["mesh"][1] + m * 48))
        # --- faces: 32-bit indices kept. Elden Ring requires them beyond 65,535 vertices.
        sets = [list(struct.unpack_from("<IBBh6i", d, t["faceset"][1] + k * 32))
                for k in struct.unpack_from(f"<{fields[8]}i", d, fields[9])]
        first = len(facesets)
        # Each face set has its own data, motion blur included: Elden Ring never shares them.
        facesets += [s[:7] + [0, 32 if s[8] == 32 else 16, 0] for s in sets]
        facesets += [[x[0] | MOTION_BLUR] + x[1:] for x in facesets[first:]]
        for x in facesets[first:]:
            raw = d[data + x[5]: data + x[5] + x[6]]; _pad(blob); x[5] = len(blob); blob += raw
        fset_ids = list(range(first, len(facesets)))
        # --- vertices
        src = streams(d, t, m)
        count = len(src[0][4]) // src[0][3]
        by = {(s[0], s[1]): s for s in src}
        bones = bone_count(by, count)
        for x in facesets[first:]: x[3] = bones
        if not fields[0] and (BONE, 0) in by:
            # rigid mesh: Elden Ring reads the bone in the 4th component of the normal, already filled
            assert by[BONE, 0][4][::by[BONE, 0][3]] == by[NORMAL, 0][4][3::4], f"mesh {m}: bone and normal differ"
            src.remove(by.pop((BONE, 0)))
        name = struct.unpack_from("<i", d, t["material"][1] + fields[1] * 32 + 4)[0]
        skip = unread(wstr(d, name))
        src = [s for s in known_formats(src, count) if (s[0], s[1]) not in skip]
        by = {(s[0], s[1]): s for s in src}
        if wstr(d, name).lower().rsplit(".", 1)[0].endswith("_eye"):
            src = [(*s[:4], eye_centres(by[POS, 0][4])) if s[0] == UV and s[2] == 0x2e and not any(s[4]) else s for s in src]
            by = {(s[0], s[1]): s for s in src}
        if (COLOR, 1) not in by:
            at = next(i for i, s in enumerate(src) if s[0] == UV)
            src.insert(at, (COLOR, 1, UBYTE4N, 4, DEFAULT_COLOR1 * count))
        if (POS, 1) in by:  # cloth
            head = [(POS, 0), (NORMAL, 0), (TANGENT, 0)]
            groups = [[by[k] for k in head], [s for s in src if (s[0], s[1]) not in head + [(POS, 1)]],
                      [by[POS, 1]] + [(k[0], 1) + by[k][2:] for k in head[1:]]]
        else:
            groups = [src]
        vb_ids = []
        for g, members in enumerate(groups):
            layout, offset = [], 0
            for sem, idx, kind, size, _ in members:
                layout.append((g, offset, kind, sem, idx)); offset += size
            twins = [without_bones(members, g), layout]
            if (POS, 1) not in by and (BONE, 0) not in by: twins.append(with_bones(members, g))
            for l in twins:
                if l not in layouts: layouts.append(l)
            out = bytearray(offset * count)
            for (_, start, *_), (_, _, _, size, raw) in zip(layout, members):
                for b in range(size): out[start + b::offset] = raw[b::size]
            _pad(blob)
            vb_ids.append(len(buffers))
            buffers.append((g, layouts.index(layout), offset, count, 0, 0, len(out), len(blob)))
            blob += out
        meshes.append((fields, fset_ids, vb_ids))
    _pad(blob)
    # layouts without bones come first, as in every Elden Ring model
    order = sorted(range(len(layouts)), key=lambda i: any(x[3] in (WEIGHT, BONE) for x in layouts[i]))
    layouts = [layouts[i] for i in order]
    buffers = [(b[0], order.index(b[1])) + b[2:] for b in buffers]

    # --- new tables, then the old block of names and properties shifted by `delta`
    n = {"dummy": t["dummy"][0], "material": t["material"][0], "bone": t["bone"][0], "texture": t["texture"][0]}
    end = (0x80 + n["dummy"] * 64 + n["material"] * 32 + n["bone"] * 128 + len(meshes) * 48 + len(facesets) * 32
           + len(buffers) * 32 + len(layouts) * 16 + n["texture"] * 32)
    old = t["end"][1]
    end += (old - end) % 16
    delta, tail = end - old, bytearray(d[old:data])
    _pad(tail)
    shift_skeleton(tail, 0, delta)
    moved = lambda v: v + delta if v else 0
    def append(raw):
        pos = end + len(tail); tail.extend(raw); return pos
    out = bytearray(d[:t["mesh"][1]])
    for i in range(n["material"]):
        p = t["material"][1] + i * 32; r = list(struct.unpack_from("<8i", out, p))
        for k in (0, 1, 5): r[k] = moved(r[k])
        struct.pack_into("<8i", out, p, *r)
    for i in range(n["bone"]):
        p = t["bone"][1] + i * 128 + 12; struct.pack_into("<i", out, p, moved(struct.unpack_from("<i", out, p)[0]))
    layout_rows = [(len(l), 0, 0, append(b"".join(struct.pack("<5i", *x) for x in l))) for l in layouts]
    for fields, fs, vb in meshes:
        assert fields[5] == 0, "per-mesh bone list not supported"
        fields[6], fields[7] = moved(fields[6]), end + len(tail)
        fields[8:12] = [len(fs), append(struct.pack(f"<{len(fs)}i", *fs)), len(vb), append(struct.pack(f"<{len(vb)}i", *vb))]
        out += struct.pack("<12i", *fields)
    for x in facesets: out += struct.pack("<IBBh6i", *x)
    for x in buffers: out += struct.pack("<8i", *x)
    for x in layout_rows: out += struct.pack("<4i", *x)
    for i in range(n["texture"]):
        r = list(struct.unpack_from("<8i", d, t["texture"][1] + i * 32)); r[0], r[1] = moved(r[0]), moved(r[1])
        out += struct.pack("<8i", *r)
    out += b"\0" * (end - len(out))
    _pad(tail)
    out += tail
    struct.pack_into("<3i", out, 8, 0x2001A, len(out), len(blob))
    struct.pack_into("<2i", out, 0x20, len(meshes), len(buffers))
    struct.pack_into("<2i", out, 0x50, len(facesets), len(layouts))
    struct.pack_into("<i", out, 0x68, 4)
    struct.pack_into("<i", out, 0x74, 0)
    return bytes(out + blob)
