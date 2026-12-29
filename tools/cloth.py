"""The fabric of the outfits, cut to the size of the hero.

All the outfits are cut for the same body, which the game then draws bigger or smaller (native/src/figure.rs). The simulated fabric keeps its own
lengths, though: at the Revenant's size, a skirt cut for a body of 1 would hang too low and swell. A simulation file (Havok "tagfile") describes its
own types: we read them, then resize every length it holds. The places of the fabric's points are left alone: they follow bones that carry the
hero's size. The volumes that stand for the body are resized whole, places included: the simulation holds them by bones of size 1. A fabric left
larger than the body it goes round never comes to rest: it jumps between two positions, one frame in two, and seems to flicker.
"""
import struct

# Sizes of the heroes, from Wylder to the Undertaker: the same as in native/src/figure.rs
TALL = (1.0, 1.15, 1.0, 0.96, 1.12, 0.85, 1.05, 1.02, 0.97, 0.99)
SWAPPED = {5630: 8, 5670: 4}                                 # two outfits whose number is that of another hero: see outfits.model

LENGTHS = {
    "hclStandardLinkConstraintSet::Link": ("restLength",),
    "hclStretchLinkConstraintSet::Link": ("restLength",),
    "hclCompressibleLinkConstraintSet::Link": ("restLength", "compressionLength"),
    "hclBendLinkConstraintSet::Link": ("bendMinLength", "stretchMaxLength"),
    "hclBendStiffnessConstraintSet": ("maxRestPoseHeightSq",),
    "hclBendStiffnessConstraintSet::Link": ("restCurvature",),
    "hclLocalRangeConstraintSet::LocalConstraint": ("maximumDistance", "maxNormalDistance", "minNormalDistance"),
    "hclTransitionConstraintSet::PerParticle": ("toSimMaxDistance",),
    "hclSimClothData::ParticleData": ("radius",),
    "hclSimClothData::CollidablePinchingData": ("pinchDetectionRadius",),
    "hclCollidable": ("pinchDetectionRadius",),
    "hclSimClothData": ("maxParticleRadius",),
    "hclTaperedCapsuleShape": ("small", "big", "coneApex", "lVec", "dVec", "smallRadius", "bigRadius", "l", "d"),
    "hclCapsuleShape": ("start", "end", "radius", "capLenSqrdInv"),
    "hclSphereShape": ("sphere",),
    "hclVolumeConstraintMx::FrameBatchData": ("frameVector",),
    "hclVolumeConstraintMx::ApplyBatchData": ("frameVector",),
    "hclVolumeConstraintMx::FrameSingleData": ("frameVector",),
    "hclVolumeConstraintMx::ApplySingleData": ("frameVector",),
}
VECTORS = ("small", "big", "coneApex", "lVec", "dVec", "start", "end", "sphere")           # four numbers in a row; "frameVector": four, or sixteen times four
POWER = {"maxRestPoseHeightSq": 2, "capLenSqrdInv": -2}                                     # a length squared, one over a length squared

class Tagfile:
    """Items of a Havok tagfile, with the types it describes: `items` holds (type, address, count)."""
    def __init__(self, d):
        self.sections = {}
        def walk(p, end):
            while p < end:
                word, = struct.unpack_from(">I", d, p); n = word & 0x3FFFFFFF
                self.sections[bytes(d[p + 4:p + 8]).decode("latin1")] = (p + 8, p + n)
                if not word >> 30 & 1: walk(p + 8, p + n)
                p += n
        walk(0, len(d))
        words = lambda *names: next([w.decode("latin1") for w in bytes(d[slice(*self.sections[k])]).split(b"\0")] for k in names if k in self.sections)
        names, fields = words("TST1", "TSTR"), words("FST1", "FSTR")
        def packed(p):
            b = d[p]
            for limit, mask, more in ((0x80, 0x7F, 0), (0xC0, 0x3F, 1), (0xE0, 0x1F, 2), (0xE8, 7, 3), (0xF0, 7, 4)):
                if b < limit: return (b & mask) << 8 * more | int.from_bytes(d[p + 1:p + 1 + more], "big"), p + 1 + more
            return int.from_bytes(d[p + 1:p + 9], "big"), p + 9
        p, _ = self.sections["TNA1"]; count, p = packed(p); self.types = [None]
        for _ in range(count - 1):
            name, p = packed(p); n, p = packed(p)
            for _ in range(n): _, p = packed(p); _, p = packed(p)
            self.types.append({"name": names[name], "parent": 0, "fields": [], "size": 0})
        p, end = self.sections["TBDY"]
        while p < end:
            i, p = packed(p)
            if i == 0: continue
            t = self.types[i]; t["parent"], p = packed(p); has, p = packed(p)
            if has & 1: _, p = packed(p)
            if has & 2: _, p = packed(p)
            if has & 4: _, p = packed(p)
            if has & 8: t["size"], p = packed(p); _, p = packed(p)
            if has & 16: _, p = packed(p)
            if has & 32:
                n, p = packed(p)
                for _ in range(n & 0xFFFF):
                    name, p = packed(p); _, p = packed(p); at, p = packed(p); _, p = packed(p); t["fields"].append((fields[name], at))
            if has & 64:
                n, p = packed(p)
                for _ in range(n): _, p = packed(p); _, p = packed(p)
            if has & 128: _, p = packed(p)
        (a, b), (data, _) = self.sections["ITEM"], self.sections["DATA"]
        self.items = [(kind & 0xFFFFFF, data + at, n) for kind, at, n in (struct.unpack_from("<3I", d, q) for q in range(a, b, 12))]
    def places(self, i): return (self.places(self.types[i]["parent"]) if self.types[i]["parent"] else {}) | dict(self.types[i]["fields"])
    def size(self, i):
        while not self.types[i]["size"]: i = self.types[i]["parent"]
        return self.types[i]["size"]

def resize(d, scale):
    """Simulation file `d`, with all its lengths multiplied by `scale`."""
    file, out = Tagfile(d), bytearray(d)
    for i, start, count in file.items:
        fields = LENGTHS.get(file.types[i]["name"]) if i else None
        if not fields: continue
        size, places, batch = file.size(i), file.places(i), "Batch" in file.types[i]["name"]
        for at in range(start, start + count * size, size):
            for name in fields:
                for k in range(4 if name in VECTORS else 1 if name != "frameVector" else 64 if batch else 4):
                    p = at + places[name] + 4 * k; v, = struct.unpack_from("<f", d, p)
                    if abs(v) < 1e6: struct.pack_into("<f", out, p, v * scale ** POWER.get(name, 1))           # beyond: "no limit"
    return bytes(out)

def scale(model):
    """Size of the hero who wears this model (5000 to 5690)."""
    return TALL[SWAPPED.get(model, model // 10 % 10 + 1) - 1]

def fitted(d, model):
    return d if scale(model) == 1 else resize(d, scale(model))
