"""Fabrique le mod a partir des deux jeux installes sur cet ordinateur, puis verifie que le resultat est le bon.

  python install.py [--er "<Game d'Elden Ring>"] [--nr "<Game de Nightreign>"] [--sceller]

Rien n'est ecrit dans les dossiers des jeux, et rien n'est envoye nulle part. Il faut posseder les deux jeux : leurs fichiers ne sont pas
distribues avec ce projet. Le travail se fait dans _work/neuf ; le dossier mod/ n'est remplace qu'a la fin, si tout a reussi.
--sceller (pour l'auteur) enregistre les empreintes du resultat dans docs/empreintes.json, que les autres joueurs doivent retrouver.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS, SEAL = ROOT / "tools", ROOT / "docs/empreintes.json"
SPACE = 16                               # Go libres necessaires
CREATURES = "3700|3703|4340|496[01]"     # la famille de la Revenante
TEXTS = r"msg/[a-z]{5}/(menu|item)[a-z0-9_]*\.msgbnd"
SCRIPTS = r"action/(script/(c0000(_talk)?|c9997|common_define|modifier|c(" + CREATURES + r"))\.hks|(eventnameid|statenameid|variablenameid)\.txt)"
ACTORS = r"chr/(c0000[a-z0-9_]*|c(" + CREATURES + r")[a-z0-9_]*)\.(anibnd|behbnd|chrbnd|texbnd)"
BRAINS = r"script/((370|434|496)[0-9]*_(battle|logic)|aicommon[a-z0-9_]*)\.luabnd"
SHARED = r"material/allmaterial[a-z0-9_]*\.matbinbnd|sfx/sfxbnd_commoneffects[a-z0-9_]*\.ffxbnd|other/systex\.tpf|parts/common_body\.tpf"
FILES = {"nr": [r"parts/(bd_m_5|wp_a_(0|10|50))[0-9]+(_l)?\.partsbnd", r"chr/c0010[a-z0-9_]*\.",
                r"menu/(00_solo|01_common|20_solo_dlc01|21_common_dlc01)_[hl]\.", r"menu/(01_000_fe|02_600_heroselect|02_610_herooperationguide)\.gfx",
                r"asset/ae[gt]/ae[gt]302/ae[gt]302_000(_l)?\.(geombnd|geomhkxbnd|tpf)"],          # la stele du Forban
         "er": [r"parts/(bd_[fm]_1540|lg_[fm]_0000|wp_a_(0550|0600|1410))(_l)?\.partsbnd",
                r"menu/(hi|low)/(00_solo|01_common|02_title|03_chrmake)\.", r"menu/(01_000_fe|02_010_equiptop|04_200_chrmake_basechrselect|05_00(0_title|1_title_logo))\.gfx",
                r"asset/ae[gt]/ae[gt]300/ae[gt]300_001(_l)?\.(geombnd|geomhkxbnd|tpf)"]}          # objet d'Elden Ring qui lui sert de modele
NAMES = {"er": ("ELDEN RING", "eldenring.exe"), "nr": ("ELDEN RING NIGHTREIGN", "nightreign.exe")}
WEAPONS = "5000 5001 5010 5011 5020 5030 5040 5052 5060 5070 5080 5090".split()

# ecran titre : depend de la bibliotheque Steam de chacun, et ne change rien au jeu ; il n'est donc pas compare
OWN = {"menu/05_001_title_logo.gfx", "menu/hi/02_title.tpf.dcx", "menu/low/02_title.tpf.dcx"}

def stop(text): sys.exit("\n[ECHEC] " + text)

def steam():
    """Bibliotheques Steam de cet ordinateur."""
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
    stop(f"{folder} introuvable. Il faut posseder et installer votre propre copie d'Elden Ring et de Nightreign : ce projet ne fournit aucun "
         f"fichier des jeux.\nSi le jeu est installe ailleurs, donner son dossier : --{game} \"<chemin>\\Game\"")

def version(exe):
    """Numero de version inscrit dans un executable."""
    d = exe.read_bytes(); at = d.rfind(b"\xbd\x04\xef\xfe")
    a, b = int.from_bytes(d[at + 8:at + 12], "little"), int.from_bytes(d[at + 12:at + 16], "little")
    return f"{a >> 16}.{a & 65535}.{b >> 16}.{b & 65535}"

def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 22): h.update(block)
    return h.hexdigest()

def prints(mod):
    files = sorted(p for p in mod.rglob("*") if p.is_file() and p.name != ".gitkeep" and p.relative_to(mod).as_posix() not in OWN)
    with ThreadPoolExecutor(4) as pool: return dict(zip((p.relative_to(mod).as_posix() for p in files), pool.map(digest, files)))

def main():
    print("Nightreign Port : projet de fan, non officiel, sans lien avec FromSoftware ni Bandai Namco.\n"
          "Il faut votre propre copie d'Elden Ring et de Nightreign. Le mod est fabrique a partir d'elles, sur cet ordinateur ;\n"
          "ne partagez pas le dossier mod/ obtenu, et ne jouez jamais sur les serveurs officiels.\n")
    p = argparse.ArgumentParser(); p.add_argument("--er"); p.add_argument("--nr"); p.add_argument("--sceller", action="store_true")
    o = p.parse_args(); start = time.time()
    for name in ("cryptography", "numpy", "PIL"):
        try: __import__(name)
        except ImportError: stop("Il manque un module Python. Lancer : pip install cryptography pillow numpy")
    node = shutil.which("node")
    if not node: stop("Node.js 22.15 ou plus recent est necessaire (nodejs.org).")
    found = tuple(map(int, re.findall(r"\d+", subprocess.run([node, "-v"], capture_output=True, text=True).stdout)[:2]))
    if found < (22, 15): stop("Node.js est trop ancien : il faut la version 22.15 ou plus recente.")
    games = {g: find(g, getattr(o, g)) for g in NAMES}; versions = {g: version(games[g] / NAMES[g][1]) for g in NAMES}
    for g in NAMES: print(f"[OK] {NAMES[g][0]} {versions[g]} : {games[g]}")
    seal = json.loads(SEAL.read_text("utf-8")) if SEAL.exists() else None
    if seal and not o.sceller:
        for g in NAMES:
            if versions[g] != seal["versions"][g]: stop(f"{NAMES[g][0]} est en version {versions[g]} ; ce mod est fait pour la {seal['versions'][g]}.")
    if shutil.disk_usage(ROOT).free < SPACE * 1e9: stop(f"Il faut {SPACE} Go libres sur ce disque.")

    home = ROOT / "_work/neuf"; shutil.rmtree(home, ignore_errors=True); new = home / "mod"
    for d in ("chr", "parts", "material", "menu", "msg", "sfx", "action/script"): (new / d).mkdir(parents=True)
    er, nr, here = str(games["er"]), str(games["nr"]), str(home)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")

    def run(label, *jobs):
        """Lance des outils en parallele ; s'arrete au premier qui echoue."""
        print(f"\n[{(time.time() - start) / 60:4.1f} min] {label}...", flush=True)
        def one(job):
            r = subprocess.run([sys.executable, str(TOOLS / job[0]), *job[1:]], env=env, cwd=home, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
            return job, r
        with ThreadPoolExecutor(len(jobs)) as pool:
            for job, r in pool.map(one, jobs):
                if r.returncode:
                    (home / "erreur.txt").write_text(r.stdout + r.stderr, "utf-8")
                    stop(f"{job[0]} s'est arrete. Details : {home / 'erreur.txt'}\n" + r.stderr[-600:])

    common = [ACTORS, BRAINS, SCRIPTS, TEXTS, SHARED]
    run("Lecture des fichiers des deux jeux", *(("extract.py", g, str(games[g]), str(home / "_work" / g), "^/(?!.*devpatch)(" + "|".join(FILES[g] + common) + ")", "--short") for g in NAMES))       # comme chez les joueurs, meme si l'auteur a les listes completes
    run("Forme de bete", ("beast.py", er, here))
    run("Tenues", ("convert.py", er, here, *(f"50{k}0" for k in range(10)), "5971", "lg_f_0000", "lg_m_0000"))
    run("Armes", ("convert.py", er, here, *("wp" + w for w in WEAPONS)))
    run("Famille de la Revenante", ("convert.py", er, here, "c3703:c3709:c3703", "c4340:c4349:c4340", "c4961:c4961:c4960"))
    run("Modeles d'effets", ("convert.py", er, here, "sfx"))
    run("Stele du Forban", ("convert.py", er, here, "aeg302_000"))
    run("Illustrations", ("portraits.py", er, here), ("charms.py", er, here))
    run("Interface et enchainements", ("hud.py", er, here), ("moveset.py", er, here))
    run("Ecran titre", ("title.py", er, here))
    run("Classes de depart", ("classes.py", er, nr, here))
    run("Competences", ("skills.py", er, nr, here))
    run("Sons", ("sound.py", er, nr, here))

    print("\nVerification...", flush=True); have = prints(new)
    if o.sceller:
        SEAL.write_text(json.dumps({"versions": versions, "fichiers": have}, indent=1), "utf-8"); print(f"{len(have)} empreintes enregistrees dans {SEAL}")
    elif seal:
        bad = sorted(k for k in have.keys() | seal["fichiers"].keys() if have.get(k) != seal["fichiers"].get(k))
        if bad: stop(f"{len(bad)} fichier(s) different(s) de ceux des autres joueurs, dont {', '.join(bad[:5])}.\nLe dossier mod n'a pas ete remplace. Le resultat est garde dans {home}.")
        print(f"[OK] Les {len(have)} fichiers sont identiques a ceux des autres joueurs.")
    else: print("[ALERTE] docs/empreintes.json manque : impossible de comparer avec les autres joueurs.")

    mod, old = ROOT / "mod", ROOT / "_work/mod_precedent"
    shutil.rmtree(old, ignore_errors=True)
    if mod.exists(): old.parent.mkdir(exist_ok=True); mod.rename(old)
    new.rename(mod)
    for keep in old.rglob(".gitkeep") if old.exists() else (): (mod / keep.relative_to(old)).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(keep, mod / keep.relative_to(old))
    shutil.rmtree(old, ignore_errors=True); shutil.rmtree(home, ignore_errors=True)
    print(f"\nTermine en {(time.time() - start) / 60:.0f} minutes. Pour jouer : double-cliquer 2-play.bat")

if __name__ == "__main__":
    main()
