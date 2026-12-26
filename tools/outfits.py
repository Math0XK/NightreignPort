"""The heroes' other outfits: five each, as in Nightreign, sold by merchants away from the main road.

Called by classes.py (armor rows, stalls, texts), skilldata.py (effects) and portraits.py (images). An outfit protects and works like the
hero's first one: only its looks change. As with the first one, whoever wears it has that hero's skills.
"""
import struct
import regulation as reg

ARMOR = 9500100                       # first outfit of hero n: ARMOR + 10000 * (n - 1), see classes.py
ROW = lambda n, kind: ARMOR + 10000 * (n - 1) + 100 * kind
NAME = lambda n, kind: 40000 + 100 * (n - 1) + kind           # name in Nightreign (GoodsName)
FACE = lambda n, kind: 49000 + 100 * (n - 1) + kind           # full-length image in Nightreign (MENU_Character)
ICON = lambda n, kind: 9000 + 100 * (n - 1) + (kind or 5)     # icon and large image; Elden Ring only uses 9000 there
SMALL = lambda n, kind: 9000 + 100 * (n - 1) + kind           # icon in Nightreign

# From the nearest to the furthest: Nightreign's number of the outfit, price in runes, and two merchants (first row of their stall in
# ShopLineupParam): heroes 1 to 5 at the first, 6 to 10 at the second. None of them sells relics (relics.py).
TIERS = (
    (10, 1500, (("Limgrave, Saintsbridge", 100525), ("Weeping Peninsula, Isolated Merchant's Shack", 100650))),
    (20, 4000, (("Liurnia, main gate of the Academy", 100675), ("Liurnia, north of Bellum Church", 100700))),
    (50, 8000, (("Caelid, Highway North", 100800), ("Caelid, south", 100825))),
    (60, 14000, (("Capital Outskirts, Hermit Merchant's Shack", 100725), ("Mt. Gelmir, north", 100775))),
    (30, 25000, (("Ainsel River, Uhl Palace Ruins", 100950), ("Mohgwyn Palace", 100975))),
)
KINDS = tuple(t[0] for t in TIERS)
ALL = [(n, kind) for n in range(1, 11) for kind in KINDS]
MODELS = [m for m in range(5100, 5700, 10) if not 5400 <= m < 5500]          # the same list is in install.py, which converts them

TEXT = {
    "engus": ("Outfit of a Nightfarer: {0}", "Protects like the hero's first outfit. Whoever wears it has the skills of that hero."),
    "frafr": ("Tenue de Nocturne : {0}", "Protège autant que la première tenue du héros. Qui la porte dispose des compétences de ce héros."),
    "deude": ("Kleidung eines Nachtwandlers: {0}", "Schützt wie die erste Kleidung des Helden. Wer sie trägt, erhält die Fertigkeiten dieses Helden."),
    "itait": ("Tenuta di un Crepuscolare: {0}", "Protegge quanto la prima tenuta dell'eroe. Chi la indossa ottiene le abilità di quell'eroe."),
    "spaes": ("Atuendo de un Azote de la Noche: {0}", "Protege igual que el primer atuendo del héroe. Quien lo lleva tiene las habilidades de ese héroe."),
    "spaar": ("Atuendo de un andanoche: {0}", "Protege igual que el primer atuendo del héroe. Quien lo lleva tiene las habilidades de ese héroe."),
    "porbr": ("Traje de um Notívago: {0}", "Protege tanto quanto o primeiro traje do herói. Quem o veste tem as habilidades desse herói."),
    "polpl": ("Strój Mrocznika: {0}", "Chroni tak samo jak pierwszy strój bohatera. Kto go nosi, zyskuje umiejętności tego bohatera."),
    "rusru": ("Облик ночного странника: {0}", "Защищает так же, как первый облик героя. Надевший получает умения этого героя."),
    "jpnjp": ("夜渡りの戦士の衣装：{0}", "性能は、その夜渡りの最初の衣装と同じ\n身に着けた者は、その夜渡りのスキルを使える"),
    "korkr": ("밤을 건너는 전사의 의상: {0}", "성능은 해당 영웅의 첫 의상과 같다.\n착용한 자는 그 영웅의 스킬을 사용할 수 있다."),
    "zhocn": ("渡夜战士的服装：{0}", "性能与该战士最初的服装相同。\n穿上的人能使用该战士的技艺。"),
    "zhotw": ("渡夜戰士的服裝：{0}", "性能與該戰士最初的服裝相同。\n穿上的人能使用該戰士的技藝。"),
    "araae": ("زي عابر الظلام: {0}", "يحمي مثل الزي الأول للبطل. من يرتديه يحصل على مهارات ذلك البطل."),
    "thath": ("ชุดของนักล่ารัตติกาล: {0}", "ป้องกันได้เท่ากับชุดแรกของวีรชน ผู้สวมใส่จะใช้ทักษะของวีรชนคนนั้นได้")}

def source(n, kind):
    """Nightreign's armor row. The numbers of the heroes added by the expansion are 10 further for the last two outfits."""
    return 5000100 + 1000 * (kind + n - 1 + 10 * (kind >= 50 and n > 8))

def model(nr, n, kind):
    """Number of the model. Not always the one expected: the Duchess's Wraith and the Executor's Sable Church are swapped."""
    m, = struct.unpack_from("<H", nr.rows[source(n, kind)], 164); assert m in MODELS, (n, kind, m)
    return m

def rows(prot, shop, nr, there):
    """Armor rows and stalls. Each merchant owns a range of 25 rows, part of which is free: ours are added there, and the Twin Maiden Husks
    take them over with the merchant's bell bearing. No Elden Ring row is changed."""
    seen = set()
    for n in range(1, 11): struct.pack_into("<2H", prot.rows[ARMOR + 10000 * (n - 1)], 166, *[ICON(n, 0)] * 2)
    for kind, price, places in TIERS:
        for n in range(1, 11):
            i, m = ROW(n, kind), model(nr, n, kind); assert i not in prot.rows and there(m), f"outfit {m} not converted"
            r = prot.rows[i] = bytearray(prot.rows[ARMOR + 10000 * (n - 1)]); seen.add(m)
            struct.pack_into("<3H", r, 164, m, ICON(n, kind), ICON(n, kind))
            first = places[n > 5][1]; k = next(k for k in range(first + 1, first + 25) if k not in shop.rows); s = shop.rows[k] = bytearray(shop.size)
            struct.pack_into("<5ih2B", s, 0, i, price, -1, 0, 0, -1, 0, 1); struct.pack_into("<h", s, 26, 1); struct.pack_into("<f", s, 32, 1.0)
            struct.pack_into("<3ih", s, 36, -1, -1, -1, -1)
    assert seen == set(MODELS)

def texts(lang, goods, heroes):
    """Names, short and long descriptions: {fmg: {row: text}}. `goods`: Nightreign's names; `heroes`: {n: name}."""
    info, use = TEXT[lang]; wide = lang in ("jpnjp", "zhocn", "zhotw")
    name = {ROW(n, k): goods[NAME(n, k)].strip() + ("（{}）" if wide else " ({})").format(heroes[n]) for n, k in ALL}
    says = {ROW(n, k): info.format(heroes[n]) for n, k in ALL}
    return {12: name, 22: says, 26: {i: s + "\n\n" + use for i, s in says.items()}}
