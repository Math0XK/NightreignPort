"""Adds Nightreign's skills and ultimate arts: character states, animations and events.

  python tools/skills.py "<Elden Ring's Game folder>" "<Nightreign's Game folder>" <project root>

Run it after moveset.py and classes.py, whose files it completes. Also writes the player's script
(mod/action/script/c0000.hks, from nightfarer.lua) and body (attachment points of the objects).
"""
import re, struct, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import analyze as a
import family
from family import quoted
import flver, hkx
import regulation as reg
import relics
import skilldata as sd
import skillgraph as sg
from classes import TIPS
from convert import read_bnd, write_bnd, compressor
from beast import CARRY, decode
from moveset import Tae, convert_tae, declare, leaf, selectors
from tagfile import Tagfile

CATS = dict(sg.SHIFT)          # 900-909 -> 290-299
CLAWS = 275                    # the Revenant's hits (see moveset.py)
HALBERD = 271                  # the Guardian's hits
COMMON = 289                   # common animations specific to Nightreign

# Pulling oneself up onto a ledge: height the body climbs, from the hanging feet. As in native/src/lib.rs (CLIMBS, PULL)
PULLS = {"a000_202481": 1.16, "a000_202471": 1.44}

def pull(d, high):
    """Nightreign draws this move from the top of the ledge, starting `high` meters below: its body gets there in one frame. Here the body goes up
    along a curve, and the animation is drawn from the body: the hero is seen in the same place, but nothing jumps while two animations blend."""
    seconds, tracks, T, R, motion = decode(d); assert tracks[0] == 0 and motion
    ease = lambda t: max(0.0, min(1.0, t)) ** 2 * (3 - 2 * max(0.0, min(1.0, t)))
    for k in range(len(T)):
        t = k * seconds / (len(T) - 1); T[k, 0, 1] += high * (1 - ease(t / 0.23)); T[k, 0, 2] -= 0.5 * (1 - ease((t - 0.07) / 0.2))
    return hkx.bake(d, seconds, T, R, motion, tracks)

GRAVITY = 9.8 + 16.5                   # that of both games, and what Nightreign adds to it during a jump (FallControlParam, row 100)
def leap(d, on, up, steer=False):
    """Kick off a wall. Nightreign ignores the height drawn in the animation (3.6 m, nearly twice too fast): its event 530 throws the body at `on` m/s
    forward and `up` m/s upward (ChrPhysicsVelocityChangeParam, rows 500 to 510), which then falls back. Same curve here: at the top after 0.34 s.
    `steer`: the stick is held towards the wall. Nightreign lets it push the body in mid-air (row 100 again: 10 m/s2, up to 2 m/s), which brings the hero
    back against the wall they pushed away from, within reach of a ledge; Elden Ring's animation decides alone."""
    seconds, tracks, T, R, motion = decode(d); m = np.frombuffer(motion, "<f4").reshape(-1, 4).copy(); assert len(m) > 1
    t = np.maximum(0, np.arange(len(m)) * seconds / (len(m) - 1) - 0.067); m[:, 1] = up * t - GRAVITY / 2 * t * t; m[:, 2] = -on * t
    if steer: full = (2.0 - on) / 10; m[:, 2] = -np.where(t < full, on * t + 5 * t * t, on * full + 5 * full ** 2 + 2.0 * (t - full))
    return hkx.bake(d, seconds, T, R, m.astype("<f4").tobytes(), tracks)
def hurl(d, on, up, start):
    """Sprinting jump. Same rule as `leap`, but the run-up is kept: the body is thrown at
      `start`, and the curve ends where it comes back to that height."""
    seconds, tracks, T, R, motion = decode(d); m = np.frombuffer(motion, "<f4").reshape(-1, 4).copy(); assert len(m) > 1
    t = np.arange(len(m)) * seconds / (len(m) - 1); run = np.interp(start, t, m[:, 2]); air = np.clip(t - start, 0, 2 * up / GRAVITY)
    m[:, 1] = up * air - GRAVITY / 2 * air * air; m[t > start, 2] = run - on * air[t > start]
    return hkx.bake(d, seconds, T, R, m.astype("<f4").tobytes(), tracks)
