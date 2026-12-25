"""Nightreign's relics: four talismans per hero, sold by merchants further and further away, and the grail.

Called by skills.py. A talisman only carries a mute effect, BASE + 600 + rank: the script (nightfarer.lua, part 4b) makes
something of it, and only for the hero concerned. Names, descriptions and images come from Nightreign.
"""
import re, struct
from concurrent.futures import ThreadPoolExecutor
import analyze as a
import regulation as reg
from convert import read_bnd, write_bnd

BASE = 9700000
RELIC = BASE + 600                    # effect of the talisman of rank k, i.e. 4 x (hero - 1) + tier (0 to 3)
VESSEL = 7700000                      # item (EquipParamGoods)
ITEM = lambda k: 7700000 + 10 * k     # EquipParamAccessory. The game's inventory loses numbers from 0x800000 (8388608) on

# From weakest to strongest: (merchant, first row of their stall in ShopLineupParam, price in runes)
SHOPS = (("Limgrave, coast near the Church of Elleh", 100575, 2000), ("Liurnia, south", 100625, 6000),
         ("Altus Plateau", 100750, 12000), ("Mountaintops of the Giants", 100900, 25000))
KALE, VESSEL_PRICE = 100500, 1000

# name (AntiqueName), effect (AttachEffectName), penalty. Relics without a name of their own each take that of a different scene.
FLASK, STAMINA, HEALTH, GAUGE, HURT, AFFINITY, WEAK = 6840100, 8760200, 330801, 6840200, 340701, 8761100, 8810000
RELICS = (
    (11000, 7020000), (11002, 7032400), (102, 7010500), (11001, 7033200, GAUGE),            # Wylder
    (12002, 7012000), (12001, 7011000), (128, 6500100), (12000, 7011600, STAMINA),          # Guardian
    (13001, 7280000), (13002, 7034700), (129, 7034600), (30029, 7270100, FLASK),            # Ironeye
    (14002, 7032700), (14001, 7010700), (14000, 7290000), (30020, 6500300, HEALTH),         # Duchess
    (15000, 7031300), (15002, 7090300), (111, 6500400), (30002, 7310000, AFFINITY),         # Raider
    (16001, 7220000), (16002, 7011200), (120, 7010900), (30011, 7031200, HURT),             # Revenant
    (110, 6500600), (17001, 7032800), (17002, 7034100), (30001, 7032900),                   # Recluse; the last one carries its penalty within
    (18000, 7034500), (18002, 7011700), (119, 6500700), (30010, 7034400),                   # Executor; likewise
    (19001, 7036300), (118, 7036500), (19000, 7036400), (30019, 6500800, WEAK),             # Scholar
    (19050, 7036900), (19051, 7036800), (101, 7037300), (30028, 6500900, GAUGE))            # Undertaker
ICONS = (19153, 19154, 19108, 19152, 19172, 19171, 19107, 21864, 19168, 19169, 19111, 19311, 19157, 19156, 19155, 19310, 19158, 19160, 19109, 19308,
         19175, 19176, 19110, 19309, 19105, 19165, 19166, 19304, 19161, 19163, 19106, 19305, 19183, 19102, 19182, 19306, 19180, 19181, 19104, 19307)
VESSEL_NAME, VESSEL_ICON = 9650, 19008                 # Sacred Erdtree Grail
assert len(RELICS) == len(ICONS) == len(set(ICONS)) == len({r[0] for r in RELICS}) == len({r[1] for r in RELICS}) == 40

