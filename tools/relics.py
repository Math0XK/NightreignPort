"""Reliques de Nightreign : quatre talismans par heros, vendus par des marchands de plus en plus lointains, et le reliquaire.

Appele par skills.py. Un talisman ne porte qu'un effet muet, BASE + 600 + rang : c'est le script (nightfarer.lua, partie 4 bis) qui en fait
quelque chose, et seulement pour le heros concerne. Noms, descriptions et images viennent de Nightreign.
"""
import re, struct
from concurrent.futures import ThreadPoolExecutor
import analyze as a
import regulation as reg
from convert import read_bnd, write_bnd

BASE = 9700000
RELIC = BASE + 600                    # effet du talisman de rang k, soit 4 x (heros - 1) + palier (0 a 3)
VESSEL, VESSEL_MARK = 7700000, BASE + 640      # objet (EquipParamGoods), et effet bref de son usage
ITEM = lambda k: 7700000 + 10 * k     # EquipParamAccessory. L'inventaire du jeu perd les numeros a partir de 0x800000 (8388608)

# Du plus faible au plus fort : (marchand, premiere ligne de son etalage dans ShopLineupParam, prix en runes)
SHOPS = (("Necrolimbe, cote pres de l'eglise d'Elleh", 100575, 2000), ("Liurnia, sud", 100625, 6000),
         ("Plateau Altus", 100750, 12000), ("Cimes des Geants", 100900, 25000))
KALE, VESSEL_PRICE = 100500, 1000

# nom (AntiqueName), effet (AttachEffectName), malus. Les reliques sans nom propre prennent chacune celui d'une scene differente.
FLASK, STAMINA, HEALTH, GAUGE, HURT, AFFINITY, WEAK = 6840100, 8760200, 330801, 6840200, 340701, 8761100, 8810000
RELICS = (
    (11000, 7020000), (11002, 7032400), (102, 7010500), (11001, 7033200, GAUGE),            # Rodeur
    (12002, 7012000), (12001, 7011000), (128, 6500100), (12000, 7011600, STAMINA),          # Gardien
    (13001, 7280000), (13002, 7034700), (129, 7034600), (30029, 7270100, FLASK),            # Oeil percant
    (14002, 7032700), (14001, 7010700), (14000, 7290000), (30020, 6500300, HEALTH),         # Duchesse
    (15000, 7031300), (15002, 7090300), (111, 6500400), (30002, 7310000, AFFINITY),         # Forban
    (16001, 7220000), (16002, 7011200), (120, 7010900), (30011, 7031200, HURT),             # Revenante
    (110, 6500600), (17001, 7032800), (17002, 7034100), (30001, 7032900),                   # Anachorete ; le dernier porte son malus en lui
    (18000, 7034500), (18002, 7011700), (119, 6500700), (30010, 7034400),                   # Executeur ; de meme
    (19001, 7036300), (118, 7036500), (19000, 7036400), (30019, 6500800, WEAK),             # Erudit
    (19050, 7036900), (19051, 7036800), (101, 7037300), (30028, 6500900, GAUGE))            # Fossoyeuse
ICONS = (19153, 19154, 19108, 19152, 19172, 19171, 19107, 21864, 19168, 19169, 19111, 19311, 19157, 19156, 19155, 19310, 19158, 19160, 19109, 19308,
         19175, 19176, 19110, 19309, 19105, 19165, 19166, 19304, 19161, 19163, 19106, 19305, 19183, 19102, 19182, 19306, 19180, 19181, 19104, 19307)
VESSEL_NAME, VESSEL_ICON = 9650, 19008                 # Graal sacre de l'Arbre-Monde
assert len(RELICS) == len(ICONS) == len(set(ICONS)) == len({r[0] for r in RELICS}) == len({r[1] for r in RELICS}) == 40

ROOM = 260                            # place gardee dans la description du reliquaire pour la liste que la DLL y ecrit
VESSEL_TEXT = {
    "engus": ("Keeps the effects of talismans you no longer wear", "Use it while wearing talismans: their effects remain once you take them off.\nUse it with none worn to empty it."),
    "frafr": ("Garde les effets de talismans que vous ne portez plus", "À utiliser en portant des talismans : leurs effets demeurent une fois retirés.\nL'utiliser sans talisman porté le vide."),
    "deude": ("Bewahrt die Wirkung abgelegter Talismane", "Beim Tragen von Talismanen benutzen: Ihre Wirkung bleibt nach dem Ablegen bestehen.\nOhne angelegten Talisman benutzen, um es zu leeren."),
    "itait": ("Conserva gli effetti dei talismani non più indossati", "Usalo indossando dei talismani: i loro effetti restano anche dopo averli tolti.\nUsalo senza talismani per svuotarlo."),
    "spaes": ("Conserva los efectos de talismanes que ya no llevas", "Úsalo con talismanes equipados: sus efectos permanecen al quitártelos.\nÚsalo sin ninguno equipado para vaciarlo."),
    "spaar": ("Conserva los efectos de talismanes que ya no llevas", "Úsalo con talismanes equipados: sus efectos permanecen al quitártelos.\nÚsalo sin ninguno equipado para vaciarlo."),
    "porbr": ("Mantém os efeitos de talismãs que você não usa mais", "Use-o com talismãs equipados: os efeitos continuam após removê-los.\nUse-o sem nenhum equipado para esvaziá-lo."),
    "polpl": ("Zachowuje działanie zdjętych talizmanów", "Użyj, nosząc talizmany: ich działanie pozostanie po zdjęciu.\nUżyj bez talizmanów, aby opróżnić."),
    "rusru": ("Сохраняет эффекты снятых талисманов", "Используйте с надетыми талисманами: их эффекты останутся после снятия.\nИспользуйте без талисманов, чтобы опустошить."),
    "jpnjp": ("外したタリスマンの効果を留める", "タリスマンを装備して使うと、外した後も効果が残る\n何も装備せずに使うと、空になる"),
    "korkr": ("벗은 탈리스만의 효과를 간직한다", "탈리스만을 장착한 채 사용하면 벗은 뒤에도 효과가 남는다.\n아무것도 장착하지 않고 사용하면 비워진다."),
    "zhocn": ("保留已卸下护符的效果", "装备护符时使用，卸下后效果依然存在。\n未装备护符时使用则会清空。"),
    "zhotw": ("保留已卸下護符的效果", "裝備護符時使用，卸下後效果依然存在。\n未裝備護符時使用則會清空。")}

