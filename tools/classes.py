"""Ajoute les personnages de Nightreign aux classes de depart d'Elden Ring, sans toucher aux classes d'origine.

  python tools/classes.py "<Game d'Elden Ring>" "<Game de Nightreign>" <racine du projet>

Lit les deux jeux et _work/{er,nr}/msg ; ecrit mod/regulation.bin et mod/msg. Repart toujours des fichiers
d'origine : relancer apres avoir complete HEROES. Un heros n'est ajoute que si sa tenue existe dans mod/parts.
"""
import re, struct, sys, textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import analyze as a
import regulation as reg
from convert import read_bnd, write_bnd, compressor

# Elden Ring utilise les classes 0 a 11 ; la classe n prend CharaInitParam 3000+n (et 3100+2n, 3101+2n pour l'apercu).
# Stats : niveau 2 de Nightreign, avec un minimum jouable dans Elden Ring. Ordre : vig esp end for dex int foi esot.
# Aucune stat au-dessus de 20 au depart. Armes et sorts : ceux de Nightreign (voir WEAPONS).
HEROES = {
    1: dict(model=5000, stats=(16, 9, 11, 15, 13, 9, 9, 7), weight=15.0,    # Wylder
            right=3750000, left=30750000),                                  # Espadon et petit bouclier de Rodeur
    2: dict(model=5010, stats=(18, 8, 13, 14, 11, 8, 10, 7), weight=18.0,   # Guardian
            right=18750000, left=32750000),                                 # Hallebarde et pavois de Gardien
    3: dict(model=5020, stats=(15, 9, 12, 10, 19, 7, 9, 8), weight=10.0,     # Ironeye
            right=41750000, right2=1000000, arrows=(50000000, 99)),         # Arc ; dague d'Elden Ring en secours, les fleches s'epuisent
    4: dict(model=5030, stats=(14, 11, 9, 8, 15, 14, 11, 7), weight=9.0,     # Duchess
            right=1750000),                                                 # Dague de Duchesse
    5: dict(model=5040, stats=(17, 8, 13, 20, 10, 6, 8, 7), weight=13.0,   # Raider
            right=23750000),                                                # Grande hache de Forban (a deux mains)
    6: dict(model=5050, stats=(13, 12, 10, 10, 10, 12, 15, 7), weight=8.0,     # Revenant
            right=21750000, left=34000000, spells=(6400, 6421)),            # Griffes ; Sceau des Doigts, commun aux deux jeux ; Rejet, Soin
    7: dict(model=5060, stats=(12, 12, 10, 8, 9, 16, 15, 7), weight=8.0,    # Recluse
            right=33750000, spells=(4000, 4070)),                           # Baton d'Anachorete ; Fleche et Arc de pierre d'eclat
    8: dict(model=5070, stats=(15, 8, 11, 11, 19, 7, 7, 11), weight=14.0,    # Executor
            right=9750000),                                                 # Lame d'Executeur
    9: dict(model=5080, stats=(14, 10, 11, 9, 9, 11, 9, 16), weight=9.0,      # Scholar
            right=5750000),                                                 # Epee d'estoc de l'Erudit
    10: dict(model=5090, stats=(16, 9, 10, 16, 9, 7, 15, 7), weight=12.0,   # Undertaker
             right=11750000),                                               # Marteau de la Fossoyeuse
}
for _n, _h in HEROES.items(): _h["slot"] = 11 + _n
IMAGE = 17           # le heros n utilise l'image IMAGE + n, ajoutee par portraits.py
DEFAULT_IMAGE = 6    # Vagabond, si les portraits n'ont pas ete generes
TEXT = 298000        # nom et description dans le menu de creation (plage libre dans toutes les langues)
MENU_NAME = 288100   # nom de la classe ailleurs dans les menus
BEAST, BEAST_MODEL = 9690000, 5971      # tenue de transformation de l'Executeur, voir beast.py
ARMOR = 9500100      # tenue du heros n : ARMOR + 10000 * (n - 1)
FLAGS = slice(306, 402)                                  # invisibleFlag_SexVer00..95, un octet chacun
HIDE = (660000, 660100, 660200, 660300, 5370000, 5010000)  # tenue complete et heaumes fermes : cheveux et peau masques
HANDS = (10, 11)                                           # poignets et main droite, compris dans les modeles

