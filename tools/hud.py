"""Grafts Nightreign's own elements into Elden Ring's in-game display: round gauges of the skill and the ultimate
art, the Recluse's mix, health bars and names of the Revenant's spirits, gauge of the downed hero.

  python tools/hud.py "<Elden Ring's Game folder>" <project root>

Reads _work/{er,nr}/menu; writes mod/menu/01_000_fe.gfx and adds an image sheet to mod/menu/{hi,low}/01_common (made by
portraits.py). Everything is under a single element, "NF", animated by the DLL (native/src/hud.rs): the game does not know it. Nightreign's
appearing animations depend on its code: each element is frozen in its steady state, only the gauges keep their frames.
"""
import io, re, struct, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
import analyze as a
from convert import read_bnd, write_bnd, tpf_read, tpf_write, compressor
from portraits import tag, tags
from skilldata import COCKTAILS

WIDE = 4096                                                        # width of the sheet
GFX, SHEET, FIRST = "menu/01_000_fe.gfx", "SB_FE_NR", 2000        # screen, sheet, first free identifier
SPRITE, SUBIMAGE, TEXT, SHAPES, PLACES = 39, 1009, 37, (2, 22, 32, 83), (26, 70)
ICON = 76                                                          # image chosen by Nightreign's code, 160 x 160
SKILLS = [f"MenuIcon_{41150 + k}" for k in range(10)]
ULTS = [f"MenuIcon_{41200 + k}" for k in range(11)]
SPIRITS = ["MenuIcon_41401", "MenuIcon_41400", "MenuIcon_41402"]    # Helen, Frederick, Sebastian
MIXES = [f"ItemIcon_{k - 1200:05}" for k in COCKTAILS]
KEEP = {518, 529, 356, 349, 350, 436, 284, 259, 264, 269, 635, 354, 389, 390, 213, 214, 215, 216, 30, 32, 33, 34, 37, 39, 43, 45, 47, 49, 52, 654, 690}       # gauges and image choices: all the frames
LOOPS = {510, 513, 528, 533, 629, 36, 42}                                  # effects: they play by themselves
# (name, Nightreign sprite, position on screen, icon frames)
PARTS = (("Ult", 527, (960, 994), ULTS), ("Skill", 538, (834, 996.65), SKILLS), ("Mix", 638, (835, 997.4), [None, *MIXES]),
         ("Family", 359, (564, 926), SPIRITS), ("Stance", 369, (56, 766), SPIRITS), ("Rescue", 439, (904, 240), []))

MARK, MARKS = 391, 4                                               # ScratchedPartsList, Ironeye's cross on his targets: one copy per target

DIAL, DIALS = 52, 8                                                  # AnalyzeTarget, the Analyse dial on each observed character
LENS, LENS_IMAGE = 690, "MENU_FE_AnalyzeGauge_07"                    # the Analyse lens, across the whole screen
SMALLER = {LENS_IMAGE: 0.7, "MENU_In_bg_05": 0.25}                   # images shown much smaller than they are, stored smaller: the lens, the shadow behind the key guide
RESCUE, ALLIES = 439, 4                                              # the downed hero's gauge again, smaller, one per downed ally
HOOK = 372                                                           # DestinyHitCursor, the three points around the enemy the claw shot aims at
CLAW = ("s60801_a", "s60811_a")                                       # the claw shot without an enemy: where it would grip, and nothing within reach (pictures of effects 460050 and 460051)
BOND, BONDS = "StatusIcon_20497", 8                                 # Communion's symbol, one per linked enemy
GUIDE, GUIDES = 654, 3                                               # ActionGuide: one line of the key guide, on the right of the screen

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
    """Fields of a PlaceObject, each kept as is."""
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
    """Places an element; `was`: already there at the previous frame, it is moved without being created again (its content keeps its state)."""
    keys = ("id", "m", "c", "ratio", "name", "clip"); f = was is not None
    if was is not None: p = {k: v for k, v in p.items() if k not in ("id", "name", "clip")} | ({"c": b"\0"} if "c" in was and "c" not in p else {})
    f |= sum(2 << k for k, n in enumerate(keys) if n in p)
    body = p["depth"] + b"".join(p[k] for k in keys if k in p)
    if "g" in p: return tag(70, bytes([f, p["g"]]) + body + p["tail"])
    return tag(26, bytes([f]) + body)

def frames(body):
    """Frames of a sprite: for each, {depth: fields}, and {label: number}."""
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
    """Sprite made of complete frames: each only places what changes."""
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
        """Image of the sheet: its name keeps Nightreign's, prefixed so as not to meet Elden Ring's."""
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
            else: assert len(states) == 1, f"sprite {i}: {len(states)} frames"
            ids = {k: self.copy(k, done) for s in states for p in s.values() for k in struct.unpack("<H", p["id"])}
            states = [{k: {**p, "id": struct.pack("<H", ids[struct.unpack("<H", p["id"])[0]])} for k, p in s.items()} for s in states]
            new = self.sprite(states)
        else:
            assert code != TEXT or d[rect(d, 2) + 1] & 0x80 and not d[rect(d, 2)] & 1, "unexpected font"
            new = self.new(); self.out += tag(code, struct.pack("<H", new) + d[2:])
        done[i] = new; return new

CURSOR = 390                                                       # AbsorbElementCursor, the Recluse's reticle: appearing (2 to 29), holding (30 to 42), disappearing (43 to 45); its "Fade" content has one frame per element

def inside(d, id):
    """Adds the elements' reticle to Elden Ring's: the game already places it on the targeted enemy."""
    at = next(s for s, c, _, _ in tags(d, 4) if c == 1); return d[:at] + write_place(place(900, id, matrix(1, 1, 0, 0), "NF_Element")) + d[at:]

