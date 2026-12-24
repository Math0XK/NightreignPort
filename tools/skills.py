"""Ajoute les competences et techniques ultimes de Nightreign : etats du personnage, animations et evenements.

  python tools/skills.py "<Game d'Elden Ring>" "<Game de Nightreign>" <racine du projet>

A lancer apres moveset.py et classes.py, dont il complete les fichiers. Ecrit aussi le script du joueur
(mod/action/script/c0000.hks, a partir de nightfarer.lua) et son corps (points d'attache des objets).
"""
import re, struct, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import analyze as a
import family
from family import quoted
import flver
import regulation as reg
import relics
import skilldata as sd
import skillgraph as sg
from convert import read_bnd, write_bnd, compressor
from beast import CARRY
from moveset import Tae, convert_tae, declare, leaf, selectors
from tagfile import Tagfile

CATS = dict(sg.SHIFT)          # 900-909 -> 290-299
CLAWS = 275                    # coups de la Revenante (voir moveset.py)
HALBERD = 271                  # coups du Gardien
COMMON = 289                   # animations communes propres a Nightreign

def move(n):
    """Numero complet d'une animation dans Elden Ring."""
    cat, anim = divmod(n, 1000000)
    if cat in CATS: return CATS[cat] * 1000000 + anim
    if cat in sg.CASTS and anim in (sg.CAST, *sg.STEPS): return sg.CASTS[cat] * 1000000 + anim
    return COMMON * 1000000 + anim if cat == 0 and anim in sg.COMMON else n

