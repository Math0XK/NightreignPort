"""Visual effects (FXR) from Nightreign -> Elden Ring.

Same format, but for a few details, deduced by comparing the effects common to both games:
  - Nightreign adds fields at the end of seven types of actions: removed, compacting the arrays in place;
  - each action, animated property and modifier repeats its type in a second field, left at zero by Nightreign;
  - the address of an empty list is null in Elden Ring, not in Nightreign;
  - type 7 curves (compact: one list of points per component) become type 6 curves, sometimes longer. Every value
    must stay in the number store whose length the header gives: a single curve stored beyond it, and Elden Ring refuses the whole
    effect, without a message (this is what hid the explosions of the Recluse's and Revenant's ultimate arts).
"""
import math, struct

FIRST = {133: 5, 10014: 75, 10015: 23, 10500: 10}         # number of fields read by Elden Ring, first array
SECOND = {605: 38, 609: 33, 10012: 41}                    # second array
PROPS = {10015: 21}                                       # animated properties of the first group
MODIFIERS = {0xD08: 4, 0xE06: 8, 0xE07: 12, 0xF05: 16}    # type of a modifier -> second field, components aside
# second field of an action: its rank among the variants of the same role (gathered from all of Elden Ring's effects, one per type)
RANK = {15: 2, 34: 3, 36: 1, 46: 4, 60: 1, 64: 2, 65: 3, 83: 5, 84: 4, 105: 5, 106: 6, 113: 7, 120: 8, 121: 9, 122: 10, 123: 11, 201: 1, 301: 1,
        399: 2, 401: 1, 402: 2, 403: 3, 404: 4, 405: 5, 501: 1, 502: 2, 503: 3}
POOL = 16 + 8 * 10                                        # header: address and length of the number store
WIDTH = {0: 1, 1: 2, 2: 3, 3: 4}

def curve(raw):
    """Compact curve -> list of integers of the Elden Ring curve."""
    c = WIDTH[raw[1]]; ints = raw[0]; f = struct.unpack(f"<{len(ints)}f", struct.pack(f"<{len(ints)}i", *ints))
    counts, p, parts = ints[1:1 + c], 1 + 3 * c, []
    for n in counts: parts.append([f[p + k * n:p + (k + 1) * n] for k in range(4)]); p += 4 * n
    assert p == len(ints), "unexpected compact curve"
    times = sorted({t for part in parts for t in part[0]} | {f[0]})
    columns = []
    for ts, vs, starts, ends in parts:
        def at(t):
            if t >= ts[-1]: return vs[-1], None, 0.0
            if t <= ts[0]: return vs[0], 0 if t == ts[0] else None, 0.0
            k = max(i for i, x in enumerate(ts) if x <= t); u = (t - ts[k]) / (ts[k + 1] - ts[k])
            a, b = math.tan(starts[k]), math.tan(ends[k])
            return vs[k] + (vs[k + 1] - vs[k]) * (u * (1 - u) ** 2 * a + u * u * (3 - 2 * u) - u * u * (1 - u) * b), k, u
        rows = []
        for i, t in enumerate(times):
            v, k, u = at(t)
            last = i + 1 == len(times)
            if t in ts and (last or times[i + 1] in ts): j = ts.index(t); rows.append((v, starts[j], ends[j]))
            else: rows.append((v, 0.0 if last else math.pi / 4, 0.0 if last else math.pi / 4))   # broken segment: straight line
        columns.append(rows)
    flat = [min(r[0] for r in col) for col in columns] + [max(r[0] for r in col) for col in columns] + times
    for k in range(3): flat += [col[i][k] for i in range(len(times)) for col in columns]
    return [len(times), *struct.unpack(f"<{len(flat)}i", struct.pack(f"<{len(flat)}f", *flat))]