AIR = 9.8 + 4.0                        # likewise in a spiritspring's stream (row 201)
SOARS = {202070: 29.4, 202071: 36.0, 202072: 41.0, 202073: 46.0, 202078: 32.5, 202079: 55.0}         # its event 530, 0.63 s after the start: speed upward (rows 3000 to 3009)
SOARING = 0.63
def soar(d, up):
    """Take-off from a spiritspring, by the same rule. The rest of the animation is a fall in place, which another one replaces."""
    seconds, tracks, T, R, motion = decode(d, first=True); m = np.frombuffer(motion, "<f4").reshape(-1, 4)[:len(T)].copy(); assert seconds > SOARING + up / AIR
    t = np.clip(np.arange(len(m)) * seconds / (len(m) - 1) - SOARING, 0, up / AIR); m[:, :3] = 0; m[:, 1] = up * t - AIR / 2 * t * t
    return hkx.bake(d, seconds, T, R, m.astype("<f4").tobytes(), tracks)
LEAPS = {"a000_202410": (4.8, 9.0), "a000_202411": (4.8, 9.0), "a000_202420": (-1.3, 10.0)}

def move(n):
    """Full number of an animation in Elden Ring."""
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

    # events
    head, files = ours["c0000.anibnd"]
    known = {leaf(f[1]).lower(): f for f in files}; nr = {leaf(f[1]).lower(): f for f in theirs["c0000.anibnd"][1]}
    kinds = {k for n, f in known.items() if n.endswith(".tae") for t in [Tae(f[2])] for x in t.anims for _, k, _ in t.events(x)}
    version, folder = known["a00.tae"][2][0x30:0x38], known["a00.tae"][1].rsplit("\\", 1)[0]
    base = known["a00.tae"][0]; tables, dropped = {}, 0
    for cat, new in [*CATS.items(), (0, COMMON)]:
        fid, _, d = nr[f"a{cat:02}.tae" if cat == 0 else f"a{cat}.tae"]
        t = Tae(d); port.hero = cat - 899 if cat else 0
        if cat == 0:
            t.only(sg.COMMON)
            for anim in sg.HEAVY | sg.SWORD:       # the guard also gives the states of Nightreign's passives, which are not here
                t.remove(anim, {at for at, kind, p in t.events(anim) if kind in (66, 67) and struct.unpack_from("<i", t.d, p)[0] >= 7000000})
        t.redirect(move); t, n = convert_tae(bytes(t.d), version, kinds, None, port); dropped += n; tables[new] = t
        if cat == 0:                               # leap out of the claw shot: gravity suspended, as in Elden Ring's own jumps; otherwise it never leaves the ground
            for anim in (202021, 202022, 202023, 202060, 202061, 202062): t.add(anim, 0.0, 0.77, 0, struct.pack("<iiiI", 27, 0, -1, 6))
        if new == 290: port.hook(t)
        if new == 291:                             # take-off and dive: gravity suspended, or the hero slides on the ground, then falls too slowly
            for anim, start, end in ((610000, 0.93, 3.45), (615000, 0.23, 2.75)): t.add(anim, start, end, 0, struct.pack("<iiiI", 27, 0, -1, 6))
        if new == 291:                             # Wings of Salvation: Nightreign puts the weapons away and shows another halberd; here, the one held stays
            for anim in t.anims:
                for at, kind, p in t.events(anim):
                    if kind == 710 and 610000 <= anim < 620000: t.d[p:p + 2] = bytes((1, 0))
        if new == 299:                             # Loathsome Hex: likewise, the bone spear is part of the hammer, which it takes the place of (convert.AWAY); the left hand alone is emptied
            for anim in t.anims:
                for at, kind, p in t.events(anim):
                    if kind == 710 and 690000 <= anim < 700000: assert t.d[p:p + 4] == bytes((1, 1, 1, 1)); t.d[p:p + 4] = bytes((1, 0, 1, 0))
        if new == 297:                             # the beast replaces the player's body: do not make it disappear
            for anim in sd.BEAST_ANIMS: t.remove(anim, {at for at, kind, _ in t.events(anim) if kind == 193})
        if new == 292:                             # Marking's dash goes through characters: "no collision between them" flags, the scenery stays solid
            for anim in (520000, 520003, 520005, 525000, 525005):
                for flag in (39, 50): t.add(anim, 0.0, 0.67, 0, struct.pack("<iiiI", flag, 0, -1, 6))
        if new == 292:                             # Single Shot's wave follows the arrow for 0.45 s: the lifetime of its parent projectile (see WAVES)
            waves = [at for anim in t.anims for at, kind, p in t.events(anim) if kind == 2 and struct.unpack_from("<i", t.d, p + 8)[0] in map(sd.judge, sd.WAVES)]
            assert len(waves) == 4; [t.delay(at, 0.45) for at in waves]
        if new == 298:                             # Analyse: in Nightreign its own camera moves closer; here, the camera of these moves
            for anim in (581000, 581001, 581002): t.add(anim, 0.0, 3600.0, 150, struct.pack("<4i", sd.STUDY_VIEW, 0, 0, 0))
        assert f"a{new}.tae" not in known, "already done: run moveset.py again first"
        files.append([base + new, f"{folder}\\a{new}.tae", bytes(t.d)])
    natives = {}
    for cat in (0, 2, 3, 10, 12, 13, 14, 15, 16, 38):  # sprint, wall jump, climbing, downed hero, halberd behind the shield: added to Elden Ring's tables
        name = f"a{cat:02}.tae"; t, own = Tae(nr[name][2]), Tae(known[name][2]); port.hero = 0; want = set(sg.BEHIND if cat == 38 else sg.NATIVE) & set(t.anims) - set(own.anims)
        t.only(want); t.redirect(move)
        t, n = convert_tae(bytes(t.d), version, kinds, set(port.er["SpEffectParam"].rows), None if cat == 38 else port); dropped += n          # 38: ordinary weapon hits
        if cat == 0:                               # wall jump: without this flag (gravity suspended, as when jumping), the animation's 3.6 m boost is lost
            for anim in (202410, 202411, 202420): t.add(anim, 0.0, 1.0, 0, struct.pack("<iiiI", 27, 0, -1, 6))
            # a spiritspring's take-off: the same flag until the top, and Nightreign's event 717, unknown here: how fast the hero turns (degrees per second)
            for anim, up in SOARS.items():
                t.add(anim, 0.0, SOARING + up / AIR, 0, struct.pack("<iiiI", 27, 0, -1, 6))
                for start, end, speed in ((0.63, 0.73, 300.0), (0.73, 0.9, 600.0), (0.9, 1.1, 360.0)): t.add(anim, start, end, 224, struct.pack("<f3i", speed, 256, 0, 0))
            # climbing: Nightreign's engine blends these moves and eases the body on its own; Elden Ring's does what the animation says, and
            # nothing if it says nothing. The first pose is blended in; pulling oneself up starts from that same pose, more slowly
            for anim, blend in ((202470, 0.25), (202480, 0.25), (202490, 0.17)): t.add(anim, 0.0, blend, 16, struct.pack("<4i", 700, 0, 0, 0))
            for anim in (202471, 202481): t.add(anim, 0.0, 0.2, 608, struct.pack("<4f", 0.5, 0.5, 0, 0)); t.add(anim, 0.2, 0.4, 608, struct.pack("<4f", 0.5, 1.0, 0, 0))
            # Nightreign's event 951, unknown here, leaves the legs to the move; Elden Ring's flag does the same. Without it, the foot still behind the
            # edge is pulled down to the ground below. Same moments as in Nightreign
            for anim, end in ((202470, 3600.0), (202480, 3600.0), (202490, 3600.0), (202471, 1.0), (202481, 0.67)): t.add(anim, 0.0, end, 0, struct.pack("<iiiI", 28, 0, -1, 6))
        if 202050 in t.anims: t.add(202050, 0.0, 0.83, 0, struct.pack("<iiiI", 27, 0, -1, 6))
        family.merge(own, t, {a: a for a in sorted(want)})
        if cat == 0: family.merge(own, t, {202420: sg.TOWARDS})
        known[name][2] = bytes(own.d); natives[cat] = t
    spells = reg.table(next(f[2] for f in night_params if leaf(f[1]) == "Magic.param"))
    port.hero = 7
    for k, (cat, new) in enumerate(sg.CASTS.items()):
        t = Tae(nr[f"a{cat}.tae"][2]); t.only({sg.CAST, *sg.STEPS}); parts = port.cocktail(k, spells[sd.COCKTAILS[k]]); shots, gone = [], set()
        for at, kind, p in t.events(sg.CAST):       # "cast the chosen spell" becomes "fire this projectile"
            if kind != 64: continue
            when = struct.unpack_from("<f", t.d, struct.unpack_from("<q", t.d, at)[0])[0]; poly, _, slot, _ = struct.unpack_from("<4i", t.d, p)
            shots.append((when, poly, slot & 0xFF)); gone.add(at)
        t.remove(sg.CAST, gone); t.redirect(move); t, n = convert_tae(bytes(t.d), version, kinds, None, port); dropped += n
        # 220: the chest. Without a point of the body, the magic blade left from nowhere and never touched anything
        for when, poly, slot in shots or [(0.67, 220, s) for s, _, _ in parts]:
            for s, kind, what in parts:
                if s == slot: t.add(sg.CAST, when, when + 0.1, kind, what if kind == 67 else struct.pack("<8i", *((poly, 0, what, 0, 1 << 26) if kind == 2 else (0, 0, what, 1023, 0)), 0, 0, 0))
        tables[new] = t; assert f"a{new}.tae" not in known
        files.append([base + new, f"{folder}\\a{new}.tae", bytes(t.d)])
    dagger = sd.Dagger(port); t, n = convert_tae(nr["a856.tae"][2], version, kinds, None, dagger); dropped += n; dagger.infuse(t)
    tables[sg.DAGGER] = t; assert f"a{sg.DAGGER}.tae" not in known
    files.append([base + sg.DAGGER, f"{folder}\\a{sg.DAGGER}.tae", bytes(t.d)])
    beast = sd.Beast(port)                         # the Executor's beast
    t = Tae(next(f[2] for f in load(src / "nr/chr/c0010.anibnd.dcx")[1] if leaf(f[1]).lower() == "c0010.tae")); t.only(set(sg.BEAST_MOVES))
    t, n = convert_tae(bytes(t.d), version, kinds, None, beast); dropped += n
    for anim in t.anims:
        assert t.source(anim) == (0, None); beast.dress(t, anim)
    for anim in (6110, 6120, 6130): t.add(anim, 0.0, 0.55, 0, struct.pack("<iiiI", 27, 0, -1, 6))        # jumps: gravity suspended until the top (5 m)
    tables[sg.BEAST] = t; assert f"a{sg.BEAST}.tae" not in known
    files.append([base + sg.BEAST, f"{folder}\\a{sg.BEAST}.tae", bytes(t.d)])
    port.hero = 6                                  # the Revenant's claws: visual effects of each hand
    claws = known[f"a{CLAWS}.tae"]; t = Tae(claws[2])
    for anim in t.anims:
        for _, kind, p in t.events(anim):
            fxr, poly = struct.unpack_from("<2i", t.d, p)
            # 35000 to 35999: the claws are the left weapon, their points are then its own
            if kind == 96 and port.effect_file(fxr): struct.pack_into("<i", t.d, p + 4, port.point(poly) + 10000 * (poly in TIPS and anim // 1000 == 35))
    claws[2] = bytes(t.d)
    # Third Volume (the Guardian's relic): his charged halberd attacks raise a tornado, under the condition of a state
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
    # an animation file can only be read with the type lexicon of its archive: we pick the archive that has the same one
    boxes = {kit(ours[n][1]): ours[n][1] for n in names[2:]}
    for n, (_, fs) in theirs.items():
        for f in fs:
            m = re.fullmatch(r"a(\d{3})_(\d{6})\.hkx", leaf(f[1]).lower())
            if not m: continue
            old = int(m[1]) * 1000000 + int(m[2]); new = move(old); name = f"a{new // 1000000:03}_{new % 1000000:06}"
            if new == old and int(m[2]) not in sg.NATIVE and not (int(m[1]) == 38 and int(m[2]) in sg.BEHIND) or name in motions: continue
            files = boxes[kit(fs)]; folder = files[-1][1].rsplit("\\", 1)[0]
            files.append([1000000000 + new, f"{folder}\\{name}.hkx", pull(f[2], PULLS[name]) if name in PULLS else leap(f[2], *LEAPS[name]) if name in LEAPS else soar(f[2], SOARS[new]) if new in SOARS else hurl(f[2], 8.0, 9.0, 0.167) if int(m[2]) == 202050 else f[2]]); motions.add(name); added += 1
            if name == "a000_202420":
                twin = f"a000_{sg.TOWARDS}"; files.append([1000000000 + sg.TOWARDS, f"{folder}\\{twin}.hkx", leap(f[2], *LEAPS[name], steer=True)]); motions.add(twin); added += 1
    files = ours["c0000_a9x.anibnd"][1]; folder = files[-1][1].rsplit("\\", 1)[0]        # made by beast.py on models of this archive
    for n in sg.BEAST_MOVES:
        name = f"a{sg.BEAST}_{n:06}"; files.append([1000000000 + sg.BEAST * 1000000 + n, f"{folder}\\{name}.hkx", (src / f"nr/beast/{name}.hkx").read_bytes()]); motions.add(name); added += 1
    for files in boxes.values():
        files.sort(key=lambda f: f[0]); assert len({f[0] for f in files}) == len(files)

    # playable animations: file present, or reference to a present file
    playable, lost = set(motions), []
    for cat, t in [*tables.items(), *natives.items()]:
        for anim in t.anims:
            kind, other = t.source(anim); other = other or cat * 1000000 + anim
            if kind == 0 and f"a{other // 1000000:03}_{other % 1000000:06}" in motions: playable.add(f"a{cat:03}_{anim:06}")
            elif kind == 1: playable.add(f"a{cat:03}_{anim:06}")
            else: lost.append(f"a{cat:03}_{anim:06} -> {other}"); playable.discard(f"a{cat:03}_{anim:06}")

    # graph
    graph = lambda b: next(f for f in b[1] if f[0] == 7000500)
    tag = Tagfile(graph(ours["c0000.behbnd"])[2])
    own = selectors(tag)                           # Magical Dagger: in the same selectors as Sacred Blade, whose move it takes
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
    port.markers(); port.relics(); port.arrows(); port.shots(); port.blade(); port.family(); port.voices(); port.bagcraft(); port.traces()          # everything that needs a visual comes before the archive
    effects = sd.effect_archive(port, [fs for _, fs in sfx["er"]], {leaf(f[1]).lower(): f for _, fs in sfx["nr"] for f in fs}, root / "_work/sfx")
    empty = src / "er/sfx/sfxbnd_commoneffects_dlc01.ffxbnd.dcx"          # empty in Elden Ring: nothing to replace there
    plain = write_bnd(load(empty)[0], effects); dest = root / "mod/sfx" / empty.name; dest.parent.mkdir(exist_ok=True)
    dest.write_bytes(dcx(empty.read_bytes(), plain)); assert a.undcx(undo, dest.read_bytes()) == plain
    port.pack(); relics.rows(params); relics.texts(root, undo, dcx); reg.write(root / "mod/regulation.bin", head_dcx, head_bnd, params)
    assert reg.read(root / "mod/regulation.bin", "er")[2] == params
    print(f"{len(effects)} visual effect files ({dest.stat().st_size / 1e6:.1f} MB); rows added: {port.added}; missing from Nightreign: {sorted(port.lost)}")
    print("\n".join(report)); print(f"{added} animations added; {dropped} events removed; not found: {lost}")

def script(root):
    """Player script: Elden Ring's, unchanged, then nightfarer.lua, which draws on the functions of Nightreign's.
    Both original scripts are compiled: they are loaded from strings."""
    read = lambda g, f: (root / f"_work/{g}/action/script/{f}").read_bytes()
    text = "local f = loadstring(" + quoted(read("er", "c0000.hks")) + ', "c0000"); f()\nNR_DEFINE=' + quoted(read("nr", "common_define.hks"))
    text += "\nNR_SCRIPT=" + quoted(read("nr", "c0000.hks")) + "\n_nf_ok, _nf_err = pcall(function()\n"
    text += Path(__file__).with_name("nightfarer.lua").read_text("utf-8") + "\nend)\n"
    dest = root / "mod/action/script/c0000.hks"; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(text.encode("latin1"))

def body(load, dcx, src, mod):
    """Player body: adds the attachment points of Nightreign's skill objects."""
    path = src / "er/chr/c0000.chrbnd.dcx"; head, files = load(path); model = files[0][2]
    files[0][2], _ = flver.add_points(model, load(src / "nr/chr/c0000.chrbnd.dcx")[1][0][2])
    beast = next(f[2] for f in load(src / "nr/chr/c0010.chrbnd.dcx")[1] if f[1].endswith(".flver"))
    files[0][2] = flver.add_points(files[0][2], beast, sd.BEAST_POINTS, CARRY)[0]          # impact points of the beast
    assert flver.bone_names(files[0][2]) == flver.bone_names(model)
    (mod / "c0000.chrbnd.dcx").write_bytes(dcx(path.read_bytes(), write_bnd(head, files)))

def names_txt(root, fix):
    """Name lists of the action folder: the game uses them to number states, events and variables."""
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
