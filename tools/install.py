"""Builds the mod from the two games installed on this computer, then checks that the result is the right one.

  python install.py [--er "<Elden Ring's Game folder>"] [--nr "<Nightreign's Game folder>"] [--seal] [--progress]

Nothing is written to the game folders, and nothing is sent anywhere. You need to own both games: their files are not
distributed with this project. The work happens in _work/new; the mod/ folder is only replaced at the end, if everything succeeded.
--seal (for the author) saves the fingerprints of the result in docs/fingerprints.json, which the other players must match.
--progress (for the window) prints a line "@ <share done> <share at the end of the step> <seconds> <step>" before each step, and the file being read or written (see follow.py).
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Thread
from follow import watch

ROOT = Path(__file__).resolve().parent.parent
TOOLS, SEAL = ROOT / "tools", ROOT / "docs/fingerprints.json"
SPACE = 20                               # free GB required
CREATURES = "3700|3703|4340|496[01]"     # the Revenant's family
TEXTS = r"msg/[a-z]{5}/(menu|item)[a-z0-9_]*\.msgbnd"
SCRIPTS = r"action/(script/(c0000(_talk)?|c9997|common_define|modifier|c(" + CREATURES + r"))\.hks|(eventnameid|statenameid|variablenameid)\.txt)"
ACTORS = r"chr/(c0000[a-z0-9_]*|c(" + CREATURES + r")[a-z0-9_]*)\.(anibnd|behbnd|chrbnd|texbnd)"
BRAINS = r"script/((370|434|496)[0-9]*_(battle|logic)|aicommon[a-z0-9_]*)\.luabnd"
SHARED = r"material/allmaterial[a-z0-9_]*\.matbinbnd|sfx/sfxbnd_commoneffects[a-z0-9_]*\.ffxbnd|other/systex\.tpf|parts/common_body\.tpf"
FILES = {"nr": [r"parts/(bd_m_5|wp_a_(0|10|50))[0-9]+(_l)?\.partsbnd", r"chr/c0010[a-z0-9_]*\.",
                r"menu/(00_solo|01_common|20_solo_dlc01|21_common_dlc01)_[hl]\.", r"menu/(01_000_fe|02_600_heroselect|02_610_herooperationguide)\.gfx",
                r"asset/ae[gt]/ae[gt]302/ae[gt]302_000(_l)?\.(geombnd|geomhkxbnd|tpf)"],          # the Raider's stela
         "er": [r"parts/(bd_[fm]_1540|lg_[fm]_0000|wp_a_(0550|0600|1410))(_l)?\.partsbnd",
                r"menu/(hi|low)/(00_solo|01_common|02_title|03_chrmake)\.", r"menu/(01_000_fe|02_010_equiptop|04_200_chrmake_basechrselect|05_00(0_title|1_title_logo))\.gfx",
                r"asset/ae[gt]/ae[gt]300/ae[gt]300_001(_l)?\.(geombnd|geomhkxbnd|tpf)"]}          # Elden Ring object used as its model
NAMES = {"er": ("ELDEN RING", "eldenring.exe"), "nr": ("ELDEN RING NIGHTREIGN", "nightreign.exe")}
OUTFITS = [str(m) for m in range(5100, 5700, 10) if not 5400 <= m < 5500]          # the heroes' other outfits (outfits.py)
WEAPONS = "5000 5001 5010 5011 5020 5030 5040 5052 5060 5070 5080 5090".split()

# title screen: depends on everyone's Steam library and Python packages, and changes nothing in the game; so it is not compared
OWN = {p + "menu/" + f for p in ("", "title_music/") for f in ("05_001_title_logo.gfx", "hi/02_title.tpf.dcx", "low/02_title.tpf.dcx")}

SECONDS = {"Reading the files of both games": 42, "Beast form": 18, "Outfits": 48, "Other outfits": 37, "Weapons": 30, "The Revenant's family": 24, "Effect models": 24,
           "The Raider's stone": 24, "Illustrations": 54, "Interface and movesets": 42, "Title screen": 18, "Starting classes": 12, "Skills": 72, "Sounds": 18,
           "Instants of the blows": 12, "Checking": 12}      # what each step took on the author's computer, for the window's progress bar

def stop(text): sys.exit("\n[FAILED] " + text)

def move(folder, to):
    """Renames a folder; waits as long as the game has a file open in it."""
    told = False
    while True:
        try: return folder.rename(to)
        except PermissionError:
            if not told: print(f"\n[WAITING] {folder} is in use. Close the game: the installation will then finish by itself.", flush=True); told = True
            time.sleep(2)

def steam():
    """Steam libraries of this computer."""
    places = []
    if os.name == "nt":
        import winreg
        for hive, key in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"), (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
            try:
                with winreg.OpenKey(hive, key) as k: places.append(Path(winreg.QueryValueEx(k, "SteamPath" if hive == winreg.HKEY_CURRENT_USER else "InstallPath")[0]))
            except OSError: pass
    for p in list(places):
        listing = p / "steamapps/libraryfolders.vdf"
        if listing.exists(): places += [Path(m.replace("\\\\", "\\")) for m in re.findall(r'"path"\s+"([^"]+)"', listing.read_text("utf-8", "replace"))]
    return places

def find(game, given):
    folder, exe = NAMES[game]
    tries = [Path(given), Path(given) / "Game"] if given else [p / "steamapps/common" / folder / "Game" for p in steam()]
    for p in tries:
        if (p / exe).exists(): return p
    stop(f"{folder} not found. You need your own installed copies of Elden Ring and Nightreign: this project does not provide any game file.\n"
         f"If the game is installed somewhere else, give its folder: --{game} \"<path>\\Game\"")

def version(exe):
    """Version number written in an executable."""
    d = exe.read_bytes(); at = d.rfind(b"\xbd\x04\xef\xfe")
    a, b = int.from_bytes(d[at + 8:at + 12], "little"), int.from_bytes(d[at + 12:at + 16], "little")
    return f"{a >> 16}.{a & 65535}.{b >> 16}.{b & 65535}"

def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 22): h.update(block)
    return h.hexdigest()

def prints(mod, own=OWN):
    files = sorted(p for p in mod.rglob("*") if p.is_file() and p.name != ".gitkeep" and p.relative_to(mod).as_posix() not in own)
    with ThreadPoolExecutor(4) as pool: return dict(zip((p.relative_to(mod).as_posix() for p in files), pool.map(digest, files)))

def damaged(home, sealed):
    """Fingerprints of the files read, and those that differ from the author's: with the same versions of the games, they are identical to the last bit."""
    read = {f"{g}/{k}": v for g in NAMES for k, v in prints(home / "_work" / g, ()).items()}
    return read, sorted(k for k, v in sealed.items() if read.get(k) != v)