def convert(raw):
    d = bytearray(raw)
    assert d[:4] == b"FXR\0" and struct.unpack_from("<2H", d, 4) in ((0, 5), (1, 5))
    if d[4] == 0: return raw
    struct.pack_into("<H", d, 4, 0)
    table, count = struct.unpack_from("<2I", d, 16 + 8 * 2)              # transitions from one state to another: two members to compare
    for at in range(table, table + 96 * count, 96):
        for side in (at + 24, at + 64):
            if struct.unpack_from("<i", d, side)[0] == 0: struct.pack_into("<i", d, side + 8, 0)
    table, count = struct.unpack_from("<2I", d, 16 + 8 * 5)
    for at in range(table, table + 64 * count, 64):
        kind, = struct.unpack_from("<h", d, at)
        a, lists, p1, b, zero, p2, fields = struct.unpack_from("<7i", d, at + 8); props, = struct.unpack_from("<i", d, at + 48)
        if a > FIRST.get(kind, a):
            keep = FIRST[kind]; tail = bytes(d[fields + 4 * a:fields + 4 * (a + b)])
            d[fields + 4 * keep:fields + 4 * keep + len(tail)] = tail; a = keep
        b = min(b, SECOND.get(kind, b))
        if p1 > PROPS.get(kind, p1):
            keep = PROPS[kind]; tail = bytes(d[props + 40 * p1:props + 40 * (p1 + p2)])
            d[props + 40 * keep:props + 40 * keep + len(tail)] = tail; p1 = keep
        if kind == 10015: lists = 0
        struct.pack_into("<5i", d, at + 4, RANK.get(kind, 0), a, lists, p1, b)
        for p in range(props, props + 40 * (p1 + p2), 40): _property(d, p)
    table, count = struct.unpack_from("<2I", d, 16 + 8 * 7)
    for at in range(table, table + 32 * count, 32):
        kind, = struct.unpack_from("<H", d, at); struct.pack_into("<i", d, at + 4, kind & 15 | MODIFIERS[kind >> 4])
        n, = struct.unpack_from("<i", d, at + 12); first, = struct.unpack_from("<i", d, at + 24)
        if n == 0: struct.pack_into("<i", d, at + 24, 0)
        for p in range(first, first + 32 * n, 32):
            kind, = struct.unpack_from("<H", d, p); assert kind >> 4 & 15 != 7
            struct.pack_into("<i", d, p + 4, kind & 15 | (kind >> 4 & 15) + 4 * (kind >> 12 & 1) << 2)
    return _grow(d, len(raw))

def _grow(d, size):
    """Stores the enlarged curves (written after `size`) at the end of the number store, whose length the header gives: beyond it, Elden
    Ring does not find them and refuses the whole effect. The lists after the store are shifted; only the header points to them."""
    extra = bytes(d[size:]); d = d[:size]
    if not extra: return bytes(d)
    pool, count = struct.unpack_from("<2I", d, POOL); end = pool + 4 * count; lists = [POOL + 8 * k for k in (2, 3, 4)]
    tail = min(struct.unpack_from("<I", d, at)[0] for at in lists); assert end <= tail < end + 16 and tail % 16 == 0
    for at in _curves(d):
        o, = struct.unpack_from("<i", d, at)
        if o >= size: struct.pack_into("<i", d, at, o - size + end)
    body = bytes(d[:end]) + extra; body += bytes(-len(body) % 16); shift = len(body) - tail; out = bytearray(body + bytes(d[tail:]))
    struct.pack_into("<I", out, POOL + 4, count + len(extra) // 4)
    for at in lists: struct.pack_into("<I", out, at, struct.unpack_from("<I", d, at)[0] + shift)
    return bytes(out)

def _curves(d):
    """Places of the value addresses: animated properties and modifier parameters."""
    table, count = struct.unpack_from("<2I", d, 16 + 8 * 6)
    yield from (at + 16 for at in range(table, table + 40 * count, 40))

def _property(d, p):
    kind, = struct.unpack_from("<H", d, p); value, shape = kind & 15, kind >> 4 & 15
    if shape == 7:
        n, _, at = struct.unpack_from("<3i", d, p + 8)
        new = curve((struct.unpack_from(f"<{n}i", d, at), value)); shape = 6
        if len(new) > n: at = len(d); d += bytes(4 * len(new))
        struct.pack_into(f"<{len(new)}i", d, at, *new)
        struct.pack_into("<H", d, p, kind & ~0xF0 | 0x60); struct.pack_into("<3i", d, p + 8, len(new), 0, at)
    loop = kind >> 12 & 1
    struct.pack_into("<i", d, p + 4, value | (shape + 4 * loop) << 2)

def references(d):
    """Numbers of the effects this one triggers in turn (action 132)."""
    table, count = struct.unpack_from("<2I", d, 16 + 8 * 5)
    return [struct.unpack_from("<i", d, struct.unpack_from("<i", d, at + 32)[0])[0]
            for at in range(table, table + 64 * count, 64) if struct.unpack_from("<h", d, at)[0] == 132]

def renumber(d, old, new):
    """Changes a model's number; returns the effect and the number of places changed. It is written as a float or an integer among the numbers."""
    out = bytearray(d); pool, count = struct.unpack_from("<2I", d, POOL); n = 0
    for at in range(pool, pool + 4 * count, 4):
        for kind in "fi":
            if struct.unpack_from("<" + kind, d, at)[0] == old: struct.pack_into("<" + kind, out, at, new); n += 1
    return bytes(out), n

def sounds(d):
    """Numbers of the sounds the effect plays by itself (action 75)."""
    table, count = struct.unpack_from("<2I", d, 16 + 8 * 5)
    return [struct.unpack_from("<i", d, struct.unpack_from("<i", d, at + 32)[0])[0]
            for at in range(table, table + 64 * count, 64) if struct.unpack_from("<h", d, at)[0] == 75]