ROOM = 260                            # room kept in the grail's description for the list the DLL writes there
VESSEL_TEXT = {
    "engus": ("Adds up to three relic slots to the equipment screen", "Relics are equipped in its slots, on the row below the talismans.\nTalisman slots do not accept relics."),
    "frafr": ("Ajoute jusqu'à trois emplacements de reliques à l'écran d'équipement", "Les reliques s'équipent dans ses emplacements, sur la rangée sous les talismans.\nLes emplacements de talismans n'acceptent pas les reliques."),
    "deude": ("Fügt dem Ausrüstungsmenü bis zu drei Reliktplätze hinzu", "Relikte werden in seinen Plätzen angelegt, in der Reihe unter den Talismanen.\nTalismanplätze nehmen keine Relikte auf."),
    "itait": ("Aggiunge fino a tre spazi per reliquie alla schermata dell'equipaggiamento", "Le reliquie si equipaggiano nei suoi spazi, nella fila sotto i talismani.\nGli spazi dei talismani non accettano reliquie."),
    "spaes": ("Añade hasta tres espacios de reliquia a la pantalla de equipo", "Las reliquias se equipan en sus espacios, en la fila bajo los talismanes.\nLos espacios de talismán no admiten reliquias."),
    "porbr": ("Adiciona até três espaços de relíquia à tela de equipamento", "As relíquias são equipadas nos espaços dele, na fileira abaixo dos talismãs.\nOs espaços de talismã não aceitam relíquias."),
    "polpl": ("Dodaje do trzech miejsc na relikwie na ekranie ekwipunku", "Relikwie zakłada się w jego miejscach, w rzędzie pod talizmanami.\nMiejsca na talizmany nie przyjmują relikwii."),
    "rusru": ("Добавляет до трёх ячеек для реликвий на экран снаряжения", "Реликвии надеваются в его ячейки, в ряду под талисманами.\nЯчейки талисманов не принимают реликвии."),
    "jpnjp": ("装備画面に、遺物の装備枠を三つまで追加する", "遺物は、タリスマンの下の段にある聖杯の枠に装備する\nタリスマンの枠に、遺物を装備することはできない"),
    "korkr": ("장비 화면에 유물 칸을 세 개까지 추가한다", "유물은 탈리스만 아랫줄에 있는 성배의 칸에 장착한다.\n탈리스만 칸에는 유물을 장착할 수 없다."),
    "zhocn": ("在装备画面中增加最多三个遗物栏位", "遗物装备在护符下方一行的圣杯栏位中。\n护符栏位无法装备遗物。"),
    "zhotw": ("在裝備畫面中增加最多三個遺物欄位", "遺物裝備在護符下方一列的聖杯欄位中。\n護符欄位無法裝備遺物。"),
    "araae": ("يضيف ما يصل إلى ثلاث خانات للآثار في شاشة العتاد", "توضع الآثار في خاناته، في الصف أسفل التعويذات.\nخانات التعويذات لا تقبل الآثار."),
    "thath": ("เพิ่มช่องสมบัติตกทอดในหน้าจออุปกรณ์ได้สูงสุดสามช่อง", "สวมสมบัติตกทอดในช่องของจอกนี้ ซึ่งอยู่แถวใต้เครื่องราง\nช่องเครื่องรางสวมสมบัติตกทอดไม่ได้"),
    "spaar": ("Añade hasta tres espacios de reliquia a la pantalla de equipo", "Las reliquias se equipan en sus espacios, en la fila bajo los talismanes.\nLos espacios de talismán no admiten reliquias.")}

