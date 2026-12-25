"""Mind scripts of the creatures: compiled Lua 5.0. Just enough to change their numbers and goal number.

A script gets its goal number from a variable of goal_list.lua, which only knows Elden Ring's: reading that variable
becomes a number here.
"""
import struct

HEADER = b"\x1bLua\x50\x01\x04\x08\x04\x06\x08\x09\x09\x08"         # little endian, 4-byte integers, 8-byte sizes, 8-byte numbers
LOADK, GETGLOBAL = 1, 5

def walk(d, p, out):
    """A function starting at position `p`: adds to `out` ((start, end, constants [(start, end, value)]), start of the code, instructions).
    Returns the end."""
    u = lambda f, p: struct.unpack_from("<" + f, d, p)[0]
    text = lambda p: p + 8 + u("Q", p)
    p = text(p) + 4 + 4                                            # file name, line, four bytes
    p += 4 + 4 * u("i", p)                                         # lines
    n = u("i", p); p += 4
    for _ in range(n): p = text(p) + 8                              # local variables
    n = u("i", p); p += 4
    for _ in range(n): p = text(p)                                  # captured variables
    head = p; n = u("i", p); p += 4; ks = []
    for _ in range(n):
        kind = d[p]; end = {0: lambda: p + 1, 3: lambda: p + 9, 4: lambda: text(p + 1)}[kind]()
        ks.append((p, end, None if kind == 0 else u("d", p + 1) if kind == 3 else bytes(d[p + 9:end - 1]))); p = end
    tail = p; n = u("i", p); p += 4
    for _ in range(n): p = walk(d, p, out)
    n = u("i", p); out.append(((head, tail, ks), p + 4, [u("I", p + 4 + 4 * k) for k in range(n)]))
    return p + 4 + 4 * n

def patch(d, numbers, names):
    """`numbers`: {number: new one}; `names`: {variable: number that replaces it}."""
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
