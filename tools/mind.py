"""Scripts d'intelligence des creatures : Lua 5.0 compile. Juste ce qu'il faut pour en changer les nombres et le numero de but.

Un script demande son numero de but a une variable de goal_list.lua, qui ne connait que ceux d'Elden Ring : la lecture de cette variable
devient ici un nombre.
"""
import struct

HEADER = b"\x1bLua\x50\x01\x04\x08\x04\x06\x08\x09\x09\x08"         # petit-boutiste, entiers de 4, tailles de 8, nombres de 8 octets
LOADK, GETGLOBAL = 1, 5

def walk(d, p, out):
    """Une fonction a partir de la position `p` : ajoute a `out` ((debut, fin, constantes [(debut, fin, valeur)]), debut du code, instructions).
    Rend la fin."""
    u = lambda f, p: struct.unpack_from("<" + f, d, p)[0]
    text = lambda p: p + 8 + u("Q", p)
    p = text(p) + 4 + 4                                            # nom du fichier, ligne, quatre octets
    p += 4 + 4 * u("i", p)                                         # lignes
    n = u("i", p); p += 4
    for _ in range(n): p = text(p) + 8                              # variables locales
    n = u("i", p); p += 4
    for _ in range(n): p = text(p)                                  # variables captees
    head = p; n = u("i", p); p += 4; ks = []
    for _ in range(n):
        kind = d[p]; end = {0: lambda: p + 1, 3: lambda: p + 9, 4: lambda: text(p + 1)}[kind]()
        ks.append((p, end, None if kind == 0 else u("d", p + 1) if kind == 3 else bytes(d[p + 9:end - 1]))); p = end
    tail = p; n = u("i", p); p += 4
    for _ in range(n): p = walk(d, p, out)
    n = u("i", p); out.append(((head, tail, ks), p + 4, [u("I", p + 4 + 4 * k) for k in range(n)]))
    return p + 4 + 4 * n

def patch(d, numbers, names):
    """`numbers` : {nombre: nouveau} ; `names` : {variable: nombre qui la remplace}."""
    assert d.startswith(HEADER); fs, d = [], bytearray(d); start = len(HEADER) + 8
    assert walk(d, start, fs) == len(d)
    edits, seen = [], set(); number = lambda v: b"\x03" + struct.pack("<d", v)
    for (head, tail, ks), code, ins in fs:
        added = b""
        for k, (a, b, v) in enumerate(ks):
            if isinstance(v, float) and v in numbers: edits.append((a, b, number(numbers[v]))); seen.add(v)
            elif isinstance(v, bytes) and v.decode("latin1") in names:
                users = [n for n, i in enumerate(ins) if i & 63 == GETGLOBAL and i >> 6 & 0x3FFFF == k]
                if not users: continue
                new = len(ks) + len(added) // 9; added += number(names[v.decode("latin1")]); seen.add(v.decode("latin1"))
                for n in users: struct.pack_into("<I", d, code + 4 * n, ins[n] & 0xFF000000 | new << 6 | LOADK)
        if added: edits.append((tail, tail, added)); struct.pack_into("<i", d, head, len(ks) + len(added) // 9)
    assert set(names) <= seen and (not numbers or seen & set(numbers)), set(names) - seen
    for a, b, new in sorted(edits, reverse=True): d[a:b] = new
    assert walk(d, start, []) == len(d)
    return bytes(d)
