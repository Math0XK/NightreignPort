"""Effets visuels (FXR) de Nightreign -> Elden Ring.

Meme format, a quelques details pres, deduits de la comparaison des effets communs aux deux jeux :
  - Nightreign ajoute des champs a la fin de sept types d'actions : retires, en tassant les tableaux sur place ;
  - chaque action, propriete animee et modificateur repete son type dans un second champ, laisse a zero par Nightreign ;
  - l'adresse d'une liste vide est nulle dans Elden Ring, pas dans Nightreign ;
  - les courbes de type 7 (compactes : une liste de points par composante) deviennent des courbes de type 6, parfois plus longues. Toute valeur
    doit rester dans la reserve de nombres dont l'en-tete donne la longueur : une seule courbe rangee au-dela, et Elden Ring refuse l'effet
    entier, sans message (c'est ce qui cachait les explosions des techniques ultimes de l'Anachorete et de la Revenante).
"""
import math, struct

FIRST = {133: 5, 10014: 75, 10015: 23, 10500: 10}         # nombre de champs lus par Elden Ring, premier tableau
SECOND = {605: 38, 609: 33, 10012: 41}                    # second tableau
PROPS = {10015: 21}                                       # proprietes animees du premier groupe
MODIFIERS = {0xD08: 4, 0xE06: 8, 0xE07: 12, 0xF05: 16}    # type d'un modificateur -> second champ, hors composantes
# second champ d'une action : son rang parmi les variantes du meme role (releve sur tous les effets d'Elden Ring, un seul par type)
RANK = {15: 2, 34: 3, 36: 1, 46: 4, 60: 1, 64: 2, 65: 3, 83: 5, 84: 4, 105: 5, 106: 6, 113: 7, 120: 8, 121: 9, 122: 10, 123: 11, 201: 1, 301: 1,
        399: 2, 401: 1, 402: 2, 403: 3, 404: 4, 405: 5, 501: 1, 502: 2, 503: 3}
POOL = 16 + 8 * 10                                        # en-tete : adresse et longueur de la reserve de nombres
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
    table, count = struct.unpack_from("<2I", d, 16 + 8 * 2)              # passages d'un etat a l'autre : deux membres a comparer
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
    """Range les courbes agrandies (ecrites apres `size`) au bout de la reserve de nombres, dont l'en-tete donne la longueur : au-dela, Elden
    Ring ne les trouve pas et refuse tout l'effet. Les listes qui suivent la reserve sont decalees ; seul l'en-tete les designe."""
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
    """Places des adresses de valeurs : proprietes animees et parametres de modificateurs."""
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
    """Numeros des effets que celui-ci declenche a son tour (action 132)."""
    table, count = struct.unpack_from("<2I", d, 16 + 8 * 5)
    return [struct.unpack_from("<i", d, struct.unpack_from("<i", d, at + 32)[0])[0]
            for at in range(table, table + 64 * count, 64) if struct.unpack_from("<h", d, at)[0] == 132]

def renumber(d, old, new):
    """Change le numero d'un modele ; rend l'effet et le nombre de places changees. Il est ecrit en reel ou en entier parmi les nombres."""
    out = bytearray(d); pool, count = struct.unpack_from("<2I", d, POOL); n = 0
    for at in range(pool, pool + 4 * count, 4):
        for kind in "fi":
            if struct.unpack_from("<" + kind, d, at)[0] == old: struct.pack_into("<" + kind, out, at, new); n += 1
    return bytes(out), n

def sounds(d):
    """Numeros des sons que l'effet joue lui-meme (action 75)."""
    table, count = struct.unpack_from("<2I", d, 16 + 8 * 5)
    return [struct.unpack_from("<i", d, struct.unpack_from("<i", d, at + 32)[0])[0]
            for at in range(table, table + 64 * count, 64) if struct.unpack_from("<h", d, at)[0] == 75]
