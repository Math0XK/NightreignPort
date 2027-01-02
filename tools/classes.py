"""Adds Nightreign's characters to Elden Ring's starting classes, without touching the original ones.

  python tools/classes.py "<Elden Ring's Game folder>" "<Nightreign's Game folder>" <project root>

Reads both games and _work/{er,nr}/msg; writes mod/regulation.bin and mod/msg. Always starts from the original
files: run it again after completing HEROES. A hero is only added if their outfit exists in mod/parts.
"""
import re, struct, sys, textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import analyze as a
import outfits
import regulation as reg
import welcome
from convert import read_bnd, write_bnd, compressor

# Elden Ring uses classes 0 to 11; class n takes CharaInitParam 3000+n (and 3100+2n, 3101+2n for the preview).
# Stats: Nightreign's level 2, with a playable minimum for Elden Ring. Order: vig mnd end str dex int fai arc.
# No stat above 20 at the start. Weapons and spells: Nightreign's (see WEAPONS).
HEROES = {
    1: dict(model=5000, stats=(16, 9, 11, 15, 13, 9, 9, 7), weight=15.0,    # Wylder
            right=3750000, left=30750000),                                  # Wylder's Greatsword and Small Shield
    2: dict(model=5010, stats=(18, 8, 13, 14, 11, 8, 10, 7), weight=18.0,   # Guardian
            right=18750000, left=32750000),                                 # Guardian's Halberd and Greatshield
    3: dict(model=5020, stats=(15, 9, 12, 10, 19, 7, 9, 8), weight=10.0,     # Ironeye
            right=41750000, right2=1000000, arrows=(50000000, 99)),         # Bow; an Elden Ring dagger as a backup, arrows run out
    4: dict(model=5030, stats=(14, 11, 9, 8, 15, 14, 11, 7), weight=9.0,     # Duchess
            right=1750000),                                                 # Duchess' Dagger
    5: dict(model=5040, stats=(17, 8, 13, 20, 10, 6, 8, 7), weight=13.0,   # Raider
            right=23750000),                                                # Raider's Greataxe (two-handed)
    6: dict(model=5050, stats=(13, 12, 10, 10, 10, 12, 15, 7), weight=8.0,     # Revenant
            right=21750000, left=34000000, spells=(6400, 6421)),            # Claws; Finger Seal, common to both games; Rejection, Heal
    7: dict(model=5060, stats=(12, 12, 10, 8, 9, 16, 15, 7), weight=8.0,    # Recluse
            right=33750000, spells=(4000, 4070)),                           # Recluse's Staff; Glintstone Pebble and Glintstone Arc
    8: dict(model=5070, stats=(15, 8, 11, 11, 19, 7, 7, 11), weight=14.0,    # Executor
            right=9750000),                                                 # Executor's Blade
    9: dict(model=5080, stats=(14, 10, 11, 9, 9, 11, 9, 16), weight=9.0,      # Scholar
            right=5750000),                                                 # Scholar's Thrusting Sword
    10: dict(model=5090, stats=(16, 9, 10, 16, 9, 7, 15, 7), weight=12.0,   # Undertaker
             right=11750000),                                               # Undertaker's Hammer
}
for _n, _h in HEROES.items(): _h["slot"] = 11 + _n
IMAGE = 17           # hero n uses image IMAGE + n, added by portraits.py
DEFAULT_IMAGE = 6    # Vagabond, if the portraits were not generated
TEXT = 298000        # name and description in the creation menu (range free in every language)
TITLE = 298100       # "Relic 1" and following
MENU_NAME = 288100   # name of the class elsewhere in the menus
BEAST, BEAST_MODEL = 9690000, 5971      # the Executor's transformation outfit, see beast.py
ARMOR = 9500100      # outfit of hero n: ARMOR + 10000 * (n - 1)
FLAGS = slice(306, 402)                                  # invisibleFlag_SexVer00..95, one byte each
HIDE = (660000, 660100, 660200, 660300, 5370000, 5010000)  # full outfit and closed helms: hair and skin hidden
HANDS = (10, 11)                                           # wrists and right hand, part of the models

