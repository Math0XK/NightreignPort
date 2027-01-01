"""Small Havok files made to measure for the skill objects: a skeleton, and "visible / hidden" animations.

In Nightreign, an event shows or hides these objects. Elden Ring does not have that event, but each piece of a weapon plays
its own animation: at rest (a999_000000) the object is lowered far below the ground, and it comes back in place during the skill.
The template files come from the Elden Ring weapon that has the smallest ones (wp_a_0550).
"""
import struct
from math import cos, sin
import flver

AWAY, FPS = -300.0, 30

class Packed:
    """Havok file whose types are in a separate lexicon (.compendium), or in the file itself (skeletons)."""
    def __init__(self, d):
        self.d, self.s = d, {}
        self._walk(0, len(d)); s = self.s
        self.data = bytearray(d[s["DATA"][0]:s["DATA"][1]])
        a, b = s["ITEM"]; self.items = [list(struct.unpack_from("<3I", d, a + 12 * i)) for i in range((b - a) // 12)]
        a, b = s["PTCH"]; self.patches = {}
        while a < b:
            kind, n = struct.unpack_from("<2I", d, a); self.patches[kind] = list(struct.unpack_from(f"<{n}I", d, a + 8)); a += 8 + 4 * n
        assert self.pack() == d, "Havok file not reproduced identically"

    def _walk(self, o, end):
        while o < end:
            head, = struct.unpack_from(">I", self.d, o); size = head & 0x3FFFFFFF
            self.s[self.d[o + 4:o + 8].decode("latin1")] = o + 8, o + size
            if not head >> 30 & 1: self._walk(o + 8, o + size)
            o += size

    def at(self, item): return self.items[item][1]
    def pointer(self, o): return struct.unpack_from("<Q", self.data, o)[0]
    def put(self, fmt, o, *v): struct.pack_into("<" + fmt, self.data, o, *v)

    def replace(self, item, raw, count, align=16):
        """New content for an array; its old pointers are forgotten."""
        old, n = self.items[item][1:]
        self.data += bytes(-len(self.data) % align); self.items[item][1:] = [len(self.data), count]; self.data += raw
        return old, n

    def text(self, item, s): raw = s.encode() + b"\0"; self.replace(item, raw, len(raw), 2)
    def add(self, like, raw, count, align=16):
        self.items.append([self.items[like][0], 0, 0]); self.replace(len(self.items) - 1, raw, count, align); return len(self.items) - 1

    def pack(self):
        section = lambda name, body, leaf=1: struct.pack(">I", leaf << 30 | len(body) + 8) + name + body
        items = b"".join(struct.pack("<3I", *x) for x in self.items)
        patches = b"".join(struct.pack(f"<2I{len(v)}I", k, len(v), *sorted(v)) for k, v in sorted(self.patches.items()) if v)
        raw = lambda k: self.d[self.s[k][0] - 8:self.s[k][1]]
        return section(b"TAG0", raw("SDKV") + section(b"DATA", bytes(self.data) + bytes(-len(self.data) % 16)) + raw("TCRF" if "TCRF" in self.s else "TYPE")
                       + section(b"INDX", section(b"ITEM", items) + section(b"PTCH", patches), 0), 0)

    def container(self):
        """Position of the hkaAnimationContainer, pointed to by the root's only variant."""
        return self.at(self.pointer(self.at(2) + 16))

def track(windows, last):
    """One track: nothing but a vertical movement. windows: None = always visible, [] = never, [(start, end)] in frames."""
    if windows is None: return bytes((0x45, 0, 0, 0)), b""
    if not windows: return bytes((0x45, 2, 0, 0)), struct.pack("<f", AWAY)
    keys = []
    def key(f, up):
        f = min(max(f, 0), last)
        if keys and f <= keys[-1][0]: keys[-1] = (keys[-1][0], up)
        else: keys.append((f, up))
    key(0, windows[0][0] <= 0)
    for a, b in windows:
        if a > 0: key(a - 1, 0); key(a, 1)
        if b < last: key(b, 1); key(b + 1, 0)
    if keys[-1][0] < last: key(last, keys[-1][1])
    assert last < 256 and len(keys) > 1
    knots = [keys[0][0]] + [k for k, _ in keys] + [keys[-1][0]]           # curve of degree 1
    raw = struct.pack("<HB", len(keys) - 1, 1) + bytes(knots); raw += bytes(-len(raw) % 4)
    raw += struct.pack("<2f", AWAY, 0) + struct.pack(f"<{len(keys)}H", *(0xFFFF if up else 0 for _, up in keys)); raw += bytes(-len(raw) % 4)
    return bytes((0x45, 0x20, 0, 0)), raw

def clip(model, name, roots, windows, seconds):
    """Animation of the bones `roots` of skeleton `name`, built on animation `model` (of the same lexicon)."""
    f = Packed(model); c = f.container(); motion, link = (f.at(f.pointer(f.at(f.pointer(c + o)))) for o in (0x28, 0x38))
    assert struct.unpack_from("<I", f.data, motion + 0x18)[0] == 3, "animation in another format"
    assert not f.pointer(motion + 0x28) and not struct.unpack_from("<I", f.data, motion + 0x24)[0]
    frames = 2 if not windows else max(2, round(seconds * FPS) + 1); step = seconds / (frames - 1); n = len(roots)
    masks, body = zip(*(track(windows, frames - 1) for _ in roots)); raw = b"".join(masks); size = len(raw)
    for b in body: raw += b
    raw += bytes(-len(raw) % 16)
    f.put("f2I", motion + 0x1C, seconds, n, 0)
    f.put("4I3f", motion + 0x40, frames, 1, 256, 4 * n, 255 * step, 1 / (255 * step), step)
    blocks, floats, data = (f.pointer(motion + o) for o in (0x60, 0x70, 0xA0))
    f.replace(blocks, bytes(4), 1); f.replace(floats, struct.pack("<I", size + sum(map(len, body))), 1); f.replace(data, raw + bytes(16), len(raw))
    notes = f.pointer(motion + 0x30); assert f.items[notes][2] >= n; f.items[notes][2] = n
    f.text(f.pointer(link + 0x18), name); f.replace(f.pointer(link + 0x28), struct.pack(f"<{n}h", *roots), n, 2)
    return f.pack()

def within(d, windows):
    """Animation of an object that is only seen during `windows`, in seconds: its first bone, which carries the others and does not move, does it."""
    f = Packed(d); motion = f.at(f.pointer(f.at(f.pointer(f.container() + 0x28)))); seconds, n = struct.unpack_from("<fI", f.data, motion + 0x1C)
    frames, = struct.unpack_from("<I", f.data, motion + 0x40); floats, data = (f.pointer(motion + o) for o in (0x70, 0xA0)); o, count = f.items[data][1:]; raw = bytes(f.data[o:o + count])
    if frames == 2:                                # nothing moves in it: as many images as needed can be told apart
        assert not any(raw[4 * i + 1] >> 4 or raw[4 * i + 2] >> 4 or raw[4 * i + 3] for i in range(n)); frames = round(seconds * FPS) + 1; step = seconds / (frames - 1)
        f.put("4I3f", motion + 0x40, frames, 1, 256, 4 * n, 255 * step, 1 / (255 * step), step)
    rate = (frames - 1) / seconds; mask, body = track([(round(a * rate), round(b * rate)) for a, b in windows], frames - 1)
    assert raw[:4] == bytes((0x45, 0, 0, 0)), "the first bone already moves"
    raw = mask + raw[4:4 * n] + body + raw[4 * n:]; size, = struct.unpack_from("<I", f.data, f.at(floats)); raw += bytes(-len(raw) % 16)
    f.replace(floats, struct.pack("<I", size + len(body)), 1); f.replace(data, raw, len(raw)); return f.pack()

def quat40(q):
    """40-bit rotation: the three smallest components, the rank and sign of the largest."""
    q = [float(x) for x in q]; big = max(range(4), key=lambda i: abs(q[i])); v = big << 36 | (q[big] < 0) << 38
    for i, x in enumerate(x for k, x in enumerate(q) if k != big): v |= min(max(round(x * 2047 / 0.5 ** 0.5) + 2047, 0), 4094) << 12 * i
    return v.to_bytes(5, "little")

def bake(model, seconds, T, R, motion, tracks=None):
    """Full animation, one track per bone, built on animation `model`: positions [frames, bones, 3], rotations [frames, bones, 4] (numpy),
    and character movement (one hkVector4 per frame) or None. `tracks`: rank of the bone of each track, when only some of them move."""
    # the last digits depend on the version of numpy: without this, an axis that only moves by them is written differently on each computer
    T, R = T.round(6) + 0.0, R.round(8) + 0.0
    f = Packed(model); c = f.container(); motion_, link = (f.at(f.pointer(f.at(f.pointer(c + o)))) for o in (0x28, 0x38)); frames, n = T.shape[:2]
    assert struct.unpack_from("<I", f.data, motion_ + 0x18)[0] == 3 and 1 < frames <= 256 and bool(f.pointer(motion_ + 0x28)) == bool(motion)
    even = lambda raw: raw + bytes(-len(raw) % 4); knots = struct.pack("<HB", frames - 1, 1) + bytes([0, *range(frames), frames - 1]); masks, body = b"", b""
    for i in range(n):
        t, r = T[:, i], R[:, i].copy(); low, high = t.min(0), t.max(0)
        for k in range(1, frames):
            if r[k] @ r[k - 1] < 0: r[k] = -r[k]
        still, fixed = (high - low).max() < 1e-4, (abs(r - r[0])).max() < 1e-4
        masks += bytes((0x45, 7 if still else 0x70, 0x0F if fixed else 0xF0, 0))
        if still: body += struct.pack("<3f", *t[0])
        else:
            span = high - low; body += even(knots) + struct.pack("<6f", *(v for i in range(3) for v in (low[i], high[i])))
            body += even(((t - low) / [x or 1 for x in span] * 65535).round().astype("<u2").tobytes())
        body += even(quat40(r[0]) if fixed else knots + b"".join(map(quat40, r)))
    raw = masks + body; size = len(raw); raw += bytes(-size % 16); step = seconds / (frames - 1)
    f.put("f2I", motion_ + 0x1C, seconds, n, 0); f.put("4I3f", motion_ + 0x40, frames, 1, 256, 4 * n, 255 * step, 1 / (255 * step), step)
    blocks, floats, data, notes = (f.pointer(motion_ + o) for o in (0x60, 0x70, 0xA0, 0x30))
    f.replace(blocks, bytes(4), 1); f.replace(floats, struct.pack("<I", size), 1); f.replace(data, raw + bytes(16), len(raw)); f.replace(notes, bytes(24 * n), n)
    f.replace(f.pointer(link + 0x28), struct.pack(f"<{n}h", *(tracks or range(n))), n, 2)
    if motion: o = f.at(f.pointer(motion_ + 0x28)); f.put("f", o + 64, seconds); f.replace(f.pointer(o + 72), motion, len(motion) // 16)
    return f.pack()

def skeleton(model, name, bones):
    """Skeleton of `bones`: [(name, parent, translation, quaternion, scale)]."""
    f = Packed(model); s = f.at(f.pointer(f.at(f.pointer(f.container() + 0x18)))); n = len(bones)
    parents, items, pose = (f.pointer(s + o) for o in (0x20, 0x30, 0x40)); first = f.pointer(f.at(items))
    text = next(k for k, v in f.patches.items() if s + 0x18 in v)         # "string" type
    old, count = f.items[items][1:]
    ids = [f.add(first, b.encode() + b"\0", len(b.encode()) + 1, 2) for b, *_ in bones]
    f.patches[text] = [o for o in f.patches[text] if not old <= o < old + 16 * count]
    f.text(f.pointer(s + 0x18), name); f.replace(parents, struct.pack(f"<{n}h", *(b[1] for b in bones)), n, 2)
    f.replace(items, b"".join(struct.pack("<2Q", i, 0) for i in ids), n); f.patches[text] += [f.at(items) + 16 * i for i in range(n)]
    f.replace(pose, b"".join(struct.pack("<12f", *t, 0, *q, *k, 0) for _, _, t, q, k in bones), n)
    return f.pack()

def bones(d):
    """Bones of a skeleton file, in the form expected by skeleton()."""
    f = Packed(d); s = f.at(f.pointer(f.at(f.pointer(f.container() + 0x18)))); parents, items, rest = (f.pointer(s + o) for o in (0x20, 0x30, 0x40)); out = []
    for i in range(f.items[items][2]):
        a, n = f.items[f.pointer(f.at(items) + 16 * i)][1:]; v = struct.unpack_from("<12f", f.data, f.at(rest) + 48 * i)
        out.append((bytes(f.data[a:a + n - 1]).decode(), struct.unpack_from("<h", f.data, f.at(parents) + 2 * i)[0], v[:3], v[4:8], v[8:11]))
    return out

def later(d, k):
    """Animation whose bones moved back by `k` places in the skeleton."""
    f = Packed(d); link = f.at(f.pointer(f.at(f.pointer(f.container() + 0x38)))); o, n = f.items[f.pointer(link + 0x28)][1:]; assert n
    f.put(f"{n}h", o, *(v + k for v in struct.unpack_from(f"<{n}h", f.data, o)))
    return f.pack()

def renumber(d, old, new):
    """Animation made for the bones `old`, for a skeleton where the same bones come in the order `new`."""
    f = Packed(d); link = f.at(f.pointer(f.at(f.pointer(f.container() + 0x38)))); o, n = f.items[f.pointer(link + 0x28)][1:]; assert n
    f.put(f"{n}h", o, *(new.index(old[v]) for v in struct.unpack_from(f"<{n}h", f.data, o)))
    return f.pack()

def named(d, name):
    """Skeleton file under another name. Elden Ring pairs the bones of a move and of a body by name only when their two skeletons
    are named differently; under the same name it trusts their order."""
    f = Packed(d); f.text(f.pointer(f.at(f.pointer(f.at(f.pointer(f.container() + 0x18)))) + 0x18), name)
    return f.pack()

def quaternion(m):
    """Rotation of a 3 x 3 matrix."""
    w = max(0.0, 1 + m[0][0] + m[1][1] + m[2][2]) ** 0.5 / 2
    if w > 1e-3: return (m[2][1] - m[1][2]) / 4 / w, (m[0][2] - m[2][0]) / 4 / w, (m[1][0] - m[0][1]) / 4 / w, w
    x, y, z = (max(0.0, (1 + m[i][i]) / 2) ** 0.5 for i in range(3)); big = max((x, 0), (y, 1), (z, 2))[1]
    return tuple(v if i == big or m[big][i] >= 0 else -v for i, v in enumerate((x, y, z))) + (0.0,)

def pose(d):
    """Bones of a FLVER, in the form expected by skeleton()."""
    t, names, out = flver.tables(d), flver.bone_names(d), []
    def times(a, b):
        ax, ay, az, aw = a; bx, by, bz, bw = b
        return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)
    for i, name in enumerate(names):
        o = t["bone"][1] + 128 * i
        move, (x, y, z), scale = (struct.unpack_from("<3f", d, o + k) for k in (0, 16, 32)); parent, = struct.unpack_from("<h", d, o + 28)
        # rounded: the last digit of a sine depends on the system's library, Wine's is not Windows', and the files must come out the same
        turn = lambda v, k: tuple(round(sin(v / 2), 12) if j == k else 0.0 for j in range(3)) + (round(cos(v / 2), 12),)
        out.append((name, parent, move, times(turn(y, 1), times(turn(z, 2), turn(x, 0))), scale))       # X, then Z, then Y
    return out

def roots(d):
    """Parentless bones of a skeleton file, and name of the skeleton."""
    f = Packed(d); s = f.at(f.pointer(f.at(f.pointer(f.container() + 0x18)))); p = f.pointer(s + 0x20); o, n = f.items[p][1:]
    label = f.pointer(s + 0x18); a, k = f.items[label][1:]
    return [i for i, v in enumerate(struct.unpack_from(f"<{n}h", f.data, o)) if v < 0], bytes(f.data[a:a + k - 1]).decode()
