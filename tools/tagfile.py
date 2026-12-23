"""Lecture et extension d'un fichier Havok TAG0 (2018) : types, objets, et ajout d'objets copies sur des objets existants.

Un pointeur est ecrit comme le numero de l'objet vise ; la section PTCH liste, par type, la position de chaque pointeur.
"""
import struct
from bisect import bisect_left

class Tagfile:
    def __init__(self, d):
        self.d, self.sections = d, {}
        self._walk(0, len(d))
        data, end = self.sections["DATA"]
        self.data = bytearray(d[data:end])
        self._types()
        a, b = self.sections["ITEM"]
        self.items = [struct.unpack_from("<III", d, a + 12 * i) for i in range((b - a) // 12)]   # (type | nature << 28, position, nombre)
        a, b = self.sections["PTCH"]
        self.patches, p = {}, a
        while p < b:
            kind, n = struct.unpack_from("<2I", d, p)
            self.patches[kind] = list(struct.unpack_from(f"<{n}I", d, p + 8)); p += 8 + 4 * n
        assert self.pack() == d, "fichier Havok non reproduit a l'identique"
        self._old = {k: list(v) for k, v in self.patches.items()}
        self._size, self.strings = len(self.data), {}

    def _walk(self, o, end):
        while o < end:
            head, = struct.unpack_from(">I", self.d, o)
            size, name = head & 0x3FFFFFFF, self.d[o + 4:o + 8].decode("latin1")
            assert size >= 8 and name not in self.sections
            self.sections[name] = o + 8, o + size
            if not head >> 30 & 1: self._walk(o + 8, o + size)
            o += size

    def _types(self):
        d, S = self.d, self.sections
        text = lambda k: [x.decode("latin1") for x in d[S[k][0]:S[k][1]].split(b"\0")]
        names, fields = text("TSTR"), text("FSTR")
        def num(p):
            """Entier de taille variable."""
            b = d[p]
            for limit, size, bits in ((0x80, 1, 7), (0xC0, 2, 14), (0xE0, 3, 21), (0xE8, 4, 27), (0xF0, 5, 35), (0xF8, 8, 59)):
                if b < limit: return int.from_bytes(d[p:p + size], "big") & (1 << bits) - 1, p + size
            raise ValueError("entier non gere")
        p = S["TNA1"][0]; n, p = num(p)
        self.types = [None] + [dict(name="", parent=0, size=0, fields=[]) for _ in range(n - 1)]
        for t in self.types[1:]:
            k, p = num(p); t["name"] = names[k]
            count, p = num(p); t["args"] = []
            for _ in range(count):
                k, p = num(p); v, p = num(p); t["args"].append((names[k], v))
        p, end = S["TBDY"]
        while p < end:
            i, p = num(p)
            if not i: continue
            t = self.types[i]; t["parent"], p = num(p); flags, p = num(p)
            for bit in (1, 2, 4):
                if flags & bit:
                    v, p = num(p)
                    if bit == 2: t["sub"] = v
            if flags & 8: t["size"], p = num(p); _, p = num(p)
            if flags & 16: _, p = num(p)
            if flags & 32:
                count, p = num(p)
                for _ in range(count & 0xFFFF):
                    k, p = num(p); _, p = num(p); at, p = num(p); kind, p = num(p)
                    t["fields"].append((fields[k], at, kind))
            if flags & 64:
                count, p = num(p)
                for _ in range(2 * count): _, p = num(p)
            assert flags < 128

    def signature(self, i, depth=5):
        """Nom complet d'un type, parametres de gabarit compris : identique d'un fichier a l'autre."""
        t = self.types[i]
        if not t or not depth: return "?"
        inner = [self.signature(v, depth - 1) if k.startswith("t") else str(v) for k, v in t.get("args", [])]
        return t["name"] + (f"<{','.join(inner)}>" if inner else "")

    def offsets(self, name):
        """Position de chaque champ d'un type, champs herites compris."""
        i = next(i for i, t in enumerate(self.types) if t and t["name"] == name)
        out = {}
        while i:
            for n, at, _ in self.types[i]["fields"]: out.setdefault(n, at)
            i = self.types[i]["parent"]
        return out

    def size(self, kind):
        while not self.types[kind]["size"]: kind = self.types[kind]["parent"]
        return self.types[kind]["size"]

    def kind(self, i): return self.types[self.items[i][0] & 0xFFFFFF]["name"] if self.items[i][0] else None
    def objects(self, name): return [i for i in range(1, len(self.items)) if self.kind(i) == name]
    def at(self, i, field=0): return self.items[i][1] + field
    def pointer(self, o): return struct.unpack_from("<Q", self.data, o)[0]
    def text(self, i): return bytes(self.data[self.items[i][1]:self.items[i][1] + self.items[i][2] - 1]).decode("utf-8") if i else ""
    def pointers(self, i): return [self.pointer(self.items[i][1] + 8 * k) for k in range(self.items[i][2])] if i else []

    def _append(self, head, raw, count, align=16):
        self.data += b"\0" * (-len(self.data) % align)
        self.items.append((head, len(self.data), count)); self.data += raw
        return len(self.items) - 1

    def _patch(self, source, size, target):
        """Declare dans la copie les memes pointeurs que dans l'original."""
        if source >= self._size:       # copie d'un objet lui-meme ajoute
            for rows in self.patches.values(): rows += [o - source + target for o in rows if source <= o < source + size]
            return
        for kind, old in self._old.items():
            for o in old[bisect_left(old, source):bisect_left(old, source + size)]: self.patches[kind].append(o - source + target)

    def clone(self, i):
        head, o, count = self.items[i]; size = self.size(head & 0xFFFFFF) * count
        new = self._append(head, bytes(self.data[o:o + size]), count)
        self._patch(o, size, self.items[new][1])
        return new

    def graft(self, other, roots, fix):
        """Copie depuis `other` les objets `roots` et tout ce qu'ils designent. `fix(type, tampon, position, nouveau)` adapte
        chaque element copie ; `fix.skip(i)` dit quels objets ne pas suivre (rend l'objet d'ici a designer, ou None)."""
        if not hasattr(self, "_kinds"):
            self._kinds = {}
            for k, x in enumerate(self.types):
                if x: self._kinds.setdefault(self.signature(k), k)
            other._where = sorted((o, k) for k, l in other._old.items() for o in l)
        where, done, todo = other._where, fix.done, []
        def new(i):
            if not i: return 0
            if i in done: return done[i]
            here = fix.skip(i)
            if here is not None: done[i] = here; return here
            head, o, count = other.items[i]; k = head & 0xFFFFFF; size = other.size(k) * count
            mine = self._kinds[other.signature(k)]
            assert self.size(mine) == other.size(k), other.signature(k)
            done[i] = self._append(head & 0xFF000000 | mine, bytes(other.data[o:o + size]), count, 16 if size > 1 and other.kind(i) != "char" else 2)
            todo.append((i, o, size, k, count)); return done[i]
        out = [new(i) for i in roots]
        while todo:
            i, o, size, k, count = todo.pop(); at = self.items[done[i]][1]
            for q in range(bisect_left(where, (o, 0)), bisect_left(where, (o + size, 0))):
                src, kind = where[q]
                target = new(other.pointer(src))
                struct.pack_into("<Q", self.data, src - o + at, target)
                if target: self.patches.setdefault(self._kinds[other.signature(kind)], []).append(src - o + at)
            for n in range(count): fix(other.types[k]["name"], at + n * other.size(k), done[i])
        return out

    def string(self, text, model):
        if text not in self.strings:
            raw = text.encode() + b"\0"
            self.strings[text] = self._append(self.items[model][0], raw, len(raw), 2)
        return self.strings[text]

    def extend(self, field, added):
        """Allonge le tableau de pointeurs (hkRefPtr, T* ou hkStringPtr) dont le champ est en `field`."""
        i = self.pointer(field); head, o, count = self.items[i]
        kind = next((k for k, v in self._old.items() if v[bisect_left(v, o):][:1] == [o]), None)
        if kind is None: kind = next(k for k, v in self.patches.items() if o in v)        # tableau lui-meme ajoute
        old = self.pointers(i)
        assert self.size(head & 0xFFFFFF) == 8 and all(old) and all(added)
        new = self._append(head, struct.pack(f"<{count + len(added)}Q", *old, *added), count + len(added))
        self.patches[kind] += range(self.items[new][1], self.items[new][1] + 8 * (count + len(added)), 8)
        struct.pack_into("<Q", self.data, field, new)

    def pack(self):
        section = lambda name, body, leaf=1: struct.pack(">I", leaf << 30 | len(body) + 8) + name + body
        S, d = self.sections, self.d
        data = bytes(self.data) + b"\0" * (-len(self.data) % 16)
        items = b"".join(struct.pack("<III", *x) for x in self.items)
        patches = b"".join(struct.pack(f"<2I{len(v)}I", k, len(v), *sorted(v)) for k, v in sorted(self.patches.items()))
        body = d[S["SDKV"][0] - 8:S["SDKV"][1]] + section(b"DATA", data) + d[S["TYPE"][0] - 8:S["TYPE"][1]]
        return section(b"TAG0", body + section(b"INDX", section(b"ITEM", items) + section(b"PTCH", patches), 0), 0)
