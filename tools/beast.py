"""Turns the Executor's beast (Nightreign's creature c0010) into a transformation of the player.

  python tools/beast.py "<Elden Ring's Game folder>" <project root>

Nightreign hides the player and makes the beast appear in their place; Elden Ring's engine cannot do that. Here, the beast is an outfit
(bd_m_5971) whose bones carry names of the player's bones, and its animations are recomputed for the player's skeleton: on screen, each
bone is where it is in Nightreign. The tail and neck borrow the player's free bones (Xtra_Multipurpose_Bone).

Reads _work/nr/chr/c0010* and _work/er/chr/c0000*; writes _work/nr/parts/bd_m_5971* (which convert.py then converts like an outfit) and
_work/nr/beast/a396_*.hkx (which skills.py adds to the game). Requires numpy.
"""
import re, struct, sys
from pathlib import Path
import numpy as np
import analyze as a
import flver, hkx
from convert import read_bnd, write_bnd, compressor
from tagfile import Tagfile

ID, DONOR = 5971, 5090        # outfit created; outfit whose file is reused
CAT = 396                     # category of its animations in Elden Ring
HORNS = 2                     # mesh that only appears for an instant, during an attack: folded away
LEAF = lambda f: f[1].replace("\\", "/").rsplit("/", 1)[-1].lower()

EXTRA = [f"Xtra_Multipurpose_Bone{x}" for x in [f"01_{i:02}" for i in range(1, 11)] + [f"02_{i:02}" for i in range(1, 11)]]
CARRY = {f"Tail_Line_{i:02}": EXTRA[i - 1] for i in range(1, 8)} | {"Neck1": EXTRA[7], "Neck2": EXTRA[8], "Jaw02": EXTRA[9], "Root": "RootPos"}
FINGERS = {"01": "1", "0102": "11", "02": "2", "0202": "21", "03": "3", "0302": "31", "04": "4", "0402": "41", "05": "01", "0502": "02"}
TOES = {"L_Toe_Root": "L_Toe0", "L_Toe_0": "L_Foot_Dummy1", "L_Toe_0_02": "L_Foot_Dummy2", "L_Toe_01": "L_Calf_Skirt", "L_Toe_0102": "L_Knee_Skirt", "L_Toe_02": "L_Thigh_Skirt"}
for side in "LR":
    CARRY |= {f"{side}_Finger_{k}": f"{side}_Finger{v}" for k, v in FINGERS.items()} | {side + k[1:]: side + v[1:] for k, v in TOES.items()}
    CARRY |= {f"{side}_Toe_{k}": EXTRA[10 + i + 5 * (side == "R")] for i, k in enumerate(("0202", "03", "0302", "04"))}

# ------------------------------------------------------------ model
def rename(d):
    """Gives the bones the names of the player's bones that will carry them; the new names go after the others, right before the data."""
    t, out, (data,) = flver.tables(d), bytearray(d), struct.unpack_from("<i", d, 12); names, new = flver.bone_names(d), bytearray()
    assert not set(CARRY.values()) & set(names), set(CARRY.values()) & set(names)
    for i, n in enumerate(names):
        if n in CARRY: struct.pack_into("<i", out, t["bone"][1] + 128 * i + 12, data + len(new)); new += CARRY[n].encode("utf-16-le") + b"\0\0"
    new += bytes(-len(new) % 16); struct.pack_into("<i", out, 12, data + len(new))
    return bytes(out[:data] + new + out[data:])

def fold(d, mesh):
    """Shrinks a mesh to a point: it can no longer be seen."""
    t, out, (data,) = flver.tables(d), bytearray(d), struct.unpack_from("<i", d, 12); n, ids = struct.unpack_from("<2i", d, t["mesh"][1] + 48 * mesh + 40)
    for k in struct.unpack_from(f"<{n}i", d, ids):
        _, layout, stride, count, _, _, _, off = struct.unpack_from("<8i", d, t["buffer"][1] + 32 * k); members, _, _, mo = struct.unpack_from("<4i", d, t["layout"][1] + 16 * layout)
        for j in range(members):
            _, start, _, sem, _ = struct.unpack_from("<5i", d, mo + 20 * j)
            if sem == flver.POS:
                for v in range(count): struct.pack_into("<3f", out, data + off + start + v * stride, 0, 1.5, 0)
    return bytes(out)

# ------------------------------------------------------------ animations
def curve(knots, deg, points, times):
    """Values of a B-spline curve at each instant."""
    points, n = np.asarray(points, float), len(points); out = np.empty((len(times), points.shape[1]))
    for f, x in enumerate(times):
        k = deg
        while k < n - 1 and x >= knots[k + 1]: k += 1
        p = points[k - deg:k + 1].copy()
        for r in range(1, deg + 1):
            for j in range(deg, r - 1, -1):
                i = j + k - deg; den = knots[i + deg - r + 1] - knots[i]; al = (x - knots[i]) / den if den else 0.0
                p[j] = (1 - al) * p[j - 1] + al * p[j]
        out[f] = p[deg]
    return out

