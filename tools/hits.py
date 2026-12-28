"""Lists the instant each of the players' attacks lands.

  python tools/hits.py "<Elden Ring's Game folder>" <project root>

A downed ally is raised by hitting them, but the game never makes a hero hit another: the mod counts the blows itself
(native/src/allies.rs). A dagger strikes 0.3 s into its move, a charged colossal weapon after more than 1.5 s: each
animation says when, in its events.

The Revenant's spirits raise her too, and their attacks land from 0.6 s to more than 3 s into the move.

Reads mod/chr/c0000.anibnd and those of the spirits, once every other script has changed it; writes mod/hits.bin: for each animation, sorted,
its number (category * 1,000,000 + animation; for the spirits, plus 1, 2 or 3 billion), the second it strikes and the second it shoots, -1 if it does not.
"""
import struct, sys
from pathlib import Path
import analyze as a
from convert import read_bnd
from moveset import Tae, leaf

SPIRITS = ("c3700", "c4340", "c4960")   # Helen, Frederick, Sebastian: in the order of FAMILY (native/src/lib.rs)
STRIKES, SHOOTS = {1}, {2, 64}          # the body or the weapon hits; a projectile or a spell leaves
WANTED = (range(30000, 46000), range(500000, 530000), range(540000, 550000), range(570000, 580000), range(600000, 700000))

def instants(taes, category, anim, depth=0):
    t = taes[category]; events = t.events(anim); kind, other = t.source(anim)
    if not events and other and depth < 4:
        c, n = divmod(other, 1000000)
        if c in taes and n in taes[c].anims: return instants(taes, c, n, depth + 1)
    first = lambda kinds: min((struct.unpack_from("<f", t.d, struct.unpack_from("<q", t.d, h)[0])[0] for h, k, _ in events if k in kinds), default=-1.0)
    return first(STRIKES), first(SHOOTS)

def moves(game, files):
    raw = (f for path in files for f in read_bnd(a.undcx(a.oodle(game), path.read_bytes()))[1])
    return {int(leaf(f[1])[1:-4]): Tae(f[2]) for f in raw if f[1].endswith(".tae")}

def main():
    game, root = Path(sys.argv[1]), Path(sys.argv[2])
    taes = moves(game, [root / "mod/chr/c0000.anibnd.dcx"])
    out = sorted((c * 1000000 + n, *instants(taes, c, n)) for c, t in taes.items() for n in t.anims if any(n in r for r in WANTED))
    assert len({r[0] for r in out}) == len(out) and sum(r[1] >= 0 for r in out) > 1000
    for k, body in enumerate(SPIRITS, 1):
        taes = moves(game, sorted((root / "mod/chr").glob(body + "*.anibnd.dcx"))); found = []
        for c, t in taes.items():
            for n in t.anims:
                if not 3000 <= n % 1000000 < 4000: continue
                strikes, shoots = instants(taes, c, n); found.append((k * 10**9 + n, strikes if strikes >= 0 else shoots, -1.0))
        assert sum(r[1] >= 0 for r in found) >= 5, body
        out += sorted(found)
    (root / "mod/hits.bin").write_bytes(b"".join(struct.pack("<I2f", *r) for r in out))
    print(f"{len(out)} attacks, {sum(r[1] >= 0 for r in out)} blows and {sum(r[2] >= 0 for r in out)} shots timed")

if __name__ == "__main__": main()
