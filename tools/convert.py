"""Converts a Nightreign outfit or weapon for Elden Ring, under a free ID (5000 and up) or an existing one.

  python convert.py "<Elden Ring's Game folder>" <project root> <id>[:<elden ring id>] wp<id> ... [--no-cloth]

`5000`: outfit bd_m_5000. `wp5000`: weapon wp_a_5000, under the same number.

Reads _work/nr and _work/er, writes to mod/parts and mod/material. Running it again for another outfit
keeps the materials already added.
"""
import argparse, ctypes, re, struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import analyze as a
import cloth, flver, hkx

MATDIR = "N:\\GR\\data\\INTERROOT_win64\\material\\matbin\\Parts\\matxml\\"

TEMPLATE = 1540  # Elden Ring file whose headers are reused for a new ID
WEAPON = "0600"  # same for weapons
# The weapon's own animations: Elden Ring's, matched to its player animations. Same bones in both games.
WEAPON_ANIMS = {5020: "1410"}
# Skill models: Nightreign keeps them in three weapon slots Elden Ring does not have. Here, they become extra
# pieces of the character's weapon (Elden Ring accepts four, each with its own animations).
GRAFTS = {5000: (5002, 5003), 5020: (5024, 5022, 5023), 5030: (5031, 5032), 5040: (5041,), 5052: (5051,), 5060: (5061,), 5070: (5071,), 5080: (5082,), 5090: (5092,)}
# Two objects without any mesh, one for each hand, that only carry moving points: here they share the last free piece of the weapon.
# {weapon: ((model, body point, added to the numbers of its points), ...)}, see flver.points_only
PAIRED = {5052: ((5050, 20, 0), (5053, 21, 10))}
HUNG = {5051: (8, 454)}      # object attached to a weapon welded to the skeleton (the claws): (last useful bone, body point), see flver.hang
ASIDE = {5024, 5031, 5032, 5041, 5051, 5082, 5092}   # objects invisible at rest, even if they have their own rest animation (Nightreign hides them another way)
# animation -> frames where the object is visible, [(start, end)] in seconds; None = from start to end, [] = never
SHOWN = {5024: {520000: [(0, 1.97)], 520005: [(0, 1.87)], 525000: None, 525005: [(0, 1.97)]}, 5031: dict.fromkeys((539000, 539005, 539100, 539105)),
         5041: {640000: None}, 5023: {620000: [], 620005: []}, 5071: {670000: []},
         5092: {690000: [(0.3, 2.6)], 690001: [(0, 0.93)], 690005: [(0.73, 2.37)], 690010: [(0.3, 2.6)], 690011: [(0, 0.93)], 695000: [(0.23, 2.03)], 695010: [(0.23, 2.03)]}}
# animations during which the weapon itself is put away, while the object that is part of it stays in the hand
AWAY = {5090: (690000, 690001, 690010, 690011, 695000, 695010)}
SMALL = "0550"   # Elden Ring weapon with the smallest animation files, model for ours
MOVED = {525 + k: 382 + k for k in range(14)}      # the Recluse's spells (see skillgraph.py)
# Elden Ring plays the weapon animation with the same full number (category included) as the character's, provided all the pieces
# have one, the main one included. Nightreign's categories a900-a909 (one per hero) are a290-a299 here (see skillgraph.py).
MOTION = {5000: 290, 5010: 291, 5020: 292, 5030: 293, 5040: 294, 5052: 295, 5060: 296, 5070: 297, 5080: 298, 5090: 299}
OWN_MOVES = (275,)   # Nightreign move categories kept as they are, that also move an object: the Revenant's claws
STILL = (5080,)  # skeleton without any animation: useless in Elden Ring

def read_bnd(b):
    """Returns (header, [[id, path, data], ...])."""
    assert b[:4] == b"BND4" and b[0x30] == 1 and b[0x32] == 4 and struct.unpack_from("<q", b, 0x20)[0] == 0x24
    out = []
    for i in range(struct.unpack_from("<i", b, 12)[0]):
        flags, minus, size, raw, off, fid, name = struct.unpack_from("<IiqqIiI", b, 0x40 + i * 0x24)
        assert flags == 0x40 and minus == -1 and size == raw, "compressed file inside a BND not supported"
        out.append([fid, a.wstr(b, name), b[off:off + size]])
    return b[:0x40], out

def path_hash(p):
    p = p.strip().replace("\\", "/").lower()
    h = 0
    for c in p if p.startswith("/") else "/" + p:
        h = (h * 37 + ord(c)) & 0xFFFFFFFF
    return h

def is_prime(n):
    return n > 1 and all(n % d for d in range(2, int(n ** .5) + 1))

def resampled(anim, bones, seconds, frames):
    """Positions and rotations of every bone of a decoded animation, over `frames` evenly spread images; held on its last one if it is shorter."""
    long, moving, t, r, _ = anim; T, R = (np.repeat(np.array([b[k] for b in bones], float)[None], len(t), 0) for k in (2, 3))
    for i, k in enumerate(moving):                                # the bones it does not move stay at rest; -1: tied to none
        if k >= 0: T[:, k], R[:, k] = t[:, i], r[:, i]
    at = np.clip(np.linspace(0, seconds, frames) / long * (len(T) - 1), 0, len(T) - 1) if len(T) > 1 else np.zeros(frames)
    a_ = at.astype(int); b = np.minimum(a_ + 1, len(T) - 1); w = (at - a_)[:, None, None]
    q = np.where((R[a_] * R[b]).sum(2, keepdims=True) < 0, -R[b], R[b]); R = R[a_] * (1 - w) + q * w
    return T[a_] * (1 - w) + T[b] * w, R / np.linalg.norm(R, axis=2, keepdims=True)

def pad(buf, n):
    buf.extend(b"\0" * (-len(buf) % n))

def write_bnd(head, files):
    n = len(files)
    out = bytearray(head) + bytearray(n * 0x24)
    names = []
    for _, name, _ in files:
        names.append(len(out)); out += name.encode("utf-16-le") + b"\0\0"
    pad(out, 8)
    table = len(out)
    groups = n // 7
    while not is_prime(groups): groups += 1
    lists = [[] for _ in range(groups)]
    for i, (_, name, _) in enumerate(files):
        h = path_hash(name); lists[h % groups].append((h, i))
    out += struct.pack("<qI4B", table + 16 + groups * 8, groups, 0x10, 8, 8, 0)
    k = 0
    for l in lists:
        out += struct.pack("<ii", len(l), k); k += len(l)
    for l in lists:
        for h, i in sorted(l, key=lambda x: x[0]): out += struct.pack("<Ii", h, i)
    end = len(out)
    for i, (fid, _, data) in enumerate(files):
        if data: pad(out, 0x10)
        struct.pack_into("<IiqqIiI", out, 0x40 + i * 0x24, 0x40, -1, len(data), len(data), len(out), fid, names[i])
        out += data
    struct.pack_into("<i", out, 12, n)
    struct.pack_into("<q", out, 0x28, end)
    struct.pack_into("<q", out, 0x38, table)
    return bytes(out)

