"""Title screen: Nightreign's lettering under Elden Ring's logo, to tell at a glance that the mod is loaded, and the mod's
name, version and author above Seamless Co-op's line. A second version, with Nightreign's blue smoke around the logo, goes with its title
music (nightreign_title_music in nightfarer.ini).

  python tools/title.py "<Elden Ring's Game folder>" "<Nightreign's Game folder>" <project root>

Nightreign does not have its lettering as an image (its title is a movie): it is taken from this computer's Steam library, which keeps it
as soon as the game is shown there. If it is not there, the logo stays Elden Ring's: nothing else depends on it.
Reads _work/er/menu; writes mod/menu/05_00{0_title,1_title_logo}.gfx, mod/menu/{hi,low}/02_title.tpf.dcx, and the last three in
mod/title_music/menu too.
"""
import io, re, struct, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import analyze as a
import smoke
from convert import compressor, tpf_read, tpf_write
from hud import PLACES, SPRITE, TEXT, frames, matrix, place, read_place, rect, show, write_place
from portraits import tag, tags

GFX, NAME, APP = "menu/05_001_title_logo.gfx", "MENU_NF_Title", "2622380"
LOGO, FIRST = 7, 2000                     # logo sprite, animated by the game (appearing, disappearing); first free identifier
SIZE, LEFT, TOP = (1280, 256), 625, 520    # image, and position on screen (1920 x 1080)

FILM, FRONT, HEAD, ADD = FIRST + 1, 4, 3, 8      # smoke sprite; its rank, free, just over the logo's; blend mode: added light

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

def veil(alpha):
    """Transparency of an element: 0 to 256."""
    b = f"01{10:04b}" + "".join(f"{v:010b}" for v in (256, 256, 256, alpha)); return int(b.ljust(48, "0"), 2).to_bytes(6, "big")

def background(gfx, size):
    """Adds the smoke: each image fades into the next, and the whole follows the logo's appearing and disappearing. It goes over the
    logo, as added light, since the logo's own picture has a black background that would hide it."""
    start = rect(gfx, 8) + 4; out = bytearray(gfx[:start]); step = 360 // smoke.KEYS; first = FILM + 1; fit = matrix(1920 / size[0], 1080 / size[1], 0, 0)
    film, now, lit = struct.pack("<H", 360), {}, {"g": 16 | 2, "tail": bytes([ADD])}
    for t in range(360):
        k, part = divmod(t, step); fade = 256 * part // step; state = dict.fromkeys(range(smoke.KEYS), 0) | {k: 256 - fade}
        if fade: state[(k + 1) % smoke.KEYS] = fade
        for n, alpha in state.items():
            if n not in now: film += write_place(place(n + 1, first + n, fit, image=True) | lit | {"c": veil(alpha)})
            elif now[n] != alpha: film += write_place({"depth": struct.pack("<H", n + 1), "c": veil(alpha)}, {"c": b""})
        film += tag(1, b""); now = state
    film += b"\0\0"
    done = False
    for s, code, d, end in tags(gfx, start):
        here = read_place(code, d) if code in PLACES else None
        if here and here["depth"][0] == HEAD:
            if not done:
                for k in range(smoke.KEYS):
                    name = f"{NAME}_{k:03}".encode(); out += tag(1009, struct.pack("<IHHH", first + k, 13, *size) + bytes([len(name)]) + name + bytes([len(name) + 4]) + name + b".tga")
                out += tag(SPRITE, struct.pack("<H", FILM) + film) + write_place(place(FRONT, FILM, b"\0")); done = True
            else: out += write_place({"depth": struct.pack("<H", FRONT), "c": here["c"]}, {"c": here["c"]})
        out += gfx[s:end]
    assert done; struct.pack_into("<I", out, 4, len(out)); return bytes(out)

def main():
    from install import steam
    er, nr, root = map(Path, sys.argv[1:4]); work, mod = root / "_work/er", root / "mod"
    version = re.search(r'^version = "(.+?)"', (Path(__file__).resolve().parent.parent / "native/Cargo.toml").read_text(encoding="utf-8"), re.M)[1]
    (mod / TITLE).write_bytes(credit((work / TITLE).read_bytes(), f"Elden Ring Nightreign Port v{version} by Math0XK"))
    letters = next((x for x in map(lettering, steam()) if x), None)
    undo, dcx = a.oodle(er), compressor(er); gfx = (work / GFX).read_bytes(); added = []
    def dds(im, **how): f = io.BytesIO(); im.save(f, "DDS", **how); return f.getvalue()
    def write(where):
        done = {}      # the two folders often hold the same file
        (where / GFX).parent.mkdir(parents=True, exist_ok=True); (where / GFX).write_bytes(gfx)
        for folder in ("hi", "low"):
            raw = (work / f"menu/{folder}/02_title.tpf.dcx").read_bytes(); head, textures = tpf_read(a.undcx(undo, raw))
            if raw not in done: x = tpf_write(head, [*textures, *added]); done[raw] = dcx(raw, x, 6 if len(x) < 1 << 24 else 4); assert a.undcx(undo, done[raw]) == x
            (where / f"menu/{folder}").mkdir(exist_ok=True); (where / f"menu/{folder}/02_title.tpf.dcx").write_bytes(done[raw])
    if letters:
        im = picture(letters); im.save(root / "_work/title.png"); gfx = screen(gfx); added.append([NAME, (5, 0, 1, 0), dds(im, pixel_format="DXT5")])
        write(mod); print("title screen: Nightreign's lettering added")
    else: print("Nightreign's lettering is not in the Steam library: logo unchanged")
    try: film = [Image.fromarray(x).convert("RGBA") for x in smoke.keys(nr)]
    except (OSError, AttributeError) as e: print("Nightreign's smoke left out:", e); return      # the title music works without it
    gfx = background(gfx, film[0].size); added += [[f"{NAME}_{k:03}", (9, 0, 1, 0), dds(x)] for k, x in enumerate(film)]
    write(mod / "title_music"); print(f"title screen: Nightreign's smoke, {len(film)} images")

if __name__ == "__main__": main()