def rows(files):
    """Talismans, grail and stalls. Each merchant owns a range of 25 rows, part of which is free: ours are added there, and
    the Twin Maiden Husks take them over with the merchant's bell bearing. No Elden Ring row is changed."""
    find = lambda k: next(f for f in files if f[1].replace("\\", "/").rsplit("/", 1)[-1] == k + ".param")
    names = ("EquipParamAccessory", "EquipParamGoods", "ShopLineupParam"); charms, goods, shop = (reg.Param(find(k)[2]) for k in names)
    groups = {struct.unpack_from("<h", r, 72)[0] for r in charms.rows.values()}; assert not groups & set(range(9700, 9740))
    for k in range(40):
        r = charms.add(ITEM(k), 1000); price = SHOPS[k % 4][2]
        struct.pack_into("<i", r, 4, RELIC + k); struct.pack_into("<f", r, 12, 0.5); struct.pack_into("<3i", r, 20, 0, price // 10, 408000 + k)       # sorting: the game only lists 400000 and up among talismans
        struct.pack_into("<H", r, 38, ICONS[k]); struct.pack_into("<h", r, 72, 9700 + k)
    r = goods.add(VESSEL, 2070); assert struct.unpack_from("<i", r, 32)[0] == 7090       # the lantern: a unique item
    struct.pack_into("<2i", r, 4, -1, -1); r[66] = r[72] = 0                            # nothing to use: no effect, no gesture, no quick slot
    struct.pack_into("<i", r, 32, 7089); struct.pack_into("<i", r, 96, -1); struct.pack_into("<H", r, 48, VESSEL_ICON); struct.pack_into("<i", r, 76, -1)
    def sell(first, item, price, kind):
        i = next(i for i in range(first + 1, first + 25) if i not in shop.rows); r = shop.rows[i] = bytearray(shop.size)
        struct.pack_into("<5ih2B", r, 0, item, price, -1, 0, 0, -1, 0, kind); struct.pack_into("<h", r, 26, 1); struct.pack_into("<f", r, 32, 1.0)
        struct.pack_into("<3ih", r, 36, -1, -1, -1, -1)
    sell(KALE, VESSEL, VESSEL_PRICE, 3)
    for tier, (_, first, price) in enumerate(SHOPS):
        for k in range(tier, 40, 4): sell(first, ITEM(k), price, 2)
    for k, t in zip(names, (charms, goods, shop)): find(k)[2] = t.pack()

def texts(root, undo, dcx):
    """Names and descriptions, in every language: Nightreign's, the effect first as on Elden Ring's talismans."""
    def one(folder):
        lang, src = folder.name, {}
        for f in sorted((root / f"_work/nr/msg/{lang}").glob("item*.dcx")):
            for i, _, d in read_bnd(a.undcx(undo, f.read_bytes()))[1]:
                i = {403: 47, 405: 49, 409: 44, 419: 10}.get(i, i)
                if i in (47, 49, 44, 10): src[i] = {k: v for k, v in reg.fmg_read(d).items() if v and v.strip()} | src.get(i, {})
        line = lambda i: re.sub(r"\s*[(（][^)）]*[)）]\s*$", "", " ".join(src[44][i].split()))        # "(greatsword only)": not here
        names, infos, captions = {}, {}, {}
        for k, (name, effect, *curse) in enumerate(RELICS):
            says = [line(i) for i in (effect, *curse)]
            names[ITEM(k)], infos[ITEM(k)] = src[47][name].strip(), "\n".join(says)
            captions[ITEM(k)] = "\n".join(says) + ("\n\n" + src[49][name].strip() if name in src[49] else "")
        info, use = VESSEL_TEXT[lang]
        want = {13: names, 23: infos, 27: captions, 10: {VESSEL: src[10][VESSEL_NAME]}, 20: {VESSEL: info}, 24: {VESSEL: use + "\n\n" + " " * ROOM}}
        path = folder / "item_dlc02.msgbnd.dcx"; raw = path.read_bytes(); head, files = read_bnd(a.undcx(undo, raw))
        for f in files:
            if f[0] in want:
                t = reg.fmg_read(f[2]); assert not any(t.get(k) for k in want[f[0]]), f"{lang}: text already in use"
                f[2] = reg.fmg_write(f[2], t | want[f[0]]); assert reg.fmg_read(f[2]) == t | want[f[0]]
        packed = dcx(raw, write_bnd(head, files)); assert read_bnd(a.undcx(undo, packed))[1] == files; path.write_bytes(packed)
    with ThreadPoolExecutor(4) as pool: list(pool.map(one, sorted(p for p in (root / "mod/msg").iterdir() if p.is_dir())))
