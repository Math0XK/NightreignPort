"""Data of Nightreign's skills: attacks, projectiles, status effects and visual effects.

Animations point to an attack with a number (6xxx for a skill, 7xxx for an ultimate art) that the game
turns into a BehaviorParam_PC row. Elden Ring already uses 6xxx and 7xxx: ours become 8xxx and 9xxx.
"""
import re
import struct
from pathlib import Path
import analyze as a
import flver
import fxr
import outfits
import regulation as reg
from classes import TIPS
from convert import SFX_MODELS, read_bnd, write_bnd
from moveset import BLADE, GLOW, SAFE, SHARED

leaf = lambda p: p.replace("\\", "/").rsplit("/", 1)[-1]
judge = lambda j: j + 2000 if 6000 <= j < 8000 else j           # number seen by the animations
row_of = lambda j: j // 1000 * 100000000 + j % 1000             # row of BehaviorParam_PC, table 0
atk_id = lambda i: i + 200000000 if 600000000 <= i < 800000000 else i
get = lambda r, o: struct.unpack_from("<i", r, o)[0]

# columns that point to another table
EFFECT_TO_EFFECT, EFFECT_TO_VFX = (292, 296, 300, 372), (368, 396, 400, 404, 408, 412, 416)
BULLET_TO_EFFECT, BULLET_TO_BULLET, BULLET_TO_SFX = (108, 112, 116, 120, 124), (104, 172), (4, 8, 12)
ATK_TO_EFFECT, ATK_TO_BULLET = (24, 28, 32, 36, 40), (144, 148)
SFX_EVENTS = (96, 110, 114, 115, 116, 117, 118, 119, 120, 121, 123)
# SpEffectParam fields whose meaning differs between the games: Elden Ring's neutral value
EFFECT_NEUTRAL = ((120, 136), (140, 148), (192, 200), (260, 264), (280, 284), (472, 476), (488, 496), (576, 600), (608, 628), (680, 692), (908, 912))

# Nightreign holds the skill objects in three extra weapon slots (attachment points 5xxx, 6xxx, 7xxx). Here they
# are pieces of the right weapon, piece n answering to 10000 + 1000 n: {character: {slot: piece}} (see convert.GRAFTS)
SLOTS = {1: {5: 1, 6: 2}, 3: {5: 1, 6: 2, 7: 3}, 4: {5: 2, 6: 3}, 5: {6: 1}, 7: {5: 1}, 8: {5: 2}, 9: {6: 2}, 10: {6: 1}}
HAND = {5: 21, 6: 20, 7: 21}                                   # object with no place in the weapon: the character's hand

def scale(r, factor, plus=0):
    """Damage multipliers of an AtkParam row: physical, magic, fire, lightning, holy."""
    for o in (62, 64, 66, 68, 390): struct.pack_into("<H", r, o, int(struct.unpack_from("<H", r, o)[0] * factor + plus))

# Nightreign's skills strike with a hidden weapon of each character; here the held weapon gives the strength.
# Nightreign's base damage, all elements together: (starting weapon, skill weapon, ultimate art weapon)
FORCE = {1: (80, 65, 410), 2: (78, 150, 110), 3: (45, 70, 280), 4: (55, 70, 70), 5: (100, 90, 360),
         6: (66, 40, 70), 7: (25, 25, 15), 8: (62, 61, 61), 9: (66, 65, 65), 10: (68, 65, 315)}
# The Guardian's whirlwind made longer by his relic strikes every half second instead of once. Such small hits hardly get through a defence in Elden Ring, where
# heroes hit less hard: without more strength, 7 seconds of it did less than the single blow of the ordinary one
GUSTS = {600000082: 1.75, 600000083: 1.75}
# Nightreign's arrows add nothing to the bow's strength. Elden Ring's do: BOW is the average strength of a bow over the game.
BOW = 130

def limb(hero, code):
    """Elden Ring attachment point for a skill object's Nightreign one."""
    if not 5000 <= code < 8000: return code
    if hero == 6 and code in TIPS: return TIPS[code]
    slot, part = code // 1000, SLOTS.get(hero, {}).get(code // 1000)
    return 10000 + 1000 * part + code % 1000 if part else HAND[slot]

def owner(i):
    """Character a Nightreign attack row belongs to."""
    return i % 1000 // 50 + 1 if 600000000 <= i < 800000000 else 6

class Vfx:
    """SpEffectVfxParam: its row names do not follow the rule of the other tables, the header is kept as is."""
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

# effects of the mod itself, read by nightfarer.lua
BASE, ARMOR, BEAST, LEVELS = 9700000, 9500100, 9690000, 90000000
BEAST_VIEW = 1500                                               # LockCamParam row taken from Nightreign: 8.8 m behind, 2.2 m high
STREAM_VIEW = 1069                                              # likewise, for the take-off from a spiritspring
STUDY_VIEW = 1071                                               # likewise, for Analyse: a meter closer than usual
BEAST_POINTS = {n: 320 + k for k, n in enumerate((1, 2, 10, 11, 12, 13, 15, 16, 17, 30, 32, 91, 220, 235, 960))}   # attachment points of the beast: free numbers of the body
BEAST_ANIMS = (670000, 670010)                                  # Executor: roar, then wait
COOLDOWN = (8, 13.5, 10, 12, 12, 0, 0, 0, 12, 14)             # seconds (Nightreign's HeroParam)

ATTACK = (56, 60, 64, 68, 476)                                 # attack multipliers of SpEffectParam
WAVES = (7105, 7131, 7145)                                    # shots of Single Shot's wave
COCKTAILS = (8000, 8001, 8002, 8003, 8010, 8011, 8012, 8013, 8014, 8015, 8020, 8021, 8022, 8023); OWN_STRENGTH = 0x20     # AtkParam_Pc, byte 129
# Status icons added by portraits.py: skill (bright, then greyed), ultimate art, absorbed elements
SKILL_ICON, WAIT_ICON, ULT_ICON, ELEMENT_ICONS = 20800, 20810, 20820, (20831, 20832, 20833, 20834)
GROUPS = (180, 166, 167, 168, 172, 173)    # spCategory where one effect replaces another (only 100 to 174 and 180 do), free: skill, ultimate, elements, cursed sword
# Nightreign effects the script applies itself
SCRIPT_EFFECTS = (701530, 701535, 704011, 704300, 706000, 706001, 706002, 706003, 706010, 706011, 603060, 603061, 707051, 707060, 709000, 709001, 709002,
                  709010, 709011, 709020, 709021, 709055, 709071, 709100, 709300, 705000, 705010, 705050, 708110,
                  708200, 706110, 706120, 708010)                                           # given by the DLL (native/src/powers.rs)

# States Nightreign gives to the bearer of a relic: its animations already have the attack or projectile that depends on it. Effect BASE + 650 + rank
RELIC_STATES = (SAFE, 2016, 2046, 2037, 2392, 2036, 2258, 2394, 2395, 2113, 2032, 2023, 2061, 2066)
RELIC_EFFECTS = (7020000, 7034702, 7032704, 7031302, 7090306, 7032903, 7034102, 7500601, 7500602, 7500603, 7500604, 7034502, 7011701, 7500702, 7034402, 7034403,
                 7500801, 7036901, 7036801, 7220001, 7220002, 6840100, 8760200, 8761100, 6851200)