def tpf_read(b):
    assert b[:4] == b"TPF\0" and b[12:16] == b"\0\3\1\0", "unsupported TPF"
    rows = [struct.unpack_from("<iiBBBBii", b, 16 + i * 20) for i in range(struct.unpack_from("<i", b, 8)[0])]
    assert not any(r[7] for r in rows)
    return b[:16], [[a.wstr(b, r[6]), r[2:6], b[r[0]:r[0] + r[1]]] for r in rows]

def tpf_write(head, textures):
    out, names = bytearray(head) + bytearray(20 * len(textures)), []
    for name, *_ in textures: names.append(len(out)); out += name.encode("utf-16-le") + b"\0\0"
    total = 0
    for i, (_, kind, data) in enumerate(textures):
        struct.pack_into("<iiBBBBii", out, 16 + i * 20, len(out), len(data), *kind, names[i], 0)
        out += data; total += len(data)
    struct.pack_into("<ii", out, 4, total, len(textures))
    return bytes(out)

# The Duchess's cape: luminous veil, transparent where its pattern is dark (`veil` adds this transparency to the texture).
AURA = {"Texture2D_2_AlbedoMap_0": "Texture2D_1_EmissiveMap"}
AURA_VALUES = {"g_GlowScale": (1, 1, 1, 0.15), "0_color_1": (0.918, 0.989, 1, 1, 1)}
VEIL = {"wp_a_5032_em"}
# Nightreign-only shaders -> material (game, name) whose shader exists in Elden Ring with the same inputs.
DONORS = {
    "c[fur][rich].spx": ("er", "c[fur].matbin"),
    "c[fur][rich]_cloth.spx": ("er", "c[c2010]_cloakfur2_cloth.matbin"),
    "c[amsn]_alphaopacity[rich].spx": ("er", "c[c8906]_eyebrow_transparence.matbin"),
    "p[bd_5050]_skin.spx": ("nr", "p[bd_m_5040]_body_sss.matbin"),
    "p[bd_5050]_eye.spx": ("nr", "p[bd_m_5020]_eye.matbin"),
    "p[wp_a_5091]_[chrcustomize][eye].spx": ("nr", "p[bd_m_5020]_eye.matbin"),
    "c[detailblend_light][crossfade].spx": ("nr", "p[wp_a_5080]_metal.matbin"),
    "c[detailblend_light][crossfade]_cloth.spx": ("er", "c[c2010]_cloak_cloth.matbin"),
    "p[wp_a_5032]_auramantle.spx": ("er", "p[bd_m_1640]_em.matbin", AURA, AURA_VALUES),
    "p[wp_a_5032]_auramantle_cloth.spx": ("er", "p[bd_m_1640]_em_cloth.matbin", AURA, AURA_VALUES),
    "c[c0010][amsn].spx": ("er", "c9713_body.matbin"),
    "c[c0010][fur]_tr.spx": ("er", "c[c2270]_fur.matbin", {}),
    "p[wp_a_5092]_bone.spx": ("nr", "p[wp_a_5080]_metal.matbin", {"Texture2D_7_AlbedoMap": "Texture2D_8_AlbedoMap", "Texture2D_8_AlbedoMap": ""}),
    "s[amsn_cl]_alpha.spx": ("er", "s88700_s[amsn]_al.matbin"),
    # the other outfits: frosted cloth, lace veil (cut out instead of see-through), hair with a glow Elden Ring does not have
    "c[crystal]_tr_cloth.spx": ("er", "c[c2100]_fabric_cloth.matbin"),
    "c[amsn]_alphaopacity[rich]_cloth.spx": ("er", "c[c5241]_fabric_cloth.matbin", {}, {"g_BlendMode": (0,), "g_AlphaRef": (50, 128)}),
    "c[c7620]_hair_glow.spx": ("er", "c[c5220]_hair.matbin"),
    "c[c7620]_hair_glow_cloth.spx": ("er", "c[c5220]_hair_cloth.matbin"),
    # the Raider's stela: the luminous matter of Elden Ring's objects, tinted with Nightreign's red
    "c[detailblend][1_0_0_0]_glow[maskscroll].spx": ("er", "aeg301_020_c[c2050]_fc_eye_blue.matbin", {"Texture2D_2_AlbedoMap_0": "Texture2D_7_AlbedoMap",
        "Texture2D_7_NormalMap_4": "Texture2D_0_NormalMap", "Texture2D_1_EmissiveMap": "Texture2D_2_EmissiveMap"}, {"0_color_0": (1, 1, 1, 1, 1), "0_color_1": (1, 0, 0, 1, 2.5)}),
}
# What Elden Ring's most common shaders never get in a vertex (3,413 original meshes for the first one): second tangent, extra
# texture coordinates, first color. With them, the bones of the Undertaker's spear went wrong in some passes: black flashes, stutter.
UNREAD = dict.fromkeys(("c[detailblend].spx", "c[detailblend]_cloth.spx"),
                       {(flver.TANGENT, 4), (flver.UV, 1), (flver.UV, 2), (flver.UV, 3), (flver.COLOR, 0)})
# Effect models whose number means something else in Elden Ring (Ironeye's arrow is a hammer there): {old: new}.
SFX_MODELS = {88240: 78240, 88880: 78880}
SIZES = {0: 1, 4: 4, 5: 8, 8: 4, 9: 8, 10: 12, 11: 16, 12: 20}   # size of a value according to its type
leaf_of = lambda p: p.replace("\\", "/").rsplit("/", 1)[-1].lower()
stem_of = lambda p: leaf_of(p).rsplit(".", 1)[0]

def matbin(d):
    """Returns (shader, {parameter: (type, position)}, {input: (position, texture)}), names without the shader prefix."""
    assert d[:4] == b"MAB\0"
    shader, _, _, params, samplers = struct.unpack_from("<qqIii", d, 8)
    short, p, s = (lambda o: a.wstr(d, o).split("_snp_")[-1]), {}, {}
    for i in range(params):
        name, value, _, kind = struct.unpack_from("<qqIi", d, 0x38 + i * 0x28); p[short(name)] = kind, value
    for i in range(samplers):
        o = 0x38 + params * 0x28 + i * 0x30
        name, path = struct.unpack_from("<qq", d, o); s[short(name)] = o, a.wstr(d, path)
    return leaf_of(a.wstr(d, shader)), p, s

