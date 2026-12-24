"""Donnees des competences de Nightreign : attaques, projectiles, effets de statut et effets visuels.

Les animations designent une attaque par un numero (6xxx pour une competence, 7xxx pour une technique ultime) que le jeu
traduit en ligne de BehaviorParam_PC. Elden Ring se sert deja de 6xxx et 7xxx : les notres deviennent 8xxx et 9xxx.
"""
import re
import struct
from pathlib import Path
import analyze as a
import fxr
import regulation as reg
from convert import SFX_MODELS, read_bnd, write_bnd
from moveset import SAFE, SHARED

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

# Les competences de Nightreign frappent avec une arme cachee, propre a chaque personnage ; ici c'est l'arme tenue qui donne la force.
# Degats de base de Nightreign, tous elements confondus : (arme de depart, arme de la competence, arme de la technique ultime)
FORCE = {1: (80, 65, 410), 2: (78, 150, 110), 3: (45, 70, 280), 4: (55, 70, 70), 5: (100, 90, 360),
         6: (66, 40, 70), 7: (25, 25, 15), 8: (62, 61, 61), 9: (66, 65, 65), 10: (68, 65, 315)}
# Les fleches de Nightreign n'ajoutent rien a la force de l'arc. Celles d'Elden Ring, si : BOW est la force moyenne d'un arc au fil du jeu.
BOW = 130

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
BASE, ARMOR, BEAST, LEVELS = 9700000, 9500100, 9690000, 90000000
BEAST_VIEW = 1500                                               # ligne de LockCamParam reprise de Nightreign : 8,8 m derriere, 2,2 m de haut
BEAST_POINTS = {n: 320 + k for k, n in enumerate((1, 2, 10, 11, 12, 13, 15, 16, 17, 30, 32, 91, 220, 235, 960))}   # points d'accroche de la bete : numeros libres du corps
BEAST_ANIMS = (670000, 670010)                                  # Executeur : rugissement, puis attente
COOLDOWN = (8, 13.5, 10, 12, 12, 0, 0, 0, 12, 14)             # secondes (HeroParam de Nightreign)

ATTACK = (56, 60, 64, 68, 476)                                 # multiplicateurs d'attaque de SpEffectParam
WAVES = (7105, 7131, 7145)                                    # tirs de l'onde du Tir unique
COCKTAILS = (8000, 8001, 8002, 8003, 8010, 8011, 8012, 8013, 8014, 8015, 8020, 8021, 8022, 8023); COCKTAIL_POWER = 1.2
# Icones d'etat ajoutees par portraits.py : competence (vive, puis grisee), technique ultime, elements absorbes
SKILL_ICON, WAIT_ICON, ULT_ICON, ELEMENT_ICONS = 20800, 20810, 20820, (20831, 20832, 20833, 20834)
GROUPS = (180, 166, 167, 168, 172, 173)    # spCategory ou un effet remplace l'autre (seuls 100 a 174 et 180 le font), libres : competence, ultime, elements, epee maudite
# effets de Nightreign que le script applique lui-meme
SCRIPT_EFFECTS = (701530, 701535, 704011, 704300, 706000, 706001, 706002, 706003, 706010, 706011, 603060, 603061, 707051, 707060, 709000, 709001, 709002,
                  709010, 709011, 709020, 709021, 709055, 709071, 709100, 709300, 705000, 705010, 705050, 708110,
                  706110, 706120, 708010, 708050)                                           # donnes par la DLL (native/src/powers.rs)

# Etats que Nightreign donne au porteur d'une relique : ses animations ont deja l'attaque ou le projectile qui en depend. Effet BASE + 650 + rang
RELIC_STATES = (SAFE, 2016, 2046, 2037, 2392, 2036, 2258, 2394, 2395, 2113, 2032, 2023, 2061, 2066)
RELIC_EFFECTS = (7034702, 7032704, 7031302, 7090306, 7032903, 7034102, 7500601, 7500602, 7500603, 7500604, 7034502, 7011701, 7500702, 7034402, 7034403,
                 7500801, 7036901, 7036801, 7220001, 7220002, 6840100, 8760200, 8761100, 6851200)
