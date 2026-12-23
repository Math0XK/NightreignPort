"""Donnees des competences de Nightreign : attaques, projectiles, effets de statut et effets visuels.

Les animations designent une attaque par un numero (6xxx pour une competence, 7xxx pour une technique ultime) que le jeu
traduit en ligne de BehaviorParam_PC. Elden Ring se sert deja de 6xxx et 7xxx : les notres deviennent 8xxx et 9xxx.
"""
import struct
from pathlib import Path
import analyze as a
import fxr
import regulation as reg
from convert import read_bnd, write_bnd

leaf = lambda p: p.replace("\\", "/").rsplit("/", 1)[-1]
judge = lambda j: j + 2000 if 6000 <= j < 8000 else j           # numero vu par les animations
row_of = lambda j: j // 1000 * 100000000 + j % 1000             # ligne de BehaviorParam_PC, table 0
atk_id = lambda i: i + 200000000 if 600000000 <= i < 800000000 else i
get = lambda r, o: struct.unpack_from("<i", r, o)[0]

# colonnes qui designent une autre table
EFFECT_TO_EFFECT, EFFECT_TO_VFX = (292, 296, 300, 372), (368, 396, 400, 404, 408, 412, 416)
BULLET_TO_EFFECT, BULLET_TO_BULLET, BULLET_TO_SFX = (108, 112, 116, 120, 124), (104, 172), (4, 8, 12)
ATK_TO_EFFECT, ATK_TO_BULLET = (24, 28, 32, 36, 40), (144, 148)
SFX_EVENTS = (96, 110, 114, 115, 116, 117, 118, 119, 120, 121, 123)
# champs de SpEffectParam dont le sens differe d'un jeu a l'autre : valeur neutre d'Elden Ring
EFFECT_NEUTRAL = ((120, 136), (140, 148), (192, 200), (260, 264), (280, 284), (472, 476), (488, 496), (576, 600), (608, 628), (680, 692), (908, 912))

# Nightreign tient les objets des competences dans trois emplacements d'arme de plus (points d'accroche 5xxx, 6xxx, 7xxx). Ici ce
# sont des morceaux de l'arme droite, le morceau n repondant a 10000 + 1000 n : {personnage: {emplacement: morceau}} (voir convert.GRAFTS)
SLOTS = {1: {5: 1, 6: 2}, 3: {5: 1, 6: 2, 7: 3}, 4: {5: 2, 6: 3}, 5: {6: 1}, 7: {5: 1}, 8: {5: 2}, 9: {6: 2}, 10: {6: 1}}
HAND = {5: 21, 6: 20, 7: 21}                                   # objet sans place dans l'arme : la main du personnage

def scale(r, factor, plus=0):
    """Multiplicateurs de degats d'une ligne d'AtkParam : physique, magie, feu, foudre, sacre."""
    for o in (62, 64, 66, 68, 390): struct.pack_into("<H", r, o, int(struct.unpack_from("<H", r, o)[0] * factor + plus))

def limb(hero, code):
    """Point d'accroche d'Elden Ring pour celui, de Nightreign, d'un objet de competence."""
    if not 5000 <= code < 8000: return code
    slot, part = code // 1000, SLOTS.get(hero, {}).get(code // 1000)
    return 10000 + 1000 * part + code % 1000 if part else HAND[slot]

def owner(i):
    """Personnage auquel appartient une ligne d'attaque de Nightreign."""
    return i % 1000 // 50 + 1 if 600000000 <= i < 800000000 else 6

