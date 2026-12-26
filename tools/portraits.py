"""Adds Nightreign's portraits and weapon icons to Elden Ring's menus, after the original images.

  python tools/portraits.py "<Elden Ring's Game folder>" <project root>

Reads _work/{er,nr}/menu; writes mod/menu. The image of hero n has number 17 + n (imageId). Icons keep their
Nightreign number, free in Elden Ring. 00_solo (large item images) is copied entirely, 1.8 GB.
"""
import io, re, shutil, struct, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
import analyze as a
from convert import read_bnd, write_bnd, tpf_read, tpf_write, compressor
import outfits, relics
from skilldata import SKILL_ICON, WAIT_ICON, ULT_ICON, ELEMENT_ICONS

GFX = "menu/04_200_chrmake_basechrselect.gfx"
SHEET, COUNT, FIRST = "SB_Preset_NR", 10, 200     # sheet, number of heroes, first free GFX identifier
SIZE = 1016, 1304                                 # same proportions as the original illustrations (1066 x 1368)
CELL = 1024, 1312

ICONS = "SB_Icon_NR"
STATUS = "SB_Status_NR"
# icons that the effects brought from Nightreign show under the gauges: without them, the game draws a green square
STATES = (20013, 20497, *range(20504, 20513), *range(20980, 20986))
WEAPON_ICONS = (10102, 12021, 10697, 12109, 11048, 10017, 10896, 10813, 11220, 10329, 10167, 10415)
ITEM_ICONS = (*WEAPON_ICONS, *relics.ICONS, relics.VESSEL_ICON)
LOOKS = [(n, kind) for n in range(1, COUNT + 1) for kind in (0, *outfits.KINDS)]         # the heroes' outfits: portrait and full-length image

def icons(nr, undo, kind="ItemIcon", wanted=None):
    """Icons of the base weapons and relics (or others), cut out of Nightreign's sheets."""
    out, wanted = {}, wanted or ITEM_ICONS
    for name in ("01_common_h", "21_common_dlc01_h"):
        sheets = {t[0]: t[-1] for t in tpf_read(a.undcx(undo, (nr / f"menu/{name}.tpf.dcx").read_bytes()))[1]}
        for _, path, d in read_bnd(a.undcx(undo, (nr / f"menu/{name}.sblytbnd.dcx").read_bytes()))[1]:
            found = {}
            for m in re.finditer(r'<SubTexture name="MENU_' + kind + r'_(\d+)\.[^>]*>', d.decode("utf-8-sig")):
                if int(m[1]) in wanted: found[int(m[1])] = [int(re.search(rf' {k}="(\d+)"', m[0])[1]) for k in ("x", "y", "width", "height")]
            if not found: continue
            page = Image.open(io.BytesIO(sheets[path.rsplit("\\", 1)[-1].rsplit(".", 1)[0]])).convert("RGBA")
            for i, (x, y, w, h) in found.items(): out[i] = page.crop((x, y, x + w, y + h))
    assert set(out) == set(wanted), "icons missing"
    assert kind != "ItemIcon" or {v.size for v in out.values()} == {(160, 160)}, "icons of another size"
    return out

