"""Greffe dans l'affichage en jeu d'Elden Ring les elements propres a Nightreign : jauges rondes de la competence et de la technique
ultime, melange de l'Anachorete, barres de vie et noms des esprits de la Revenante, jauge du heros a terre.

  python tools/hud.py "<Game d'Elden Ring>" <racine du projet>

Lit _work/{er,nr}/menu ; ecrit mod/menu/01_000_fe.gfx et ajoute une planche d'images a mod/menu/{hi,low}/01_common (faites par
portraits.py). Tout est sous un seul element, « NF », anime par la DLL (native/src/hud.rs) : le jeu ne le connait pas. Les animations
d'apparition de Nightreign dependent de son code : chaque element est fige dans son etat stable, seules les jauges gardent leurs images.
"""
import io, re, struct, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
import analyze as a
from convert import read_bnd, write_bnd, tpf_read, tpf_write, compressor
from portraits import tag, tags
from skilldata import COCKTAILS

WIDE = 4096                                                        # largeur de la planche
GFX, SHEET, FIRST = "menu/01_000_fe.gfx", "SB_FE_NR", 2000        # ecran, planche, premier identifiant libre
SPRITE, SUBIMAGE, TEXT, SHAPES, PLACES = 39, 1009, 37, (2, 22, 32, 83), (26, 70)
ICON = 76                                                          # image choisie par le code de Nightreign, 160 x 160
SKILLS = [f"MenuIcon_{41150 + k}" for k in range(10)]
ULTS = [f"MenuIcon_{41200 + k}" for k in range(11)]
SPIRITS = ["MenuIcon_41401", "MenuIcon_41400", "MenuIcon_41402"]    # Helen, Frederick, Sebastian
MIXES = [f"ItemIcon_{k - 1200:05}" for k in COCKTAILS]
KEEP = {518, 529, 356, 349, 350, 436, 284, 259, 264, 269, 635, 354, 389, 390, 213, 214, 215, 216, 30, 32, 33, 34, 39, 45, 49}       # jauges et choix d'images : toutes les images
LOOPS = {510, 513, 528, 533, 629, 36, 37, 42, 43, 47}                                  # effets : tournent d'eux-memes
# (nom, sprite de Nightreign, position a l'ecran, images de l'icone)
PARTS = (("Ult", 527, (960, 994), ULTS), ("Skill", 538, (834, 996.65), SKILLS), ("Mix", 638, (835, 997.4), [None, *MIXES]),
         ("Family", 359, (564, 926), SPIRITS), ("Stance", 369, (56, 766), SPIRITS), ("Rescue", 439, (904, 240), []))

MARK, MARKS = 391, 4                                               # ScratchedPartsList, la croix d'Oeil percant sur ses cibles : un exemplaire par cible

DIAL, DIALS = 51, 6                                                  # AnalyzeTarget, le cadran de l'Analyse sur chaque personnage observe