# Nightreign's base weapons, under their own ID (free in Elden Ring): the Elden Ring weapon they take their
# damage and reinforcement from, tuned to the game's enemies. Model, icon, scaling, weight, skill, special
# attacks and the lack of requirements come from Nightreign.
WEAPONS = {
    3750000: 3000000, 30750000: 30000000, 18750000: 18000000, 32750000: 32290000, 41750000: 41000000, 1750000: 1000000,
    23750000: 23040000, 21750000: 21000000, 33750000: 33000000, 9750000: 9000000, 5750000: 5020000, 11750000: 11000000,
}
DAGGER = 1056                  # SwordArtsParam; its animations are at 600 + 257 (see skills.py)
SHIELDS = (30750000, 32750000)
CLAWS = 21750000       # mostly magic damage, tied to faith
CLAWS_CORRECT = 9500100  # added AttackElementCorrectParam row: faith counts for magic damage
# Attacks of each hero, added by moveset.py: weapon -> (animation category, hit table).
MOVES = {3750000: (270, 350), 18750000: (271, 1850), 1750000: (273, 150), 23750000: (274, 2350), 21750000: (275, 2150),
         9750000: (277, 950), 5750000: (279, 550), 11750000: (280, 1150)}
BOW = 41750000
CRITICAL = range(500, 600)     # critical hits: backstab, riposte, enemy whose stance is broken
COPY = [(16, 4), (36, 16), (412, 4), (188, 4)]        # weight, scaling, model and icon
GUARD = [(52, 16), (392, 4), (216, 2)]                # damage reductions and stability: shields, and the Executor's Blade, made for parrying
ORIGIN = [*range(96, 160, 4), *range(592, 632, 4)]   # original weapon of each reinforcement level

CUTS = [*range(12, 16, 2), *range(196, 204, 2), 304]     # resistances (u16)
RATES = [16, 20, *range(228, 256, 4), 284]               # poise, stability and damage reductions (f32)

def outfit(prot, nr, n, h):
    row = prot.add(ARMOR + 10000 * (n - 1), 660100)
    src = nr.rows[5000100 + 1000 * (n - 1)]
    assert struct.unpack_from("<H", src, 164)[0] == h["model"], "unexpected Nightreign outfit"
    for o in CUTS: row[o:o + 2] = src[o:o + 2]
    for o in RATES: row[o:o + 4] = src[o:o + 4]
    struct.pack_into("<f", row, 36, h["weight"]); struct.pack_into("<H", row, 164, h["model"])
    row[FLAGS] = bytes(max(v) for v in zip(*(prot.rows[i][FLAGS] for i in HIDE)))
    for i in HANDS: row[FLAGS.start + i] = 1

def beast(prot, hero):
    """Outfit of the Executor's beast (model made by beast.py), worn during the ultimate art: head, body, arms, legs."""
    for k, naked in enumerate((10000, None, 10200, 10300)):
        row = prot.rows[BEAST + 100 * k] = bytearray(prot.rows[naked or ARMOR + 10000 * (hero - 1)])
        if naked is None: struct.pack_into("<H", row, 164, BEAST_MODEL)

TIPS = {6303: 13303, 7303: 13313}   # tips of the Revenant's spectral claws, right hand and left hand: points of the weapon's last piece (convert.PAIRED)
OFF_HAND = range(2150400, 2150440)  # her claws' hits when they are the left weapon: the same points, but on that weapon