# Armes de base de Nightreign, sous leur propre ID (libre dans Elden Ring) : arme d'Elden Ring dont elles reprennent les
# degats et le renforcement, accordes aux ennemis du jeu. Modele, icone, caracteristiques, poids, competence, coups
# speciaux et absence de prerequis viennent de Nightreign.
WEAPONS = {
    3750000: 3000000, 30750000: 30000000, 18750000: 18000000, 32750000: 32290000, 41750000: 41000000, 1750000: 1000000,
    23750000: 23040000, 21750000: 21000000, 33750000: 33000000, 9750000: 9000000, 5750000: 5020000, 11750000: 11000000,
}
DAGGER = 1056                  # SwordArtsParam ; ses animations sont en 600 + 257 (voir skills.py)
SHIELDS = (30750000, 32750000)
CLAWS = 21750000       # degats surtout magiques, lies a la foi
CLAWS_CORRECT = 9500100  # ligne AttackElementCorrectParam ajoutee : la foi compte pour les degats magiques
# Attaques propres au heros, ajoutees par moveset.py : arme -> (categorie d'animations, table des coups).
MOVES = {3750000: (270, 350), 18750000: (271, 1850), 1750000: (273, 150), 23750000: (274, 2350), 21750000: (275, 2150),
         9750000: (277, 950), 5750000: (279, 550), 11750000: (280, 1150)}
BOW = 41750000
CRITICAL = range(500, 600)     # coups critiques : attaque dans le dos, riposte, ennemi dont la posture est brisee
COPY = [(16, 4), (36, 16), (412, 4), (188, 4)]        # poids, caracteristiques, modele et icone
GUARD = [(52, 16), (392, 4), (216, 2)]                # reductions de degats et stabilite
ORIGIN = [*range(96, 160, 4), *range(592, 632, 4)]   # arme d'origine de chaque niveau de renforcement

CUTS = [*range(12, 16, 2), *range(196, 204, 2), 304]     # resistances (u16)
RATES = [16, 20, *range(228, 256, 4), 284]               # poise, stabilite et reductions de degats (f32)

def outfit(prot, nr, n, h):
    row = prot.add(ARMOR + 10000 * (n - 1), 660100)
    src = nr.rows[5000100 + 1000 * (n - 1)]
    assert struct.unpack_from("<H", src, 164)[0] == h["model"], "tenue de Nightreign inattendue"
    for o in CUTS: row[o:o + 2] = src[o:o + 2]
    for o in RATES: row[o:o + 4] = src[o:o + 4]
    struct.pack_into("<f", row, 36, h["weight"]); struct.pack_into("<H", row, 164, h["model"])
    row[FLAGS] = bytes(max(v) for v in zip(*(prot.rows[i][FLAGS] for i in HIDE)))
    for i in HANDS: row[FLAGS.start + i] = 1

def beast(prot, hero):
    """Tenue de la bete de l'Executeur (modele fait par beast.py), portee pendant sa technique ultime : tete, corps, bras, jambes."""
    for k, naked in enumerate((10000, None, 10200, 10300)):
        row = prot.rows[BEAST + 100 * k] = bytearray(prot.rows[naked or ARMOR + 10000 * (hero - 1)])
        if naked is None: struct.pack_into("<H", row, 164, BEAST_MODEL)

TIPS = {6303: 335, 7303: 336}       # bout des griffes de la Revenante : points du corps ajoutes par skills.py (CLAW_TIPS)