def quat40(b):
    v = int.from_bytes(b, "little"); c = [((v >> 12 * i & 0xFFF) - 2047) * (0.5 ** 0.5 / 2047) for i in range(3)]
    w = max(0.0, 1 - sum(x * x for x in c)) ** 0.5; c.insert(v >> 36 & 3, -w if v >> 38 & 1 else w); return c

def parts(d):
    """(animation, binding) of a file: positions of their objects."""
    f = hkx.Packed(d); c = f.container(); return f, *(f.at(f.pointer(f.at(f.pointer(c + o)))) for o in (0x28, 0x38))

def decode(d, first=False):
    """-> (duration, bone of each track, positions [frames, tracks, 3], rotations [frames, tracks, 4], character movement or None). `first`: a long animation comes in blocks of 256 images; only read the first one"""
    f, m, link = parts(d); D = f.data; duration, n = struct.unpack_from("<fI", D, m + 0x1C); frames, blocks = struct.unpack_from("<2I", D, m + 0x40); assert blocks == 1 or first
    if blocks > 1: duration, frames = duration * 255 / (frames - 1), 256
    base = f.at(f.pointer(m + 0xA0)); p = base + 4 * n; times = range(frames); T, R = np.zeros((frames, n, 3)), np.zeros((frames, n, 4))
    align = lambda p: base + (p - base + 3) // 4 * 4
    def head(p):
        num, deg = struct.unpack_from("<HB", D, p); return list(D[p + 3:p + 5 + num + deg]), deg, num + 1, p + 5 + num + deg
    def vector(mask, p, default):
        if not mask: return default, p
        if mask >> 4 & 7:
            knots, deg, count, p = head(p); p = align(p); span = []
            for i in range(3):
                if mask >> 4 + i & 1: span.append(struct.unpack_from("<2f", D, p)); p += 8
                elif mask >> i & 1: span.append(struct.unpack_from("<f", D, p) * 2); p += 4
                else: span.append((default, default))
            moving = [i for i in range(3) if mask >> 4 + i & 1]; raw = np.frombuffer(bytes(D[p:p + 2 * count * len(moving)]), "<u2").reshape(count, -1) / 65535
            points = np.tile([s[0] for s in span], (count, 1)); points[:, moving] += raw * [span[i][1] - span[i][0] for i in moving]
            return curve(knots, deg, points, times), align(p + 2 * count * len(moving))
        out = []
        for i in range(3):
            if mask >> i & 1: out.append(struct.unpack_from("<f", D, p)[0]); p += 4
            else: out.append(default)
        return out, align(p)
    for i in range(n):
        kind, pos, rot, size = D[base + 4 * i:base + 4 * i + 4]; assert kind == 0x45
        T[:, i], p = vector(pos, p, 0.0)
        if rot >> 4:
            knots, deg, count, p = head(p); R[:, i] = curve(knots, deg, [quat40(D[p + 5 * k:p + 5 * k + 5]) for k in range(count)], times); p = align(p + 5 * count)
        elif rot: R[:, i] = quat40(D[p:p + 5]); p = align(p + 5)
        else: R[:, i] = 0, 0, 0, 1
        s, p = vector(size, p, 1.0)
    idx = f.items[f.pointer(link + 0x28)]; ref = f.pointer(m + 0x28); motion = None
    if ref: o, count = f.items[f.pointer(f.at(ref) + 72)][1:]; motion = bytes(D[o:o + 16 * count])
    return duration, struct.unpack_from(f"<{idx[2]}h", D, idx[1]), T, R / np.linalg.norm(R, axis=2, keepdims=True), motion

def mul(p, q):
    (ax, ay, az, aw), (bx, by, bz, bw) = np.moveaxis(p, -1, 0), np.moveaxis(q, -1, 0)
    return np.stack((aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz), -1)

def turn(q, v): u = q[..., :3]; t = 2 * np.cross(u, v); return v + q[..., 3:] * t + np.cross(u, t)
inverse = lambda q: q * (-1, -1, -1, 1)

def bones(d):
    """(names, parents, rest positions and rotations) of a skeleton alone."""
    if b"TCRF" in d[:len(d)] and b"TNA1" not in d and b"TST1" not in d:
        f = hkx.Packed(d); s = f.at(f.pointer(f.at(f.pointer(f.container() + 0x18)))); D, items, ptr, o = f.data, f.items, f.pointer, {"parentIndices": 0x20, "bones": 0x30, "referencePose": 0x40}
    else:
        f = Tagfile(d); o = f.offsets("hkaSkeleton"); s = f.at(f.objects("hkaSkeleton")[0]); D, items, ptr = f.data, f.items, f.pointer
    get = lambda k: items[ptr(s + o[k])][1:]; at, n = get("bones"); names = []
    for i in range(n): q, m = items[ptr(at + 16 * i)][1:]; names.append(bytes(D[q:q + m - 1]).decode())
    pose = np.array([struct.unpack_from("<12f", D, get("referencePose")[0] + 48 * i) for i in range(n)])
    return names, struct.unpack_from(f"<{n}h", D, get("parentIndices")[0]), pose[:, :3], pose[:, 4:8]

