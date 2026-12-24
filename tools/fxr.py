"""Effets visuels (FXR) de Nightreign -> Elden Ring.

Meme format, a quelques details pres, deduits de la comparaison des effets communs aux deux jeux :
  - Nightreign ajoute des champs a la fin de sept types d'actions : retires, en tassant les tableaux sur place ;
  - chaque propriete animee et chaque modificateur repetent leur type dans un second champ, laisse a zero par Nightreign ;
  - les courbes de type 7 (compactes : une liste de points par composante) deviennent des courbes de type 6.
"""
import math, struct

FIRST = {133: 5, 10014: 75, 10015: 23, 10500: 10}         # nombre de champs lus par Elden Ring, premier tableau
SECOND = {605: 38, 609: 33, 10012: 41}                    # second tableau
PROPS = {10015: 21}                                       # proprietes animees du premier groupe
MODIFIERS = {0xD08: 4, 0xE06: 8, 0xE07: 12, 0xF05: 16}    # type d'un modificateur -> second champ, hors composantes
WIDTH = {0: 1, 1: 2, 2: 3, 3: 4}

def curve(raw):
    """Courbe compacte -> liste d'entiers de la courbe d'Elden Ring."""
    c = WIDTH[raw[1]]; ints = raw[0]; f = struct.unpack(f"<{len(ints)}f", struct.pack(f"<{len(ints)}i", *ints))
    counts, p, parts = ints[1:1 + c], 1 + 3 * c, []
    for n in counts: parts.append([f[p + k * n:p + (k + 1) * n] for k in range(4)]); p += 4 * n
    assert p == len(ints), "courbe compacte inattendue"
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
            else: rows.append((v, 0.0 if last else math.pi / 4, 0.0 if last else math.pi / 4))   # segment coupe : droite
        columns.append(rows)
    flat = [min(r[0] for r in col) for col in columns] + [max(r[0] for r in col) for col in columns] + times
    for k in range(3): flat += [col[i][k] for i in range(len(times)) for col in columns]
    return [len(times), *struct.unpack(f"<{len(flat)}i", struct.pack(f"<{len(flat)}f", *flat))]

def convert(raw):
    d = bytearray(raw)
    assert d[:4] == b"FXR\0" and struct.unpack_from("<2H", d, 4) in ((0, 5), (1, 5))
    if d[4] == 0: return raw
    struct.pack_into("<H", d, 4, 0)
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
        struct.pack_into("<4i", d, at + 8, a, lists, p1, b)
        for p in range(props, props + 40 * (p1 + p2), 40): _property(d, p)
    table, count = struct.unpack_from("<2I", d, 16 + 8 * 7)
    for at in range(table, table + 32 * count, 32):
        kind, = struct.unpack_from("<H", d, at); struct.pack_into("<i", d, at + 4, kind & 15 | MODIFIERS[kind >> 4])
        n, = struct.unpack_from("<i", d, at + 12); first, = struct.unpack_from("<i", d, at + 24)
        for p in range(first, first + 32 * n, 32):
            kind, = struct.unpack_from("<H", d, p); assert kind >> 4 & 15 != 7
            struct.pack_into("<i", d, p + 4, kind & 15 | (kind >> 4 & 15) + 4 * (kind >> 12 & 1) << 2)
    d += b"\0" * (-len(d) % 16)
    return bytes(d)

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
    """Numeros des effets que celui-ci declenche a son tour (action 132)."""
    table, count = struct.unpack_from("<2I", d, 16 + 8 * 5)
    return [struct.unpack_from("<i", d, struct.unpack_from("<i", d, at + 32)[0])[0]
            for at in range(table, table + 64 * count, 64) if struct.unpack_from("<h", d, at)[0] == 132]