class Vfx:
    """SpEffectVfxParam : le nom des lignes n'y suit pas la regle des autres tables, on garde l'en-tete tel quel."""
    def __init__(self, d):
        n, = struct.unpack_from("<H", d, 10); t = [struct.unpack_from("<i4xqq", d, 0x40 + 24 * k) for k in range(n)]
        self.d, self.size = d, t[1][1] - t[0][1]
        self.rows = {i: bytearray(d[p:p + self.size]) for i, p, _ in t}
        self.end, self.names = t[-1][1] + self.size, {i: q for i, _, q in t}; self.name = t[0][2]
    def pack(self):
        d, ids = self.d, sorted(self.rows); start = 0x40 + 24 * len(ids); body = b"".join(bytes(self.rows[i]) for i in ids)
        shift = start + len(body) - self.end; pad = -shift % 8; shift += pad
        head = bytearray(d[:0x40]); struct.pack_into("<I", head, 0, struct.unpack_from("<I", d, 0)[0] + shift); struct.pack_into("<H", head, 10, len(ids))
        struct.pack_into("<q", head, 0x10, struct.unpack_from("<q", d, 0x10)[0] + shift); struct.pack_into("<q", head, 0x30, start)
        table = b"".join(struct.pack("<i4xqq", i, start + k * self.size, self.names.get(i, self.name) + shift) for k, i in enumerate(ids))
        return bytes(head) + table + body + bytes(pad) + d[self.end:]

# effets propres au mod, lus par nightfarer.lua
BASE, ARMOR, BEAST = 9700000, 9500100, 9690000
BEAST_VIEW = 1500                                               # ligne de LockCamParam reprise de Nightreign : 8,8 m derriere, 2,2 m de haut
BEAST_POINTS = {n: 320 + k for k, n in enumerate((1, 2, 10, 11, 12, 13, 15, 16, 17, 30, 32, 91, 220, 235, 960))}   # points d'accroche de la bete : numeros libres du corps
BEAST_ANIMS = (670000, 670010)                                  # Executeur : rugissement, puis attente
COOLDOWN = (8, 13.5, 10, 12, 12, 0, 0, 0, 12, 14)             # secondes (HeroParam de Nightreign)

ATTACK = (56, 60, 64, 68, 476)                                 # multiplicateurs d'attaque de SpEffectParam
COCKTAILS = (8000, 8001, 8002, 8003, 8010, 8011, 8012, 8013, 8014, 8015, 8020, 8021, 8022, 8023); COCKTAIL_POWER = 4
# Icones d'etat ajoutees par portraits.py : competence (vive, puis grisee), technique ultime, elements absorbes
SKILL_ICON, WAIT_ICON, ULT_ICON, ELEMENT_ICONS = 20800, 20810, 20820, (20831, 20832, 20833, 20834)
GROUPS = (180, 166, 167, 168, 172)    # spCategory ou un effet remplace l'autre (seuls 100 a 174 et 180 le font), libres : competence, ultime, elements
# effets de Nightreign que le script applique lui-meme
SCRIPT_EFFECTS = (701530, 701535, 704011, 704300, 706000, 706001, 706002, 706003, 706010, 706011, 603060, 603061, 707051, 707060, 709000, 709001, 709002,
                  709010, 709011, 709020, 709021, 709055, 709071, 709100, 709300, 705000, 705010, 705050)

TABLES = {"BehaviorParam_PC": reg.Param, "AtkParam_Pc": reg.Param, "Bullet": reg.Param, "SpEffectParam": reg.Param, "SpEffectVfxParam": Vfx}