def veil(texture):
    """BC1 -> BC3 texture: colors unchanged, transparency drawn from the brightness of the pattern."""
    name, kind, d = texture; assert d[84:88] == b"DX10" and struct.unpack_from("<i", d, 128)[0] == 72, "BC1 sRGB expected"
    blocks = np.frombuffer(d, "<u2", offset=148).reshape(-1, 4); codes = blocks[:, 2] | blocks[:, 3].astype("<u4") << 16
    c = np.stack([np.stack([blocks[:, k] >> 11 & 31, blocks[:, k] >> 5 & 63, blocks[:, k] & 31], 1) * (255 / np.array([31, 63, 31])) for k in (0, 1)], 1)
    c = np.stack([c[:, 0], c[:, 1], (2 * c[:, 0] + c[:, 1]) / 3, (c[:, 0] + 2 * c[:, 1]) / 3], 1).max(2)
    a_ = np.clip(np.take_along_axis(c, np.stack([codes >> 2 * k & 3 for k in range(16)], 1).astype(int), 1) * 1.4, 0, 255).round().astype(int)
    top, low = a_.max(1), a_.min(1); steps = np.round((top[:, None] - a_) * 7 / np.maximum(top - low, 1)[:, None]).astype(np.uint64)
    index = np.where(steps == 0, 0, np.where(steps == 7, 1, steps + 1)).astype(np.uint64)
    alpha = top.astype(np.uint64) | low.astype(np.uint64) << np.uint64(8)
    for k in range(16): alpha |= index[:, k] << np.uint64(16 + 3 * k)
    head = bytearray(d[:148]); struct.pack_into("<i", head, 20, 2 * struct.unpack_from("<i", d, 20)[0]); struct.pack_into("<i", head, 128, 78)
    return [name, (5, *kind[1:]), bytes(head) + np.concatenate([alpha.astype("<u8").view("<u2").reshape(-1, 4), blocks], 1).astype("<u2").tobytes()]

def translate(d, donor, alias=None, values=None):
    """Elden Ring material carrying the textures and settings of the Nightreign one."""
    (_, sp, ss), (_, dp, ds), out = matbin(d), matbin(donor), bytearray(donor)
    ss = {k: v for k, v in {k: ss.get((alias or {}).get(k, k)) for k in ds}.items() if v}
    for k, (kind, o) in dp.items():
        if alias is not None and k[0] == "0": continue       # another shader: these numbered settings do not mean the same there
        if k in sp and sp[k][0] == kind: out[o:o + SIZES[kind]] = d[sp[k][1]:sp[k][1] + SIZES[kind]]
    for k, v in (values or {}).items(): struct.pack_into(f"<{len(v)}{'i' if dp[k][0] in (4, 5) else 'f'}", out, dp[k][1], *v)
    for k, (o, _) in ds.items():
        out += b"\0" * (len(out) % 2)
        struct.pack_into("<q", out, o + 8, len(out))
        out += (ss[k][1] if k in ss else "").encode("utf-16-le") + b"\0\0"
        if k in ss: out[o + 20:o + 28] = d[ss[k][0] + 20:ss[k][0] + 28]
    # identity of the material: its own source path and key, not the model's
    out += b"\0" * (len(out) % 2)
    struct.pack_into("<q", out, 16, len(out)); out[24:28] = d[24:28]
    out += a.wstr(d, struct.unpack_from("<q", d, 16)[0]).encode("utf-16-le") + b"\0\0"
    return bytes(out)

def full_paths(d):
    """Elden Ring finds the textures of a scenery object through the folder written in its material; Nightreign only puts the file name there.
    Without that folder, they are never loaded and the object is not drawn, without any error."""
    out = bytearray(d)
    for o, path in matbin(d)[2].values():
        if not path or "\\" in path: continue
        folder = f"Asset\\Environment\\texture\\{path[:6].upper()}" if path[:3].upper() == "AET" else "Model\\parts\\tex"
        out += b"\0" * (len(out) % 2); struct.pack_into("<q", out, o + 8, len(out))
        out += f"N:\\GR\\data\\{folder}\\{path}".encode("utf-16-le") + b"\0\0"
    return bytes(out)

def unmask(d):
    """Removes the #NN# labels: they would hide the outfit through its own invisibleFlag flags."""
    out, t = bytearray(d), flver.tables(d)
    for i in range(t["material"][0]):
        o, = struct.unpack_from("<i", d, t["material"][1] + i * 32)
        name = a.wstr(d, o)
        out[o:o + 2 * len(name)] = name.replace("#", "_").encode("utf-16-le")
    return bytes(out)

def sampler_names(d):
    params, samplers = struct.unpack_from("<ii", d, 28)
    return [a.wstr(d, struct.unpack_from("<q", d, 0x38 + params * 0x28 + i * 0x30)[0]) for i in range(samplers)]

def align_textures(d, original, final):
    """When a material is replaced, aligns the model's texture list with the inputs of the new shader.

    `original` and `final`: functions material name -> matbin. One input too many makes the game write outside its
    memory. Rows are rewritten in place: the table keeps its size, only the number per material decreases."""
    t, out, names = flver.tables(d), bytearray(d), {}
    for i in range(t["material"][0]):
        p = t["material"][1] + i * 32
        _, path, count, first = struct.unpack_from("<4i", d, p)
        old, new = original(stem_of(a.wstr(d, path)) + ".matbin"), final(stem_of(a.wstr(d, path)) + ".matbin")
        if old is None or matbin(old)[0] == matbin(new)[0]: continue
        want = {n.split("_snp_")[-1]: n for n in sampler_names(new)}
        rows = []
        for k in range(first, first + count):
            r = list(struct.unpack_from("<8i", d, t["texture"][1] + k * 32))
            n = want.get(a.wstr(d, r[1]).split("_snp_")[-1])
            if n: rows.append((r, n))
        if not rows:                 # another shader family, no common name: all its inputs, in its order
            rows = [(list(struct.unpack_from("<8i", d, t["texture"][1] + k * 32)), n) for k, n in enumerate(sampler_names(new), first)]
            assert len(rows) <= count, "the replacement material has more inputs than the model"
        for k, (r, n) in enumerate(rows): names[first + k] = (r, n)
        struct.pack_into("<i", out, p + 8, len(rows))
        # total size of the material's names, in bytes: name, path, then type and path of each texture
        texts = [a.wstr(d, o) for o in struct.unpack_from("<2i", d, p)] + [x for r, n in rows for x in (n, a.wstr(d, r[0]))]
        struct.pack_into("<i", out, p + 16, sum(2 * len(x) + 2 for x in texts))
    if not names: return d
    # the new names go at the end of the name block, before the data: everything after is shifted
    data, size = struct.unpack_from("<2i", d, 12)
    extra, where = bytearray(), {}
    for _, n in names.values():
        if n not in where: where[n] = data + len(extra); extra += n.encode("utf-16-le") + b"\0\0"
    pad(extra, 16)
    for k, (r, n) in names.items(): struct.pack_into("<8i", out, t["texture"][1] + k * 32, r[0], where[n], *r[2:])
    struct.pack_into("<i", out, 12, data + len(extra))
    return bytes(out[:data] + extra + out[data:])