def retarget(anim, beast, player):
    """Transposes an animation: each player bone takes the place, in the world, of the beast bone it carries."""
    duration, tracks, T, R, motion = anim; names, up, rest_t, rest_r = beast; pn, pup, pt, pr = player; frames = len(T); W = {}
    for i, n in enumerate(names):
        t, r = (T[:, tracks.index(i)], R[:, tracks.index(i)]) if i in tracks else (np.tile(rest_t[i], (frames, 1)), np.tile(rest_r[i], (frames, 1)))
        if up[i] >= 0: qt, qr = W[names[up[i]]]; t, r = qt + turn(qr, t), mul(qr, r)
        W[n] = t, r
    away = {pn.index(f"{side}_{k}") for side in "LR" for k in ("Weapon", "Shield") if f"{side}_{k}" in pn}      # the beast has no weapon
    source, V, out_t, out_r = {CARRY.get(n, n): n for n in names}, [], np.empty((frames, len(pn), 3)), np.empty((frames, len(pn), 4))
    for i, n in enumerate(pn):
        base = V[pup[i]] if pup[i] >= 0 else (np.zeros((frames, 3)), np.tile((0.0, 0, 0, 1), (frames, 1)))
        if n in source: world = W[source[n]]
        else: world = base[0] + turn(base[1], np.tile(pt[i], (frames, 1))), mul(base[1], np.tile(pr[i], (frames, 1)))
        if i in away: world = np.tile((0.0, -60.0, 0.0), (frames, 1)), base[1]
        V.append(world); out_t[:, i], out_r[:, i] = turn(inverse(base[1]), world[0] - base[0]), mul(inverse(base[1]), world[1])
    return duration, out_t, out_r, motion

def main():
    game, root = sys.argv[1], Path(sys.argv[2]); undo, dcx, src = a.oodle(game), compressor(game), root / "_work/nr"
    load = lambda p: read_bnd(a.undcx(undo, p.read_bytes()))
    model = next(f[2] for f in load(src / "chr/c0010.chrbnd.dcx")[1] if f[1].endswith(".flver")); done = rename(fold(model, HORNS))
    for suffix, letter in (("", "h"), ("_l", "l")):
        path = src / f"parts/bd_m_{DONOR}{suffix}.partsbnd.dcx"; head, files = load(path); donor = {f[0]: f for f in files}
        textures = load(src / f"chr/c0010_{letter}.texbnd.dcx")[1]; assert len(textures) == 1; name = lambda f: f[1].replace(str(DONOR), str(ID))
        (src / f"parts/bd_m_{ID}{suffix}.partsbnd.dcx").write_bytes(dcx(path.read_bytes(), write_bnd(head, [[100, name(donor[100]), textures[0][2]], [200, name(donor[200]), done]])))
    theirs = {LEAF(f): f[2] for f in load(src / "chr/c0010.anibnd.dcx")[1]}
    beast = bones(theirs["skeleton.hkx"]); player = bones(next(f[2] for f in load(root / "_work/er/chr/c0000.anibnd.dcx")[1] if LEAF(f) == "skeleton.hkx"))
    assert set(CARRY) <= set(beast[0]) and set(CARRY.values()) <= set(player[0]) and len(set(CARRY.values())) == len(CARRY)
    models = {LEAF(f): f[2] for f in load(root / "_work/er/chr/c0000_a9x.anibnd.dcx")[1]}; out = src / "beast"; out.mkdir(exist_ok=True)
    for n, d in sorted(theirs.items()):
        m = re.fullmatch(r"a000_(\d{6})\.hkx", n)
        if not m: continue
        duration, T, R, motion = retarget(decode(d), beast, player)
        new = hkx.bake(models["a454_045000.hkx" if motion else "a300_099900.hkx"], duration, T, R, motion); (out / f"a{CAT}_{m[1]}.hkx").write_bytes(new)
        check = decode(new); assert np.abs(check[2] - T).max() < 0.002 and (np.abs((check[3] * R).sum(2)) > 0.9999).all() and check[4] == motion, n
    print(f"beast: model {ID}, {len(list(out.glob('*.hkx')))} animations, {len(set(beast[0]) & set(player[0]) | set(CARRY))} bones carried")

if __name__ == "__main__":
    main()