class Port:
    sfx_events, hero = SFX_EVENTS, 0                           # hero : personnage dont on convertit les animations
    def __init__(self, er_files, nr_files, known_sfx, nr_sfx):
        find = lambda fs, k: next(f for f in fs if leaf(f[1]) == k + ".param")
        self.all, self.nr_files = er_files, nr_files; self.files = {k: find(er_files, k) for k in TABLES}
        self.er = {k: c(self.files[k][2]) for k, c in TABLES.items()}; self.nr = {k: c(find(nr_files, k)[2]) for k, c in TABLES.items()}
        for k, t in self.er.items():
            assert t.pack() == self.files[k][2], f"{k} : table non reproduite a l'identique"
        self.known_sfx, self.nr_sfx, self.sfx, self.lost, self.added = known_sfx, nr_sfx, set(), set(), {k: 0 for k in TABLES}

    def _new(self, table, old, new):
        """Vrai s'il faut creer la ligne `new` a partir de `old`."""
        if new in self.er[table].rows: return False
        if old not in self.nr[table].rows: self.lost.add((table, old)); return False
        self.added[table] += 1; return True

    def effect(self, i):
        if i <= 0 or not self._new("SpEffectParam", i, i): return i in self.er["SpEffectParam"].rows
        rows = self.er["SpEffectParam"].rows; src, model = self.nr["SpEffectParam"].rows[i], rows[0]
        r = rows[i] = bytearray(src[:len(model)])
        for a_, b in EFFECT_NEUTRAL: r[a_:b] = model[a_:b]
        r[850] &= 0xBF
        for o in EFFECT_TO_EFFECT:
            if get(r, o) > 0 and not self.effect(get(r, o)): struct.pack_into("<i", r, o, -1)
        for o in EFFECT_TO_VFX: self.vfx(get(r, o))
        return True

    def vfx(self, i):
        if i <= 0 or i not in self.nr["SpEffectVfxParam"].rows or not self._new("SpEffectVfxParam", i, i): return
        rows = self.er["SpEffectVfxParam"].rows; r = rows[i] = bytearray(self.nr["SpEffectVfxParam"].rows[i]); r[150:156] = rows[0][150:156]
        for o in range(0, 24, 4): self.effect_file(get(r, o))

    def bullet(self, i):
        if i <= 0 or not self._new("Bullet", i, i): return
        r = self.er["Bullet"].rows[i] = bytearray(self.nr["Bullet"].rows[i][:self.er["Bullet"].size]); r[140:144] = bytes(4)
        if get(r, 0) > 0: struct.pack_into("<i", r, 0, self.attack(get(r, 0)))
        for o in BULLET_TO_EFFECT:
            if get(r, o) > 0 and not self.effect(get(r, o)): struct.pack_into("<i", r, o, -1)
        for o in BULLET_TO_BULLET: self.bullet(get(r, o))
        for o in BULLET_TO_SFX: self.effect_file(get(r, o))

    def attack(self, i):
        new = atk_id(i)
        if i not in self.nr["AtkParam_Pc"].rows: self.lost.add(("AtkParam_Pc", i)); return 0
        if self._new("AtkParam_Pc", i, new):
            rows = self.er["AtkParam_Pc"].rows; model = rows[600000010]      # une attaque de competence d'Elden Ring
            r = rows[new] = bytearray(self.nr["AtkParam_Pc"].rows[i][:len(model)])
            r[79] = model[79]; r[129] &= 0x7F; r[394] &= 0xEF; r[438:446] = model[438:446]; r[454:456] = model[454:456]
            struct.pack_into("<8h", r, 44, *(limb(owner(i), v) for v in struct.unpack_from("<8h", r, 44)))
            for o in ATK_TO_EFFECT:
                if get(r, o) > 0 and not self.effect(get(r, o)): struct.pack_into("<i", r, o, -1)
            for o in ATK_TO_BULLET: self.bullet(get(r, o))
        return new

    def behaviour(self, j):
        """Numero d'attaque d'une animation de Nightreign -> numero a y ecrire, ou None."""
        old, new = row_of(j), row_of(judge(j))
        if old not in self.nr["BehaviorParam_PC"].rows: self.lost.add(("BehaviorParam_PC", old)); return None
        if self._new("BehaviorParam_PC", old, new):
            r = self.er["BehaviorParam_PC"].rows[new] = bytearray(self.nr["BehaviorParam_PC"].rows[old]); ref = get(r, 12)
            if r[9] == 0: struct.pack_into("<i", r, 12, self.attack(ref))
            elif r[9] == 1: self.bullet(ref)
            else: self.effect(ref)
        return judge(j)

    def hook(self, t):
        """Grappin : Nightreign demande au moteur ce que la chaine a touche. Ici un projectile invisible la suit et se change, contre un
        decor, en celui qui previent le script (40000019, voir markers)."""
        self.bullet(40000018); rows = self.er["Bullet"].rows; r = rows[97000050] = bytearray(rows[10170000])     # une fleche d'Elden Ring
        struct.pack_into("<4i", r, 0, -1, -1, -1, -1); struct.pack_into("<2f", r, 16, 0.32, 21.0); struct.pack_into("<3f", r, 28, 0, 0, 0)
        struct.pack_into("<3f", r, 40, 70.0, 0.0, 0.0); struct.pack_into("<2f", r, 52, 70.0, 70.0); struct.pack_into("<i", r, 104, 40000019)
        struct.pack_into("<5i", r, 108, -1, -1, -1, -1, -1)
        b = self.er["BehaviorParam_PC"].rows; assert row_of(8019) not in b
        n = b[row_of(8019)] = bytearray(b[2100]); struct.pack_into("<i", n, 12, 97000050); assert n[9] == 1
        for anim in (500000, 505000): t.add(anim, 0.17, 0.27, 2, struct.pack("<8i", 220, 0, 8019, 0, 16711680, 0, 0, 0))

    def arrows(self):
        """Tirs de l'arc d'Oeil percant : pour chaque fleche d'Elden Ring, un projectile par sorte de tir, avec le vol et la puissance de
        Nightreign (la fleche ordinaire y sert de modele) ; degats de base et effets restent ceux de la fleche."""
        nb, nu, na = (self.nr[t].rows for t in ("BehaviorParam_PC", "Bullet", "AtkParam_Pc"))
        eb, eu, ea = (self.er[t].rows for t in ("BehaviorParam_PC", "Bullet", "AtkParam_Pc"))
        kinds = [j for j in range(200) if 105000000 + j in nb and nb[105000000 + j][9] == 1]; n = 0; assert len(kinds) >= 12
        weapons = reg.Param(next(f for f in self.all if leaf(f[1]) == "EquipParamWeapon.param")[2]).rows
        for v in sorted({struct.unpack_from("<i", weapons[w], 4)[0] for w in weapons if 50000000 <= w < 52000000}):
            base = 100000300 + v * 1000
            if base not in eb or eb[base][9] != 1: continue
            shot, = struct.unpack_from("<i", eb[base], 12); hit, = struct.unpack_from("<i", eu[shot], 0)
            for j in kinds:
                model = nu[struct.unpack_from("<i", nb[105000000 + j], 12)[0]]; new = 97100000 + n; n += 1; row = 100000600 + v * 1000 + j
                assert row not in eb and new not in eu and new not in ea
                r = eu[new] = bytearray(eu[shot])
                for a, b in ((16, 36), (40, 64)): r[a:b] = model[a:b]
                r[24:28] = eu[shot][24:28]
                if hit in ea:
                    struct.pack_into("<i", r, 0, new); q = ea[new] = bytearray(ea[hit])
                    scale(q, struct.unpack_from("<H", na[struct.unpack_from("<i", model, 0)[0]], 62)[0] / 100)
                q = eb[row] = bytearray(eb[base]); struct.pack_into("<i", q, 4, 600 + j); struct.pack_into("<i", q, 12, new)
        print(n, "tirs a l'arc")

    def cocktail(self, k, spell):
        """[(rang dans le sort, type d'evenement, parametres)] de ce que lance un cocktail."""
        out = []
        for slot, i in enumerate(struct.unpack_from("<4i", spell, 104)):
            if i <= 0 or slot == 3: continue
            before = set(self.er["AtkParam_Pc"].rows); j = 8900 + 3 * k + slot; row = row_of(j)
            if i in self.nr["Bullet"].rows: self.bullet(i); kind = 1
            elif i in self.nr["SpEffectParam"].rows: self.effect(i); out.append((slot, 67, struct.pack("<i", i))); continue
            else: i = self.attack(i); kind = 0
            for new in set(self.er["AtkParam_Pc"].rows) - before:      # degats calcules sur le baton : comme un sort et non un coup
                r = self.er["AtkParam_Pc"].rows[new]; scale(r, COCKTAIL_POWER)
            assert row not in self.er["BehaviorParam_PC"].rows; self.added["BehaviorParam_PC"] += 1
            r = self.er["BehaviorParam_PC"].rows[row] = bytearray(self.nr["BehaviorParam_PC"].rows[row_of(7300)]); r[9] = kind; struct.pack_into("<i", r, 12, i)
            out.append((slot, 2 if kind else 1, j))
        return out

    def shot(self, k, bullet, model=None, effects=(), **fields):
        """Effet BASE+520+k : tire `bullet` depuis le joueur. Avec `model`, le projectile est cree : invisible, il porte des effets aux allies
        proches ou a l'ennemi vise."""
        er = {t: self.er[t].rows for t in ("Bullet", "SpEffectParam", "BehaviorParam_PC")}
        if model:
            r = er["Bullet"][bullet] = bytearray(er["Bullet"][model])
            struct.pack_into("<3i", r, 4, -1, -1, -1); struct.pack_into("<5i", r, 108, *(list(effects) + [-1] * 5)[:5])
            for i in effects: assert i in er["SpEffectParam"] or self.effect(i), i
            for name, v in fields.items(): struct.pack_into("<" + name[0], r, int(name[1:]), v)
        b = er["BehaviorParam_PC"][97001 + k] = bytearray(er["BehaviorParam_PC"][2100]); struct.pack_into("<i", b, 12, bullet)
        e = er["SpEffectParam"][BASE + 520 + k] = bytearray(er["SpEffectParam"][1601])
        struct.pack_into("<i", e, 152, 97001 + k); struct.pack_into("<i", e, 296, -1)

    def shots(self):
        self.bullet(40000018)
        self.shot(0, 97000010, 40000018, [708000, 708020], i104=-1)              # Analyse : l'ennemi attaque moins et subit plus
        self.shot(1, 97000020, 10660000, [708031, 708041], i0=-1)                # Analyse, mode soutien (portee du Serment dore)
        self.shot(2, 97000030, 10660000, [BASE + 362], i0=-1)                    # Confluence : une technique ultime eveille celle de la Fossoyeuse
        self.shot(3, 97000040, 10660000, [705010, BASE + 331], i0=-1)            # Marche immortelle : les allies ne peuvent plus mourir
        self.shot(4, 20000951)                                                   # spectres de Rosus, a defaut d'un second esprit

    def family(self):
        """Revenante : Helen, Frederick et Sebastian sont des cendres d'esprit, avec les creatures d'Elden Ring correspondantes."""
        find = lambda k: next(f for f in self.all if leaf(f[1]) == k + ".param")
        npc, buddy, stone, goods = (reg.Param(find(k)[2]) for k in ("NpcParam", "BuddyParam", "BuddyStoneParam", "EquipParamGoods"))
        # ce qui distingue une cendre d'esprit de l'ennemi dont elle vient : valeur la plus frequente
        spirits = {get(r, 8) for r in buddy.rows.values()}; pairs = [(npc.rows[i], npc.rows[i - 100000000]) for i in spirits if i > 100000000 and i in npc.rows and i - 100000000 in npc.rows]
        change = {}
        for o in range(npc.size):
            values = [a_[o] for a_, b in pairs if a_[o] != b[o]]
            if len(values) > 0.6 * len(pairs):
                v = max(set(values), key=values.count)
                if values.count(v) > 0.6 * len(pairs): change[o] = v
        for k, (source, target, dx, dz) in enumerate(((None, 137030000, 2.0, 1.0), (43400000, 143400000, -3.0, 1.5), (None, 135004000, 1.0, 2.0))):
            if source:
                r = npc.rows[target] = bytearray(npc.rows[source])
                for o, v in change.items(): r[o] = v
            row = buddy.rows[27000000 + 100000 * k] = bytearray(buddy.rows[22000000])
            n = 270000 + 1000 * k                         # l'objet, l'effet et l'esprit doivent porter le meme numero
            struct.pack_into("<3i", row, 4, n, target, target if not source else source); struct.pack_into("<3f", row, 24, dx, dz, 0.0)
            for t in (goods.rows, self.er["SpEffectParam"].rows): assert n not in t; t[n] = bytearray(t[220000])
            struct.pack_into("<i", goods.rows[n], 4, n)
        # les steles d'invocation portent plus loin et ne demandent plus d'etre pres d'un lieu precis
        for i, r in stone.rows.items():
            if i: struct.pack_into("<i", r, 0, 1); struct.pack_into("<i", r, 8, 0); struct.pack_into("<h", r, 28, 999); struct.pack_into("<i", r, 32, 0)
        for k, t in (("NpcParam", npc), ("BuddyParam", buddy), ("BuddyStoneParam", stone), ("EquipParamGoods", goods)): find(k)[2] = t.pack()

    def point(self, code): return limb(self.hero, code)

    def effect_file(self, i):
        """Vrai si l'effet visuel existe ou existera dans Elden Ring."""
        if i <= 0: return True
        if i in self.known_sfx or i in self.sfx: return True
        if i not in self.nr_sfx: self.lost.add(("fxr", i)); return False
        self.sfx.add(i); return True

    def markers(self):
        """Effets muets qui disent au script qui est le personnage, si la competence recharge et si un coup a porte."""
        rows = self.er["SpEffectParam"].rows; assert not any(BASE <= i < BASE + 1000 for i in rows)
        self.effect(700500); model = rows[700500]                      # un effet permanent sans aucune action
        def add(k, seconds=-1.0, source=model, **fields):
            """Champs : f<position>=reel, i<position>=entier."""
            assert BASE + k not in rows
            r = rows[BASE + k] = bytearray(source); struct.pack_into("<f", r, 8, seconds)
            for name, v in fields.items(): struct.pack_into("<" + name[0], r, int(name[1:]), v)
            return r
        assert not any(struct.unpack_from("<H", r, 318)[0] in GROUPS for r in rows.values())
        group = lambda r, k: struct.pack_into("<H", r, 318, GROUPS[k])
        power = lambda x: {f"f{o}": float(x) for o in ATTACK}
        for n, cd in enumerate(COOLDOWN, 1):
            add(n); group(add(100 + n, float(cd or 1), i0=WAIT_ICON + n), 0); group(add(110 + n, i0=SKILL_ICON + n), 0); group(add(210 + n, i0=ULT_ICON + n), 1)
        for k in range(5): group(add(202 + k, 0.1), k)                                              # effacent l'icone de leur groupe
        add(301, 0.15)
        r = add(300, source=rows[320800]); struct.pack_into("<i", r, 0, -1); struct.pack_into("<if", r, 372, BASE + 301, 0)
        struct.pack_into("<i", r, 376, 1); struct.pack_into("<f", r, 8, struct.unpack_from("<f", rows[320800], 8)[0])
        for i in SCRIPT_EFFECTS: self.effect(i)
        # competences
        add(310, 0.5); struct.pack_into("<i", self.er["Bullet"].rows[40000019], 96, BASE + 310)    # grappin accroche
        for k in range(7): add(320 + k, 1.0, **power(k or 0.01))                                    # Repetition : coups a rejouer
        scale(self.er["AtkParam_Pc"].rows[800000150], 0, 75)
        for k in range(1, 6): add(390 + k, 4.0, i0=20422, **power(1 + 0.04 * k))                    # Transe : attaques enchainees
        # Aspects du Creuset : la tenue de la bete, deux fois plus de vie, 30 % des degats recus, ne meurt pas (707110 et 707115 de Nightreign)
        self.effect(707115); assert rows[707115][16:20] == struct.pack("<f", 2.0)
        r = add(370, 45.0, source=rows[707115], i0=20406, i368=BASE + 370, i372=-1, i396=-1, **{f"f{o}": 0.3 for o in (*range(28, 56, 4), 464)}); group(r, 2)
        views = next(f for f in self.all if leaf(f[1]) == "LockCamParam.param"); table = reg.Param(views[2]); assert BEAST_VIEW not in table.rows   # camera reculee
        table.rows[BEAST_VIEW] = bytearray(reg.Param(next(f for f in self.nr_files if leaf(f[1]) == "LockCamParam.param")[2]).rows[BEAST_VIEW][:table.size]); views[2] = table.pack()
        add(371, 0.0, f156=-100.0)                                                                  # sa vie est pleine quand elle apparait
        looks = self.er["SpEffectVfxParam"].rows; r = looks[BASE + 370] = bytearray(looks[21201000])            # comme les transformations d'Elden Ring
        struct.pack_into("<i", r, 32, BEAST); r[47] |= 1                                                        # tenue portee ; armes cachees
        for k, icon in enumerate(ELEMENT_ICONS, 1):
            for slot in range(3): group(add(400 + 10 * slot + k, i0=icon), 2 + slot)
        # Communion : le lien entre ennemis n'existe pas dans Elden Ring ; les ennemis lies subissent davantage de degats, et les coups soignent
        self.effect(708161); add(532, 0.0, f156=-3.0)
        for o in (*range(28, 56, 4), 464): struct.pack_into("<f", rows[708161], o, 1.25)
        # passifs : effet porte par l'armure, ou applique par le script
        add(330, 1.6, source=rows[705050], i368=-1, i396=-1); add(331, 0.0, f156=-50.0);                                                                 # Sixieme sens : soin
        add(380, 20.0, i0=20406, i184=12, **power(1.15))                                            # Tenacite
        passive = [0] * 11
        passive[3] = add(403 + 60, source=rows[311000], i0=-1) and BASE + 463                      # Vision d'aigle
        self.effect(703520); assert rows[703520][500:504] == struct.pack("<f", 0.5); passive[4] = 703520     # Pose grandiose : endurance
        passive[5] = 704300                                                                         # Hargne guerriere
        passive[6] = add(466, source=rows[350300], i0=-1, i780=BASE + 361) and BASE + 466; add(361, 0.3); add(362, 4.0)      # Necromancie : ennemi tue
        craft = add(469, source=rows[312300 if 312300 in rows else 322100], i0=-1); craft[312:316] = bytes(x | y for x, y in zip(rows[322100][312:316], rows[322200][312:316]))
        for o in ATTACK: struct.pack_into("<f", craft, o, 1.3)
        passive[9] = BASE + 469                                                                     # Artisanat
        file = next(f for f in self.all if leaf(f[1]) == "EquipParamProtector.param"); armor = reg.Param(file[2])
        for n in range(1, 11): struct.pack_into("<3i", armor.rows[ARMOR + 10000 * (n - 1)], 40, BASE + n, BASE + 300, passive[n] or -1)
        struct.pack_into("<3i", armor.rows[BEAST + 100], 40, BASE + 8, BASE + 300, -1)
        file[2] = armor.pack()

    def pack(self):
        for k, t in self.er.items(): self.files[k][2] = t.pack()