# Setting blocks (GXList) present in every Elden Ring model that uses these shaders, and absent from
# Nightreign: (before GX00, after GX00). Constant content in the original files.
GXMD = struct.pack("<4s2i3i2f3f", b"GXMD", 792, 44, 1, 457, 11, 0, 0, 1, 1, 1)
GX15 = struct.pack("<4s2i6f", b"GX15", 100, 36, 1, 1, 1, 0, 0, 0)
GX_ITEMS = {
    "c[detailblend][s2].spx": (GXMD, b""), "c[detailblend][s2]_cloth.spx": (GXMD, b""),
    "c[detailblend]_sss.spx": (b"", GX15), "c[face][s2]_sss.spx": (b"", GX15),
    "p[chrcustomize][amsn]_sss.spx": (b"", GX15),
}

def complete_gx(d, final):
    """Adds to the materials the GXList blocks their shader expects in Elden Ring.

    The lists follow each other, without gaps, in the order the materials name them, as in the 639 original models."""
    if not flver.tables(d)["material"][0]: return d       # plain skeleton, no mesh
    t, out, (data,) = flver.tables(d), bytearray(d), struct.unpack_from("<i", d, 12)
    def read(o):
        items = []
        while True:
            kind, _, size = struct.unpack_from("<4s2i", d, o)
            items.append((kind, d[o:o + size])); o += size
            if kind in (b"\xff\xff\xff\x7f", b"\xff\xff\xff\xff"): return items, o
    rows = [struct.unpack_from("<8i", d, t["material"][1] + i * 32) for i in range(t["material"][0])]
    assert all(r[5] for r in rows), "material without a GXList"
    start, end = min(r[5] for r in rows), max(read(r[5])[1] for r in rows)
    block, where, chosen = bytearray(), {}, []
    for r in rows:
        shader = matbin(final(stem_of(a.wstr(d, r[1])) + ".matbin"))[0]
        items, _ = read(r[5])
        before, after = GX_ITEMS.get(shader, (b"", b""))
        have = {k for k, _ in items}
        new = b"" if before[:4] in have else before
        for k, v in items: new += v + (after if k == b"GX00" and after[:4] not in have else b"")
        if new not in where: where[new] = start + len(block); block += new
        chosen.append(where[new])
    # the block grows in place: everything after it is shifted by a multiple of 16
    delta = -(-(len(block) - (end - start)) // 16) * 16
    block += b"\0" * (end - start + delta - len(block))
    def shift(table, size, fields):
        for i in range(t[table][0]):
            for k in fields:
                q = t[table][1] + i * size + k * 4; v, = struct.unpack_from("<i", d, q)
                assert not start < v < end or table == "material" and k == 5, "data in the middle of the GXLists"
                if v >= end: struct.pack_into("<i", out, q, v + delta)
    shift("material", 32, (0, 1)); shift("bone", 128, (3,)); shift("mesh", 48, (6, 7, 9, 11)); shift("layout", 16, (3,)); shift("texture", 32, (0, 1))
    for i, o in enumerate(chosen): struct.pack_into("<i", out, t["material"][1] + i * 32 + 20, o)
    assert t["end"][1] + 32 == struct.unpack_from("<i", d, t["end"][1] + 4)[0], "misplaced bone hierarchy"
    if struct.unpack_from("<i", d, t["end"][1] + 4)[0] >= end: flver.shift_skeleton(out, t["end"][1], delta)
    struct.pack_into("<i", out, 12, data + delta)
    return bytes(out[:start] + block + out[end:])

# Vertex buffer the cloth simulation writes to (hclBufferDefinition, type 4): position, normal, tangent.
# Nightreign: three separate slots. Elden Ring: a single one, interleaved over 20 bytes, as in the converted model.
# Without this translation, the simulation writes outside the buffer and the game crashes a few seconds later.
CLOTH_NR = bytes.fromhex("010c00000204010002040200fa000000000c0004000400000002")
CLOTH_ER = bytes.fromhex("010c00000204000c02040010fa00000000140000000000000002")

def compressor(gamedir):
    dll = ctypes.WinDLL(str(Path(gamedir) / "oo2core_6_win64.dll"))
    defaults = dll.OodleLZ_CompressOptions_GetDefault
    defaults.restype, defaults.argtypes = ctypes.c_void_p, [ctypes.c_int, ctypes.c_int]
    options = (ctypes.c_int32 * 16).from_buffer_copy(ctypes.string_at(defaults(8, 6), 64))
    # Independent 256 KiB blocks: without this, Elden Ring crashes while loading the file.
    options[2], options[3] = 1, 0x40000
    f = dll.OodleLZ_Compress
    f.restype = ctypes.c_int64
    f.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int] + [ctypes.c_void_p] * 4 + [ctypes.c_int64]
    def dcx(head, raw, level=6):
        buf = ctypes.create_string_buffer(len(raw) + 274 * (len(raw) // 0x40000 + 2))
        size = f(8, raw, len(raw), buf, level, options, None, None, None, 0)  # 8 = Kraken
        assert size > 0, "compression failed"
        h = bytearray(head[:0x4C]); struct.pack_into(">II", h, 0x1C, len(raw), size)
        return bytes(h) + buf.raw[:size]
    return dcx

def main():
    p = argparse.ArgumentParser()
    p.add_argument("gamedir"); p.add_argument("root", type=Path); p.add_argument("ids", nargs="+")
    p.add_argument("--no-cloth", action="store_true", help="removes the cloth simulation")
    o = p.parse_args()
    undo, dcx = a.oodle(o.gamedir), compressor(o.gamedir)
    load = lambda q: read_bnd(a.undcx(undo, q.read_bytes()))
    src, ref, mod = o.root / "_work/nr", o.root / "_work/er", o.root / "mod"
    needed, jobs = set(), []

    # Nightreign materials with a shader known to Elden Ring
    base = ref / "material/allmaterial.matbinbnd.dcx"
    target = mod / "material/allmaterial.matbinbnd.dcx"
    raw = a.undcx(undo, base.read_bytes())
    head, mats = read_bnd(raw)
    assert write_bnd(head, mats) == raw, "rebuilt materials differ"
    index = lambda files: {leaf_of(f[1]): f[2] for f in files}
    known, found = index(mats), {}
    for q in (ref / "material").glob("allmaterial_dlc*.dcx"): known |= index(load(q)[1])
    for q in (src / "material").glob("*.dcx"): found |= index(load(q)[1])
    # Elden Ring keeps an unused p[wp_a_5000]_metal material, left over from development: Nightreign's replaces it.
    unused = [k for k in known if k.startswith("p[wp_a_50")]
    for k in unused: del known[k]
    mats = [f for f in mats if leaf_of(f[1]) not in unused]
    shaders = {a.wstr(d, struct.unpack_from("<q", d, 8)[0]).replace("\\", "/").rsplit("/", 1)[-1].lower() for d in known.values()}
    # The same shader does not always have the same parameters in both games. One parameter too many makes the game write
    # outside the planned block: the material is then rewritten on the Elden Ring one whose list is closest.
    signature = lambda d: frozenset((k, v[0]) for k, v in matbin(d)[1].items())
    signatures = {}
    for d in known.values(): signatures.setdefault(matbin(d)[0], {}).setdefault(signature(d), d)
    def material(name):
        if name in known: return known[name]
        d = found[name]; shader = matbin(d)[0]
        if shader not in shaders:
            game, donor, *alias = DONORS[shader]
            d = translate(d, (known if game == "er" else found)[donor], *alias)
        if name.startswith("aeg"): d = full_paths(d)
        assert matbin(d)[0] in shaders
        mine, models = signature(d), signatures[matbin(d)[0]]
        if mine not in models: d = translate(d, models[min(models, key=lambda k: (len(k ^ mine), sorted(k)))])
        return d

    unread = lambda path: UNREAD.get(matbin(material(stem_of(path) + ".matbin"))[0], ())

    # shared textures: those Elden Ring does not have are added to each outfit
    tpf = lambda q: tpf_read(a.undcx(undo, q.read_bytes()))[1]
    shared = {t[0].lower() for q in ("parts/common_body", "other/systex") for t in tpf(ref / f"{q}.tpf.dcx")}
    extra = {t[0].lower(): t for q in ("parts/common_body", "other/systex") for t in tpf(src / f"{q}.tpf.dcx")}
    for q in (src / "parts").glob("wp_a_*.partsbnd.dcx"):
        for f in load(q)[1]:
            if f[1].lower().endswith(".tpf"): extra |= {t[0].lower(): t for t in tpf_read(f[2])[1]}
    def borrowed(k):
        """Texture an outfit takes from another one ("bd_m_5060[5060]_1m" in bd_m_5160): the game has both at hand, we put it in."""
        m = re.match(r"(bd_m_\d{4})\[", k)
        for end in ("", "_l") if m else ():
            for f in load(src / f"parts/{m[1]}{end}.partsbnd.dcx")[1]:
                if f[1].lower().endswith(".tpf"):
                    for t in tpf_read(f[2])[1]: extra.setdefault(t[0].lower(), t)
    def complete(data, suffix, names):
        head, textures = tpf_read(data)
        own = {t[0].lower() for t in textures}
        for m in sorted(names):
            for _, path in matbin(material(m + ".matbin"))[2].values():
                k = stem_of(path) if path else ""
                if not k or k in shared or {k, k + suffix} & own: continue
                if k not in extra: borrowed(k)
                assert k in extra, f"texture not found: {k} ({m})"
                for v in {k, k + suffix}:
                    if v in extra: textures.append(extra[v]); own.add(v)
        textures = [veil(t) if t[0].lower() in VEIL else t for t in textures]
        return tpf_write(head, sorted(textures, key=lambda t: t[0].lower()))
    player = next(f[2] for f in load(ref / "chr/c0000.chrbnd.dcx")[1] if f[2][:5] == b"FLVER")
    def model(data): return complete_gx(align_textures(unmask(flver.face_rest(flver.to_elden_ring(data, unread), player)), found.get, material), material)
    def weapon(n):
        names, jobs = set(), []
        for suffix in ("", "_l"):
            dest = f"parts/wp_a_{n:04}{suffix}.partsbnd.dcx"
            assert not (ref / dest).exists(), f"wp_a_{n} already exists in Elden Ring"
            template = ref / f"parts/wp_a_{WEAPON}{suffix}.partsbnd.dcx"
            raw = a.undcx(undo, template.read_bytes())
            head, original = read_bnd(raw)
            assert write_bnd(head, original) == raw, f"rebuilt file differs: {template.name}"
            folder = original[0][1].rsplit("\\", 2)[0]
            _, files = load(src / dest)
            used, out = {m for f in files if f[1].lower().endswith(".flver") for m in a.flver(f[2])["materials"]}, []
            names |= used
            for fid, name, data in files:
                leaf = name.rsplit("\\", 1)[1]; kind = leaf.lower().rsplit(".", 1)[1]
                if kind == "anibnd" and n in STILL: continue
                if kind == "flver": data = model(data)
                if kind == "tpf": data = complete(data, suffix, used)
                if kind == "anibnd" and n in WEAPON_ANIMS: data = animations(data, WEAPON_ANIMS[n], suffix, fid, n)
                out.append([fid, f"{folder}\\WP_A_{n:04}\\{leaf}", data])
            stem = f"{folder}\\WP_A_{n:04}\\WP_A_{n:04}"
            grafted = graft(n, 1 + max(f[0] - 200 for f in out if 200 <= f[0] < 204), suffix, stem, used)
            if grafted: grafted += bones(out + grafted, stem); together(out + grafted, stem, AWAY.get(n, ()))
            tpf_ = next(f for f in out if f[0] == 100); tpf_[2] = complete(tpf_[2], suffix, used); names |= used
            jobs.append((mod / dest, template.read_bytes(), head, sorted(out + grafted, key=lambda f: f[0])))
        return names, jobs
    def graft(n, first, suffix, stem, used):
        """Skill models added to the weapon: [[id, name, data]] from piece `first` on."""
        out = []
        for k, m in enumerate(GRAFTS.get(n, ()), first):
            files = {f[0]: f[2] for f in load(src / f"parts/wp_a_{m:04}{suffix}.partsbnd.dcx")[1]}
            assert k < 4; used |= set(a.flver(files[200])["materials"])
            shape, place = model(files[200]), None
            if m in HUNG: last, code = HUNG[m]; place = flver.hold_place(next(f[2] for f in load(src / "chr/c0000.chrbnd.dcx")[1] if f[2][:5] == b"FLVER"), code); shape = flver.hang(shape, last, *place)
            out.append([200 + k, f"{stem}_{k}{suffix.upper()}.flver", shape])
            for fid, ext in ((700, "clm2"), (900, "hkx")):   # simulated cloth: same piece number as the model
                if fid in files and not o.no_cloth: out.append([fid + k, f"{stem}_{k}_c.{ext}", files[fid].replace(CLOTH_NR, CLOTH_ER)])
            if 400 not in files and m not in SHOWN: continue
            ahead, anims = show(m, files)
            if place:
                own = hkx.bones(next(f[2] for f in anims if f[0] == 1000000)); still = (0, 0, 0), (0, 0, 0, 1), (1, 1, 1)
                own = [(place[0], -1, *still), ("NF_Hold", 0, tuple(place[1]), hkx.quaternion(place[2].tolist()), (1, 1, 1))] + [(b, up + 2 if up >= 0 else 1, *rest) for b, up, *rest in own]
                anims = [[f[0], f[1], hkx.skeleton(f[2], f"WP_A_{m}", own) if f[0] == 1000000 else hkx.later(f[2], 2) if f[0] >= 1000000000 else f[2]] for f in anims]
            folder, new = stem.rsplit("\\", 1)[0] + "\\hkx_compendium", []
            for i, path, d in anims:
                cat, anim = divmod(i - 1000000000, 1000000)
                if i == 1000000: name = f"skeleton_{k}.hkx"
                elif i == 7000000: name = f"{stem.rsplit(chr(92), 1)[1]}_{k}.compendium"
                else: cat = MOTION[n] if 900 <= cat < 910 else MOVED.get(cat, cat); i = 1000000000 + cat * 1000000 + anim; name = f"a{cat:03}_{anim:06}_{k}.hkx"
                new.append([i, f"{folder}\\{name}", d])
            assert len({f[0] for f in new}) == len(new)
            out.append([400 + k, f"{stem}_{k}.anibnd", write_bnd(ahead, sorted(new, key=lambda f: f[0]))])
        if n in PAIRED: out += paired(first + len(GRAFTS.get(n, ())), PAIRED[n], suffix, stem)
        return out
    def paired(k, hands, suffix, stem):
        """Piece `k`: the points of both hands' objects, hung from the character's hands, with the animations of both."""
        import beast                               # it imports this file
        assert k < 4
        body = next(f[2] for f in load(src / "chr/c0000.chrbnd.dcx")[1] if f[2][:5] == b"FLVER"); frame, points, packs = [], [], []
        for m, code, more in hands:
            files = {f[0]: f[2] for f in load(src / f"parts/wp_a_{m:04}{suffix}.partsbnd.dcx")[1]}; ahead, anims = read_bnd(files[400]); anims = {f[0]: f[2] for f in anims}
            bone, move, turn = flver.hold_place(body, code); at = len(frame); own = hkx.bones(anims[1000000]); still = (0, 0, 0), (0, 0, 0, 1), (1, 1, 1)
            frame += [(bone, -1, *still), (f"NF_Hold_{bone[0]}", at, tuple(move), hkx.quaternion(turn.tolist()), (1, 1, 1))] + [(b, up + at + 2 if up >= 0 else at + 1, *rest) for b, up, *rest in own]
            points += [(ref + more, name, *place) for ref, name, *place in flver.points_of(files[200])]
            packs.append((at + 2, own, anims))
        out = [[200 + k, f"{stem}_{k}{suffix.upper()}.flver", flver.points_only(files[200], frame, points)]]
        lexicon = packs[0][2][7000000]; assert all(p[2][7000000] == lexicon for p in packs), "different Havok types"
        folder, base = stem.rsplit("\\", 1); tracks = [at + i for at, own, _ in packs for i in range(len(own))]
        new = [[1000000, f"{folder}\\hkx_compendium\\skeleton_{k}.hkx", hkx.skeleton(packs[0][2][1000000], f"{base}_{k}", frame)], [7000000, f"{folder}\\hkx_compendium\\{base}_{k}.compendium", lexicon]]
        for i in sorted({i for _, _, anims in packs for i in anims if i >= 1000000000}):
            moves = [beast.decode(anims.get(i, anims[1999000000]), True) for _, _, anims in packs]     # a hand that does not strike rests
            seconds = max(x[0] for x in moves); frames = min(256, max(2, round(seconds * 60) + 1))      # as many images as Nightreign, up to what bake() can hold
            T, R = zip(*(resampled(x, own, seconds, frames) for x, (_, own, _) in zip(moves, packs)))
            new.append([i, f"{folder}\\hkx_compendium\\a{i // 1000000 - 1000:03}_{i % 1000000:06}_{k}.hkx", hkx.bake(next(anims[i] for _, _, anims in packs if i in anims), seconds, np.concatenate(T, 1), np.concatenate(R, 1), None, tracks)])
        return out + [[400 + k, f"{stem}_{k}.anibnd", write_bnd(ahead, new)]]
    def show(m, files):
        """Animation file of an object, with what it takes to show and hide it."""
        ahead, anims = read_bnd(files[400]) if 400 in files else (0, [])
        own = any(f[0] == 7000000 for f in anims) or not (m in ASIDE or m in SHOWN)
        if not own:
            ahead, anims = read_bnd(next(f[2] for f in load(ref / f"parts/wp_a_{SMALL}_l.partsbnd.dcx")[1] if f[0] == 400))
        kept = {f[0]: f for f in anims}; samples = [f[2] for f in anims if f[0] >= 1000000000]
        if not own:                                # one more bone, above all the others, carries the whole object
            bones = [("NF_Root", -1, (0, 0, 0), (0, 0, 0, 1), (1, 1, 1))] + [(b, up + 1, *rest) for b, up, *rest in hkx.pose(files[200])]
            kept = {1000000: [1000000, "", hkx.skeleton(kept[1000000][2], f"WP_A_{m}", bones)], 7000000: kept[7000000]}
        if m in ASIDE or m in SHOWN:
            top, name = hkx.roots(kept[1000000][2])
            if not samples:                        # lighter version, without animation: those of the full model share the same lexicon
                samples = [f[2] for f in read_bnd(next(f[2] for f in load(src / f"parts/wp_a_{m:04}.partsbnd.dcx")[1] if f[0] == 400))[1] if f[0] >= 1000000000]
            sample = min(samples, key=len)
            assert len(top) == 1 and (m in ASIDE or 1999000000 not in kept)
            put = lambda i, windows: kept.__setitem__(i, [i, "", hkx.clip(sample, name, top, windows and [(round(a_ * hkx.FPS), round(b * hkx.FPS)) for a_, b in windows], 8.0 if windows else 1.0)])
            put(1999000000, [] if m in ASIDE else None)
            for anim, windows in SHOWN.get(m, {}).items():
                i = next((k for k in kept if 1900000000 <= k < 1910000000 and k % 1000000 == anim), 1900000000 + anim)
                if i in kept: kept[i] = [i, kept[i][1], hkx.within(kept[i][2], windows)]        # it moves on its own: only the moments when it is seen are added
                else: put(i, windows)
        return ahead, sorted(kept.values(), key=lambda f: f[0])
    def bones(out, stem):
        """As soon as one piece is animated, all must have a skeleton and a rest animation: otherwise the game animates nothing."""
        have = {f[0]: f[2] for f in out}; parts = [f[0] - 200 for f in out if 200 <= f[0] < 204]; new = []
        if not any(400 + k in have for k in parts): return []
        ahead, theirs = read_bnd(next(f[2] for f in load(ref / f"parts/wp_a_{SMALL}_l.partsbnd.dcx")[1] if f[0] == 400))
        kept = {f[0]: f[2] for f in theirs}; sample = min((d for i, d in kept.items() if i >= 1000000000), key=len); base = stem.rsplit("\\", 1)
        for k in parts:
            if 400 + k in have: continue
            tag = f"_{k}" if k else ""; pose = [(b, up + 1, *rest) for b, up, *rest in hkx.pose(have[200 + k])]
            frame = hkx.skeleton(kept[1000000], base[1] + tag, [("NF_Root", -1, (0, 0, 0), (0, 0, 0, 1), (1, 1, 1))] + pose); top, name = hkx.roots(frame)
            anims = [(1000000, f"Skeleton{tag}.hkx", frame), (7000000, f"{base[1]}{tag}.compendium", kept[7000000]), (1999000000, f"a999_000000{tag}.hkx", hkx.clip(sample, name, top, None, 1.0))]
            new.append([400 + k, f"{stem}{tag}.anibnd", write_bnd(ahead, [[i, f"{base[0]}\\hkx_compendium\\{leaf}", d] for i, leaf, d in anims])])
        return new
    def together(out, stem, away):
        """Gives each piece all the animations of the others: failing its own, its rest animation. `away`: those that hide the weapon itself."""
        packs = {f[0] - 400: (f, *read_bnd(f[2])) for f in out if 400 <= f[0] < 404}
        wanted = {x[0] for _, _, anims in packs.values() for x in anims if 1290000000 <= x[0] < 1400000000 or x[0] // 1000000 - 1000 in OWN_MOVES}
        for k, (f, ahead, anims) in packs.items():
            have = {x[0]: x for x in anims}; tag = f"_{k}" if k else ""
            if 1999000000 not in have:
                sample = min((x[2] for x in anims if x[0] >= 1000000000), key=len); top, name = hkx.roots(have[1000000][2])
                rest = hkx.clip(sample, name, top, None, 1.0)
            else: rest = have[1999000000][2]
            folder = have[1000000][1].rsplit("\\", 1)[0]
            if away and not k: top, name = hkx.roots(have[1000000][2]); gone = hkx.clip(min((x[2] for x in anims if x[0] >= 1000000000), key=len), name, top, [], 1.0)
            anims += [[i, f"{folder}\\a{i // 1000000 - 1000:03}_{i % 1000000:06}{tag}.hkx", gone if not k and i % 1000000 in away else rest] for i in wanted - set(have)]
            f[2] = write_bnd(ahead, sorted(anims, key=lambda x: x[0]))
    def animations(data, model, suffix, fid, n):
        """Animations of an Elden Ring weapon, with the skeleton of the Nightreign weapon."""
        ahead, ours = read_bnd(next(f[2] for f in load(ref / f"parts/wp_a_{model}{suffix}.partsbnd.dcx")[1] if f[0] == fid))
        theirs = {f[0]: f[2] for f in read_bnd(data)[1]}
        assert next(f[2] for f in ours if f[0] == 7000000) == theirs[7000000], "different Havok types"
        return write_bnd(ahead, [[i, p.replace(f"WP_A_{model}", f"WP_A_{n:04}"), theirs[i] if i == 1000000 else d] for i, p, d in ours])
    def outfit(pair):
        nr, er = (int(v) for v in (pair.split(":") * 2)[:2])
        names, jobs = set(), []
        for suffix in ("", "_l"):
            new = not (ref / f"parts/bd_m_{er:04}{suffix}.partsbnd.dcx").exists()
            template = ref / f"parts/bd_m_{TEMPLATE if new else er:04}{suffix}.partsbnd.dcx"
            raw = a.undcx(undo, template.read_bytes())
            head, original = read_bnd(raw)
            assert write_bnd(head, original) == raw, f"rebuilt file differs: {template.name}"
            folder = original[0][1].rsplit("\\", 1)[0].rsplit("\\", 1)[0]
            _, files = load(src / f"parts/bd_m_{nr:04}{suffix}.partsbnd.dcx")
            for sex in ("m", "f"):
                # A new ID is unisex (equipModelGender 4): the game only reads bd_m.
                if sex == "f" and (new or not (ref / f"parts/bd_f_{er:04}{suffix}.partsbnd.dcx").exists()): continue
                stem, out = f"BD_{sex.upper()}_{er:04}", []
                used = {m for f in files if f[1].lower().endswith(".flver") for m in a.flver(f[2])["materials"]}
                names |= used
                for fid, name, data in files:
                    leaf = name.rsplit("\\", 1)[1]
                    if o.no_cloth and leaf.lower().endswith(("_c.clm2", "_c.hkx")): continue
                    if leaf.lower().endswith(".flver"): data = model(data)
                    if leaf.lower().endswith("_c.hkx"): data = cloth.fitted(data.replace(CLOTH_NR, CLOTH_ER), nr)  # absent if only bones are simulated
                    if leaf.lower().endswith(".tpf"): data = complete(data, suffix, used)
                    leaf = leaf.upper().replace(f"BD_M_{nr:04}", stem, 1).rsplit(".", 1)[0] + "." + leaf.rsplit(".", 1)[1]
                    if "_C." in leaf: leaf = leaf.replace("_C.", "_c.")
                    out.append([fid, f"{folder}\\{stem}\\{leaf}", data])
                jobs.append((mod / f"parts/bd_{sex}_{er:04}{suffix}.partsbnd.dcx", template.read_bytes(), head, out))
        return names, jobs
    def creature(pair):
        """Nightreign creature ("c3703:c3709:c3703": its own, its number here, its Elden Ring twin). Its graph is the universal one,
        c3703's: the only one naming the moves of every variant; with its twin's, its own moves would never play."""
        nr, er, twin = pair.split(":"); names, jobs = set(), []
        graph = next(f[2] for f in read_bnd(a.undcx(undo, (ref / "chr/c3703.behbnd.dcx").read_bytes()))[1] if f[1].lower().endswith("c9997.hkx"))
        def renamed(d):
            for enc in ("ascii", "utf-16-le"):
                for old in {nr, twin, "c3703"}: d = d.replace(old.encode(enc), er.encode(enc))
            return d
        for part in (".chrbnd", ".behbnd", ".anibnd", "_h.texbnd", "_l.texbnd"):
            dest = f"chr/{er}{part}.dcx"; template = ref / f"chr/{twin}{part}.dcx"; assert not (ref / dest).exists(), dest
            head, original = read_bnd(a.undcx(undo, template.read_bytes())); ours = {f[0]: f for f in original}; out = []
            for fid, name, data in load(src / f"chr/{nr}{part}.dcx")[1]:
                leaf, kind = name.rsplit("\\", 1)[1], name.lower().rsplit(".", 1)[1]
                if part == ".anibnd":                         # only the skeleton, with the number and place of a child creature: without it, Elden Ring does not read its parent's moves
                    if leaf.lower() == "skeleton.hkx": out.append([1000000, f"N:\\GR\\data\\INTERROOT_win64\\chr\\{er}\\hkx\\{leaf}", hkx.named(data, er)])   # its own name: its bones are not in the order of its parent's
                    continue
                if kind == "flver":
                    used = set(a.flver(data)["materials"]); names |= used
                    # its #NN# labels stay: one body holds the heads and weapons of several enemies, and NpcParam says which ones to show
                    data = complete_gx(align_textures(flver.to_elden_ring(data, unread), found.get, material), material)
                elif kind == "tpf": data = complete(data, part[:2], used)
                elif kind == "hkx" and part == ".behbnd": data = renamed(data if leaf.lower() != "c9997.hkx" else graph)
                elif leaf.lower().endswith("_c.hkx"): data = data.replace(CLOTH_NR, CLOTH_ER)
                path = ours[fid][1] if fid in ours else original[0][1].rsplit("\\", 1)[0] + "\\" + leaf
                out.append([fid, path.replace(twin, er), data])
            jobs.append((mod / dest, template.read_bytes(), head, out))
        return names, jobs
    (mod / "chr").mkdir(exist_ok=True)
    def effect_models(_):
        """Renumbered effect models, stored in _work/sfx where skills.py takes them."""
        names, wanted, taken = set(), {f"s{k:05}.flver": f"s{v:05}.flver" for k, v in SFX_MODELS.items()}, set()
        for q in (ref / "sfx").glob("*.dcx"): taken |= {leaf_of(f[1]) for f in load(q)[1]}
        assert not taken & set(wanted.values()); (o.root / "_work/sfx").mkdir(exist_ok=True)
        for q in sorted((src / "sfx").glob("*.dcx")):
            for f in load(q)[1]:
                new = wanted.pop(leaf_of(f[1]), None)
                if new: names |= set(a.flver(f[2])["materials"]); (o.root / "_work/sfx" / new).write_bytes(model(f[2]))
        assert not wanted, wanted
        return names, []
    def thing(name):
        """Scenery object created by a skill ("aeg302_000"): model, animations, collision and textures."""
        home = lambda p: p.replace("W:\\CL\\data\\Target\\", "N:\\GR\\data\\")
        model_, names, jobs = "aeg300_001", set(), []; place = lambda n, k: f"asset/{k}/{k}{n[3:6]}/{k}{n[3:]}"
        (mod / place(name, "aeg")).parent.mkdir(parents=True, exist_ok=True); (mod / place(name, "aet")).parent.mkdir(parents=True, exist_ok=True)
        template = ref / f"{place(model_, 'aeg')}.geombnd.dcx"; sample = read_bnd(next(f[2] for f in load(template)[1] if f[0] == 400))
        for end in (".geombnd.dcx", "_l.geomhkxbnd.dcx"):                # collisions have exactly the same format in both games
            template = ref / f"{place(model_, 'aeg')}{end}"; head, original = read_bnd(a.undcx(undo, template.read_bytes())); out = []
            for fid, path, data in load(src / f"{place(name, 'aeg')}{end}")[1]:
                if path.lower().endswith(".flver"): names |= set(a.flver(data)["materials"]); data = model(data)
                if path.lower().endswith(".anibnd"):
                    # the game does not animate a projectile's object: it would freeze it on the first frame, buried underground. The skeleton alone (and the compendium describing its types) leaves it upright.
                    anims = [f for f in read_bnd(data)[1] if f[1].lower().endswith(("skeleton.hkx", ".compendium"))]; assert len(anims) == 2
                    for f in anims: f[1] = home(f[1])
                    data = write_bnd(sample[0], anims)
                out.append([fid, home(path), data])
            jobs.append((mod / f"{place(name, 'aeg')}{end}", template.read_bytes(), head, out))
        for suffix in ("", "_l"):
            template = (ref / f"{place(model_, 'aet')}{suffix}.tpf.dcx").read_bytes()
            files = complete(a.undcx(undo, (src / f"{place(name, 'aet')}{suffix}.tpf.dcx").read_bytes()), suffix, names)
            packed = dcx(template, files); assert a.undcx(undo, packed) == files; (mod / f"{place(name, 'aet')}{suffix}.tpf.dcx").write_bytes(packed)
        return names, jobs
    def bare(name):
        """Elden Ring's bare legs ("lg_f_0000"): one piece of the underwear has no mask number, and sticks out of tight outfits. It takes the others'."""
        path = f"parts/{name}.partsbnd.dcx"; template = (ref / path).read_bytes(); head, files = read_bnd(a.undcx(undo, template))
        for f in files:
            if not f[1].lower().endswith(".flver"): continue
            d = bytearray(f[2]); n, at = flver.tables(d)["material"]; rows = [at + 32 * k for k in range(n)]
            called = lambda r: a.wstr(d, struct.unpack_from("<i", d, r)[0])
            bad, good = [r for r in rows if not called(r).startswith("#")], [r for r in rows if called(r).startswith("#55#")]; assert len(bad) == 1 and good
            d[bad[0]:bad[0] + 4] = d[good[0]:good[0] + 4]; f[2] = bytes(d)
        return set(), [(mod / path, template, head, files)]
    kinds = {"wp": lambda i: weapon(int(i[2:])), "lg": bare, "c": creature, "sfx": effect_models, "aeg": thing}
    with ThreadPoolExecutor(4) as pool:
        for names, new in pool.map(lambda i: next((f for k, f in kinds.items() if i.startswith(k)), outfit)(i), o.ids): needed |= names; jobs += new

    def build(job):
        dest, dcx_head, head, out = job
        packed = dcx(dcx_head, write_bnd(head, out))
        assert [x[2] for x in read_bnd(a.undcx(undo, packed))[1]] == [x[2] for x in out], "differs when read back"
        dest.write_bytes(packed)
        return f"{dest.name:28} {len(packed) / 1e6:6.1f} MB  {len(out)} files"
    with ThreadPoolExecutor(8) as pool: print(*pool.map(build, jobs), sep="\n")

    # Additions from earlier conversions are kept, those of the requested outfits are redone.
    before, wanted = len(mats), {m + ".matbin": material(m + ".matbin") for m in needed if m + ".matbin" not in known}
    if target.exists(): wanted = {k: d for k, d in index(load(target)[1]).items() if k not in known} | wanted
    display = {leaf_of(f[1]): f[1].rsplit("\\", 1)[1] for q in (src / "material").glob("*.dcx") for f in load(q)[1] if leaf_of(f[1]) in wanted}
    next_id = max(f[0] for f in mats) + 1
    for i, k in enumerate(sorted(wanted)): mats.append([next_id + i, MATDIR + display[k], wanted[k]])
    packed = dcx(base.read_bytes(), write_bnd(head, mats))
    assert len(read_bnd(a.undcx(undo, packed))[1]) == len(mats)
    target.write_bytes(packed)
    print(f"{len(jobs)} parts files, {len(mats) - before} materials added ({before} -> {len(mats)})")

if __name__ == "__main__":
    main()
