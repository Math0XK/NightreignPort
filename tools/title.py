"""Title screen: Nightreign's lettering under Elden Ring's logo, to tell at a glance that the mod is loaded, and the mod's
name, version and author above Seamless Co-op's line.

  python tools/title.py "<Elden Ring's Game folder>" <project root>

Nightreign does not have its lettering as an image (its title is a movie): it is taken from this computer's Steam library, which keeps it
as soon as the game is shown there. If it is not there, the logo stays Elden Ring's: nothing else depends on it.
Reads _work/er/menu; writes mod/menu/05_00{0_title,1_title_logo}.gfx and mod/menu/{hi,low}/02_title.tpf.dcx.
"""
import io, re, struct, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import analyze as a
from convert import compressor, tpf_read, tpf_write
from hud import SPRITE, TEXT, frames, matrix, place, rect, show
from portraits import tag, tags

GFX, NAME, APP = "menu/05_001_title_logo.gfx", "MENU_NF_Title", "2622380"
LOGO, FIRST = 7, 2000                     # logo sprite, animated by the game (appearing, disappearing); first free identifier
SIZE, LEFT, TOP = (1280, 256), 625, 520    # image, and position on screen (1920 x 1080)

TITLE, INFO, MODEL, HEIGHT = "menu/05_000_title.gfx", 32, 31, -10.05      # sprite of the version lines, text field copied (DLC), free rank between the DLC and Seamless

def credit(er, line):
    """One more line among the versions, at the bottom right: same font, same size, same color, and it follows their appearances."""
    start = rect(er, 8) + 4; out = bytearray(er[:start]); done = False
    for s, code, d, end in tags(er, start):
        i = struct.unpack_from("<H", d)[0] if len(d) > 1 else -1
        if code == TEXT and i == MODEL: field = d[2:].removesuffix(b"ONLINEEE\0"); assert len(field) < len(d) - 2
        if code == SPRITE and i == INFO:
            out += tag(TEXT, struct.pack("<H", FIRST) + field + line.encode() + b"\0"); states, _ = frames(d)
            for f in states: f[50] = place(50, FIRST, matrix(1, 1, -232, HEIGHT), "NF_Credit")
            out += tag(SPRITE, struct.pack("<H", INFO) + show(states)[2:]); done = True
        else: out += er[s:end]
    assert done; struct.pack_into("<I", out, 4, len(out)); return bytes(out)

def lettering(steam):
    """"NIGHTREIGN", without the "ELDEN RING" above it."""
    for p in sorted((steam / "appcache/librarycache" / APP).rglob("logo.png")) if steam else ():
        im = Image.open(p).convert("RGBA")
        if im.size == (640, 124): return im.crop((0, 49, 640, 124))

def picture(letters):
    """The lettering, and "MOD" between two lines."""
    im = Image.new("RGBA", SIZE); w = SIZE[0]; mid = 670      # middle of the letters: a streak comes before them
    im.alpha_composite(letters.resize((w, letters.height * w // letters.width), Image.LANCZOS), (0, 0))
    draw = ImageDraw.Draw(im); font = ImageFont.truetype("pala.ttf", 44); y, tone = 206, (176, 196, 224)
    for x, c in zip((-58, 0, 58), "MOD"): draw.text((mid + x, y), c, font=font, fill=(*tone, 255), anchor="mm")
    for k in range(300):                  # lines fading outwards
        for x in (mid - 110 - k, mid + 110 + k): draw.line((x, y - 1, x, y), fill=(*tone, 210 * (300 - k) // 300))
    return im

def screen(er):
    """Adds the image to the logo's sprite: it appears and disappears with it."""
    start = rect(er, 8) + 4; out = bytearray(er[:start]); done = False
    for s, code, d, end in tags(er, start):
        if code == SPRITE and struct.unpack_from("<H", d)[0] == LOGO:
            name = NAME.encode(); out += tag(1009, struct.pack("<IHHH", FIRST, 13, *SIZE) + bytes([len(name)]) + name + bytes([len(name) + 4]) + name + b".tga")
            states, _ = frames(d)
            for f in states: f[50] = place(50, FIRST, matrix(0.5, 0.5, LEFT, TOP), image=True)
            out += tag(SPRITE, struct.pack("<H", LOGO) + show(states)[2:]); done = True
        else: out += er[s:end]
    assert done; struct.pack_into("<I", out, 4, len(out)); return bytes(out)

def main():
    from install import steam
    er, root = Path(sys.argv[1]), Path(sys.argv[2]); work, mod = root / "_work/er", root / "mod"
    version = re.search(r'^version = "(.+?)"', (Path(__file__).resolve().parent.parent / "native/Cargo.toml").read_text(encoding="utf-8"), re.M)[1]
    (mod / TITLE).write_bytes(credit((work / TITLE).read_bytes(), f"Elden Ring Nightreign Port v{version} by Math0XK"))
    letters = next((x for x in map(lettering, steam()) if x), None)
    if not letters: print("Nightreign's lettering is not in the Steam library: logo unchanged"); return
    undo, dcx = a.oodle(er), compressor(er); dds = io.BytesIO(); im = picture(letters); im.save(dds, "DDS", pixel_format="DXT5")
    (mod / GFX).write_bytes(screen((work / GFX).read_bytes()))
    for folder in ("hi", "low"):
        raw = (work / f"menu/{folder}/02_title.tpf.dcx").read_bytes(); head, textures = tpf_read(a.undcx(undo, raw))
        x = tpf_write(head, [*textures, [NAME, (5, 0, 1, 0), dds.getvalue()]]); packed = dcx(raw, x); assert a.undcx(undo, packed) == x
        (mod / f"menu/{folder}/02_title.tpf.dcx").write_bytes(packed)
    im.save(root / "_work/title.png"); print("title screen: Nightreign's lettering added")

if __name__ == "__main__": main()
