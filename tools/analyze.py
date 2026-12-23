"""Analyse les partsbnd extraits : contenu, materiaux absents d'Elden Ring, os.

  python analyze.py "<dossier Game d'Elden Ring>" <racine du projet>
"""
import ctypes, json, re, struct, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def oodle(gamedir):
    f = ctypes.WinDLL(str(Path(gamedir) / "oo2core_6_win64.dll")).OodleLZ_Decompress
    f.restype = ctypes.c_int64
    f.argtypes = [ctypes.c_char_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int64] + [ctypes.c_int] * 3 + \
                 [ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64, ctypes.c_int]
    return f

def undcx(f, data):
    assert data[:4] == b"DCX\0" and data[0x28:0x2C] == b"KRAK", "compression inattendue"
    raw, comp = struct.unpack_from(">II", data, 0x1C)
    buf = ctypes.create_string_buffer(raw)
    got = f(data[0x4C:0x4C + comp], comp, buf, raw, 1, 0, 0, None, 0, None, None, None, 0, 3)
    assert got == raw, f"decompression incomplete ({got}/{raw})"
    return buf.raw

def wstr(b, o):
    e = o
    while b[e:e + 2] != b"\0\0": e += 2
    return b[o:e].decode("utf-16-le")

def bnd4(b):
    assert b[:4] == b"BND4", "BND4 attendu"
    count, = struct.unpack_from("<i", b, 0x0C)
    hsize, = struct.unpack_from("<q", b, 0x20)
    assert hsize == 0x24 and b[0x30] == 1, f"variante BND4 non geree ({hsize:#x})"
    for i in range(count):
        o = 0x40 + i * hsize
        size, _raw, off, fid, name = struct.unpack_from("<qqIiI", b, o + 8)
        yield fid, wstr(b, name).replace("\\", "/").split("/")[-1], b[off:off + size]

def flver(b):
    assert b[:6] == b"FLVER\0"
    ver, = struct.unpack_from("<i", b, 8)
    dummies, mats, bones, meshes = struct.unpack_from("<4i", b, 0x14)
    mo = 0x80 + dummies * 64
    bo = mo + mats * 32
    m = [wstr(b, struct.unpack_from("<i", b, mo + i * 32 + 4)[0]) for i in range(mats)]
    n = [wstr(b, struct.unpack_from("<i", b, bo + i * 128 + 12)[0]) for i in range(bones)]
    return dict(version=hex(ver), meshes=meshes, materials=[Path(x.replace("\\", "/")).stem.lower() for x in m], bones=n)

def main():
    f, root = oodle(sys.argv[1]), Path(sys.argv[2])
    def matbins(p): return {n.lower().removesuffix(".matbin") for _, n, _ in bnd4(undcx(f, p.read_bytes()))}
    er = set().union(*map(matbins, (root / "_work/er/material").glob("*.dcx")))
    nr = set().union(*map(matbins, (root / "_work/nr/material").glob("*.dcx")))
    print(f"matbin : {len(er)} dans Elden Ring, {len(nr)} dans Nightreign")
    def one(p):
        try:
            files = [(n, len(d), d if n.lower().endswith(".flver") else None) for _, n, d in bnd4(undcx(f, p.read_bytes()))]
            return p, [(n, s) for n, s, _ in files], [flver(d) for *_, d in files if d], None
        except Exception as e: return p, [], [], repr(e)
    paths = sorted((root / "_work/nr/parts").glob("bd_m_*.dcx")) + sorted((root / "_work/er/parts").glob("bd_m_*.dcx"))
    with ThreadPoolExecutor(4) as ex: res = list(ex.map(one, paths))
    ref = {b for p, _, fl, _ in res if "er" in p.parts for x in fl for b in x["bones"]}
    print("reference ER :", [(p.name, x["version"], len(x["bones"])) for p, _, fl, _ in res if "er" in p.parts for x in fl])
    report = {}
    for p, names, fl, err in res:
        if err: print("ERREUR", p.name, err); continue
        mats = {m for x in fl for m in x["materials"]}
        r = report[p.name.split(".")[0]] = dict(
            fichiers=[n for n, _ in names], versions=sorted({x["version"] for x in fl}),
            meshes=sum(x["meshes"] for x in fl), materiaux=len(mats),
            absents_er=sorted(mats - er), introuvables=sorted(mats - er - nr), os=sorted({b for x in fl for b in x["bones"]}))
        if re.fullmatch(r"bd_m_(50\d\d|1000)", p.name.split(".")[0]):
            print(p.name.split(".")[0], r["versions"], "mesh", r["meshes"], "mat", len(mats), "absents ER", len(r["absents_er"]),
                  "introuvables", len(r["introuvables"]), "os", len(r["os"]), "hors ref", len(set(r["os"]) - ref), r["fichiers"])
    (root / "_work/analyse.json").write_text(json.dumps(report, indent=1), "utf-8")
    print(len(report), "fichiers analyses,", len({m for r in report.values() for m in r["absents_er"]}), "matbin a ajouter au total,",
          len({m for r in report.values() for m in r["introuvables"]}), "introuvables")

if __name__ == "__main__": main()