class Beast:
    """Ce dont se servent les animations de la bete (creature c0010) : attaques du corps, projectiles et points d'accroche. Dans Nightreign
    elle frappe avec ses propres degats, 96 pour le premier coup ; ici ils suivent l'arme du heros, dans le meme rapport qu'avec son katana."""
    sfx_events, KATANA, TABLE = SFX_EVENTS, 62, 100
    def __init__(self, port):
        self.port, self.judges = port, {}; find = lambda k: reg.Param(next(f for f in port.nr_files if leaf(f[1]) == k + ".param")[2]).rows
        self.moves = {get(r, 4): r for r in find("BehaviorParam").values() if get(r, 0) == self.TABLE}; self.hits = find("AtkParam_Npc")
        self.effect, self.effect_file = port.effect, port.effect_file
    def point(self, code): return BEAST_POINTS.get(code, code)

    def attack(self, i):
        if i not in self.hits or i < 10000: return -1
        new, rows = 880000000 + i, self.port.er["AtkParam_Pc"].rows
        if new not in rows:
            src = self.hits[i]; r = rows[new] = bytearray(rows[800000200])      # modele : un coup donne par le corps
            base = struct.unpack_from("<5H", src, 80)
            for a_, b in ((0, 62), (90, 92), (98, 100), (114, 115)): r[a_:b] = src[a_:b]                    # portee, points, garde, recul
            struct.pack_into("<4H", r, 62, *[round(base[0] / self.KATANA * 100)] * 4); struct.pack_into("<H", r, 390, round(base[0] / self.KATANA * 100)); struct.pack_into("<H", r, 70, 100)
            struct.pack_into("<5H", r, 80, 0, 0, 0, 0, 0); radius = struct.unpack_from("<4f", r, 0); points = struct.unpack_from("<8h", r, 44)
            struct.pack_into("<8h", r, 44, *(self.point(v) if radius[k % 4] else -1 for k, v in enumerate(points)))
            for o in ATK_TO_EFFECT:
                if get(r, o) > 0 and not self.effect(get(r, o)): struct.pack_into("<i", r, o, -1)
        return new

    def bullet(self, i):
        rows = self.port.er["Bullet"].rows; new = 97200000 + i
        if i <= 0 or i not in self.port.nr["Bullet"].rows: return -1
        if new not in rows:
            r = rows[new] = bytearray(self.port.nr["Bullet"].rows[i][:self.port.er["Bullet"].size]); r[140:144] = bytes(4)
            struct.pack_into("<i", r, 0, self.attack(get(r, 0)))
            for o in BULLET_TO_EFFECT:
                if get(r, o) > 0 and not self.effect(get(r, o)): struct.pack_into("<i", r, o, -1)
            for o in BULLET_TO_BULLET:
                if get(r, o) > 0: struct.pack_into("<i", r, o, self.bullet(get(r, o)))
            for o in BULLET_TO_SFX: self.effect_file(get(r, o))
        return new

    def behaviour(self, j):
        if j not in self.moves: return None
        if j not in self.judges:
            src = self.moves[j]; ref = (self.attack if src[9] == 0 else self.bullet)(get(src, 12)); assert src[9] < 2
            new, rows = 9900 + len(self.judges), self.port.er["BehaviorParam_PC"].rows
            if ref < 0: self.judges[j] = None
            else:
                assert row_of(new) not in rows; r = rows[row_of(new)] = bytearray(rows[2100]); r[9] = src[9]; struct.pack_into("<2i", r, 0, 0, new % 1000); struct.pack_into("<i", r, 12, ref)      # numero court, sinon le coup est ignore
                self.judges[j] = new
        return self.judges[j]

    def dress(self, t, anim):
        """Acheve une animation : ses projectiles partent des points de la bete, ses armes sont rangees."""
        for at, kind, p in t.events(anim):
            if kind == 2: struct.pack_into("<i", t.d, p, self.point(get(t.d, p)))
        t.remove(anim, {at for at, kind, _ in t.events(anim) if kind == 150}); t.add(anim, 0.0, 60.0, 150, struct.pack("<4i", BEAST_VIEW, 0, 0, 0))
        t.add(anim, 0.0, 60.0, 710, bytes((1, 1)) + bytes(14))