RISEN = 1_000_000_000                                                         # added to the number of a mind (NpcThinkParam): the one it has once risen
GHOST, AGAIN = 1000, 1001                                                     # row of PhantomParam, after all the others (unsorted table)
# NpcParam: health, move series, and what describes the body (size, visible pieces, toughness, item carried)
NPC_HP, NPC_EFFECT0, SPIRIT_BODY = 36, 76, ((20, 8), (236, 4), (330, 2), (334, 2), (340, 8), (610, 2), (632, 4), (680, 4))

TABLES = {"BehaviorParam_PC": reg.Param, "AtkParam_Pc": reg.Param, "Bullet": reg.Param, "SpEffectParam": reg.Param, "SpEffectVfxParam": Vfx,
          "AssetEnvironmentGeometryParam": reg.Param}
THINGS, BULLET_TO_THING = {302000}, 204                            # converted scenery objects (convert.thing): the Raider's stela; Bullet column that creates them

class Port:
    sfx_events, hero = SFX_EVENTS, 0                           # hero: character whose animations are being converted
    def __init__(self, er_files, nr_files, known_sfx, nr_sfx):
        find = lambda fs, k: next(f for f in fs if leaf(f[1]) == k + ".param")
        self.all, self.nr_files = er_files, nr_files; self.files = {k: find(er_files, k) for k in TABLES}
        self.er = {k: c(self.files[k][2]) for k, c in TABLES.items()}; self.nr = {k: c(find(nr_files, k)[2]) for k, c in TABLES.items()}
        self.moves = {(get(r, 0), get(r, 4)) for r in reg.table(find(er_files, "BehaviorParam")[2]).values()}      # attacks of the creatures
        for k, t in self.er.items():
            assert t.pack() == self.files[k][2], f"{k}: table not reproduced identically"
        self.known_sfx, self.nr_sfx, self.sfx, self.lost, self.added = known_sfx, nr_sfx, set(), set(), {k: 0 for k in TABLES}

    def _new(self, table, old, new):
        """True if row `new` must be created from `old`."""
        if new in self.er[table].rows: return False
        if old not in self.nr[table].rows: self.lost.add((table, old)); return False
        self.added[table] += 1; return True

    def effect(self, i):
        if i <= 0 or not self._new("SpEffectParam", i, i): return i in self.er["SpEffectParam"].rows
        rows = self.er["SpEffectParam"].rows; src, model = self.nr["SpEffectParam"].rows[i], rows[0]
        r = rows[i] = bytearray(src[:len(model)])
        for a_, b in EFFECT_NEUTRAL: r[a_:b] = model[a_:b]
        r[850] &= 0xBF; r[364] &= 0xEF                                   # the second one, unknown to Elden Ring, freezes the effect's duration there
        for o in EFFECT_TO_EFFECT:
            if get(r, o) > 0 and not self.effect(get(r, o)): struct.pack_into("<i", r, o, -1)
        for o in EFFECT_TO_VFX: self.vfx(get(r, o))
        return True

    def borrow(self, i, new):
        """Copy of a Nightreign effect under another number."""
        rows = self.er["SpEffectParam"].rows; assert new not in rows; old = rows.pop(i, None); assert self.effect(i)
        rows[new] = rows.pop(i)
        if old is not None: rows[i] = old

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
        if get(r, BULLET_TO_THING) > 0 and not self.thing(get(r, BULLET_TO_THING)): struct.pack_into("<i", r, BULLET_TO_THING, -1)

    def thing(self, i):
        """Scenery object created by a projectile."""
        table = "AssetEnvironmentGeometryParam"; rows = self.er[table].rows
        if i in rows: return True
        if i not in THINGS or not self._new(table, i, i): self.lost.add((table, i)); return False
        r = rows[i] = bytearray(self.nr[table].rows[i]); like = rows[300001]        # Radahn's banner: created by a projectile too
        r[8:12], r[14] = like[8:12], like[14]                                        # sound bank and kind specific to Nightreign
        return True

    def attack(self, i, hero=None):
        new = atk_id(i)
        if i not in self.nr["AtkParam_Pc"].rows: self.lost.add(("AtkParam_Pc", i)); return 0
        if self._new("AtkParam_Pc", i, new):
            rows = self.er["AtkParam_Pc"].rows; model = rows[600000010]      # a skill attack from Elden Ring
            r = rows[new] = bytearray(self.nr["AtkParam_Pc"].rows[i][:len(model)])
            r[79] = model[79]; r[129] &= 0x7F; r[394] &= 0xEF; r[438:446] = model[438:446]; r[454:456] = model[454:456]
            if 600000000 <= i < 800000000 and r[78] in (122, 123) and get(r, 62) | get(r, 66):
                own, *arms = FORCE[owner(i)]; scale(r, arms[r[78] - 122] / own)
            if i in GUSTS: scale(r, GUSTS[i])
            struct.pack_into("<8h", r, 44, *(limb(hero or owner(i), v) for v in struct.unpack_from("<8h", r, 44)))
            for o in ATK_TO_EFFECT:
                if get(r, o) > 0 and not self.effect(get(r, o)): struct.pack_into("<i", r, o, -1)
            for o in ATK_TO_BULLET: self.bullet(get(r, o))
        return new

    def behaviour(self, j):
        """Attack number of a Nightreign animation -> number to write there, or None."""
        old, new = row_of(j), row_of(judge(j))
        if old not in self.nr["BehaviorParam_PC"].rows: self.lost.add(("BehaviorParam_PC", old)); return None
        if self._new("BehaviorParam_PC", old, new):
            r = self.er["BehaviorParam_PC"].rows[new] = bytearray(self.nr["BehaviorParam_PC"].rows[old]); ref = get(r, 12)
            if r[9] == 0: struct.pack_into("<i", r, 12, self.attack(ref))
            elif r[9] == 1: self.bullet(ref)
            else: self.effect(ref)
        return judge(j)

    def blade(self):
        """Strikes of the Executor with his cursed sword drawn. Nightreign takes them from a hidden weapon (hits of family 960); here the animations
        ask for the same ones under other numbers (moveset.convert_tae), and they follow the blade, piece of the held weapon."""
        rows, n = self.er["BehaviorParam_PC"].rows, 0
        for r in self.nr["BehaviorParam_PC"].rows.values():
            if get(r, 0) != 960 or not 200 <= get(r, 4) < 400: continue
            j = BLADE + get(r, 4); assert r[9] == 0 and row_of(j) not in rows; n += 1
            new = rows[row_of(j)] = bytearray(r); struct.pack_into("<2i", new, 0, 0, j % 1000); struct.pack_into("<i", new, 12, self.attack(get(r, 12), 8))
        self.added["BehaviorParam_PC"] += n; assert n == 21, n

    def assault(self, variant, j):
        """Attack of a creature only Nightreign knows: Sebastian's laser. False if it does not exist there either."""
        find = lambda fs, k: next(f for f in fs if leaf(f[1]) == k + ".param"); i = 200000000 + variant * 1000 + j
        src = reg.table(find(self.nr_files, "BehaviorParam")[2]).get(i)
        if src is None or src[9] != 1: return False
        shot = get(src, 12); blow = get(self.nr["Bullet"].rows[shot], 0)
        for k, n, row in (("BehaviorParam", i, src), ("AtkParam_Npc", blow, reg.table(find(self.nr_files, "AtkParam_Npc")[2])[blow])):
            f = find(self.all, k); t = reg.Param(f[2]); assert n not in t.rows
            t.rows[n] = bytearray(row[:t.size])
            if k == "AtkParam_Npc":
                r, model = t.rows[n], t.rows[variant * 100 + 530]
                r[79] = model[79]; r[129] &= 0x7F; r[394] &= 0xEF; r[438:446] = model[438:446]; r[454:456] = model[454:456]
            f[2] = t.pack()
        self.bullet(shot); struct.pack_into("<i", self.er["Bullet"].rows[shot], 0, blow); return True

    def hook(self, t):
        """Claw shot: Nightreign asks the engine what the chain touched. Here an invisible projectile follows it and turns, against
        scenery, into the one that tells the script (40000019, see markers)."""
        self.bullet(40000018); rows = self.er["Bullet"].rows; r = rows[97000050] = bytearray(rows[10170000])     # an arrow from Elden Ring
        struct.pack_into("<4i", r, 0, -1, -1, -1, -1); struct.pack_into("<2f", r, 16, 0.32, 21.0); struct.pack_into("<3f", r, 28, 0, 0, 0)
        struct.pack_into("<3f", r, 40, 70.0, 0.0, 0.0); struct.pack_into("<2f", r, 52, 70.0, 70.0); struct.pack_into("<i", r, 104, 40000019)
        struct.pack_into("<5i", r, 108, -1, -1, -1, -1, -1)
        b = self.er["BehaviorParam_PC"].rows; assert row_of(8019) not in b
        n = b[row_of(8019)] = bytearray(b[2100]); struct.pack_into("<i", n, 12, 97000050); assert n[9] == 1
        for anim in (500000, 505000): t.add(anim, 0.17, 0.27, 2, struct.pack("<8i", 220, 0, 8019, 0, 16711680, 0, 0, 0))
        # The enemy that is pulled staggers as if pushed: an invisible hit without damage, as Nightreign's own does not reach that far here
        r = rows[97000051] = bytearray(rows[97000050]); hit = self.attack(600000005); a = self.er["AtkParam_Pc"].rows[hit]; assert hit > 0
        a[114] = 5; struct.pack_into("<f", a, 16, 0.0); struct.pack_into("<H", a, 70, 60000)         # stamina: no guard holds against it
        struct.pack_into("<i", r, 0, hit); struct.pack_into("<2f", r, 16, 0.16, 23.0); struct.pack_into("<3f", r, 40, 150.0, 0.0, 0.0); struct.pack_into("<2f", r, 52, 150.0, 150.0); struct.pack_into("<f", r, 68, 0.6)
        struct.pack_into("<i", r, 104, -1); assert row_of(8018) not in b
        n = b[row_of(8018)] = bytearray(b[2100]); struct.pack_into("<i", n, 12, 97000051)
        for anim in (500005, 505005): t.add(anim, 0.03, 0.13, 2, struct.pack("<8i", 220, 0, 8018, 0, 16711680, 0, 0, 0))

    def arrows(self):
        """Shots of Ironeye's bow: for each Elden Ring arrow, one projectile per kind of shot, with Nightreign's flight, spread, power and
        posture damage; base damage and effects stay the arrow's. The model is the hero's own arrow (family 5050): its heavy shots loose
        three arrows at once, where the ordinary arrow (5000) only looses one."""
        for i in GLOW: assert self.effect(i)
        nb, nu, na = (self.nr[t].rows for t in ("BehaviorParam_PC", "Bullet", "AtkParam_Pc"))
        eb, eu, ea = (self.er[t].rows for t in ("BehaviorParam_PC", "Bullet", "AtkParam_Pc"))
        kinds = [j for j in range(200) if 105050000 + j in nb and nb[105050000 + j][9] == 1]; n = 0; assert len(kinds) >= 12
        weapons = reg.Param(next(f for f in self.all if leaf(f[1]) == "EquipParamWeapon.param")[2]).rows; kindred = {}
        for w in weapons:
            if 50000000 <= w < 52000000: kindred.setdefault(struct.unpack_from("<i", weapons[w], 4)[0], []).append(sum(struct.unpack_from("<4H", weapons[w], 200)))
        for v, powers in sorted(kindred.items()):
            base = 100000300 + v * 1000
            if base not in eb or eb[base][9] != 1: continue
            shot, = struct.unpack_from("<i", eb[base], 12); hit, = struct.unpack_from("<i", eu[shot], 0)
            for j in kinds:
                model = nu[struct.unpack_from("<i", nb[105050000 + j], 12)[0]]; new = 97100000 + n; n += 1; row = 100000600 + v * 1000 + j
                assert row not in eb and new not in eu and new not in ea
                r = eu[new] = bytearray(eu[shot])
                for a, b in ((16, 36), (40, 64), (128, 130), (132, 138), (144, 145)): r[a:b] = model[a:b]
                r[24:28] = eu[shot][24:28]
                if hit in ea:
                    struct.pack_into("<i", r, 0, new); q = ea[new] = bytearray(ea[hit])
                    own = na[struct.unpack_from("<i", model, 0)[0]]; scale(q, struct.unpack_from("<H", own, 62)[0] / 100 * BOW / (BOW + sum(powers) / len(powers)))
                    q[432:436] = own[432:436]; q[396:400] = own[396:400]; q[406:408] = own[406:408]      # posture, and ailments shared between the three
                q = eb[row] = bytearray(eb[base]); struct.pack_into("<i", q, 4, 600 + j); struct.pack_into("<i", q, 12, new)
        print(n, "bow shots")

    def cocktail(self, k, spell):
        """[(rank in the spell, event type, parameters)] of what a cocktail casts."""
        out = []
        for slot, i in enumerate(struct.unpack_from("<4i", spell, 104)):
            if i <= 0 or slot == 3: continue
            before = set(self.er["AtkParam_Pc"].rows); j = 8900 + 3 * k + slot; row = row_of(j)
            if i in self.nr["Bullet"].rows: self.bullet(i); kind = 1
            elif i in self.nr["SpEffectParam"].rows: self.effect(i); out.append((slot, 67, struct.pack("<i", i))); continue
            else: i = self.attack(i); kind = 0
            # Fired by a move, an attack only has the strength of the weapon held: the cocktail's own, and its element, count for nothing without this flag
            # (measured: every cocktail did the same damage, whatever its numbers). It grows in native/src/powers.rs (brew)
            for new in set(self.er["AtkParam_Pc"].rows) - before:
                r = self.er["AtkParam_Pc"].rows[new]
                if any(struct.unpack_from("<H", r, o)[0] for o in (80, 82, 84, 86, 392)): r[129] |= OWN_STRENGTH; scale(r, 0)
            assert row not in self.er["BehaviorParam_PC"].rows; self.added["BehaviorParam_PC"] += 1
            r = self.er["BehaviorParam_PC"].rows[row] = bytearray(self.nr["BehaviorParam_PC"].rows[row_of(7300)]); r[9] = kind; struct.pack_into("<i", r, 12, i)
            out.append((slot, 2 if kind else 1, j))
        return out

    def shot(self, k, bullet, model=None, effects=(), **fields):
        """Effect BASE+520+k: fires `bullet` from the player. With `model`, the projectile is created: invisible, it brings effects to nearby
        allies or to the targeted enemy."""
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
        self.shot(0, 97000010, 40000018, [708000, 708020], i104=-1)              # Analyse: the enemy hits less hard and takes more
        self.shot(1, 97000020, 10660000, [708031, 708041], i0=-1)                # Analyse, support mode (Golden Vow's range)
        # (these waves only reach the computer that fires them: between players, the DLL watches, native/src/allies.rs)
        self.shot(3, 97000040, 10660000, [705000, BASE + 331, 705100], i0=-1, f68=30.0)    # Immortal March: the family can no longer die; the present spirit plays its special attack
        # Analyse on oneself, dial full: the next hit is absorbed and sent back as a wave. In Nightreign the engine turns the shield (708050, state 2029,
        # unknown to Elden Ring) into the wave (708052) when the hit lands; here the DLL does it (native/src/powers.rs, parry)
        self.effect(708050); struct.pack_into("<H", self.er["SpEffectParam"].rows[708050], 342, 0); self.effect(708052); self.volley(708052)
        # its stance damage: 20 points, plus 600 % of the skill weapon's 5. Elden Ring drops that second part, as an effect strikes with no weapon (measured)
        r = self.er["AtkParam_Pc"].rows[atk_id(600000400)]; assert struct.unpack_from("<f", r, 132)[0] == 20 and struct.unpack_from("<f", r, 432)[0] == 600
        struct.pack_into("<f", r, 132, 20 + 6 * 5); struct.pack_into("<f", r, 432, 0)
        for falls in (1, 2, 3):                                        # a downed hero tells the other computers what is left to strike (native/src/rescue.rs)
            for need in range(1, 10): self.mark(700 + 10 * falls + need, 1.0)
        for k in range(48): self.mark(800 + k, 1.0)                    # the Revenant tells the other computers which enemy she raises (native/src/risen.rs)
        self.mark(680, 0.1); self.er["SpEffectParam"].rows[BASE + 680][364] = 6
        looks = self.er["SpEffectVfxParam"].rows; r = looks[BASE + 681] = bytearray(self.nr["SpEffectVfxParam"].rows[503803])     # hit replayed by the Duchess
        self.effect_file(get(r, 0)); r[150:156] = looks[0][150:156]; self.mark(681, 0.5, i368=BASE + 681)
        r = looks[BASE + 682] = bytearray(looks[BASE + 681]); struct.pack_into("<i", r, 8, 460801); self.effect_file(460801); self.mark(682, 1.0, i368=BASE + 682)   # a Restage phantom arrives or leaves
        self.shot(4, 20000951)                                                   # Rosus's specters, for want of a second spirit

    def family(self):
        """Revenant: Helen, Frederick and Sebastian. Nightreign's bodies and moves (see family.py), strength of a spirit ash."""
        find = lambda k: next(f for f in self.all if leaf(f[1]) == k + ".param")
        names = ("NpcParam", "NpcThinkParam", "BuddyParam", "BuddyStoneParam", "EquipParamGoods", "ChrModelParam")
        npc, think, buddy, stone, goods, models = (reg.Param(find(k)[2]) for k in names)
        night = {k: reg.table(next(f[2] for f in self.nr_files if leaf(f[1]) == k + ".param")) for k in ("NpcParam", "NpcThinkParam", "ChrModelParam")}
        effects = self.er["SpEffectParam"].rows; spirit = npc.rows[137030000]      # Helen exists as an ash in Elden Ring
        # spirit look: Nightreign's, pale and luminous; Elden Ring's can barely be seen
        ghost, looks = reg.Param(find("PhantomParam")[2]), self.er["SpEffectVfxParam"].rows; assert GHOST not in ghost.rows
        ghost.rows[GHOST] = bytearray(reg.table(next(f[2] for f in self.nr_files if leaf(f[1]) == "PhantomParam.param"))[200])
        # Elden Ring lights much stronger with the same values: Nightreign's hues, intensities tuned by eye on its rendering
        struct.pack_into("<3f", ghost.rows[GHOST], 0, 0.4, 0.02, 0.9); struct.pack_into("<f", ghost.rows[GHOST], 52, 0.02)
        # the Restage phantoms: Nightreign's look 370 (PlayerCommonParam), a pale silhouette with a blue edge, same tuning
        ghost.rows[AGAIN] = bytearray(reg.table(next(f[2] for f in self.nr_files if leaf(f[1]) == "PhantomParam.param"))[370])
        struct.pack_into("<3f", ghost.rows[AGAIN], 0, 0.8, 0.04, 1.0); struct.pack_into("<f", ghost.rows[AGAIN], 52, 0.02); find("PhantomParam")[2] = ghost.pack()
        assert self.effect(297004)
        r = effects[BASE + 353] = bytearray(effects[295000]); look = get(r, 368); struct.pack_into("<i", r, 368, BASE + 353)
        looks[BASE + 353] = bytearray(looks[look]); struct.pack_into("<i", looks[BASE + 353], 128, GHOST)
        for k, (body, twin, model, goal, dx, dz) in enumerate(((137030000, 37030000, 3709, 370390, 2.0, 1.0), (143400000, 43400000, 4349, 434090, -3.0, 2.0), (149610000, 49600000, 4961, 496090, -3.0, 0.1))):
            new, src = 100000000 + model * 10000, night["NpcParam"][body + 10]; r = npc.rows[new] = bytearray(npc.rows[twin])
            for o in range(npc.size):                     # what makes an enemy a spirit ash: Helen compared with the enemy she comes from
                if spirit[o] != npc.rows[37030000][o]: r[o] = spirit[o]
            for o, n in SPIRIT_BODY: r[o:o + n] = src[o:o + n]
            assert get(r, 528) == 295000; struct.pack_into("<i", r, 528, BASE + 353)
            struct.pack_into("<h", r, 608, struct.unpack_from("<h", src, 610)[0])             # inherited moves: without this parent, Elden Ring loads none
            struct.pack_into("<i", r, 8, 904027000 + k)                                       # name shown above its health (see classes.py)
            struct.pack_into("<I", r, NPC_HP, round(get(src, NPC_HP) * 2.1))
            struct.pack_into("<i", r, NPC_EFFECT0, get(src, NPC_EFFECT0)); assert get(src, NPC_EFFECT0) in effects     # move series
            free = next(o for o in range(NPC_EFFECT0 + 4, NPC_EFFECT0 + 56, 4) if get(r, o) <= 0); struct.pack_into("<i", r, free, 297004)   # "the Revenant's spirit": their minds attack much more with it
            m = think.rows[new] = bytearray(night["NpcThinkParam"][body + 10]); assert len(m) == think.size; struct.pack_into("<i", m, 8, goal)      # see family.MINDS
            if model not in models.rows: models.rows[model] = bytearray(models.rows[twin // 10000])
            row = buddy.rows[27000000 + 100000 * k] = bytearray(buddy.rows[22000000])
            n = 270000 + 1000 * k                         # the item, the effect and the spirit must carry the same number
            struct.pack_into("<3i", row, 4, n, new, new); struct.pack_into("<3f", row, 24, dx, dz, 0.0)
            for t in (goods.rows, effects):
                for level in range(11):
                    if 220000 + level in t: assert n + level not in t; t[n + level] = bytearray(t[220000 + level])
            struct.pack_into("<i", goods.rows[n], 4, n)
        # Necromancy: the mind of an enemy that rises (native/src/risen.rs). An ordinary one guards the place it was born at and only sees in
        # front of it: its twin goes anywhere and sees all around. The rest, its way of fighting first, does not change
        for i in [i for i in think.rows if i > 1 and not 100000000 <= i < 200000000]:
            r = think.rows[RISEN + i] = bytearray(think.rows[i]); struct.pack_into("<2H", r, 60, 9999, 9979)        # distances from home: those of the spirit ashes
            for o in (52, 76): struct.pack_into("<H", r, o, max(20, struct.unpack_from("<H", r, o)[0]))           # sees, then attacks, this far (m)
            r[85:87] = bytes((180, 180))                                                                         # angles of its sight
        # summoning stakes reach further and no longer require being near a precise place
        for i, r in stone.rows.items():
            if i: struct.pack_into("<i", r, 0, 1); struct.pack_into("<i", r, 8, 0); struct.pack_into("<h", r, 28, 999); struct.pack_into("<i", r, 32, 0)
        for k, t in zip(names, (npc, think, buddy, stone, goods, models)): find(k)[2] = t.pack()

    def voices(self):
        """Heroes' voices: values 71 to 80 of the voice setting, which Nightreign adds (sounds: see sound.py; choice: the DLL). Elden Ring
        counts ten more for a male body: the same voices also answer from 81 to 90."""
        name = "WwiseValueToStrParam_Switch_PlayerVoiceType.param"; file = next(f for f in self.all if leaf(f[1]) == name); words = reg.Param(file[2])
        night = reg.table(next(f[2] for f in self.nr_files if leaf(f[1]) == name))
        for i in range(71, 91): assert i not in words.rows; words.rows[i] = bytearray(night[71 + (i - 71) % 10]); words.rows[i][:4] = bytes(4)
        file[2] = words.pack()

    def bagcraft(self):
        """Scholar's Bagcraft: an item used often becomes stronger. For each item and level, a row LEVELS + 10 x item
        + level, which the game never uses, gives the DLL (bagcraft) the effect or projectile to cast and the number of uses required. In
        Nightreign: 20 points per use, thresholds in PlayerCommonParam (positions 564 to 599), kind of item at position 163."""
        find = lambda fs, k: next(f for f in fs if leaf(f[1]) == k + ".param")
        file = find(self.all, "EquipParamGoods"); goods = reg.Param(file[2]); night = reg.table(find(self.nr_files, "EquipParamGoods")[2])
        common = find(self.nr_files, "PlayerCommonParam")[2]; at = struct.unpack_from("<q", common, 0x48)[0]
        need = struct.unpack_from("<18h", common, at + 564); assert need[:4] == (120, 320, 40, 120), need
        effects, er, nr, n = self.er["SpEffectParam"].rows, self.er, self.nr, 0
        for i, r in night.items():
            gain, sort = struct.unpack_from("<h", r, 216)[0], r[163]
            if gain <= 0 or not 1 <= sort <= 9 or i not in goods.rows or get(goods.rows[i], 4) != get(r, 4): continue
            first, thrown = get(r, 4), get(r, 184) not in nr["SpEffectParam"].rows
            old = set(effects); here = struct.unpack_from("<f", effects[first], 8)[0] if not thrown and first in effects else 0
            there = struct.unpack_from("<f", nr["SpEffectParam"].rows[first], 8)[0] if here and first in nr["SpEffectParam"].rows else 0
            for level, (ref, points) in enumerate(((first, 0), (get(r, 184), need[2 * sort - 2]), (get(r, 192), need[2 * sort - 1])), 1):
                if level > 1:
                    if thrown: self.bullet(ref)
                    else: self.effect(ref); self.volley(ref)
                assert ref in er["Bullet" if thrown else "SpEffectParam"].rows, (i, level, ref)
                row = goods.rows[LEVELS + 10 * i + level] = bytearray(goods.rows[i]); struct.pack_into("<2i", row, 4, ref, -(-points // gain))
                most = get(row, 56) >> 16                               # the Scholar carries twice as many, half as many more knives (position 58); level 1 tells the DLL
                if level == 1 and most > 1: struct.pack_into("<h", row, 58, max(most, min(99, most * 3 // 2 if sort == 1 else most * 2)))
            if here > there > 0:                                       # the effect lasts longer in Elden Ring: so do the levels
                for k in set(effects) - old:
                    t = struct.unpack_from("<f", effects[k], 8)[0]
                    if t >= there > 1: struct.pack_into("<f", effects[k], 8, t * here / there)
            n += 1
        file[2] = goods.pack(); print(n, "items with levels")

    def volley(self, i):
        """Effect that fires a projectile (field 152): at level 3, an item also serves nearby allies."""
        rows, seen, own = self.er["SpEffectParam"].rows, set(), self.er["BehaviorParam_PC"]
        while i > 0 and i in rows and i not in seen:
            seen.add(i); shot = get(rows[i], 152); src = self.nr["BehaviorParam_PC"].rows
            if shot > 0 and shot not in own.rows and shot in src: own.rows[shot] = bytearray(src[shot][:own.size]); self.bullet(get(own.rows[shot], 12))
            i = get(rows[i], 292)

    def point(self, code): return limb(self.hero, code)

    def effect_file(self, i):
        """True if the visual effect exists or will exist in Elden Ring."""
        if i <= 0: return True
        if i in self.known_sfx or i in self.sfx: return True
        if i not in self.nr_sfx: self.lost.add(("fxr", i)); return False
        self.sfx.add(i); return True

    def mark(self, k, seconds=-1.0, source=None, **fields):
        """Effect BASE + k, with no action if it is not a copy of `source`. Fields: f<position>=float, i<position>=integer."""
        rows = self.er["SpEffectParam"].rows; assert BASE + k not in rows
        r = rows[BASE + k] = bytearray(source or rows[700500]); struct.pack_into("<f", r, 8, seconds)
        for name, v in fields.items(): struct.pack_into("<" + name[0], r, int(name[1:]), v)
        return r

    def markers(self):
        """Mute effects that tell the script who the character is, whether the skill is recharging and whether a hit landed."""
        rows = self.er["SpEffectParam"].rows; assert not any(BASE <= i < BASE + 353 or BASE + 358 <= i < BASE + 1000 for i in rows)
        self.effect(700500); add = self.mark
        assert not any(struct.unpack_from("<H", r, 318)[0] in GROUPS for r in rows.values())
        group = lambda r, k: struct.pack_into("<H", r, 318, GROUPS[k])
        power = lambda x: {f"f{o}": float(x) for o in ATTACK}
        for n, cd in enumerate(COOLDOWN, 1):
            add(n); group(add(100 + n, float(cd or 1), i0=WAIT_ICON + n), 0); group(add(110 + n, i0=SKILL_ICON + n), 0); group(add(210 + n, i0=ULT_ICON + n), 1)
        for k in range(5): group(add(202 + k, 0.1), k)                                              # erase the icon of their group
        add(301, 0.15)
        r = add(300, source=rows[320800]); struct.pack_into("<i", r, 0, -1); struct.pack_into("<if", r, 372, BASE + 301, 0)
        struct.pack_into("<i", r, 376, 1); struct.pack_into("<f", r, 8, struct.unpack_from("<f", rows[320800], 8)[0])
        for i in SCRIPT_EFFECTS: self.effect(i)
        rows[706120][364] |= 4                                                  # the DLL gives it to the hero: Nightreign only allows it on an enemy
        for i, new in SHARED.items(): self.borrow(i, new)
        for k in (340, 341): add(k, 0.9, source=rows[8541], f220=0.0, H342=464)                                                  # fall without damage, from any height
        # running fast costs stamina in the fight against a boss only (nightfarer.lua): Elden Ring's "out of combat" state, which makes its run free;
        # a quarter of the usual recovery (45 points per second); the state Nightreign's sprint asks for
        add(345, 0.2, H342=499); add(346, 0.5, f12=0.089, i180=-1); add(347, 0.2, H342=627)
        # bosses as tough as Nightreign's with several players (native/src/bosses.rs): posture damage and ailments received, health
        for k in range(15): add(750 + k, f604=0.95 - 0.05 * k)
        for k, v in enumerate((0.85, 0.70)): add(770 + k, **{f"f{o}": v for o in range(864, 892, 4)})
        for k in range(20): add(780 + k, f16=1.1 + 0.1 * k)
        add(332, 0.0, f156=100.0)                                                                   # the end: no health left
        # skills
        add(310, 0.5); struct.pack_into("<i", self.er["Bullet"].rows[40000019], 96, BASE + 310)    # claw shot caught
        for k in range(7): add(320 + k, 1.0, **power(k or 0.01))                                    # Restage: hits to replay
        scale(self.er["AtkParam_Pc"].rows[800000150], 0, 75)
        # Ironeye's Marking: in Nightreign the engine sets the mark itself (17 s). Here it is an effect of the attack: 10% more damage
        # taken; the DLL (brand) counts the wounds and breaks the mark
        r = add(385, 17.0, **{f"f{o}": 1.1 for o in (*range(28, 56, 4), 464)}); r[364] = 1
        dash = self.er["AtkParam_Pc"].rows[atk_id(600000110)]; struct.pack_into("<i", dash, 28, BASE + 385); dash[126] |= 1      # no shield stops it
        wave = self.er["BehaviorParam_PC"].rows                                                      # Single Shot's wave: its parent projectile, empty, never lets it go
        for j in WAVES: r = wave[row_of(judge(j))]; struct.pack_into("<i", r, 12, get(self.er["Bullet"].rows[get(r, 12)], 104))
        # Trance: 35% less damage taken and 10% more attack, 8 s or 15 s (enhanced); another 10% after four hits
        for k, i, seconds, g in ((391, 709050, 8.0, 2), (392, 709050, 15.0, 2), (393, 709051, 15.0, 3)):
            self.borrow(i, BASE + k); r = rows[BASE + k]; struct.pack_into("<f", r, 8, seconds); struct.pack_into("<2i", r, 292, -1, -1); r[364] = 7; group(r, g)
        # Aspects of the Crucible: the beast's outfit, twice the health, 30% of the damage taken, does not die (Nightreign's 707110 and 707115)
        self.effect(707115); assert rows[707115][16:20] == struct.pack("<f", 2.0)
        r = add(370, 45.0, source=rows[707115], i0=20406, i368=BASE + 370, i372=-1, i396=-1, **{f"f{o}": 0.3 for o in (*range(28, 56, 4), 464)}); group(r, 2)
        views = next(f for f in self.all if leaf(f[1]) == "LockCamParam.param"); table = reg.Param(views[2]); theirs = reg.Param(next(f for f in self.nr_files if leaf(f[1]) == "LockCamParam.param")[2]).rows
        for view in (BEAST_VIEW, STREAM_VIEW, STUDY_VIEW): assert view not in table.rows; table.rows[view] = bytearray(theirs[view][:table.size])   # camera moved back, camera moved closer
        views[2] = table.pack()
        add(371, 0.0, f156=-100.0)                                                                  # its health is full when it appears
        looks = self.er["SpEffectVfxParam"].rows; r = looks[BASE + 370] = bytearray(looks[21201000])            # like Elden Ring's transformations
        struct.pack_into("<i", r, 32, BEAST); r[47] |= 1                                                        # outfit worn; weapons hidden
        for k, icon in enumerate(ELEMENT_ICONS, 1):
            for slot in range(3): group(add(400 + 10 * slot + k, i0=icon), 2 + slot)
        # Traces left on an enemy by elemental damage, which the Recluse absorbs (see traces); the last one replaces the other
        # (in Nightreign it never fades by itself: ten hours here, because the DLL erases a trace by emptying its remaining time)
        # The weapon held leaves its own, apart: the game adds it to every hit, even to that of a cocktail, which must leave its own element (DLL, residue)
        for k in range(1, 9): group(add(480 + k, 36000.0), k > 4); rows[BASE + 480 + k][364] = 1   # on the attacker's enemy
        # Communion: enemies marked by this effect share their wounds (DLL, share); hitting them heals
        # Nightreign sets a very brief effect (708160) that turns into a 20 s mark (708161). Elden Ring erases that mark at once:
        # so the first one is the one that lasts
        self.effect(708160); struct.pack_into("<f", rows[708160], 8, 20.0); struct.pack_into("<i", rows[708160], 292, -1)
        # Orb of linked characters: 708110 on the Scholar and their allies; linked enemies have the same one (Nightreign's 708100)
        self.effect(708110); struct.pack_into("<H", rows[708110], 342, 0)                          # state unknown to Elden Ring
        # it hangs from the head there (point 907): at the chest, as on heroes, the body of a large enemy hides it
        looks = self.er["SpEffectVfxParam"].rows
        for n, (o, point) in enumerate(((368, 36), (396, 38))):
            r = looks[BASE + 690 + n] = bytearray(looks[get(rows[708110], o)]); assert struct.unpack_from("<h", r, point)[0] == 220
            struct.pack_into("<h", r, point, 907); struct.pack_into("<i", rows[708160], o, BASE + 690 + n)
        rows[708160][364], rows[708110][364] = 1, 6                                                # targets: 1 enemy, 2 ally, 4 self
        self.bullet(30908010); r = self.er["Bullet"].rows[30908010]; assert get(r, 116) <= 0       # Communion's projectile sets both
        struct.pack_into("<i", r, 116, 708110)
        # Nightreign only sets these effects on someone who already carries a state (field 696): 624, permanent on the Revenant (705012), and 2222, that
        # of linked characters. Elden Ring knows neither and refused them; the projectile or the script already chooses who gets them.
        for k in (705000, 705010, 705022, 708130): self.effect(k); rows[k][696:700] = bytes(4); rows[k][364] = 7
        # Cursed sword: each parry gives 5, 15 or 20 points depending on the hit (the script counts them), the blade reveals itself at 50 and the strike
        # puts it back to rest: 707052 replaces 707051, which Elden Ring only does in certain groups
        for k in (707000, 707051, 707052, 707053, 707055, 707056): self.effect(k)
        # a perfect parry costs a tenth of the stamina (field 904). Elden Ring only counts it for the state of its own perfect guard, 158, and does not
        # know Nightreign's, 606
        assert struct.unpack_from("<H", rows[707000], 342)[0] == 606; struct.pack_into("<H", rows[707000], 342, 158)
        for k in (707053, 707055, 707056): r = rows[k]; r[696:700] = bytes(4); struct.pack_into("<2f", r, 8, 0.15, 0.0); struct.pack_into("<i", r, 372, -1)
        struct.pack_into("<i", rows[707052], 292, -1); struct.pack_into("<i", rows[707051], 372, -1)
        for k in (707051, 707052): group(rows[k], 5); rows[k][320:324] = rows[BASE + 1][320:324]
        # the revealed blade burns. Nightreign coats it like a grease (visual 503705), which Elden Ring only does for the first two pieces of a weapon:
        # the same flames hang from its five points instead. The burst that comes with them (503700) leaves its middle
        looks = self.er["SpEffectVfxParam"].rows; struct.pack_into("<h", looks[503700], 38, limb(8, 5302)); flame = looks[503705]; assert get(rows[707051], 396) == 503705
        flame[42] = 0; struct.pack_into("<16i", flame, 60, *[-1] * 16)
        for k, o in enumerate((396, 400, 404, 408, 412)):
            if k: assert get(rows[707051], o) == -1 and BASE + 710 + k not in looks; looks[BASE + 710 + k] = bytearray(flame); struct.pack_into("<i", rows[707051], o, BASE + 710 + k)
            struct.pack_into("<h", looks[BASE + 710 + k if k else 503705], 36, limb(8, 5300 + k))
        # passives: effect carried by the armor, or applied by the script
        for k in (330, 333): add(k, 1.5, source=rows[705050], i368=-1, i396=-1)          # not dying: two effects taking turns
        add(331, 0.0, f156=-50.0);                                                                 # Sixth Sense: healing
        add(380, 20.0, i0=20406, i184=15, **power(1.2))                                            # Tenacity
        passive = [0] * 11
        passive[3] = add(403 + 60, source=rows[311000], i0=-1) and BASE + 463                      # Eagle Eye
        self.effect(703520); assert rows[703520][500:504] == struct.pack("<f", 0.5); passive[4] = 703520     # Magnificent Poise: stamina
        passive[5] = 704300                                                                         # Fighter's Resolve
        passive[6] = add(466, source=rows[350300], i0=-1, i780=BASE + 361) and BASE + 466; add(361, 0.3); add(362, 4.0)      # Necromancy: enemy killed; Confluence: the ultimate art offered lasts 4 s (effect 709300)
        file = next(f for f in self.all if leaf(f[1]) == "EquipParamProtector.param"); armor = reg.Param(file[2])
        for n in range(1, 11):
            for kind in (0, *outfits.KINDS): struct.pack_into("<3i", armor.rows[outfits.ROW(n, kind)], 40, BASE + n, BASE + 300, passive[n] or -1)
        struct.pack_into("<3i", armor.rows[BEAST + 100], 40, BASE + 8, BASE + 300, -1)
        file[2] = armor.pack()

    def relics(self):
        """Relic effects (relics.py): the script sets them, and the DLL removes them. The armor that follows the level is here too."""
        rows, bodies = self.er["SpEffectParam"].rows, (*range(28, 56, 4), 464)
        for k in range(40): self.mark(600 + k)
        for k, state in enumerate(RELIC_STATES): self.mark(650 + k, H342=state)
        for i in RELIC_EFFECTS:
            assert self.effect(i), i; r = rows[i]; r[696:700] = bytes(4); r[364] |= 4              # Nightreign reserves them for those carrying a state; here the script chooses
            if struct.unpack_from("<H", r, 342)[0] > 2000: r[342:344] = bytes(2)
        # Slate Whetstone: the attack that follows the claw shot sets the weapon on fire, for 20 s. Nightreign adds 20 points, where its fire grease gives 35;
        # Elden Ring's grease gives 110, hence 63 here.
        for i in (7020001, 7020003): assert self.effect(i), i
        for i in (7020002, 7020004): assert struct.unpack_from("<i", rows[i], 96)[0] == 20, i; struct.pack_into("<i", rows[i], 96, 63)
        self.mark(671, source=rows[350300], i0=-1, i780=BASE + 361)                                # an enemy killed
        self.mark(672, 0.0, i236=500)                                                              # Scholar: runes per specimen
        self.mark(673, f16=0.94); self.mark(674, **{f"f{o}": 1.05 for o in bodies})                # Nightreign penalties whose number Elden Ring uses
        self.mark(675, 2.0, i368=1642000)                                                          # quick rest: the glow of healing
        assert not any(97006 + k in self.er["BehaviorParam_PC"].rows for k in range(3))
        self.shot(5, 97000060, 10660000, [7031202], i0=-1); self.shot(7, 97000070, 10660000, [7036301], i0=-1)      # the family; analyzed allies
        for i in (7031202, 7036301): rows[i][696:700] = bytes(4); rows[i][364] = 6
        self.bullet(12413000); self.shot(6, 12413000)                                              # Terra Magica
        for t in range(1, 11): self.mark(570 + t, **{f"f{o}": 1 - 0.02 * t for o in bodies})       # armor: 2% less damage every 12 levels

    def traces(self):
        """Every attack or weapon with an element leaves a trace. All multipliers equal: the element is the weapon's."""
        get16 = lambda r, o: struct.unpack_from("<H", r, o)[0]; count = [0, 0, 0]; sort = {}
        def mark(r, power, slots, first=481):
            e = max(range(4), key=lambda k: power[k]); free = [o for o in slots if get(r, o) <= 0]
            if power[e] > 0 and free: struct.pack_into("<i", r, free[0], BASE + first + e); return 1 + e
            return 0
        for i, r in self.er["AtkParam_Pc"].rows.items():
            by = [get16(r, o) for o in (64, 66, 68, 390)]; own = [get16(r, o) for o in (82, 84, 86, 392)]
            sort[i] = mark(r, own if any(own) else by if len({get16(r, 62), *by}) > 1 and sum(v > 0 for v in by) == 1 else [0] * 4, ATK_TO_EFFECT)
            count[0] += sort[i] > 0
        for r in self.er["Bullet"].rows.values():                      # a projectile only sets its own effects, not those of its attack
            e = sort.get(get(r, 0), 0); count[2] += e > 0 and mark(r, [k == e - 1 for k in range(4)], BULLET_TO_EFFECT) > 0
        file = next(f for f in self.all if leaf(f[1]) == "EquipParamWeapon.param"); weapons = reg.Param(file[2])
        for r in weapons.rows.values(): count[1] += mark(r, [get16(r, o) for o in (202, 204, 206, 396)], (68, 72, 76), 485) > 0
        # A cocktail also throws projectiles that do no damage, to carry the others: were one to touch an enemy, only the weapon would leave a trace
        bullets, judges = self.er["Bullet"].rows, self.er["BehaviorParam_PC"].rows; carriers = 0
        for first in range(8900, 8942, 3):                             # three throws per cocktail
            throws = []
            for r in filter(None, (judges.get(row_of(first + k)) for k in range(3))):
                todo, chain = [get(r, 12)] if r[9] == 1 else [], []
                while todo:
                    n = todo.pop()
                    if n in bullets and n not in chain: chain.append(n); todo += [get(bullets[n], 104), get(bullets[n], 172)]
                throws.append({n: {get(bullets[n], o) - BASE - 480 for o in BULLET_TO_EFFECT if BASE + 481 <= get(bullets[n], o) <= BASE + 484} for n in chain})
            whole = {e for t in throws for es in t.values() for e in es}          # a throw without any element, such as a pool on the ground, has the cocktail's
            for t in throws:
                kinds = {e for es in t.values() for e in es} or whole
                for n in t:
                    if len(kinds) == 1 and not t[n]: carriers += mark(bullets[n], [e in kinds for e in range(1, 5)], BULLET_TO_EFFECT) > 0
        file[2] = weapons.pack(); print(f"elemental traces: {count[0]} attacks, {count[2]} projectiles, {count[1]} weapons, {carriers} carriers")

    def pack(self):
        for k, t in self.er.items(): self.files[k][2] = t.pack()

class Dagger:
    """The Duchess's Magical Dagger: a hit of her dagger alone (variant 150 here, 117 in Nightreign), then the blade stays infused."""
    sfx_events, VARIANT = SFX_EVENTS, (117, 150)
    def __init__(self, port):
        self.port = port; self.effect, self.effect_file, self.point = port.effect, port.effect_file, port.point; port.hero = 4
        for k, i in enumerate((880, 881, 882, 883)): port.borrow(i, BASE + 354 + k)          # numbers taken in Elden Ring
        rows = port.er["SpEffectParam"].rows
        for k in (354, 356): struct.pack_into("<i", rows[BASE + k], 296, BASE + k + 1)
    def behaviour(self, j):
        old, new = (300000000 + 1000 * v + j - 3000 for v in self.VARIANT); port = self.port
        rows = port.er["BehaviorParam_PC"].rows; assert new not in rows
        r = rows[new] = bytearray(port.nr["BehaviorParam_PC"].rows[old]); assert r[9] == 0
        struct.pack_into("<2i", r, 0, self.VARIANT[1], j - 3000); struct.pack_into("<i", r, 12, port.attack(get(r, 12))); return j
    def infuse(self, t):
        n = 0
        for anim in t.anims:
            for _, kind, p in t.events(anim):
                if kind == 331: struct.pack_into("<i", t.d, p, {880: BASE + 354, 882: BASE + 356}[struct.unpack_from("<i", t.d, p)[0]]); n += 1
        assert n == 2

class Beast:
    """What the beast's animations (creature c0010) use: body attacks, projectiles and attachment points. In Nightreign
    it strikes with its own damage, 96 for the first hit; here it follows the hero's weapon, in the same ratio as with his katana."""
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
            src = self.hits[i]; r = rows[new] = bytearray(rows[800000200])      # model: a hit given by the body
            base = struct.unpack_from("<5H", src, 80)
            for a_, b in ((0, 62), (90, 92), (98, 100), (114, 115)): r[a_:b] = src[a_:b]                    # range, points, guard, knockback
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
                assert row_of(new) not in rows; r = rows[row_of(new)] = bytearray(rows[2100]); r[9] = src[9]; struct.pack_into("<2i", r, 0, 0, new % 1000); struct.pack_into("<i", r, 12, ref)      # short number, otherwise the hit is ignored
                self.judges[j] = new
        return self.judges[j]

    def dress(self, t, anim):
        """Finishes an animation: its projectiles start from the beast's points, its weapons are put away."""
        for at, kind, p in t.events(anim):
            if kind == 2: struct.pack_into("<i", t.d, p, self.point(get(t.d, p)))
        t.remove(anim, {at for at, kind, _ in t.events(anim) if kind == 150}); t.add(anim, 0.0, 60.0, 150, struct.pack("<4i", BEAST_VIEW, 0, 0, 0))
        t.add(anim, 0.0, 60.0, 710, bytes((1, 1)) + bytes(14))

def effect_archive(port, er_binders, nr_files, models):
    """Effect archive: the added FXRs, their lists, and the textures and models Elden Ring does not have."""
    have = {leaf(f[1]).lower() for b in er_binders for f in b}
    moved = {f"s{k:05}": (k, v, flver.true_size((models / f"s{v:05}.flver").read_bytes())) for k, v in SFX_MODELS.items()}
    todo, out = set(port.sfx), {}
    while todo:
        i = todo.pop(); name = f"f{i:09}.fxr"; new = fxr.convert(nr_files[name][2]); out[name] = new
        for sub in fxr.references(new):
            if sub > 0 and port.effect_file(sub) and sub in port.sfx and f"f{sub:09}.fxr" not in out: todo.add(sub)
        listing = nr_files[f"f{i:09}.ffxreslist"][2]; out[f"f{i:09}.ffxreslist"] = listing
        for line in listing.decode("ascii").split():
            stem = leaf(line).lower().rsplit(".", 1)[0]
            if stem in moved and line.lower().endswith(".sib"):
                old, k, data = moved[stem]; out[name], n = fxr.renumber(new, old, k); assert n, (name, old); new = out[name]
                out[f"s{k:05}.flver"] = data; at = re.escape(line.encode()); swap = line[:-9].encode() + f"{k:05}".encode() + line[-4:].encode()
                listing = out[f"f{i:09}.ffxreslist"] = re.sub(at, lambda _: swap, listing); continue
            for n in (stem + ".tpf", stem + ".flver", stem + ".anibnd"):
                if n in nr_files and n not in have: out[n] = nr_files[n][2]
    folders = {"fxr": ("effect", 0), "tpf": ("tex", 100000), "flver": ("model", 200000), "anibnd": ("hkx", 300000), "ffxreslist": ("ResourceList", 400000)}
    files, count = [], {}
    for n in sorted(out, key=lambda n: (folders[n.rsplit(".", 1)[1]][1], n)):
        folder, first = folders[n.rsplit(".", 1)[1]]; k = count[folder] = count.get(folder, -1) + 1
        files.append([first + k, f"N:\\GR\\data\\INTERROOT_win64\\sfx\\{folder}\\{n}", out[n]])
    return files