def main():
    game, night, root = map(Path, sys.argv[1:4])
    undo, dcx, src, mod = a.oodle(game), compressor(game), root / "_work", root / "mod/chr"
    load = lambda p: read_bnd(a.undcx(undo, p.read_bytes()))
    names = ("c0000.behbnd", "c0000.anibnd", "c0000_a9x.anibnd", "c0000_dlc01.anibnd")
    with ThreadPoolExecutor(4) as pool:
        ours = dict(zip(names, pool.map(lambda n: load(mod / f"{n}.dcx"), names)))
        paths = sorted((src / "nr/chr").glob("c0000*bnd.dcx"))
        theirs = {p.name[:-4]: b for p, b in zip(paths, pool.map(load, paths))}
        others = list(pool.map(load, sorted((src / "er/chr").glob("c0000_*bnd.dcx"))))
        sfx = {g: list(pool.map(load, sorted((src / g / "sfx").glob("sfxbnd_common*.dcx")))) for g in ("er", "nr")}
    head_dcx, head_bnd, params = reg.read(root / "mod/regulation.bin", "er")
    numbers = lambda g: {int(leaf(f[1])[1:-4]) for _, fs in sfx[g] for f in fs if f[1].endswith(".fxr")}
    night_params = reg.read(night / "regulation.bin", "nr")[2]
    port = sd.Port(params, night_params, numbers("er"), numbers("nr"))

    # evenements
    head, files = ours["c0000.anibnd"]
    known = {leaf(f[1]).lower(): f for f in files}; nr = {leaf(f[1]).lower(): f for f in theirs["c0000.anibnd"][1]}
    kinds = {k for n, f in known.items() if n.endswith(".tae") for t in [Tae(f[2])] for x in t.anims for _, k, _ in t.events(x)}
    version, folder = known["a00.tae"][2][0x30:0x38], known["a00.tae"][1].rsplit("\\", 1)[0]
    base = known["a00.tae"][0]; tables, dropped = {}, 0
    for cat, new in [*CATS.items(), (0, COMMON)]:
        fid, _, d = nr[f"a{cat:02}.tae" if cat == 0 else f"a{cat}.tae"]
        t = Tae(d); port.hero = cat - 899 if cat else 0
        if cat == 0: t.only(sg.COMMON)
        t.redirect(move); t, n = convert_tae(bytes(t.d), version, kinds, None, port); dropped += n; tables[new] = t
        if new == 290: port.hook(t)
        if new == 297:                             # la bete remplace le corps du joueur : ne pas le faire disparaitre
            for anim in sd.BEAST_ANIMS: t.remove(anim, {at for at, kind, _ in t.events(anim) if kind == 193})
        if new == 292:                             # l'elan du Marquage traverse les personnages : drapeaux « sans collision entre eux », le decor reste solide
            for anim in (520000, 520003, 520005, 525000, 525005):
                for flag in (39, 50): t.add(anim, 0.0, 0.67, 0, struct.pack("<iiiI", flag, 0, -1, 6))
        if new == 292:                             # l'onde du Tir unique suit la fleche de 0,45 s : la duree de son projectile parent (voir WAVES)
            waves = [at for anim in t.anims for at, kind, p in t.events(anim) if kind == 2 and struct.unpack_from("<i", t.d, p + 8)[0] in map(sd.judge, sd.WAVES)]
            assert len(waves) == 4; [t.delay(at, 0.45) for at in waves]
        assert f"a{new}.tae" not in known, "deja fait : relancer moveset.py d'abord"
        files.append([base + new, f"{folder}\\a{new}.tae", bytes(t.d)])
    natives = {}
    for cat in (0, 2, 3, 10, 12, 13, 14, 15, 16):  # sprint, saut mural, escalade, heros a terre : ajoutes aux tables d'Elden Ring
        name = f"a{cat:02}.tae"; t, own = Tae(nr[name][2]), Tae(known[name][2]); port.hero = 0; want = sg.NATIVE & set(t.anims) - set(own.anims)
        t.only(want); t.redirect(move); t, n = convert_tae(bytes(t.d), version, kinds, None, port); dropped += n
        if cat == 0:                               # saut mural : sans ce drapeau (pesanteur suspendue, comme au saut), l'elan de 3,6 m de l'animation est perdu
            for anim in (202410, 202411, 202420): t.add(anim, 0.0, 1.0, 0, struct.pack("<iiiI", 27, 0, -1, 6))
        family.merge(own, t, {a: a for a in sorted(want)}); known[name][2] = bytes(own.d); natives[cat] = t
    spells = reg.table(next(f[2] for f in night_params if leaf(f[1]) == "Magic.param"))
    port.hero = 7
    for k, (cat, new) in enumerate(sg.CASTS.items()):
        t = Tae(nr[f"a{cat}.tae"][2]); t.only({sg.CAST, *sg.STEPS}); parts = port.cocktail(k, spells[sd.COCKTAILS[k]]); shots, gone = [], set()
        for at, kind, p in t.events(sg.CAST):       # "lancer le sort choisi" devient "tirer tel projectile"
            if kind != 64: continue
            when = struct.unpack_from("<f", t.d, struct.unpack_from("<q", t.d, at)[0])[0]; poly, _, slot, _ = struct.unpack_from("<4i", t.d, p)
            shots.append((when, poly, slot & 0xFF)); gone.add(at)
        t.remove(sg.CAST, gone); t.redirect(move); t, n = convert_tae(bytes(t.d), version, kinds, None, port); dropped += n
        for when, poly, slot in shots or [(0.67, -1, s) for s, _, _ in parts]:
            for s, kind, what in parts:
                if s == slot: t.add(sg.CAST, when, when + 0.1, kind, what if kind == 67 else struct.pack("<8i", *((poly, 0, what, 0, 1 << 26) if kind == 2 else (0, 0, what, 1023, 0)), 0, 0, 0))
        tables[new] = t; assert f"a{new}.tae" not in known
        files.append([base + new, f"{folder}\\a{new}.tae", bytes(t.d)])
    dagger = sd.Dagger(port); t, n = convert_tae(nr["a856.tae"][2], version, kinds, None, dagger); dropped += n; dagger.infuse(t)
    tables[sg.DAGGER] = t; assert f"a{sg.DAGGER}.tae" not in known
    files.append([base + sg.DAGGER, f"{folder}\\a{sg.DAGGER}.tae", bytes(t.d)])
    beast = sd.Beast(port)                         # la bete de l'Executeur
    t = Tae(next(f[2] for f in load(src / "nr/chr/c0010.anibnd.dcx")[1] if leaf(f[1]).lower() == "c0010.tae")); t.only(set(sg.BEAST_MOVES))
    t, n = convert_tae(bytes(t.d), version, kinds, None, beast); dropped += n
    for anim in t.anims:
        assert t.source(anim) == (0, None); beast.dress(t, anim)
    tables[sg.BEAST] = t; assert f"a{sg.BEAST}.tae" not in known
    files.append([base + sg.BEAST, f"{folder}\\a{sg.BEAST}.tae", bytes(t.d)])
    port.hero = 6                                  # griffes de la Revenante : effets visuels de chaque main
    claws = known[f"a{CLAWS}.tae"]; t = Tae(claws[2])
    for anim in t.anims:
        for _, kind, p in t.events(anim):
            fxr, poly = struct.unpack_from("<2i", t.d, p)
            if kind == 96 and port.effect_file(fxr): struct.pack_into("<i", t.d, p + 4, port.point(poly))
    claws[2] = bytes(t.d)
    # Troisieme volume (relique du Gardien) : ses coups charges a la hallebarde levent une tornade, sous condition d'un etat
    port.hero = 2; hall = known[f"a{HALBERD}.tae"]; t, src_t, storms = Tae(hall[2]), Tae(nr[f"a{HALBERD}.tae"][2]), 0
    for anim in src_t.anims:
        for at, kind, p in src_t.events(anim):
            if kind != 2 or struct.unpack_from("<H", src_t.d, p + 14)[0] != 2036: continue
            w = list(struct.unpack_from("<8i", src_t.d, p)); w[2] = port.behaviour(w[2]); assert w[2]
            start, end = (struct.unpack_from("<f", src_t.d, q)[0] for q in struct.unpack_from("<2q", src_t.d, at))
            t.add(anim, start, end, 2, struct.pack("<8i", *w)); storms += 1
    hall[2] = bytes(t.d); assert storms == 8, storms
    files.sort(key=lambda f: f[0]); assert len({f[0] for f in files}) == len(files)

    # animations
    motions = {leaf(f[1])[:-4].lower() for b in [*others, *(ours[n] for n in names[2:])] for f in b[1] if f[1].lower().endswith(".hkx")}
    kit = lambda fs: next(f[2] for f in fs if f[1].endswith("compendium")); added = 0
    # un fichier d'animation ne se lit qu'avec le lexique de types de son archive : on choisit l'archive qui a le meme
    boxes = {kit(ours[n][1]): ours[n][1] for n in names[2:]}
    for n, (_, fs) in theirs.items():
        for f in fs:
            m = re.fullmatch(r"a(\d{3})_(\d{6})\.hkx", leaf(f[1]).lower())
            if not m: continue
            old = int(m[1]) * 1000000 + int(m[2]); new = move(old); name = f"a{new // 1000000:03}_{new % 1000000:06}"
            if new == old and int(m[2]) not in sg.NATIVE or name in motions: continue
            files = boxes[kit(fs)]; folder = files[-1][1].rsplit("\\", 1)[0]
            files.append([1000000000 + new, f"{folder}\\{name}.hkx", f[2]]); motions.add(name); added += 1
    files = ours["c0000_a9x.anibnd"][1]; folder = files[-1][1].rsplit("\\", 1)[0]        # faites par beast.py sur des modeles de cette archive
    for n in sg.BEAST_MOVES:
        name = f"a{sg.BEAST}_{n:06}"; files.append([1000000000 + sg.BEAST * 1000000 + n, f"{folder}\\{name}.hkx", (src / f"nr/beast/{name}.hkx").read_bytes()]); motions.add(name); added += 1
    for files in boxes.values():
        files.sort(key=lambda f: f[0]); assert len({f[0] for f in files}) == len(files)

    # animations jouables : fichier present, ou renvoi vers un fichier present
    playable, lost = set(motions), []
    for cat, t in [*tables.items(), *natives.items()]:
        for anim in t.anims:
            kind, other = t.source(anim); other = other or cat * 1000000 + anim
            if kind == 0 and f"a{other // 1000000:03}_{other % 1000000:06}" in motions: playable.add(f"a{cat:03}_{anim:06}")
            elif kind == 1: playable.add(f"a{cat:03}_{anim:06}")
            else: lost.append(f"a{cat:03}_{anim:06} -> {other}"); playable.discard(f"a{cat:03}_{anim:06}")

    # graphe
    graph = lambda b: next(f for f in b[1] if f[0] == 7000500)
    tag = Tagfile(graph(ours["c0000.behbnd"])[2])
    own = selectors(tag)                           # Dague magique : dans les memes selecteurs que la Lame sacree, dont elle reprend le geste
    declare(tag, own, {k: {f"a{sg.DAGGER}_{v[1]:06}": next(m for c, (_, m) in v[3].items() if c.startswith("a619"))} for k, v in own.items()
                       if v[1] in tables[sg.DAGGER].anims and any(c.startswith("a619") for c in v[3])})
    report, fix = sg.graft(tag, Tagfile(graph(theirs["c0000.behbnd"])[2]), playable)
    graph(ours["c0000.behbnd"])[2] = tag.pack(); Tagfile(graph(ours["c0000.behbnd"])[2])

    def save(n):
        raw = (mod / f"{n}.dcx").read_bytes(); plain = write_bnd(*ours[n]); packed = dcx(raw, plain)
        assert a.undcx(undo, packed) == plain
        (mod / f"{n}.dcx").write_bytes(packed); return f"{n:22} {len(packed) / 1e6:6.1f} Mo"
    with ThreadPoolExecutor(4) as pool: print(*pool.map(save, names), sep="\n")
    names_txt(root, fix); script(root)
    def store(dest, like, plain):
        packed = dcx(like.read_bytes(), plain); assert a.undcx(undo, packed) == plain; dest.write_bytes(packed)
    family.build(load, store, port, src, root / "mod")
    body(load, dcx, src, mod)
    port.markers(); port.relics(); port.arrows(); port.shots(); port.family(); port.voices(); port.bagcraft(); port.traces()          # tout ce qui demande un visuel passe avant l'archive
    effects = sd.effect_archive(port, [fs for _, fs in sfx["er"]], {leaf(f[1]).lower(): f for _, fs in sfx["nr"] for f in fs}, root / "_work/sfx")
    empty = src / "er/sfx/sfxbnd_commoneffects_dlc01.ffxbnd.dcx"          # vide dans Elden Ring : rien a y remplacer
    plain = write_bnd(load(empty)[0], effects); dest = root / "mod/sfx" / empty.name; dest.parent.mkdir(exist_ok=True)
    dest.write_bytes(dcx(empty.read_bytes(), plain)); assert a.undcx(undo, dest.read_bytes()) == plain
    port.pack(); relics.rows(params); relics.texts(root, undo, dcx); reg.write(root / "mod/regulation.bin", head_dcx, head_bnd, params)
    assert reg.read(root / "mod/regulation.bin", "er")[2] == params
    print(f"{len(effects)} fichiers d'effets visuels ({dest.stat().st_size / 1e6:.1f} Mo) ; lignes ajoutees : {port.added} ; absents de Nightreign : {sorted(port.lost)}")
    print("\n".join(report)); print(f"{added} animations ajoutees ; {dropped} evenements retires ; introuvables : {lost}")