def screen(er, nr, sizes):
    g = Graft(nr, FIRST); parts = {}
    for k, (name, root, at, names) in enumerate(PARTS):
        done = {ICON: g.icon(names, sizes)} if names else {}
        parts[10 * k + 1] = place(10 * k + 1, g.copy(root, done), matrix(1, 1, *at), name)
    (mark,), done = frames(g.defs[MARK][1])[0][0].values(), {}         # with its halo
    for k in range(MARKS): parts[100 + k] = {**mark, "depth": struct.pack("<H", 100 + k), "id": struct.pack("<H", g.copy(struct.unpack("<H", mark["id"])[0], done)), "name": b"Mark_%d\0" % k}
    dial, line = g.copy(DIAL, {}), g.copy(GUIDE, {}); parts[109] = place(109, g.copy(LENS, {}), matrix(1, 1, 960, 540), "Lens")
    for k in range(DIALS): parts[110 + k] = place(110 + k, dial, matrix(1, 1, 0, 0), f"Dial_{k}")
    for k in range(GUIDES): parts[130 + k] = place(130 + k, line, matrix(1, 1, 1900, 918 + 44 * (k + 1 - GUIDES)), f"Guide_{k}")
    bond = g.icon([BOND], sizes)
    for k in range(BONDS): parts[150 + k] = place(150 + k, bond, matrix(0.3, 0.3, 0, 0), f"Bond_{k}")
    parts[160] = place(160, g.copy(HOOK, {}), matrix(1, 1, 0, 0), "Hook")
    claw = [{1: place(1, g.image("MENU_" + n, sizes["MENU_" + n]), matrix(1, 1, -31, -128), image=True)} for n in CLAW]          # its dot is the place
    parts[161] = place(161, g.sprite(claw), matrix(1, 1, 0, 0), "Claw")
    ally = g.copy(RESCUE, {})
    for k in range(ALLIES): parts[140 + k] = place(140 + k, ally, matrix(0.7, 0.7, 0, 0), f"Ally_{k}")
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
    """Nightreign images: {name: (sheet, x, y, width, height)} and the sheets."""
    where, pages = {}, {}
    for name in ("01_common_h", "21_common_dlc01_h"):
        for t in tpf_read(a.undcx(undo, (nr / f"menu/{name}.tpf.dcx").read_bytes()))[1]: pages[name, t[0]] = t[-1]
        for _, path, d in read_bnd(a.undcx(undo, (nr / f"menu/{name}.sblytbnd.dcx").read_bytes()))[1]:
            for m in re.finditer(r'<SubTexture name="(MENU_[^".]+)\.[^>]*>', d.decode("utf-8-sig")):
                where.setdefault(m[1], ((name, path.rsplit("\\", 1)[-1].rsplit(".", 1)[0]), *(int(re.search(rf' {k}="(\d+)"', m[0])[1]) for k in ("x", "y", "width", "height"))))
    for f in read_bnd(a.undcx(undo, (nr / "sfx/sfxbnd_commoneffects.ffxbnd.dcx").read_bytes()))[1]:
        n = f[1].replace("/", "\\").rsplit("\\", 1)[-1].rsplit(".", 1)
        if n[0] in CLAW and n[1] == "tpf": pages["effect", n[0]] = tpf_read(f[2])[1][0][-1]; where["MENU_" + n[0]] = (("effect", n[0]), 0, 54, 64, 150)
    return where, pages

def pack(names, where, pages):
    """Lays the images out on a sheet, by height: (sheet, [(name, x, y, width, height)])."""
    opened, page, rows = {}, Image.new("RGBA", (WIDE, 2048)), []; x = y = line = 0; beside = (0, 0)      # size of the lens: rows start to its right, then below
    for n in sorted(names, key=lambda n: (n != LENS_IMAGE, -where[n][4] * SMALLER.get(n, 1), n)):
        sheet, sx, sy, w, h = where[n]
        if sheet not in opened: opened[sheet] = Image.open(io.BytesIO(pages[sheet])).convert("RGBA")
        piece = opened[sheet].crop((sx, sy, sx + w, sy + h))
        if n in SMALLER: w, h = int(w * SMALLER[n]), int(h * SMALLER[n]); piece = piece.resize((w, h), Image.LANCZOS)
        assert w <= 2048
        if n == LENS_IMAGE: page.paste(piece, (0, 0)); rows.append((n, 0, 0, w, h)); x, beside = w + 4 + -w % 4, (w + 4 + -w % 4, h + 4 + -h % 4); continue
        if x + w > WIDE: x, y, line = beside[0] if y + line < beside[1] else 0, y + line, 0
        if x and x == beside[0] and y < beside[1] < y + h: x, y, line = 0, beside[1], 0
        page.paste(piece, (x, y)); rows.append((n, x, y, w, h)); x += w + 4 + -w % 4; line = max(line, h + 4 + -h % 4)
    used = max(y + line, beside[1]); assert used <= 2048
    return page.crop((0, 0, WIDE, 512 * -(-used // 512))), rows

def main():
    er, root = Path(sys.argv[1]), Path(sys.argv[2]); mod, undo, dcx = root / "mod", a.oodle(er), compressor(er); work = root / "_work"
    where, pages = atlas(work / "nr", undo); nr = (work / "nr" / GFX).read_bytes()
    out, names = screen((work / "er" / GFX).read_bytes(), nr, {k: v[3:] for k, v in where.items()})
    wide = [n for n in names if where[n][3] > 2044 and n != LENS_IMAGE]                  # stretched bars of 2890 pixels: cut in the middle, they are plain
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
    page.save(work / "display.png")
    print(f"display: {len(names)} images, {len(out)} bytes")

if __name__ == "__main__": main()
