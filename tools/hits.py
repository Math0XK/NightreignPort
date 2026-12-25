"""Lists the instant each of the players' attacks lands.

  python tools/hits.py "<Elden Ring's Game folder>" <project root>

A downed ally is raised by hitting them, but the game never makes a hero hit another: the mod counts the blows itself
(native/src/allies.rs). A dagger strikes 0.3 s into its move, a charged colossal weapon after more than 1.5 s: each
animation says when, in its events.

Reads mod/chr/c0000.anibnd, once every other script has changed it; writes mod/hits.bin: for each animation, sorted,
its number (category * 1,000,000 + animation), the second it strikes and the second it shoots, -1 if it does not.
"""
import struct, sys
from pathlib import Path
import analyze as a
from convert import read_bnd
from moveset import Tae, leaf

STRIKES, SHOOTS = {1}, {2, 64}          # the body or the weapon hits; a projectile or a spell leaves
WANTED = (range(30000, 46000), range(500000, 530000), range(540000, 550000), range(570000, 580000), range(600000, 700000))

def instants(taes, category, anim, depth=0):
    t = taes[category]; events = t.events(anim); kind, other = t.source(anim)
    if not events and other and depth < 4:
        c, n = divmod(other, 1000000)
        if c in taes and n in taes[c].anims: return instants(taes, c, n, depth + 1)
    first = lambda kinds: min((struct.unpack_from("<f", t.d, struct.unpack_from("<q", t.d, h)[0])[0] for h, k, _ in events if k in kinds), default=-1.0)
    return first(STRIKES), first(SHOOTS)

def main():
    game, root = Path(sys.argv[1]), Path(sys.argv[2])
    files = read_bnd(a.undcx(a.oodle(game), (root / "mod/chr/c0000.anibnd.dcx").read_bytes()))[1]
    taes = {int(leaf(f[1])[1:-4]): Tae(f[2]) for f in files if f[1].endswith(".tae")}
    out = sorted((c * 1000000 + n, *instants(taes, c, n)) for c, t in taes.items() for n in t.anims if any(n in r for r in WANTED))
    assert len({r[0] for r in out}) == len(out) and sum(r[1] >= 0 for r in out) > 1000
    (root / "mod/hits.bin").write_bytes(b"".join(struct.pack("<I2f", *r) for r in out))
    print(f"{len(out)} attacks, {sum(r[1] >= 0 for r in out)} blows and {sum(r[2] >= 0 for r in out)} shots timed")

if __name__ == "__main__": main()
