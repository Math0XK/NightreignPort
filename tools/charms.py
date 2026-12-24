"""Ajoute a l'ecran d'equipement d'Elden Ring une rangee de trois talismans : ceux que garde le reliquaire.

  python tools/charms.py "<Game d'Elden Ring>" <racine du projet>

Rien ne se voit tant que la DLL (native/src/hud.rs) ne le demande pas : sans reliquaire, l'ecran reste celui du jeu. Quand il est possede,
elle resserre la grille, descend les deux rangees d'objets et montre celle-ci a leur place.
"""
import struct, sys
from pathlib import Path
import regulation as reg
from hud import FIRST, SPRITE, frames, matrix, place, read_place, rect, show, tags, tag
from relics import ICONS, VESSEL_ICON

GFX = "menu/02_010_equiptop.gfx"
FRONT, BACK, CELL = 60, 46, 45                    # ItemList (contenu des cases), BackItemList (cases), case d'un talisman
ROW, COLUMNS = 212.4, (-204.35, -84.7, 34.95, 154.6)              # hauteur de la premiere rangee d'objets, milieu des colonnes
LOW = (*range(47, 66, 2), *range(81, 91))         # cases et dessins des deux rangees d'objets
SIZE = 0.62                                       # taille des images d'objets dans une case

def icons(er):
    """Images de tous les talismans, dans l'ordre des numeros : la DLL retrouve ainsi chacune par son rang."""
    files = reg.read(er / "regulation.bin", "er")[2]; t = reg.table(next(f[2] for f in files if f[1].endswith("EquipParamAccessory.param")))
    return sorted(({struct.unpack_from("<H", r, 38)[0] for r in t.values()} | set(ICONS)) - {0})

def screen(d, names):
    start = rect(d, 8) + 4; out, extra, new = bytearray(d[:start]), bytearray(), [FIRST]
    def add(code, body): new[0] += 1; extra.extend(tag(code, struct.pack("<H", new[0] - 1) + body)); return new[0] - 1
    def image(icon):
        name = f"MENU_ItemIcon_{icon:05}".encode(); i = new[0]; new[0] += 1
        extra.extend(tag(1009, struct.pack("<IHHH", i, 13, 160, 160) + bytes([len(name)]) + name + bytes([len(name) + 4]) + name + b".tga")); return i
    sprite = lambda states: add(SPRITE, show(states)[2:])
    def content(states):
        """Contenu des cases : le reliquaire lui-meme, puis trois talismans dont l'image 2 + rang est celle a montrer."""
        at = lambda x: matrix(SIZE, SIZE, x - 82 * SIZE, ROW + 3.5 - 80 * SIZE); draw = lambda i: {1: place(1, i, matrix(1, 1, 0, 0), image=True)}
        slot = sprite([{}, *(draw(image(n)) for n in names)]); vessel = sprite([draw(image(VESSEL_ICON))])
        row = {1: place(1, vessel, at(COLUMNS[0])), **{k + 2: place(k + 2, slot, at(COLUMNS[k + 1]), f"Slot_{k}") for k in range(3)}}
        return [{**states[0], 1000: place(1000, sprite([{}, {}, row]), matrix(1, 1, 0, 0), "NF")}]
    def cells(states):
        now = states[0]; low = {k: now[k] for k in LOW}; assert all("name" not in p for p in low.values())
        kept = {k: p for k, p in now.items() if k not in LOW}
        box = [place(k + 1, CELL, matrix(1, 1, COLUMNS[k + 1] - 78.5, ROW - 74.95)) for k in range(3)]
        kept[47] = place(47, sprite([low]), matrix(1, 1, 0, 0), "NF_Low")
        kept[100] = place(100, sprite([{}, {}, *({k + 1: box[k] for k in range(n)} for n in (1, 2, 3))]), matrix(1, 1, 0, 0), "NF"); return [kept]
    done = 0
    for s, code, body, end in tags(d, start):
        i = struct.unpack_from("<H", body)[0] if len(body) > 1 else -1
        assert code not in (SPRITE, 1009) or i < FIRST
        if code == SPRITE and i in (FRONT, BACK):
            states, labels = frames(body); assert len(states) == 1 and not labels
            states = (content if i == FRONT else cells)(states); out += extra + tag(SPRITE, struct.pack("<H", i) + show(states)[2:]); extra.clear(); done += 1
        else: out += d[s:end]
    assert done == 2; struct.pack_into("<I", out, 4, len(out)); return bytes(out)

def main():
    er, root = Path(sys.argv[1]), Path(sys.argv[2]); names = icons(er)
    out = screen((root / "_work/er" / GFX).read_bytes(), names); (root / "mod" / GFX).write_bytes(out)
    print(f"equipement : {len(names)} images, {len(out)} octets")

if __name__ == "__main__": main()