def effect_archive(port, er_binders, nr_files):
    """Archive d'effets : les FXR ajoutes, leurs listes, et les textures et modeles qu'Elden Ring n'a pas."""
    have = {leaf(f[1]).lower() for b in er_binders for f in b}
    todo, out = set(port.sfx), {}
    while todo:
        i = todo.pop(); name = f"f{i:09}.fxr"; new = fxr.convert(nr_files[name][2]); out[name] = new
        for sub in fxr.references(new):
            if sub > 0 and port.effect_file(sub) and sub in port.sfx and f"f{sub:09}.fxr" not in out: todo.add(sub)
        listing = nr_files[f"f{i:09}.ffxreslist"][2]; out[f"f{i:09}.ffxreslist"] = listing
        for line in listing.decode("ascii").split():
            stem = line.lower().rsplit(".", 1)[0]
            for n in (stem + ".tpf", stem + ".flver", stem + ".anibnd"):
                if n in nr_files and n not in have: out[n] = nr_files[n][2]
    folders = {"fxr": ("effect", 0), "tpf": ("tex", 100000), "flver": ("model", 200000), "anibnd": ("hkx", 300000), "ffxreslist": ("ResourceList", 400000)}
    files, count = [], {}
    for n in sorted(out, key=lambda n: (folders[n.rsplit(".", 1)[1]][1], n)):
        folder, first = folders[n.rsplit(".", 1)[1]]; k = count[folder] = count.get(folder, -1) + 1
        files.append([first + k, f"N:\\GR\\data\\INTERROOT_win64\\sfx\\{folder}\\{n}", out[n]])
    return files