def check_read(games, home, sealed, env):
    """Files that came out damaged are read a second time, straight from the drive; stops, with their names, if that is not enough."""
    read, bad = damaged(home, sealed)
    if not bad: return read
    print(f"[WARNING] {len(bad)} file(s) came out damaged, including {', '.join(bad[:3])}: reading them again, straight from the drive.", flush=True)
    for g in NAMES:
        names = [re.escape(k[3:]) for k in bad if k.startswith(g + "/")]
        for i in range(0, len(names), 200):          # Windows limits the length of a command
            again = "|".join(names[i:i + 200])
            subprocess.run([sys.executable, str(TOOLS / "extract.py"), g, str(games[g]), str(home / "_work" / g), f"^/({again})$", "--short", "--fresh"], env=env, cwd=home, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    read, bad = damaged(home, sealed)
    if not bad: print("[OK] The second reading is right.", flush=True); return read
    (home / "error.txt").write_text("Damaged files:\n" + "\n".join(bad), "utf-8")
    which = " and ".join(NAMES[g][0] for g in NAMES if any(k.startswith(g + "/") for k in bad))
    stop(f"{len(bad)} file(s) of {which} are damaged, even when read a second time, including {', '.join(k[3:] for k in bad[:3])}.\n"
         "In Steam, right-click the game, then Properties > Installed Files > Verify integrity of game files, and build again.\n"
         "If this message comes back, move the game to another drive (same page of Steam): the drive may be failing.\n"
         f"All the names are in {home / 'error.txt'}")

def main():
    print("Nightreign Port: an unofficial fan project, not affiliated with FromSoftware or Bandai Namco.\n"
          "You need your own copies of Elden Ring and Nightreign. The mod is built from them, on this computer;\n"
          "do not share the resulting mod/ folder, and never play on the official servers.\n")
    p = argparse.ArgumentParser(); p.add_argument("--er"); p.add_argument("--nr"); p.add_argument("--seal", action="store_true"); p.add_argument("--progress", action="store_true")
    o = p.parse_args(); start = time.time()
    if sys.version_info < (3, 12): stop(f"Python {sys.version.split()[0]} is too old: version 3.12 or newer is required (python.org).")
    for name in ("cryptography", "numpy", "PIL"):
        try: __import__(name)
        except ImportError: stop(f'A Python module is missing. Open a terminal and run this command, then start again:\n"{sys.executable}" -m pip install cryptography pillow numpy')
    node = shutil.which("node")
    if not node: stop("Node.js 22.15 or newer is required (nodejs.org).")
    try: said = subprocess.run([node, "-v"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace"); answer, code = said.stdout.strip(), said.returncode
    except OSError as e: answer, code = str(e), "none"
    found = re.search(r"^v(\d+)\.(\d+)\.\d+", answer, re.M)
    if not found: stop(f"Node.js does not answer when asked for its version (exit code: {code}): {node}\n{answer[-600:]}\nInstall it again (nodejs.org), then start again.")
    if tuple(map(int, found.groups())) < (22, 15): stop(f"Node.js {found[0]} is too old: version 22.15 or newer is required (nodejs.org).\nThis is the one Windows finds first: {node}\nIf you have a newer one, uninstall this one, then start again.")
    games = {g: find(g, getattr(o, g)) for g in NAMES}; versions = {g: version(games[g] / NAMES[g][1]) for g in NAMES}
    for g in NAMES: print(f"[OK] {NAMES[g][0]} {versions[g]}: {games[g]}")
    seal = json.loads(SEAL.read_text("utf-8")) if SEAL.exists() else None
    if seal and not o.seal:
        for g in NAMES:
            if versions[g] != seal["versions"][g]: stop(f"{NAMES[g][0]} is at version {versions[g]}; this mod is made for {seal['versions'][g]}.\nUpdate the game in Steam or, if it is already up to date, look for a newer version of this mod.")
    if shutil.disk_usage(ROOT).free < SPACE * 1e9: stop(f"{SPACE} GB of free space are needed on this drive: {ROOT.drive or ROOT}")

    home = ROOT / "_work/new"; shutil.rmtree(home, ignore_errors=True); new = home / "mod"
    for d in ("chr", "parts", "material", "menu", "msg", "sfx", "action/script"): (new / d).mkdir(parents=True)
    er, nr, here = str(games["er"]), str(games["nr"]), str(home)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1", NIGHTREIGNPORT_ER=er, NIGHTREIGNPORT_NR=nr)

    done = [0]
    def advance(label):
        """Tells the window how far the work is, from the time each step takes on the author's computer."""
        name = label.split(" (")[0]; took = SECONDS[name]; whole = sum(v * (len(range(0, len(OUTFITS), 5)) if k == "Other outfits" else 1) for k, v in SECONDS.items())
        if o.progress: print(f"@ {done[0] / whole:.4f} {(done[0] + took) / whole:.4f} {took} {label}", flush=True)
        done[0] += took

    def run(label, *jobs):
        """Runs tools in parallel; stops at the first that fails."""
        advance(label)
        print(f"\n[{(time.time() - start) / 60:4.1f} min] {label}...", flush=True)
        def one(job):
            tool = [str(TOOLS / "follow.py")] * o.progress + [str(TOOLS / job[0]), *job[1:]]; said, wrong = [], []
            with subprocess.Popen([sys.executable, *tool], env=env, cwd=home, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace") as p:
                errors = Thread(target=lambda: wrong.append(p.stderr.read())); errors.start()
                for line in p.stdout:
                    if o.progress and line.startswith("~ "): print(line, end="", flush=True)
                    else: said.append(line)
                errors.join()
            return job, p.returncode, "".join(said), wrong[0]
        with ThreadPoolExecutor(len(jobs)) as pool:
            for job, code, said, wrong in pool.map(one, jobs):
                if code:
                    (home / "error.txt").write_text(said + wrong, "utf-8")
                    stop(f"{job[0]} stopped. Details: {home / 'error.txt'}\n" + wrong[-600:])

    common = [ACTORS, BRAINS, SCRIPTS, TEXTS, SHARED]
    run("Reading the files of both games", *(("extract.py", g, str(games[g]), str(home / "_work" / g), "^/(?!.*devpatch)(" + "|".join(FILES[g] + common) + ")", "--short") for g in NAMES))       # as on the players' side, even if the author has the complete lists
    read = check_read(games, home, seal.get("read", {}) if seal and not o.seal else {}, env)
    run("Beast form", ("beast.py", er, here))
    run("Outfits", ("convert.py", er, here, *(f"50{k}0" for k in range(10)), "5971", "lg_f_0000", "lg_m_0000"))
    for k in range(0, len(OUTFITS), 5): run(f"Other outfits ({k + 5}/{len(OUTFITS)})", ("convert.py", er, here, *OUTFITS[k:k + 5]))
    run("Weapons", ("convert.py", er, here, *("wp" + w for w in WEAPONS)))
    run("The Revenant's family", ("convert.py", er, here, "c3703:c3709:c3703", "c4340:c4349:c4340", "c4961:c4961:c4960"))
    run("Effect models", ("convert.py", er, here, "sfx"))
    run("The Raider's stone", ("convert.py", er, here, "aeg302_000"))
    run("Illustrations", ("portraits.py", er, here), ("charms.py", er, here))
    run("Interface and movesets", ("hud.py", er, here), ("moveset.py", er, here))
    run("Title screen", ("title.py", er, nr, here))
    run("Starting classes", ("classes.py", er, nr, here))
    run("Skills", ("skills.py", er, nr, here))
    run("Sounds", ("sound.py", er, nr, here))
    run("Instants of the blows", ("hits.py", er, here))

    if o.progress: watch(home, er, nr)
    advance("Checking"); print("\nChecking...", flush=True); have = prints(new)
    if o.seal:
        SEAL.write_text(json.dumps({"versions": versions, "files": have, "read": read}, indent=1), "utf-8"); print(f"{len(have)} fingerprints saved in {SEAL}")
    elif seal:
        bad = sorted(k for k in have.keys() | seal["files"].keys() if have.get(k) != seal["files"].get(k))
        if bad: stop(f"{len(bad)} file(s) differ from those of the other players, including {', '.join(bad[:5])}.\nThe mod folder was not replaced. The result is kept in {home}.")
        print(f"[OK] All {len(have)} files are identical to those of the other players.")
    else: print("[WARNING] docs/fingerprints.json is missing: cannot compare with the other players.")

    mod, old = ROOT / "mod", ROOT / "_work/previous_mod"
    shutil.rmtree(old, ignore_errors=True)
    if mod.exists(): old.parent.mkdir(exist_ok=True); move(mod, old)
    move(new, mod)
    for keep in old.rglob(".gitkeep") if old.exists() else (): (mod / keep.relative_to(old)).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(keep, mod / keep.relative_to(old))
    shutil.rmtree(old, ignore_errors=True); shutil.rmtree(home, ignore_errors=True)
    print(f"\nDone in {(time.time() - start) / 60:.0f} minutes. To play: open NightreignPort.bat, or scripts/2-play.bat")

if __name__ == "__main__":
    main()