def status_icons(nr, undo):
    """Skills (bright and greyed), ultimate arts, absorbed elements and states of the heroes, at the size of Elden Ring's status icons."""
    skill, ult, element = 41150, 41200, 41221
    src = icons(nr, undo, "MenuIcon", [*range(skill, skill + 10), *range(ult, ult + 10), *range(element, element + 4)]) | icons(nr, undo, "StatusIcon", STATES)
    src = {k: v.resize((40, 40), Image.LANCZOS) for k, v in src.items()}
    def grey(v):
        r, g, b, alpha = v.split(); l = Image.merge("RGB", (r, g, b)).convert("L").point(lambda x: x * 45 // 100)
        return Image.merge("RGBA", (l, l, l, alpha))
    out = {SKILL_ICON + 1 + k: src[skill + k] for k in range(10)} | {WAIT_ICON + 1 + k: grey(src[skill + k]) for k in range(10)}
    return out | {ULT_ICON + 1 + k: src[ult + k] for k in range(10)} | {n: src[element + k] for k, n in enumerate(ELEMENT_ICONS)} | {n: src[n] for n in STATES}

def archive(path):
    """Index of a tpfbhd archive: (header, [[name, size, position], ...])."""
    b, out = path.read_bytes(), []
    assert b[:4] == b"BHF4" and struct.unpack_from("<q", b, 0x20)[0] == 0x24
    for i in range(struct.unpack_from("<i", b, 12)[0]):
        flags, minus, size, raw, off, fid, name = struct.unpack_from("<IiqqIiI", b, 0x40 + i * 0x24)
        assert (flags, minus, raw, fid) == (0x40, -1, size, i)
        out.append([a.wstr(b, name), size, off])
    return b, out

def index(head, files):
    """tpfbhd index: same layout as write_bnd, without the data, which is in the tpfbdt."""
    out = bytearray(write_bnd(head, [[i, name, b""] for i, (name, *_) in enumerate(files)]))
    for i, (_, size, off) in enumerate(files): struct.pack_into("<qqI", out, 0x40 + i * 0x24 + 8, size, size, off)
    struct.pack_into("<q", out, 0x28, 0)
    return bytes(out)

def pictures(src, nr, mod, undo, dcx, folder, letter):
    """Large images of the weapons and relics, added at the end of Elden Ring's 00_solo archive."""
    head, files = archive(src / f"menu/{folder}/00_solo.tpfbhd")
    rebuilt = index(head[:0x40], files)
    assert rebuilt.rstrip(b"\0") == head.rstrip(b"\0"), "00_solo index not reproduced identically"
    new = {}
    for name in (f"00_solo_{letter}", f"20_solo_dlc01_{letter}"):
        _, entries = archive(nr / f"menu/{name}.tpfbhd")
        with open(nr / f"menu/{name}.tpfbdt", "rb") as data:
            for path, size, off in entries:
                m = re.fullmatch(r"MENU_Knowledge_(\d+)\.tpf\.dcx", path)
                if m and int(m[1]) in ITEM_ICONS: data.seek(off); new["00_Solo\\" + path] = data.read(size)
    # outfits: Nightreign shows them on its character screen, Elden Ring as large item images
    ours, size = {f"MENU_Character_{outfits.FACE(*k)}.tpf.dcx": outfits.ICON(*k) for k in LOOKS}, 1024 if letter == "h" else 512
    def look(job):
        name, raw = job; k = f"MENU_Knowledge_{ours[name]:05}"; head, (texture,) = tpf_read(a.undcx(undo, raw))
        dds = io.BytesIO(); Image.open(io.BytesIO(texture[-1])).convert("RGBA").resize((size, size), Image.LANCZOS).save(dds, "DDS", pixel_format="DXT5")
        return f"00_Solo\\{k}.tpf.dcx", dcx(raw, tpf_write(head, [[k, (5, 0, 1, 0), dds.getvalue()]]))
    found = {}
    for name in (f"00_solo_{letter}", f"20_solo_dlc01_{letter}"):
        with open(nr / f"menu/{name}.tpfbdt", "rb") as data:
            for path, length, off in archive(nr / f"menu/{name}.tpfbhd")[1]:
                if path in ours: data.seek(off); found[path] = data.read(length)
    assert len(found) == len(LOOKS)
    with ThreadPoolExecutor(4) as pool: new |= dict(pool.map(look, sorted(found.items())))
    assert len(new) == len(ITEM_ICONS) + len(LOOKS) and not set(new) & {f[0] for f in files}
    dest = mod / f"menu/{folder}/00_solo.tpfbdt"
    shutil.copyfile(src / f"menu/{folder}/00_solo.tpfbdt", dest)
    with open(dest, "r+b") as out:
        out.seek(0, 2)
        for path, raw in new.items():
            plain = a.undcx(undo, raw); packed = dcx(raw, plain)
            assert a.undcx(undo, packed) == plain
            out.write(b"\0" * (-out.tell() % 16)); files.append([path, len(packed), out.tell()]); out.write(packed)
        assert out.tell() < 1 << 32, "archive too large for its index"
    dest.with_suffix(".tpfbhd").write_bytes(index(head[:0x40], sorted(files, key=lambda f: f[0].lower())))

def portraits(nr, undo):
    out = {}
    for name in ("00_solo_h", "20_solo_dlc01_h"):
        head = (nr / f"menu/{name}.tpfbhd").read_bytes()
        with open(nr / f"menu/{name}.tpfbdt", "rb") as data:
            for i in range(struct.unpack_from("<i", head, 12)[0]):
                _, _, size, _, off, _, path = struct.unpack_from("<IiqqIiI", head, 0x40 + i * 0x24)
                m = re.search(r"MENU_Character_49(\d)00\.", a.wstr(head, path))
                if not m: continue
                data.seek(off)
                out[int(m[1]) + 1] = Image.open(io.BytesIO(tpf_read(a.undcx(undo, data.read(size)))[1][0][-1])).convert("RGBA")
    assert sorted(out) == list(range(1, COUNT + 1)), "portraits missing"
    return out

def frame(image):
    """Reframes the character: as large as possible, centered, standing at the bottom."""
    image = image.crop(image.getchannel("A").point(lambda v: 255 * (v > 8)).getbbox())
    scale = min(1240 / image.height, 1.12 * SIZE[0] / image.width)
    image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    out = Image.new("RGBA", SIZE)
    out.paste(image, ((SIZE[0] - image.width) // 2, SIZE[1] - image.height))
    return out

def tag(code, body):
    return struct.pack("<H", code << 6 | min(len(body), 63)) + (struct.pack("<I", len(body)) if len(body) > 62 else b"") + body

def tags(d, o):
    while o < len(d):
        start, h = o, struct.unpack_from("<H", d, o)[0]; o += 2
        size = h & 63
        if size == 63: size, = struct.unpack_from("<I", d, o); o += 4
        yield start, h >> 6, d[o:o + size], o + size
        o += size

def matrix(scale, dx, dy):
    """SWF matrix: uniform scale (16.16 fixed point) and translation (twentieths of a pixel)."""
    s, n = round(scale * 65536), max(dx, dy, -dx, -dy).bit_length() + 1
    bits = "1" + f"{18:05b}" + f"{s:018b}" * 2 + "0" + f"{n:05b}" + "".join(f"{v & (1 << n) - 1:0{n}b}" for v in (dx, dy))
    bits += "0" * (-len(bits) % 8)
    return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8))

def matrix_read(b):
    bits, p = "".join(f"{x:08b}" for x in b), 0
    def take(n):
        nonlocal p; p += n; return int(bits[p - n:p] or "0", 2)
    assert take(1); n = take(5); sx, sy = take(n), take(n)
    if take(1): n = take(5); take(n); take(n)
    n = take(5); t = [take(n) for _ in "xy"]
    return sx / 65536, sy / 65536, *(v - (1 << n) if v >> n - 1 else v for v in t)

def screen(d):
    start = 8 + (5 + 4 * (d[8] >> 3) + 7) // 8 + 4
    out, done, image = bytearray(d[:start]), False, None
    for s, code, body, end in tags(d, start):
        if code == 1009 and b"MENU_Ch_12" in body: image = body
        if code == 39 and struct.unpack_from("<HH", body) == (93, 17):
            places = [b for _, c, b, _ in tags(body, 4) if c == 70]
            assert len(places) == 17 and image and places[-1][:5] == bytes.fromhex("0610010000")[:4] + image[:1]
            sx, sy, dx, dy = matrix_read(places[-1][6:])
            assert sx == sy == 0.5
            assert matrix_read(matrix(sx, dx, dy)) == (sx, sy, dx, dy)
            m = matrix(sx * 1066 / SIZE[0], dx, dy)
            frames = b""
            for i in range(COUNT):
                name = f"MENU_Ch_{13 + i}".encode()
                out += tag(1009, struct.pack("<IHHH", FIRST + i, 13, *SIZE) + bytes([len(name)]) + name
                           + bytes([len(name) + 4]) + name + b".tga")
                frames += tag(28, b"\1\0") + tag(70, bytes.fromhex("06100100") + struct.pack("<H", FIRST + i) + m) + tag(1, b"")
            assert body[-2:] == b"\0\0"
            out += tag(39, struct.pack("<HH", 93, 17 + COUNT) + body[4:-2] + frames + b"\0\0"); done = True
        else: out += d[s:end]
    assert done, "image selector not found"
    struct.pack_into("<I", out, 4, len(out))
    return bytes(out)

def main():
    er, root = Path(sys.argv[1]), Path(sys.argv[2])
    src, mod, undo, dcx = root / "_work/er", root / "mod", a.oodle(er), compressor(er)
    images = {n: frame(i) for n, i in portraits(root / "_work/nr", undo).items()}
    small = icons(root / "_work/nr", undo) | (lambda v: {outfits.ICON(*k): v[outfits.SMALL(*k)] for k in LOOKS})(icons(root / "_work/nr", undo, wanted=[outfits.SMALL(*k) for k in LOOKS])); status = status_icons(root / "_work/nr", undo)
    gfx = (src / GFX).read_bytes()
    (mod / "menu").mkdir(exist_ok=True)
    (mod / GFX).write_bytes(screen(gfx))

    def sheet(job):
        folder, half = job
        w, h = (v // (1 + half) for v in SIZE); cw, ch = (v // (1 + half) for v in CELL)
        page, lines = Image.new("RGBA", (4096 // (1 + half),) * 2), []
        for n, image in images.items():
            x, y = (n - 1) % 4 * cw, (n - 1) // 4 * ch
            page.paste(image.resize((w, h), Image.LANCZOS) if half else image, (x, y))
            lines.append(f'\t<SubTexture name="MENU_Ch_{12 + n}.png" x="{x}" y="{y}" width="{w}" height="{h}" half="{half}"/>\r\n')
        dds = io.BytesIO(); page.save(dds, "DDS", pixel_format="DXT5")
        # sheet
        path = src / f"menu/{folder}/01_common.tpf.dcx"; raw = path.read_bytes(); plain = a.undcx(undo, raw)
        head, textures = tpf_read(plain)
        assert tpf_write(head, textures) == plain, "TPF not reproduced identically"
        at = 1 + next(i for i, t in enumerate(textures) if t[0] == "SB_Preset_2")
        textures.insert(at, [SHEET, (5, 0, 1, 0), dds.getvalue()])
        # cutting
        lay = src / f"menu/{folder}/01_common.sblytbnd.dcx"; lraw = lay.read_bytes()
        lhead, files = read_bnd(a.undcx(undo, lraw))
        model = next(f for f in files if f[1].endswith("SB_Preset_2.layout"))
        text = model[2].decode("utf-8")
        first, last = text.index("\t<SubTexture"), text.index("</TextureAtlas>")
        eol = "\r\n" if "\r\n" in text else "\n"
        new = text[:first].replace("SB_Preset_2", SHEET) + "".join(lines).replace("\r\n", eol) + text[last:]
        files.append([max(f[0] for f in files) + 1, model[1].replace("SB_Preset_2", SHEET), new.encode("utf-8")])
        # icons of weapons, relics and outfits: rows of twelve, same size in hi and low like the original ones
        page2, rows = Image.new("RGBA", (2048, 2048)), []
        for k, (n, image) in enumerate(sorted(small.items())):
            x, y = k % 12 * 164, k // 12 * 164
            page2.paste(image, (x, y))
            rows.append(f'\t<SubTexture name="MENU_ItemIcon_{n:05}.png" x="{x}" y="{y}" width="160" height="160" half="0"/>{eol}')
        dds = io.BytesIO(); page2.save(dds, "DDS", pixel_format="DXT5")
        at = 1 + next(i for i, t in enumerate(textures) if t[0] == "SB_Icon_07_dlc_A")
        textures.insert(at, [ICONS, (5, 0, 1, 0), dds.getvalue()])
        new = text[:first].replace("SB_Preset_2", ICONS) + "".join(rows) + text[last:]
        files.append([max(f[0] for f in files) + 1, model[1].replace("SB_Preset_2", ICONS), new.encode("utf-8")])
        # status icons: skills, ultimate arts, elements
        page3, rows = Image.new("RGBA", (512, 256)), []
        for k, (n, image) in enumerate(sorted(status.items())):
            x, y = k % 11 * 44 + 2, k // 11 * 44 + 2
            page3.paste(image, (x, y))
            rows.append(f'\t<SubTexture name="MENU_StatusIcon_{n}.png" x="{x}" y="{y}" width="40" height="40" half="0"/>{eol}')
        dds = io.BytesIO(); page3.save(dds, "DDS", pixel_format="DXT5")
        at = 1 + next(i for i, t in enumerate(textures) if t[0] == "SB_Status_01_dlc")
        textures.insert(at, [STATUS, (5, 0, 1, 0), dds.getvalue()])
        new = text[:first].replace("SB_Preset_2", STATUS) + "".join(rows) + text[last:]
        files.append([max(f[0] for f in files) + 1, model[1].replace("SB_Preset_2", STATUS), new.encode("utf-8")])
        (mod / f"menu/{folder}").mkdir(exist_ok=True)
        for p, r, x in ((path, raw, tpf_write(head, textures)), (lay, lraw, write_bnd(lhead, files))):
            packed = dcx(r, x); assert a.undcx(undo, packed) == x
            (mod / f"menu/{folder}/{p.name}").write_bytes(packed)
        return page
    with ThreadPoolExecutor(2) as pool: page = list(pool.map(sheet, (("hi", 0), ("low", 1))))[1]
    page.save(root / "_work/portraits.png")
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda j: pictures(src, root / "_work/nr", mod, undo, dcx, *j), (("hi", "h"), ("low", "l"))))
    print(f"{COUNT} portraits added, images {18} to {17 + COUNT}; {len(small)} icons and large item images")

if __name__ == "__main__":
    main()