def script(root):
    """Script du joueur : celui d'Elden Ring, inchange, puis nightfarer.lua, qui puise dans les fonctions de celui de Nightreign.
    Les deux scripts d'origine sont compiles : on les charge depuis des chaines."""
    read = lambda g, f: (root / f"_work/{g}/action/script/{f}").read_bytes()
    text = "local f = loadstring(" + quoted(read("er", "c0000.hks")) + ', "c0000"); f()\nNR_DEFINE=' + quoted(read("nr", "common_define.hks"))
    text += "\nNR_SCRIPT=" + quoted(read("nr", "c0000.hks")) + "\n_nf_ok, _nf_err = pcall(function()\n"
    text += Path(__file__).with_name("nightfarer.lua").read_text("utf-8") + "\nend)\n"
    dest = root / "mod/action/script/c0000.hks"; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(text.encode("latin1"))

CLAW_TIPS = {1: (335, 0.9), 2: (336, 0.9)}       # point de la main: (point ajoute, metres) ; voir classes.TIPS

def body(load, dcx, src, mod):
    """Corps du joueur : ajoute les points d'attache des objets de competence de Nightreign."""
    path = src / "er/chr/c0000.chrbnd.dcx"; head, files = load(path); model = files[0][2]
    files[0][2], _ = flver.add_points(model, load(src / "nr/chr/c0000.chrbnd.dcx")[1][0][2])
    beast = next(f[2] for f in load(src / "nr/chr/c0010.chrbnd.dcx")[1] if f[1].endswith(".flver"))
    files[0][2] = flver.add_points(files[0][2], beast, sd.BEAST_POINTS, CARRY)[0]          # points d'impact de la bete
    files[0][2] = flver.reach(files[0][2], CLAW_TIPS)               # bout des griffes de la Revenante, main droite et main gauche
    assert flver.bone_names(files[0][2]) == flver.bone_names(model)
    (mod / "c0000.chrbnd.dcx").write_bytes(dcx(path.read_bytes(), write_bnd(head, files)))