def rect(d, o): return o + (5 + 4 * (d[o] >> 3) + 7) // 8
def _bits(d, o, n): return int.from_bytes(d[o // 8:o // 8 + 9].ljust(9, b"\0"), "big") >> 72 - o % 8 - n & (1 << n) - 1
def matrix_end(d, o):
    b = o * 8
    for _ in "sr": b += 1 + (5 + 2 * _bits(d, b + 1, 5) if _bits(d, b, 1) else 0)
    b += 5 + 2 * _bits(d, b, 5); return (b + 7) // 8
def color_end(d, o):
    b = o * 8; both = _bits(d, b, 1) + _bits(d, b + 1, 1); return (b + 6 + 4 * both * _bits(d, b + 2, 4) + 7) // 8
def text_end(d, o): return d.index(b"\0", o) + 1

def matrix(sx, sy, x, y):
    n = 18 if max(sx, sy) < 1.9 else 22; t = round(x * 20), round(y * 20); m = max(abs(v) for v in t).bit_length() + 1
    f = "".join(f"{round(s * 65536):0{n}b}" for s in (sx, sy)); b = f"1{n:05b}{f}0{m:05b}" + "".join(f"{v & (1 << m) - 1:0{m}b}" for v in t)
    b += "0" * (-len(b) % 8); return bytes(int(b[i:i + 8], 2) for i in range(0, len(b), 8))

def read_place(code, d):
    """Champs d'un PlaceObject, chacun garde tel quel."""
    f, g, o = d[0], 0, 1
    if code == 70: g, o = d[1], 2
    p = {"depth": d[o:o + 2], "move": f & 1}; o += 2
    assert not f & 128 and not g & 8
    for bit, key, end in ((2, "id", lambda o: o + 2), (4, "m", lambda o: matrix_end(d, o)), (8, "c", lambda o: color_end(d, o)),
                          (16, "ratio", lambda o: o + 2), (32, "name", lambda o: text_end(d, o)), (64, "clip", lambda o: o + 2)):
        if f & bit: e = end(o); p[key] = d[o:e]; o = e
    if g: p["g"], p["tail"] = g, d[o:]
    return p

def write_place(p, was=None):
    """Pose un element ; `was` : deja la a l'image d'avant, il est deplace sans etre recree (son contenu garde son etat)."""
    keys = ("id", "m", "c", "ratio", "name", "clip"); f = was is not None
    if was is not None: p = {k: v for k, v in p.items() if k not in ("id", "name", "clip")} | ({"c": b"\0"} if "c" in was and "c" not in p else {})
    f |= sum(2 << k for k, n in enumerate(keys) if n in p)
    body = p["depth"] + b"".join(p[k] for k in keys if k in p)
    if "g" in p: return tag(70, bytes([f, p["g"]]) + body + p["tail"])
    return tag(26, bytes([f]) + body)

def frames(body):
    """Images d'un sprite : pour chacune, {profondeur: champs}, et {etiquette: numero}."""
    now, out, labels = {}, [], {}
    for _, code, d, _ in tags(body, 4):
        if code in PLACES:
            p = read_place(code, d); k = struct.unpack("<H", p["depth"])[0]
            now[k] = {**now[k], **p} if p["move"] and k in now else p
        elif code in (5, 28): now.pop(struct.unpack("<H", d[-2:])[0], None)
        elif code == 43: labels[d[:-1].decode()] = len(out)
        elif code == 1: out.append(dict(now))
    return out, labels

def show(states):
    """Sprite fait d'images completes : chacune ne pose que ce qui change."""
    same = lambda x, y: x is not None and y is not None and all(x.get(n) == y.get(n) for n in ("id", "name", "clip", "g", "tail"))
    out, now = b"", {}
    for s in states:
        for k in sorted(now):
            if not same(s.get(k), now[k]): out += tag(28, struct.pack("<H", k))
        for k in sorted(s):
            if s[k] != now.get(k): out += write_place(s[k], now[k] if same(s[k], now.get(k)) else None)
        out += tag(1, b""); now = s
    return struct.pack("<HH", 0, len(states)) + out + b"\0\0"

def place(depth, id, m, name=None, image=False):
    p = {"depth": struct.pack("<H", depth), "move": 0, "id": struct.pack("<H", id), "m": m}
    if name: p["name"] = name.encode() + b"\0"
    if image: p["g"], p["tail"] = 16, b""
    return p

class Graft:
    def __init__(self, nr, first):
        self.next, self.out, self.images = first, bytearray(), {}
        o = rect(nr, 8) + 4; self.defs = {}
        for _, code, d, _ in tags(nr, o):
            if code in (SPRITE, SUBIMAGE, TEXT, *SHAPES): self.defs[struct.unpack_from("<H", d)[0]] = code, d
    def new(self): self.next += 1; return self.next - 1
    def image(self, name, size):
        """Image de la planche : son nom garde celui de Nightreign, prefixe pour ne pas rencontrer ceux d'Elden Ring."""
        if name not in self.images:
            i, own = self.new(), b"MENU_NF_" + name.removeprefix("MENU_").encode(); self.images[name] = i
            self.out += tag(SUBIMAGE, struct.pack("<IHHH", i, 13, *size) + bytes([len(own)]) + own + bytes([len(own) + 4]) + own + b".tga")
        return self.images[name]
    def sprite(self, states): i = self.new(); self.out += tag(SPRITE, struct.pack("<H", i) + show(states)[2:]); return i
    def icon(self, names, sizes):
        states = []
        for n in names:
            if n is None: states.append({}); continue
            w, h = sizes["MENU_" + n]; states.append({1: place(1, self.image("MENU_" + n, (w, h)), matrix(160 / w, 160 / h, 0, 0), image=True)})
        return self.sprite(states)
    def copy(self, i, done):
        if i in done: return done[i]
        code, d = self.defs[i]
        if code == SUBIMAGE:
            name = d[11:11 + d[10]].decode(); new = self.image(name, struct.unpack_from("<HH", d, 6))
        elif code == SPRITE:
            states, labels = frames(d)
            if i in KEEP | LOOPS: pass
            elif "Grayout" in labels: states = [states[labels.get("Normal", 0)], states[labels["Grayout"]]]
            elif "Loop" in labels: states = [states[labels["Loop"]]]
            else: assert len(states) == 1, f"sprite {i} : {len(states)} images"
            ids = {k: self.copy(k, done) for s in states for p in s.values() for k in struct.unpack("<H", p["id"])}
            states = [{k: {**p, "id": struct.pack("<H", ids[struct.unpack("<H", p["id"])[0]])} for k, p in s.items()} for s in states]
            new = self.sprite(states)
        else:
            assert code != TEXT or d[rect(d, 2) + 1] & 0x80 and not d[rect(d, 2)] & 1, "police inattendue"
            new = self.new(); self.out += tag(code, struct.pack("<H", new) + d[2:])
        done[i] = new; return new

CURSOR = 390                                                       # AbsorbElementCursor, viseur de l'Anachorete : apparition (2 a 29), pose (30 a 42), disparition (43 a 45) ; son contenu « Fade » a une image par element

def inside(d, id):
    """Ajoute au viseur d'Elden Ring celui des elements : le jeu le place deja sur l'ennemi vise."""
    at = next(s for s, c, _, _ in tags(d, 4) if c == 1); return d[:at] + write_place(place(900, id, matrix(1, 1, 0, 0), "NF_Element")) + d[at:]

def screen(er, nr, sizes):
    g = Graft(nr, FIRST); parts = {}
    for k, (name, root, at, names) in enumerate(PARTS):
        done = {ICON: g.icon(names, sizes)} if names else {}
        parts[10 * k + 1] = place(10 * k + 1, g.copy(root, done), matrix(1, 1, *at), name)
    (mark,), done = frames(g.defs[MARK][1])[0][0].values(), {}         # avec son halo
    for k in range(MARKS): parts[100 + k] = {**mark, "depth": struct.pack("<H", 100 + k), "id": struct.pack("<H", g.copy(struct.unpack("<H", mark["id"])[0], done)), "name": b"Mark_%d\0" % k}
    dial = g.copy(DIAL, {})
    for k in range(DIALS): parts[110 + k] = place(110 + k, dial, matrix(1, 1, 0, 0), f"Dial_{k}")
    root = g.sprite([parts]); start = rect(er, 8) + 4; out, done = bytearray(er[:start]), False
    used = [struct.unpack_from("<H", d)[0] for _, c, d, _ in tags(er, start) if c in (SPRITE, SUBIMAGE, TEXT, *SHAPES)]
    assert max(used) < FIRST
    cursor = g.copy(CURSOR, {}); lock = next(p["id"] for _, c, d, _ in tags(er, start) if c in PLACES for p in [read_place(c, d)] if p.get("name") == b"LockOn\0")
    for s, code, d, end in tags(er, start):
        if code == SPRITE and d[:2] == lock: out += g.out + tag(SPRITE, inside(d, cursor)); continue
        if code == 1: out += write_place(place(3000, root, matrix(1, 1, 0, 0), "NF")); done = True
        out += er[s:end]
    assert done; struct.pack_into("<I", out, 4, len(out)); return bytes(out), sorted(g.images)

def atlas(nr, undo):
    """Images de Nightreign : {nom: (feuille, x, y, largeur, hauteur)} et les feuilles."""
    where, pages = {}, {}
    for name in ("01_common_h", "21_common_dlc01_h"):
        for t in tpf_read(a.undcx(undo, (nr / f"menu/{name}.tpf.dcx").read_bytes()))[1]: pages[name, t[0]] = t[-1]
        for _, path, d in read_bnd(a.undcx(undo, (nr / f"menu/{name}.sblytbnd.dcx").read_bytes()))[1]:
            for m in re.finditer(r'<SubTexture name="(MENU_[^".]+)\.[^>]*>', d.decode("utf-8-sig")):
                where.setdefault(m[1], ((name, path.rsplit("\\", 1)[-1].rsplit(".", 1)[0]), *(int(re.search(rf' {k}="(\d+)"', m[0])[1]) for k in ("x", "y", "width", "height"))))
    return where, pages

def pack(names, where, pages):
    """Range les images sur une planche, par hauteur : (planche, [(nom, x, y, largeur, hauteur)])."""
    opened, page, rows = {}, Image.new("RGBA", (WIDE, 2048)), []; x = y = line = 0
    for n in sorted(names, key=lambda n: (-where[n][4], n)):
        sheet, sx, sy, w, h = where[n]
        if sheet not in opened: opened[sheet] = Image.open(io.BytesIO(pages[sheet])).convert("RGBA")
        assert w <= 2048
        if x + w > WIDE: x, y, line = 0, y + line, 0
        page.paste(opened[sheet].crop((sx, sy, sx + w, sy + h)), (x, y)); rows.append((n, x, y, w, h)); x += w + 4 + -w % 4; line = max(line, h + 4 + -h % 4)
    used = y + line; assert used <= 2048
    return page.crop((0, 0, WIDE, 512 * -(-used // 512))), rows

def main():
    er, root = Path(sys.argv[1]), Path(sys.argv[2]); mod, undo, dcx = root / "mod", a.oodle(er), compressor(er); work = root / "_work"
    where, pages = atlas(work / "nr", undo); nr = (work / "nr" / GFX).read_bytes()
    out, names = screen((work / "er" / GFX).read_bytes(), nr, {k: v[3:] for k, v in where.items()})
    wide = [n for n in names if where[n][3] > 2044]                  # barres etirees de 2890 pixels : coupees au milieu, elles sont unies
    for n in wide: s, x, y, w, h = where[n]; where[n] = (s, x + (w - 2040) // 2, y, 2040, h)
    page, rows = pack(names, where, pages); dds = io.BytesIO(); page.save(dds, "DDS", pixel_format="DXT5")
    (mod / GFX).write_bytes(out)
    def sheet(folder):
        path = mod / f"menu/{folder}/01_common.tpf.dcx"; raw = path.read_bytes(); head, textures = tpf_read(a.undcx(undo, raw))
        textures = [t for t in textures if t[0] != SHEET]; at = 1 + next(i for i, t in enumerate(textures) if t[0] == "SB_Status_NR")
        textures.insert(at, [SHEET, (5, 0, 1, 0), dds.getvalue()])
        lay = mod / f"menu/{folder}/01_common.sblytbnd.dcx"; lraw = lay.read_bytes(); lhead, files = read_bnd(a.undcx(undo, lraw))
        files = [f for f in files if not f[1].endswith(SHEET + ".layout")]; model = next(f for f in files if f[1].endswith("SB_Status_NR.layout"))
        text = model[2].decode("utf-8"); first, last = text.index("\t<SubTexture"), text.index("</TextureAtlas>"); eol = "\r\n" if "\r\n" in text else "\n"
        lines = "".join(f'\t<SubTexture name="MENU_NF_{n.removeprefix("MENU_")}.png" x="{x}" y="{y}" width="{w}" height="{h}" half="0"/>{eol}' for n, x, y, w, h in rows)
        files.append([max(f[0] for f in files) + 1, model[1].replace("SB_Status_NR", SHEET), (text[:first].replace("SB_Status_NR", SHEET) + lines + text[last:]).encode()])
        for p, r, x in ((path, raw, tpf_write(head, textures)), (lay, lraw, write_bnd(lhead, files))):
            packed = dcx(r, x); assert a.undcx(undo, packed) == x; p.write_bytes(packed)
    with ThreadPoolExecutor(2) as pool: list(pool.map(sheet, ("hi", "low")))
    page.save(work / "affichage.png")
    print(f"affichage : {len(names)} images, {len(out)} octets")

if __name__ == "__main__": main()