def criticals(er, nr, effects):
    """Critical hits with bows. Elden Ring forbids them: its table only has empty rows, replaced by Nightreign's."""
    table, = struct.unpack_from("<i", nr[2].rows[BOW], 4); count = 0
    for i, r in nr[0].rows.items():
        kind, hit = struct.unpack_from("<2i", r)
        source, = struct.unpack_from("<i", r, 12)
        if kind == table and hit in CRITICAL and r[8] == 1 and source in nr[1].rows:      # a few references are dead in Nightreign
            er[0].rows[i] = bytearray(r); attack(source, er[1].rows[100000 + hit // 10 * 10], er, nr, effects); count += 1
    assert count >= 9, f"{count} critical hits for bows"

def attack(n, model, er, nr, effects):
    """Takes a Nightreign AtkParam_Pc row; `model` gives the fields specific to Elden Ring."""
    src = nr[1].rows[n]; new = er[1].rows[n] = bytearray(src[:len(model)])
    new[79] = model[79]; new[129] &= 0x7F; new[394] &= 0xEF        # fields or flags specific to each game
    new[438:446] = model[438:446]; new[454:456] = model[454:456]
    for o in range(24, 44, 4):
        if struct.unpack_from("<i", new, o)[0] not in effects: struct.pack_into("<i", new, o, -1)
    for o in range(44, 60, 2): v, = struct.unpack_from("<h", new, o); struct.pack_into("<h", new, o, TIPS.get(v, v) + 10000 * (v in TIPS and n in OFF_HAND)); assert v < 1000 or v in TIPS or v >= 10000, (n, v)

def moves(table, er, nr, effects):
    """Copies a hero's hit table. `er` and `nr`: BehaviorParam_PC and AtkParam_Pc. Hits missing from the table
    are looked up by the game in the one of the weapon category (350 -> 300)."""
    base = table // 100 * 100
    read = lambda r: struct.unpack_from("<2iBBhi", r)                  # table, hit, kind, target, -, attack
    common = {read(r)[1]: read(r)[5] for r in er[0].rows.values() if read(r)[0] == base and read(r)[3] == 0 and read(r)[5] in er[1].rows}
    assert not any(read(r)[0] == table for r in er[0].rows.values()), f"table {table} already in use"
    for i, r in nr[0].rows.items():
        if read(r)[0] != table or read(r)[5] not in nr[1].rows: continue      # a few references are dead in Nightreign
        assert i not in er[0].rows and read(r)[3] == 0
        er[0].rows[i] = bytearray(r)
        hit = read(r)[5]
        if hit not in er[1].rows: attack(hit, er[1].rows[common.get(read(r)[1], common[0])], er, nr, effects)

def poke(er, nr, effects):
    """The Guardian's blow from behind the shield, for every halberd: Elden Ring only has it for spears, and his own halberd brings its own (see moves).
    The one of the category is enough: the others look it up there."""
    row, hit = 101800170, 1800170; assert row not in er[0].rows and hit not in er[1].rows and struct.unpack_from("<i", nr[0].rows[row], 12)[0] == hit
    er[0].rows[row] = bytearray(nr[0].rows[row]); attack(hit, er[1].rows[struct.unpack_from("<i", er[0].rows[101800000], 12)[0]], er, nr, effects)

# skill objects attached to the weapon: {weapon: (free row of WepAbsorpPosParam, {piece: body point})}, see convert.GRAFTS
HELD = {3750000: (3, {1: 450, 2: 451}), 41750000: (4, {1: 21, 2: 21, 3: 470}), 1750000: (5, {2: 21, 3: 20}), 23750000: (6, {1: 20}),
        33750000: (7, {1: 453}), 9750000: (8, {2: 2454}), 5750000: (9, {2: 454}), 11750000: (10, {1: 20}), 21750000: (11, {2: 454, 3: 20})}

def weapon(new, old, er, nr):
    """`er` and `nr`: tables EquipParamWeapon, SwordArtsParam, WepAbsorpPosParam, AttackElementCorrectParam of each game."""
    assert not any(new <= k < new + 10000 for k in er[0].rows), f"weapon {new}: ID already in use"
    known = {struct.unpack_from("<iH", bytes(r[4:8] + r[238:240])) for r in er[0].rows.values()}   # (hits, special hits)
    row, src = er[0].add(new, old), nr[0].rows[new]
    for o, size in COPY + GUARD * (new in SHIELDS or new == 9750000): row[o:o + size] = src[o:o + size]
    row[242:246], row[405] = bytes(4), 0                               # no requirements
    for o in ORIGIN: struct.pack_into("<i", row, o, new)
    row[265] |= 0x80; row[577] = 0                                     # fixed skill, as in Nightreign
    art, = struct.unpack_from("<i", src, 408)
    if art == DAGGER and art not in er[1].rows:                         # Magical Dagger: absent from Elden Ring, modeled on Sacred Blade
        r = er[1].add(art, 119); assert all(x[24:26] != struct.pack("<H", 257) for x in er[1].rows.values()); struct.pack_into("<H", r, 24, 257)
    if art in er[1].rows: struct.pack_into("<i", row, 408, art)
    if new in MOVES: struct.pack_into("<i", row, 4, MOVES[new][1]); struct.pack_into("<H", row, 238, MOVES[new][0])
    elif struct.unpack_from("<iH", bytes(src[4:8] + src[238:240])) in known: row[4:8], row[238:240] = src[4:8], src[238:240]
    if new == BOW:                                                     # Ironeye's shots and critical hits; arrow damage: the bows'
        struct.pack_into("<H", row, 238, 272); row[265] |= src[265] & 0x10
    grip, = struct.unpack_from("<i", src, 372)                         # attachment points on the body
    if grip not in er[2].rows:
        r = er[2].add(grip, 410); r[:] = nr[2].rows[grip]
        struct.pack_into("<h", r, 6, 0); struct.pack_into("<2h", r, 84, -1, -1)   # fields unused by Nightreign
    if new in HELD:
        line, parts = HELD[new]; assert line not in {struct.unpack_from("<i", r, 372)[0] for r in er[0].rows.values()}
        r = er[2].rows[line]; r[:] = er[2].rows[grip]; grip = line
        for k, point in parts.items(): struct.pack_into("<5h", r, 8 + 10 * k, *[point] * 5); struct.pack_into("<h", r, 52 + 2 * k, point); r[48 + k] = 1
        if new == 9750000: struct.pack_into("<h", r, 32, 20)           # the cursed sword's place when both hands hold the weapon, as in its stance: the right hand, blade up (Nightreign: event 719 of a907_579000)
    struct.pack_into("<i", row, 372, grip)
    if new == CLAWS:
        er[3].add(CLAWS_CORRECT, 10000)[:] = nr[3].rows[10000]
        total, (physical, magic) = struct.unpack_from("<H", row, 200)[0], struct.unpack_from("<2H", src, 200)
        part = round(total * physical / (physical + magic))
        struct.pack_into("<2H", row, 200, part, total - part)
        row[381] = src[381]; struct.pack_into("<i", row, 556, CLAWS_CORRECT)

def chara(row, n, h):
    struct.pack_into("<8i", row, 16, h["right"], h.get("right2", -1), h.get("left", -1), -1,
                     -1, ARMOR + 10000 * (n - 1), -1, -1)
    arrow, count = h.get("arrows", (-1, 0))
    struct.pack_into("<i", row, 48, arrow); struct.pack_into("<H", row, 178, count)
    struct.pack_into("<7i", row, 96, *(*h.get("spells", ()), *[-1] * 7)[:7])
    struct.pack_into("<h8B", row, 192, sum(h["stats"]) - 79, *h["stats"])

def params(er, nr, out, heroes):
    dcx, head, files = reg.read(er / "regulation.bin", "er")
    find = lambda fs, k: next(f for f in fs if f[1].replace("\\", "/").rsplit("/", 1)[-1] == k + ".param")
    names = ("CharaInitParam", "EquipParamProtector", "BaseChrSelectMenuParam", "CharMakeMenuListItemParam", "CharMakeMenuTopParam")
    init, prot, base, items, top = tables = [reg.Param(find(files, k)[2]) for k in names]
    source = reg.read(nr / "regulation.bin", "nr")[2]
    nr_prot = reg.Param(find(source, "EquipParamProtector")[2])
    arms = ("EquipParamWeapon", "SwordArtsParam", "WepAbsorpPosParam", "AttackElementCorrectParam")
    er_arms, nr_arms = ([reg.Param(find(fs, k)[2]) for k in arms] for fs in (files, source))
    assert (out / "chr/c0000.behbnd.dcx").exists(), "run moveset.py first"
    hits = ("BehaviorParam_PC", "AtkParam_Pc")
    er_hits, nr_hits = ([reg.Param(find(fs, k)[2]) for k in hits] for fs in (files, source))
    effects = set(reg.Param(find(files, "SpEffectParam")[2]).rows)
    for _, table in MOVES.values(): moves(table, er_hits, nr_hits, effects)
    poke(er_hits, nr_hits, effects)
    criticals(er_hits, nr_hits + nr_arms[:1], effects)
    for new, old in WEAPONS.items():
        weapon(new, old, er_arms, nr_arms)
        assert (out / f"parts/wp_a_{struct.unpack_from('<H', er_arms[0].rows[new], 188)[0]}.partsbnd.dcx").exists(), f"weapon {new} not converted"
    stalls = reg.Param(find(files, "ShopLineupParam")[2])
    pictures = (out / "menu/04_200_chrmake_basechrselect.gfx").exists()
    # "Origin" list: the game hides two Elden Ring classes in it (rows 100210 and 100211) but counts them when placing the cursor: everything
    # after them is off by two, and the last class crashes it. So the list gets its own series of rows, without those two; the game's own,
    # which it also uses to write the name of the chosen class, is only completed.
    assert not [k for k in items.rows if 100600 <= k < 100700]
    for k in range(10): items.add(100600 + k, 100200 + k)
    assert struct.unpack_from("<i", top.rows[6], 12)[0] == 100200; struct.pack_into("<i", top.rows[6], 12, 100600)
    for n, h in heroes.items():
        s = h["slot"]
        outfit(prot, nr_prot, n, h)
        if n == 8: beast(prot, n)
        for new, old in ((3000 + s, 3000), (3100 + 2 * s, 3100), (3101 + 2 * s, 3101)): chara(init.add(new, old), n, h)
        struct.pack_into("<4i", base.add(2000 + s, 2000), 4, 3100 + 2 * s, 3000 + s,
                         IMAGE + n if pictures else DEFAULT_IMAGE, MENU_NAME + s)
        for k in (100200 + s, 100609 + n): struct.pack_into("<2i", items.add(k, 100200), 0, s, TEXT + s)
    outfits.rows(prot, stalls, nr_prot, lambda m: (out / f"parts/bd_m_{m}.partsbnd.dcx").exists())
    for k, t in zip(names + arms + hits + ("ShopLineupParam",), tables + er_arms + er_hits + [stalls]): find(files, k)[2] = t.pack()
    reg.write(out / "regulation.bin", dcx, head, files)
    assert reg.read(out / "regulation.bin", "er")[2] == files, "regulation.bin differs when read back"

def short(text, lang):
    """First sentences of the presentation, in three lines at most."""
    text = " ".join(text.split("\n\n")[0].split())
    cjk = lang in ("jpnjp", "zhocn", "zhotw")
    wrap = lambda s: textwrap.wrap(s, 24 if cjk else 48)
    best = None
    for m in re.finditer(r"[.!?؟。！？]+(?=\s|$)" if not cjk else r"[。！？]", text):
        if len(wrap(text[:m.end()])) > 3: break
        best = text[:m.end()]
    return "\n".join(wrap(best or text)[:3])

def texts(er, root, heroes, story):
    undo, dcx = a.oodle(er), compressor(er)
    def one(folder):
        lang, src = folder.name, {}
        for f in (root / f"_work/nr/msg/{lang}").glob("menu*.dcx"):
            for _, _, d in read_bnd(a.undcx(undo, f.read_bytes()))[1]:
                for k, v in reg.fmg_read(d).items():
                    if v: src.setdefault(k, v)
        goods = {}
        arms = {11: {}, 25: {}, 42: {}, 43: {}}                                       # names and descriptions of the weapons
        for f in (root / f"_work/nr/msg/{lang}").glob("item*.dcx"):
            for i, _, d in read_bnd(a.undcx(undo, f.read_bytes()))[1]:
                if i in (10, 411): goods |= {k: v for k, v in reg.fmg_read(d).items() if 40000 <= k < 41000 and v}      # names of the outfits
                i = {426: 11, 428: 25}.get(i, i)                         # texts of Nightreign's DLC
                if i in arms: arms[i] |= {k: v for k, v in reg.fmg_read(d).items() if (k in WEAPONS if i < 40 else k == DAGGER) and v}
        assert all(set(v) == (set(WEAPONS) if i < 40 else {DAGGER}) for i, v in arms.items()), f"{lang}: weapon texts missing"
        name = {n: src[288049 + n] for n in heroes}
        family = [re.sub(r"<[^>]*>", "", src[k]).strip() for k in (332002, 332001, 332003)]   # Helen, Frederick, Sebastian
        spirits = {270000 + 1000 * k + level: v for k, v in enumerate(family) for level in range(11)}
        spell = lambda text, key: re.sub(r"<\?keyicon@\d+\?>\s*", f"<?keyicon@{key}?> ", text)              # Elden Ring's keys: R1, R2, L1, L2
        spirits |= {274000 + k: spell(src[n], 22 + k) for k, n in enumerate((332002, 332001, 332003, 332004))}       # shown by the DLL
        # Analyse's key guide, also shown by the DLL: enemy (L2), self (R2), cancel (action + L2)
        lines = re.split(r"\s*<\?keyicon@[^>]*>", src[144891])[1:]                         # not by line: one language lacks a line break
        for k, (line, key) in enumerate(zip(lines, ("<?keyicon@25?>", "<?keyicon@23?>", "<?keyicon@26?> + <?keyicon@25?>"), strict=True)):
            spirits[274004 + k] = key + line
        full = {n: src[story[n]] for n in heroes}; others = outfits.texts(lang, goods, name)
        relic = src[136036].replace("\u200b", "").strip()                              # "Relic": title of the grail's slots, see native/src/grail.rs
        for file, want in (("menu_dlc02", {200: [(MENU_NAME, name), (TEXT, name)], 201: [(TEXT, {n: short(t, lang) for n, t in full.items()})],
                                          203: {welcome.ID: welcome.TEXT[lang]}}),
                           ("item_dlc02", {12: name, 18: {904027000 + k: v for k, v in enumerate(family)}, 22: name, 26: full, 46: spirits, **arms})):
            raw = (folder / f"{file}.msgbnd.dcx").read_bytes()
            head, files = read_bnd(a.undcx(undo, raw))
            for f in files:
                if f[0] not in want: continue
                t = reg.fmg_read(f[2])
                if f[0] == 200 and file[0] == "m":
                    own = {103050 + k: t[103050 + k].rstrip() for k in range(3)}; new = {k: relic + re.search(r"\W*\d$", v)[0] for k, v in own.items()}
                    assert not any(t.get(TITLE + k) for k in range(3)), f"{lang}: text already in use"
                    t |= {k: v.ljust(len(new[k])) for k, v in own.items()} | {TITLE + k - 103050: v for k, v in new.items()}      # the game's text leaves room for ours
                add = (want[f[0]] if f[0] == 203 else {b + heroes[n]["slot"]: v for b, d in want[f[0]] for n, v in d.items()} if file[0] == "m"
                       else want[f[0]] if f[0] in arms or f[0] in (18, 46) else {ARMOR + 10000 * (n - 1): v for n, v in want[f[0]].items()} | others.get(f[0], {}))
                assert not any(t.get(k) for k in add), f"{lang} {file}: text already in use"
                f[2] = reg.fmg_write(f[2], t | add)
                assert reg.fmg_read(f[2]) == t | add
            dest = root / f"mod/msg/{lang}/{file}.msgbnd.dcx"
            dest.parent.mkdir(parents=True, exist_ok=True)
            packed = dcx(raw, write_bnd(head, files))
            assert read_bnd(a.undcx(undo, packed))[1] == files, "texts differ when read back"
            dest.write_bytes(packed)
        return f"{lang} : " + ", ".join(f"{name[n]} | {short(full[n], lang)!r}" for n in heroes)
    with ThreadPoolExecutor(4) as pool: return list(pool.map(one, sorted((root / "_work/er/msg").iterdir())))

def main():
    er, nr, root = map(Path, sys.argv[1:4])
    heroes = {n: h for n, h in HEROES.items() if (root / f"mod/parts/bd_m_{h['model']}.partsbnd.dcx").exists()}
    assert heroes, "no converted outfit in mod/parts"
    files = reg.read(nr / "regulation.bin", "nr")[2]
    hero = reg.Param(next(f[2] for f in files if f[1].endswith("HeroParam.param")))
    story = {n: struct.unpack_from("<i", hero.rows[n], 52)[0] for n in heroes}
    params(er, nr, root / "mod", heroes)
    lines = texts(er, root, heroes, story)
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"{len(heroes)} class(es) added, {len(lines)} languages", *lines, sep="\n")

if __name__ == "__main__":
    main()