GHOST = 1000                                                     # ligne de PhantomParam, apres toutes les autres (table non triee)
# NpcParam : vie, serie de gestes, et ce qui decrit le corps (taille, morceaux visibles, robustesse, objet porte)
NPC_HP, NPC_EFFECT0, SPIRIT_BODY = 36, 76, ((20, 8), (236, 4), (330, 2), (334, 2), (340, 8), (610, 2), (632, 4), (680, 4))

TABLES = {"BehaviorParam_PC": reg.Param, "AtkParam_Pc": reg.Param, "Bullet": reg.Param, "SpEffectParam": reg.Param, "SpEffectVfxParam": Vfx,
          "AssetEnvironmentGeometryParam": reg.Param}
THINGS, BULLET_TO_THING = {302000}, 204                            # objets du decor convertis (convert.thing) : la stele du Forban ; colonne de Bullet qui les cree

class Port:
    sfx_events, hero = SFX_EVENTS, 0                           # hero : personnage dont on convertit les animations
    def __init__(self, er_files, nr_files, known_sfx, nr_sfx):
        find = lambda fs, k: next(f for f in fs if leaf(f[1]) == k + ".param")
        self.all, self.nr_files = er_files, nr_files; self.files = {k: find(er_files, k) for k in TABLES}
        self.er = {k: c(self.files[k][2]) for k, c in TABLES.items()}; self.nr = {k: c(find(nr_files, k)[2]) for k, c in TABLES.items()}
        self.moves = {(get(r, 0), get(r, 4)) for r in reg.table(find(er_files, "BehaviorParam")[2]).values()}      # attaques des creatures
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
        r[850] &= 0xBF; r[364] &= 0xEF                                   # le second, inconnu d'Elden Ring, y fige la duree de l'effet
        for o in EFFECT_TO_EFFECT:
            if get(r, o) > 0 and not self.effect(get(r, o)): struct.pack_into("<i", r, o, -1)
        for o in EFFECT_TO_VFX: self.vfx(get(r, o))
        return True

    def borrow(self, i, new):
        """Copie d'un effet de Nightreign sous un autre numero."""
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
        """Objet du decor cree par un projectile."""
        table = "AssetEnvironmentGeometryParam"; rows = self.er[table].rows
        if i in rows: return True
        if i not in THINGS or not self._new(table, i, i): self.lost.add((table, i)); return False
        r = rows[i] = bytearray(self.nr[table].rows[i]); like = rows[300001]        # la banniere de Radahn : creee par un projectile, elle aussi
        r[8:12], r[14] = like[8:12], like[14]                                        # banque de sons et genre propres a Nightreign
        return True

    def attack(self, i):
        new = atk_id(i)
        if i not in self.nr["AtkParam_Pc"].rows: self.lost.add(("AtkParam_Pc", i)); return 0
        if self._new("AtkParam_Pc", i, new):
            rows = self.er["AtkParam_Pc"].rows; model = rows[600000010]      # une attaque de competence d'Elden Ring
            r = rows[new] = bytearray(self.nr["AtkParam_Pc"].rows[i][:len(model)])
            r[79] = model[79]; r[129] &= 0x7F; r[394] &= 0xEF; r[438:446] = model[438:446]; r[454:456] = model[454:456]
            if 600000000 <= i < 800000000 and r[78] in (122, 123) and get(r, 62) | get(r, 66):
                own, *arms = FORCE[owner(i)]; scale(r, arms[r[78] - 122] / own)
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

    def assault(self, variant, j):
        """Attaque d'une creature que seul Nightreign connait : le laser de Sebastian. Faux si elle n'y existe pas non plus."""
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
        weapons = reg.Param(next(f for f in self.all if leaf(f[1]) == "EquipParamWeapon.param")[2]).rows; kindred = {}
        for w in weapons:
            if 50000000 <= w < 52000000: kindred.setdefault(struct.unpack_from("<i", weapons[w], 4)[0], []).append(sum(struct.unpack_from("<4H", weapons[w], 200)))
        for v, powers in sorted(kindred.items()):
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
                    scale(q, struct.unpack_from("<H", na[struct.unpack_from("<i", model, 0)[0]], 62)[0] / 100 * BOW / (BOW + sum(powers) / len(powers)))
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
            for new in set(self.er["AtkParam_Pc"].rows) - before:      # un sort profite du baton, pas un cocktail : voir aussi les effets 560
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
        # (ces ondes n'atteignent que l'ordinateur qui les tire : entre joueurs, c'est la DLL qui regarde, native/src/allies.rs)
        self.shot(3, 97000040, 10660000, [705000, BASE + 331, 705100], i0=-1, f68=30.0)    # Marche immortelle : la famille ne peut plus mourir ; l'esprit present joue son attaque speciale
        self.mark(680, 0.1); self.er["SpEffectParam"].rows[BASE + 680][364] = 6
        looks = self.er["SpEffectVfxParam"].rows; r = looks[BASE + 681] = bytearray(self.nr["SpEffectVfxParam"].rows[503803])     # coup rejoue par la Duchesse
        self.effect_file(get(r, 0)); r[150:156] = looks[0][150:156]; self.mark(681, 0.5, i368=BASE + 681)
        self.shot(4, 20000951)                                                   # spectres de Rosus, a defaut d'un second esprit

    def family(self):
        """Revenante : Helen, Frederick et Sebastian. Corps et gestes de Nightreign (voir family.py), force d'une cendre d'esprit."""
        find = lambda k: next(f for f in self.all if leaf(f[1]) == k + ".param")
        names = ("NpcParam", "NpcThinkParam", "BuddyParam", "BuddyStoneParam", "EquipParamGoods", "ChrModelParam")
        npc, think, buddy, stone, goods, models = (reg.Param(find(k)[2]) for k in names)
        night = {k: reg.table(next(f[2] for f in self.nr_files if leaf(f[1]) == k + ".param")) for k in ("NpcParam", "NpcThinkParam", "ChrModelParam")}
        effects = self.er["SpEffectParam"].rows; spirit = npc.rows[137030000]      # Helen existe comme cendre dans Elden Ring
        # aspect d'esprit : celui de Nightreign, pale et lumineux ; celui d'Elden Ring se voit a peine
        ghost, looks = reg.Param(find("PhantomParam")[2]), self.er["SpEffectVfxParam"].rows; assert GHOST not in ghost.rows
        ghost.rows[GHOST] = bytearray(reg.table(next(f[2] for f in self.nr_files if leaf(f[1]) == "PhantomParam.param"))[200])
        # Elden Ring eclaire bien plus fort avec les memes valeurs : teintes de Nightreign, intensites reglees a l'oeil sur son rendu
        struct.pack_into("<3f", ghost.rows[GHOST], 0, 0.4, 0.02, 0.9); struct.pack_into("<f", ghost.rows[GHOST], 52, 0.02); find("PhantomParam")[2] = ghost.pack()
        assert self.effect(297004)
        r = effects[BASE + 353] = bytearray(effects[295000]); look = get(r, 368); struct.pack_into("<i", r, 368, BASE + 353)
        looks[BASE + 353] = bytearray(looks[look]); struct.pack_into("<i", looks[BASE + 353], 128, GHOST)
        for k, (body, twin, model, goal, dx, dz) in enumerate(((137030000, 37030000, 3709, 370390, 2.0, 1.0), (143400000, 43400000, 4349, 434090, -3.0, 2.0), (149610000, 49600000, 4961, 496090, -3.0, 0.1))):
            new, src = 100000000 + model * 10000, night["NpcParam"][body + 10]; r = npc.rows[new] = bytearray(npc.rows[twin])
            for o in range(npc.size):                     # ce qui fait d'un ennemi une cendre d'esprit : Helen comparee a l'ennemi dont elle vient
                if spirit[o] != npc.rows[37030000][o]: r[o] = spirit[o]
            for o, n in SPIRIT_BODY: r[o:o + n] = src[o:o + n]
            assert get(r, 528) == 295000; struct.pack_into("<i", r, 528, BASE + 353)
            struct.pack_into("<h", r, 608, struct.unpack_from("<h", src, 610)[0])             # gestes herites : sans ce parent, Elden Ring n'en charge aucun
            struct.pack_into("<i", r, 8, 904027000 + k)                                       # nom affiche au-dessus de sa vie (voir classes.py)
            struct.pack_into("<I", r, NPC_HP, round(get(src, NPC_HP) * 2.1))
            struct.pack_into("<i", r, NPC_EFFECT0, get(src, NPC_EFFECT0)); assert get(src, NPC_EFFECT0) in effects     # serie de gestes
            free = next(o for o in range(NPC_EFFECT0 + 4, NPC_EFFECT0 + 56, 4) if get(r, o) <= 0); struct.pack_into("<i", r, free, 297004)   # « esprit de la Revenante » : leurs intelligences attaquent bien plus avec
            m = think.rows[new] = bytearray(night["NpcThinkParam"][body + 10]); assert len(m) == think.size; struct.pack_into("<i", m, 8, goal)      # voir family.MINDS
            if model not in models.rows: models.rows[model] = bytearray(models.rows[twin // 10000])
            row = buddy.rows[27000000 + 100000 * k] = bytearray(buddy.rows[22000000])
            n = 270000 + 1000 * k                         # l'objet, l'effet et l'esprit doivent porter le meme numero
            struct.pack_into("<3i", row, 4, n, new, new); struct.pack_into("<3f", row, 24, dx, dz, 0.0)
            for t in (goods.rows, effects):
                for level in range(11):
                    if 220000 + level in t: assert n + level not in t; t[n + level] = bytearray(t[220000 + level])
            struct.pack_into("<i", goods.rows[n], 4, n)
        # les steles d'invocation portent plus loin et ne demandent plus d'etre pres d'un lieu precis
        for i, r in stone.rows.items():
            if i: struct.pack_into("<i", r, 0, 1); struct.pack_into("<i", r, 8, 0); struct.pack_into("<h", r, 28, 999); struct.pack_into("<i", r, 32, 0)
        for k, t in zip(names, (npc, think, buddy, stone, goods, models)): find(k)[2] = t.pack()

    def voices(self):
        """Voix des heros : les valeurs 71 a 80 du reglage de voix, que Nightreign ajoute (sons : voir sound.py ; choix : la DLL). Elden Ring
        compte dix de plus pour un corps masculin : les memes voix y repondent aussi de 81 a 90."""
        name = "WwiseValueToStrParam_Switch_PlayerVoiceType.param"; file = next(f for f in self.all if leaf(f[1]) == name); words = reg.Param(file[2])
        night = reg.table(next(f[2] for f in self.nr_files if leaf(f[1]) == name))
        for i in range(71, 91): assert i not in words.rows; words.rows[i] = bytearray(night[71 + (i - 71) % 10]); words.rows[i][:4] = bytes(4)
        file[2] = words.pack()

    def bagcraft(self):
        """Artisanat de l'Erudit : un objet souvent utilise devient plus fort. Pour chaque objet et chaque niveau, une ligne LEVELS + 10 x objet
        + niveau, que le jeu n'utilise jamais, donne a la DLL (bagcraft) l'effet ou le projectile a lancer et le nombre d'usages demande. Dans
        Nightreign : 20 points par usage, seuils dans PlayerCommonParam (positions 564 a 599), sorte d'objet a la position 163."""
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
            if here > there > 0:                                       # l'effet dure plus longtemps dans Elden Ring : les niveaux aussi
                for k in set(effects) - old:
                    t = struct.unpack_from("<f", effects[k], 8)[0]
                    if t >= there > 1: struct.pack_into("<f", effects[k], 8, t * here / there)
            n += 1
        file[2] = goods.pack(); print(n, "objets a niveaux")

    def volley(self, i):
        """Effet qui tire un projectile (champ 152) : au niveau 3, un objet sert aussi aux allies proches."""
        rows, seen, own = self.er["SpEffectParam"].rows, set(), self.er["BehaviorParam_PC"]
        while i > 0 and i in rows and i not in seen:
            seen.add(i); shot = get(rows[i], 152); src = self.nr["BehaviorParam_PC"].rows
            if shot > 0 and shot not in own.rows and shot in src: own.rows[shot] = bytearray(src[shot][:own.size]); self.bullet(get(own.rows[shot], 12))
            i = get(rows[i], 292)

    def point(self, code): return limb(self.hero, code)

    def effect_file(self, i):
        """Vrai si l'effet visuel existe ou existera dans Elden Ring."""
        if i <= 0: return True
        if i in self.known_sfx or i in self.sfx: return True
        if i not in self.nr_sfx: self.lost.add(("fxr", i)); return False
        self.sfx.add(i); return True

    def mark(self, k, seconds=-1.0, source=None, **fields):
        """Effet BASE + k, sans aucune action s'il n'est pas copie de `source`. Champs : f<position>=reel, i<position>=entier."""
        rows = self.er["SpEffectParam"].rows; assert BASE + k not in rows
        r = rows[BASE + k] = bytearray(source or rows[700500]); struct.pack_into("<f", r, 8, seconds)
        for name, v in fields.items(): struct.pack_into("<" + name[0], r, int(name[1:]), v)
        return r

    def markers(self):
        """Effets muets qui disent au script qui est le personnage, si la competence recharge et si un coup a porte."""
        rows = self.er["SpEffectParam"].rows; assert not any(BASE <= i < BASE + 353 or BASE + 358 <= i < BASE + 1000 for i in rows)
        self.effect(700500); add = self.mark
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
        for i, new in SHARED.items(): self.borrow(i, new)
        for k in (340, 341): add(k, 0.9, source=rows[8541], f220=0.0, H342=464)                                                  # chute sans degats, a toute hauteur
        add(332, 0.0, f156=100.0)                                                                   # la fin : plus de vie
        # competences
        add(310, 0.5); struct.pack_into("<i", self.er["Bullet"].rows[40000019], 96, BASE + 310)    # grappin accroche
        for k in range(7): add(320 + k, 1.0, **power(k or 0.01))                                    # Repetition : coups a rejouer
        scale(self.er["AtkParam_Pc"].rows[800000150], 0, 75)
        # Marquage d'Oeil percant : dans Nightreign le moteur pose la marque lui-meme (17 s). Ici c'est un effet de l'attaque : 10 % de degats
        # recus en plus ; la DLL (brand) compte les blessures et brise la marque
        r = add(385, 17.0, **{f"f{o}": 1.1 for o in (*range(28, 56, 4), 464)}); r[364] = 1
        dash = self.er["AtkParam_Pc"].rows[atk_id(600000110)]; struct.pack_into("<i", dash, 28, BASE + 385); dash[126] |= 1      # aucun bouclier ne l'arrete
        wave = self.er["BehaviorParam_PC"].rows                                                      # l'onde du Tir unique : son projectile parent, vide, ne la lache pas
        for j in WAVES: r = wave[row_of(judge(j))]; struct.pack_into("<i", r, 12, get(self.er["Bullet"].rows[get(r, 12)], 104))
        # Transe : 35 % de degats en moins et 10 % d'attaque en plus, 8 s ou 15 s (amelioree) ; encore 10 % apres quatre coups
        for k, i, seconds, g in ((391, 709050, 8.0, 2), (392, 709050, 15.0, 2), (393, 709051, 15.0, 3)):
            self.borrow(i, BASE + k); r = rows[BASE + k]; struct.pack_into("<f", r, 8, seconds); struct.pack_into("<2i", r, 292, -1, -1); r[364] = 7; group(r, g)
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
        # Traces laissees sur un ennemi par un degat elementaire, que l'Anachorete absorbe (voir traces) ; la derniere remplace l'autre
        # (dans Nightreign elle ne s'efface jamais d'elle-meme : ici dix heures, car la DLL efface une trace en vidant son temps restant)
        for k in range(1, 5): group(add(480 + k, 36000.0), 0); rows[BASE + 480 + k][364] = 1       # sur l'ennemi de qui frappe
        # Communion : les ennemis marques par cet effet partagent leurs blessures (DLL, share) ; les frapper soigne
        # Nightreign pose un effet tres bref (708160) qui se change en marque de 20 s (708161). Elden Ring efface aussitot cette marque :
        # c'est donc le premier qui dure
        self.effect(708160); struct.pack_into("<f", rows[708160], 8, 20.0); struct.pack_into("<i", rows[708160], 292, -1)
        # Boule des personnages lies : 708110 sur l'Erudit et ses allies ; les ennemis lies ont la meme (708100 de Nightreign)
        self.effect(708110); struct.pack_into("<H", rows[708110], 342, 0)                          # etat inconnu d'Elden Ring
        rows[708160][368:372], rows[708160][396:400] = rows[708110][368:372], rows[708110][396:400]
        rows[708160][364], rows[708110][364] = 1, 6                                                # cibles : 1 ennemi, 2 allie, 4 soi
        self.bullet(30908010); r = self.er["Bullet"].rows[30908010]; assert get(r, 116) <= 0       # le projectile de la Communion pose les deux
        struct.pack_into("<i", r, 116, 708110)
        # Nightreign ne pose ces effets que sur qui porte deja un etat (champ 696) : 624, permanent chez la Revenante (705012), et 2222, celui
        # des lies. Elden Ring ne connait ni l'un ni l'autre et les refusait ; le projectile ou le script choisit deja qui les recoit.
        for k in (705000, 705010, 705022, 708130): self.effect(k); rows[k][696:700] = bytes(4); rows[k][364] = 7
        # Epee maudite : chaque parade pose 5, 15 ou 20 points selon le coup (le script les compte), la lame se revele a 50 et la frappe
        # la remet au repos : 707052 remplace 707051, ce qu'Elden Ring ne fait que dans certains groupes
        for k in (707051, 707052, 707053, 707055, 707056): self.effect(k)
        for k in (707053, 707055, 707056): r = rows[k]; r[696:700] = bytes(4); struct.pack_into("<2f", r, 8, 0.15, 0.0); struct.pack_into("<i", r, 372, -1)
        struct.pack_into("<i", rows[707052], 292, -1); struct.pack_into("<i", rows[707051], 372, -1)
        for k in (707051, 707052): group(rows[k], 5); rows[k][320:324] = rows[BASE + 1][320:324]
        add(532, 0.0, f156=-3.0)
        for t in range(1, 11): add(560 + t, 12.0, **power(1 + 0.18 * t))      # cocktails : ils suivent le niveau, comme un baton ameliore
        # passifs : effet porte par l'armure, ou applique par le script
        for k in (330, 333): add(k, 1.5, source=rows[705050], i368=-1, i396=-1)          # ne pas mourir : deux effets qui se relaient
        add(331, 0.0, f156=-50.0);                                                                 # Sixieme sens : soin
        add(380, 20.0, i0=20406, i184=15, **power(1.2))                                            # Tenacite
        passive = [0] * 11
        passive[3] = add(403 + 60, source=rows[311000], i0=-1) and BASE + 463                      # Vision d'aigle
        self.effect(703520); assert rows[703520][500:504] == struct.pack("<f", 0.5); passive[4] = 703520     # Pose grandiose : endurance
        passive[5] = 704300                                                                         # Hargne guerriere
        passive[6] = add(466, source=rows[350300], i0=-1, i780=BASE + 361) and BASE + 466; add(361, 0.3); add(362, 4.0)      # Necromancie : ennemi tue
        file = next(f for f in self.all if leaf(f[1]) == "EquipParamProtector.param"); armor = reg.Param(file[2])
        for n in range(1, 11): struct.pack_into("<3i", armor.rows[ARMOR + 10000 * (n - 1)], 40, BASE + n, BASE + 300, passive[n] or -1)
        struct.pack_into("<3i", armor.rows[BEAST + 100], 40, BASE + 8, BASE + 300, -1)
        file[2] = armor.pack()

    def relics(self):
        """Effets des reliques (relics.py) : le script les pose, et la DLL les retire. Les armures qui suivent le niveau sont ici aussi."""
        rows, bodies = self.er["SpEffectParam"].rows, (*range(28, 56, 4), 464)
        for k in range(40): self.mark(600 + k)
        self.mark(640, 0.5)                                                                        # le reliquaire vient de servir
        for k, state in enumerate(RELIC_STATES): self.mark(650 + k, H342=state)
        for i in RELIC_EFFECTS:
            assert self.effect(i), i; r = rows[i]; r[696:700] = bytes(4); r[364] |= 4              # Nightreign les reserve a qui porte un etat ; ici le script choisit
            if struct.unpack_from("<H", r, 342)[0] > 2000: r[342:344] = bytes(2)
        self.mark(670, 20.0, source=rows[3161])                                                    # arme de feu : la graisse d'Elden Ring
        self.mark(671, source=rows[350300], i0=-1, i780=BASE + 361)                                # un ennemi tue
        self.mark(672, 0.0, i236=500)                                                              # Erudit : runes par specimen
        self.mark(673, f16=0.94); self.mark(674, **{f"f{o}": 1.05 for o in bodies})                # malus de Nightreign dont Elden Ring emploie le numero
        self.mark(675, 2.0, i368=1642000)                                                          # repos rapide : la lueur du soin
        assert not any(97006 + k in self.er["BehaviorParam_PC"].rows for k in range(3))
        self.shot(5, 97000060, 10660000, [7031202], i0=-1); self.shot(7, 97000070, 10660000, [7036301], i0=-1)      # la famille ; les allies analyses
        for i in (7031202, 7036301): rows[i][696:700] = bytes(4); rows[i][364] = 6
        self.bullet(12413000); self.shot(6, 12413000)                                              # Domaine magique
        for t in range(1, 11): self.mark(570 + t, **{f"f{o}": 1 - 0.02 * t for o in bodies})       # armures : 2 % de degats en moins tous les 12 niveaux

    def traces(self):
        """Chaque attaque ou arme a element laisse une trace. Multiplicateurs tous egaux : l'element est celui de l'arme."""
        get16 = lambda r, o: struct.unpack_from("<H", r, o)[0]; count = [0, 0, 0]; sort = {}
        def mark(r, power, slots):
            e = max(range(4), key=lambda k: power[k]); free = [o for o in slots if get(r, o) <= 0]
            if power[e] > 0 and free: struct.pack_into("<i", r, free[0], BASE + 481 + e); return 1 + e
            return 0
        for i, r in self.er["AtkParam_Pc"].rows.items():
            by = [get16(r, o) for o in (64, 66, 68, 390)]; own = [get16(r, o) for o in (82, 84, 86, 392)]
            sort[i] = mark(r, own if any(own) else by if len({get16(r, 62), *by}) > 1 and sum(v > 0 for v in by) == 1 else [0] * 4, ATK_TO_EFFECT)
            count[0] += sort[i] > 0
        for r in self.er["Bullet"].rows.values():                      # un projectile ne pose que ses propres effets, pas ceux de son attaque
            e = sort.get(get(r, 0), 0); count[2] += e > 0 and mark(r, [k == e - 1 for k in range(4)], BULLET_TO_EFFECT) > 0
        file = next(f for f in self.all if leaf(f[1]) == "EquipParamWeapon.param"); weapons = reg.Param(file[2])
        for r in weapons.rows.values(): count[1] += mark(r, [get16(r, o) for o in (202, 204, 206, 396)], (68, 72, 76)) > 0
        file[2] = weapons.pack(); print(f"traces d'element : {count[0]} attaques, {count[2]} projectiles, {count[1]} armes")

    def pack(self):
        for k, t in self.er.items(): self.files[k][2] = t.pack()

class Dagger:
    """Dague magique de la Duchesse : un coup propre a sa dague (variante 150 ici, 117 dans Nightreign), puis la lame reste infusee."""
    sfx_events, VARIANT = SFX_EVENTS, (117, 150)
    def __init__(self, port):
        self.port = port; self.effect, self.effect_file, self.point = port.effect, port.effect_file, port.point; port.hero = 4
        for k, i in enumerate((880, 881, 882, 883)): port.borrow(i, BASE + 354 + k)          # numeros pris dans Elden Ring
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

def effect_archive(port, er_binders, nr_files, models):
    """Archive d'effets : les FXR ajoutes, leurs listes, et les textures et modeles qu'Elden Ring n'a pas."""
    have = {leaf(f[1]).lower() for b in er_binders for f in b}
    moved = {f"s{k:05}": (k, v, (models / f"s{v:05}.flver").read_bytes()) for k, v in SFX_MODELS.items()}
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