def criticals(er, nr, effects):
    """Coups critiques des arcs. Elden Ring les leur interdit : sa table n'a que des lignes vides, remplacees par celles de Nightreign."""
    table, = struct.unpack_from("<i", nr[2].rows[BOW], 4); count = 0
    for i, r in nr[0].rows.items():
        kind, hit = struct.unpack_from("<2i", r)
        source, = struct.unpack_from("<i", r, 12)
        if kind == table and hit in CRITICAL and r[8] == 1 and source in nr[1].rows:      # quelques renvois sont morts dans Nightreign
            er[0].rows[i] = bytearray(r); attack(source, er[1].rows[100000 + hit // 10 * 10], er, nr, effects); count += 1
    assert count >= 9, f"{count} coups critiques pour les arcs"

def attack(n, model, er, nr, effects):
    """Reprend une ligne d'AtkParam_Pc de Nightreign ; `model` donne les champs propres a Elden Ring."""
    src = nr[1].rows[n]; new = er[1].rows[n] = bytearray(src[:len(model)])
    new[79] = model[79]; new[129] &= 0x7F; new[394] &= 0xEF        # champs ou drapeaux propres a chaque jeu
    new[438:446] = model[438:446]; new[454:456] = model[454:456]
    for o in range(24, 44, 4):
        if struct.unpack_from("<i", new, o)[0] not in effects: struct.pack_into("<i", new, o, -1)
    for o in range(44, 60, 2): v, = struct.unpack_from("<h", new, o); struct.pack_into("<h", new, o, TIPS.get(v, v)); assert v < 1000 or v in TIPS or v >= 10000, (n, v)

def moves(table, er, nr, effects):
    """Copie la table des coups d'un heros. `er` et `nr` : BehaviorParam_PC et AtkParam_Pc. Les coups absents de la table
    sont cherches par le jeu dans celle de la categorie d'arme (350 -> 300)."""
    base = table // 100 * 100
    read = lambda r: struct.unpack_from("<2iBBhi", r)                  # table, coup, nature, cible, -, attaque
    common = {read(r)[1]: read(r)[5] for r in er[0].rows.values() if read(r)[0] == base and read(r)[3] == 0 and read(r)[5] in er[1].rows}
    assert not any(read(r)[0] == table for r in er[0].rows.values()), f"table {table} deja utilisee"
    for i, r in nr[0].rows.items():
        if read(r)[0] != table or read(r)[5] not in nr[1].rows: continue      # quelques renvois sont morts dans Nightreign
        assert i not in er[0].rows and read(r)[3] == 0
        er[0].rows[i] = bytearray(r)
        hit = read(r)[5]
        if hit not in er[1].rows: attack(hit, er[1].rows[common.get(read(r)[1], common[0])], er, nr, effects)

# objets de competence joints a l'arme : {arme: (ligne libre de WepAbsorpPosParam, {morceau: point du corps})}, voir convert.GRAFTS
HELD = {3750000: (3, {1: 450, 2: 451}), 41750000: (4, {1: 21, 2: 21, 3: 470}), 1750000: (5, {2: 21, 3: 20}), 23750000: (6, {1: 20}),
        33750000: (7, {1: 453}), 9750000: (8, {2: 2454}), 5750000: (9, {2: 454}), 11750000: (10, {1: 20}), 21750000: (11, {2: 454})}

def weapon(new, old, er, nr):
    """`er` et `nr` : tables EquipParamWeapon, SwordArtsParam, WepAbsorpPosParam, AttackElementCorrectParam de chaque jeu."""
    assert not any(new <= k < new + 10000 for k in er[0].rows), f"arme {new} : ID deja utilise"
    known = {struct.unpack_from("<iH", bytes(r[4:8] + r[238:240])) for r in er[0].rows.values()}   # (coups, coups speciaux)
    row, src = er[0].add(new, old), nr[0].rows[new]
    for o, size in COPY + GUARD * (new in SHIELDS): row[o:o + size] = src[o:o + size]
    row[242:246], row[405] = bytes(4), 0                               # aucun prerequis
    for o in ORIGIN: struct.pack_into("<i", row, o, new)
    row[265] |= 0x80; row[577] = 0                                     # competence fixe, comme dans Nightreign
    art, = struct.unpack_from("<i", src, 408)
    if art == DAGGER and art not in er[1].rows:                         # Dague magique : absente d'Elden Ring, sur le modele de la Lame sacree
        r = er[1].add(art, 119); assert all(x[24:26] != struct.pack("<H", 257) for x in er[1].rows.values()); struct.pack_into("<H", r, 24, 257)
    if art in er[1].rows: struct.pack_into("<i", row, 408, art)
    if new in MOVES: struct.pack_into("<i", row, 4, MOVES[new][1]); struct.pack_into("<H", row, 238, MOVES[new][0])
    elif struct.unpack_from("<iH", bytes(src[4:8] + src[238:240])) in known: row[4:8], row[238:240] = src[4:8], src[238:240]
    if new == BOW:                                                     # tirs et coups critiques d'Oeil percant ; degats des fleches : ceux des arcs
        struct.pack_into("<H", row, 238, 272); row[265] |= src[265] & 0x10
    grip, = struct.unpack_from("<i", src, 372)                         # points d'attache sur le corps
    if grip not in er[2].rows:
        r = er[2].add(grip, 410); r[:] = nr[2].rows[grip]
        struct.pack_into("<h", r, 6, 0); struct.pack_into("<2h", r, 84, -1, -1)   # champs inutilises de Nightreign
    if new in HELD:
        line, parts = HELD[new]; assert line not in {struct.unpack_from("<i", r, 372)[0] for r in er[0].rows.values()}
        r = er[2].rows[line]; r[:] = er[2].rows[grip]; grip = line
        for k, point in parts.items(): struct.pack_into("<5h", r, 8 + 10 * k, *[point] * 5); struct.pack_into("<h", r, 52 + 2 * k, point); r[48 + k] = 1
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
    assert (out / "chr/c0000.behbnd.dcx").exists(), "lancer moveset.py d'abord"
    hits = ("BehaviorParam_PC", "AtkParam_Pc")
    er_hits, nr_hits = ([reg.Param(find(fs, k)[2]) for k in hits] for fs in (files, source))
    effects = set(reg.Param(find(files, "SpEffectParam")[2]).rows)
    for _, table in MOVES.values(): moves(table, er_hits, nr_hits, effects)
    criticals(er_hits, nr_hits + nr_arms[:1], effects)
    for new, old in WEAPONS.items():
        weapon(new, old, er_arms, nr_arms)
        assert (out / f"parts/wp_a_{struct.unpack_from('<H', er_arms[0].rows[new], 188)[0]}.partsbnd.dcx").exists(), f"arme {new} non convertie"
    pictures = (out / "menu/04_200_chrmake_basechrselect.gfx").exists()
    chara(init.add(97000, 3000), 4, heroes[4])                                  # double de la Duchesse : la DLL y ecrit son equipement
    # liste « Origine » : le jeu y cache deux classes d'Elden Ring (lignes 100210 et 100211) mais les compte pour placer le curseur : tout ce qui
    # les suit est decale de deux, et la derniere classe le fait planter. La liste a donc sa propre serie de lignes, sans ces deux-la ; celle du jeu,
    # qui lui sert aussi a ecrire le nom de la classe choisie, est seulement completee.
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
    for k, t in zip(names + arms + hits, tables + er_arms + er_hits): find(files, k)[2] = t.pack()
    reg.write(out / "regulation.bin", dcx, head, files)
    assert reg.read(out / "regulation.bin", "er")[2] == files, "regulation.bin relu different"

def short(text, lang):
    """Premieres phrases de la presentation, en trois lignes au plus."""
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
        arms = {11: {}, 25: {}, 42: {}, 43: {}}                                       # noms et descriptions des armes
        for f in (root / f"_work/nr/msg/{lang}").glob("item*.dcx"):
            for i, _, d in read_bnd(a.undcx(undo, f.read_bytes()))[1]:
                i = {426: 11, 428: 25}.get(i, i)                         # textes du DLC de Nightreign
                if i in arms: arms[i] |= {k: v for k, v in reg.fmg_read(d).items() if (k in WEAPONS if i < 40 else k == DAGGER) and v}
        assert all(set(v) == (set(WEAPONS) if i < 40 else {DAGGER}) for i, v in arms.items()), f"{lang} : textes d'armes manquants"
        name = {n: src[288049 + n] for n in heroes}
        family = [re.sub(r"<[^>]*>", "", src[k]).strip() for k in (332002, 332001, 332003)]   # Helen, Frederick, Sebastian
        spirits = {270000 + 1000 * k + level: v for k, v in enumerate(family) for level in range(11)}
        spell = lambda text, key: re.sub(r"<\?keyicon@\d+\?>\s*", f"<?keyicon@{key}?> ", text)              # touches d'Elden Ring : R1, R2, L1, L2
        spirits |= {274000 + k: spell(src[n], 22 + k) for k, n in enumerate((332002, 332001, 332003, 332004))}       # affiches par la DLL
        full = {n: src[story[n]] for n in heroes}
        for file, want in (("menu_dlc02", {200: [(MENU_NAME, name), (TEXT, name)], 201: [(TEXT, {n: short(t, lang) for n, t in full.items()})]}),
                           ("item_dlc02", {12: name, 18: {904027000 + k: v for k, v in enumerate(family)}, 22: name, 26: full, 46: spirits, **arms})):
            raw = (folder / f"{file}.msgbnd.dcx").read_bytes()
            head, files = read_bnd(a.undcx(undo, raw))
            for f in files:
                if f[0] not in want: continue
                t = reg.fmg_read(f[2])
                add = ({b + heroes[n]["slot"]: v for b, d in want[f[0]] for n, v in d.items()} if file[0] == "m"
                       else want[f[0]] if f[0] in arms or f[0] in (18, 46) else {ARMOR + 10000 * (n - 1): v for n, v in want[f[0]].items()})
                assert not any(t.get(k) for k in add), f"{lang} {file} : texte deja utilise"
                f[2] = reg.fmg_write(f[2], t | add)
                assert reg.fmg_read(f[2]) == t | add
            dest = root / f"mod/msg/{lang}/{file}.msgbnd.dcx"
            dest.parent.mkdir(parents=True, exist_ok=True)
            packed = dcx(raw, write_bnd(head, files))
            assert read_bnd(a.undcx(undo, packed))[1] == files, "textes relus differents"
            dest.write_bytes(packed)
        return f"{lang} : " + ", ".join(f"{name[n]} | {short(full[n], lang)!r}" for n in heroes)
    with ThreadPoolExecutor(4) as pool: return list(pool.map(one, sorted((root / "_work/er/msg").iterdir())))

def main():
    er, nr, root = map(Path, sys.argv[1:4])
    heroes = {n: h for n, h in HEROES.items() if (root / f"mod/parts/bd_m_{h['model']}.partsbnd.dcx").exists()}
    assert heroes, "aucune tenue convertie dans mod/parts"
    files = reg.read(nr / "regulation.bin", "nr")[2]
    hero = reg.Param(next(f[2] for f in files if f[1].endswith("HeroParam.param")))
    story = {n: struct.unpack_from("<i", hero.rows[n], 52)[0] for n in heroes}
    params(er, nr, root / "mod", heroes)
    lines = texts(er, root, heroes, story)
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"{len(heroes)} classe(s) ajoutee(s), {len(lines)} langues", *lines, sep="\n")

if __name__ == "__main__":
    main()