def names_txt(root, fix):
    """Listes de noms du dossier action : le jeu s'en sert pour numeroter etats, evenements et variables."""
    for kind in ("eventnameid", "statenameid", "variablenameid"):
        ours = (root / f"_work/er/action/{kind}.txt").read_bytes(); theirs = (root / f"_work/nr/action/{kind}.txt").read_bytes()
        row = re.compile(rb'^\s*(\d+)\s*=\s*"([^"]*)"', re.M)
        have = {m[2] for m in row.finditer(ours)}; last = max(int(m[1]) for m in row.finditer(ours))
        if kind == "statenameid": want = [m[2] for m in row.finditer(theirs)] + [n.encode() for n, _, _, _ in sg.ADDED]
        else: want = [n.encode() for n in (fix.new_events if kind == "eventnameid" else fix.new_vars)]
        new = [n for n in dict.fromkeys(want) if n not in have]
        eol = b"\r\n" if b"\r\n" in ours else b"\n"
        out = re.sub(rb"(Num\s*=\s*)\d+", lambda m: m[1] + str(last + len(new)).encode(), ours, count=1).rstrip(b"\r\n") + eol
        out += b"".join(b"%-4d = \"%s\"%s" % (last + 1 + k, n, eol) for k, n in enumerate(new))
        dest = root / f"mod/action/{kind}.txt"; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(out)

if __name__ == "__main__":
    main()