def rows(files):
    """Talismans, reliquaire et etalages. Chaque marchand possede une plage de 25 lignes dont une partie est libre : les notres s'y ajoutent, et
    les Jumelles vierges les reprennent avec son grelot. Aucune ligne d'Elden Ring n'est modifiee."""
    find = lambda k: next(f for f in files if f[1].replace("\\", "/").rsplit("/", 1)[-1] == k + ".param")
    names = ("EquipParamAccessory", "EquipParamGoods", "ShopLineupParam"); charms, goods, shop = (reg.Param(find(k)[2]) for k in names)
    groups = {struct.unpack_from("<h", r, 72)[0] for r in charms.rows.values()}; assert not groups & set(range(9700, 9740))
    for k in range(40):
        r = charms.add(ITEM(k), 1000); price = SHOPS[k % 4][2]
        struct.pack_into("<i", r, 4, RELIC + k); struct.pack_into("<f", r, 12, 0.5); struct.pack_into("<3i", r, 20, 0, price // 10, 408000 + k)       # tri : le jeu ne range parmi les talismans que 400000 et la suite
        struct.pack_into("<H", r, 38, ICONS[k]); struct.pack_into("<h", r, 72, 9700 + k)
    r = goods.add(VESSEL, 2070); assert struct.unpack_from("<i", r, 32)[0] == 7090       # la lanterne : un objet unique, qui ne s'use pas
    struct.pack_into("<2i", r, 4, VESSEL_MARK, -1); struct.pack_into("<i", r, 32, 7089); struct.pack_into("<i", r, 96, -1); struct.pack_into("<H", r, 48, VESSEL_ICON); struct.pack_into("<i", r, 76, -1)
    def sell(first, item, price, kind):
        i = next(i for i in range(first + 1, first + 25) if i not in shop.rows); r = shop.rows[i] = bytearray(shop.size)
        struct.pack_into("<5ih2B", r, 0, item, price, -1, 0, 0, -1, 0, kind); struct.pack_into("<h", r, 26, 1); struct.pack_into("<f", r, 32, 1.0)
        struct.pack_into("<3ih", r, 36, -1, -1, -1, -1)
    sell(KALE, VESSEL, VESSEL_PRICE, 3)
    for tier, (_, first, price) in enumerate(SHOPS):
        for k in range(tier, 40, 4): sell(first, ITEM(k), price, 2)
    for k, t in zip(names, (charms, goods, shop)): find(k)[2] = t.pack()

def texts(root, undo, dcx):
    """Noms et descriptions, dans toutes les langues : ceux de Nightreign, l'effet en tete comme sur les talismans d'Elden Ring."""
    def one(folder):
        lang, src = folder.name, {}
        for f in sorted((root / f"_work/nr/msg/{lang}").glob("item*.dcx")):
            for i, _, d in read_bnd(a.undcx(undo, f.read_bytes()))[1]:
                i = {403: 47, 405: 49, 409: 44, 419: 10}.get(i, i)
                if i in (47, 49, 44, 10): src[i] = {k: v for k, v in reg.fmg_read(d).items() if v and v.strip()} | src.get(i, {})
        line = lambda i: re.sub(r"\s*[(（][^)）]*[)）]\s*$", "", " ".join(src[44][i].split()))        # « (espadon uniquement) » : pas ici
        names, infos, captions = {}, {}, {}
        for k, (name, effect, *curse) in enumerate(RELICS):
            says = [line(i) for i in (effect, *curse)]
            names[ITEM(k)], infos[ITEM(k)] = src[47][name].strip(), "\n".join(says)
            captions[ITEM(k)] = "\n".join(says) + ("\n\n" + src[49][name].strip() if name in src[49] else "")
        info, use = VESSEL_TEXT.get(lang, VESSEL_TEXT["engus"])
        want = {13: names, 23: infos, 27: captions, 10: {VESSEL: src[10][VESSEL_NAME]}, 20: {VESSEL: info}, 24: {VESSEL: use + "\n\n" + " " * ROOM}}
        path = folder / "item_dlc02.msgbnd.dcx"; raw = path.read_bytes(); head, files = read_bnd(a.undcx(undo, raw))
        for f in files:
            if f[0] in want:
                t = reg.fmg_read(f[2]); assert not any(t.get(k) for k in want[f[0]]), f"{lang} : texte deja utilise"
                f[2] = reg.fmg_write(f[2], t | want[f[0]]); assert reg.fmg_read(f[2]) == t | want[f[0]]
        packed = dcx(raw, write_bnd(head, files)); assert read_bnd(a.undcx(undo, packed))[1] == files; path.write_bytes(packed)
    with ThreadPoolExecutor(4) as pool: list(pool.map(one, sorted(p for p in (root / "mod/msg").iterdir() if p.is_dir())))
