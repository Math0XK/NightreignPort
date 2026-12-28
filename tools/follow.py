"""Runs a tool and tells which file it is on, for the window of NightreignPort.exe: python follow.py <tool.py> <arguments>
The tool itself is unchanged: Python reports each file it opens. Prints lines "~ <read or write> <er, nr, mod or -> <file>"."""
import os, runpy, sys, time
from pathlib import Path

PAUSE = 0.1      # seconds between two lines, at least: some steps open hundreds of small files

def place(path, home, games):
    """(where, short name) of a file of the games or of the mod, or nothing for any other file."""
    p = os.path.abspath(path.removeprefix("\\\\?\\")); low = p.lower()
    for where, folder in [("er", home + "\\_work\\er"), ("nr", home + "\\_work\\nr"), ("mod", home + "\\mod"), *games, ("-", home)]:
        folder = os.path.normpath(folder)
        if low.startswith(folder.lower() + os.sep): return where, p[len(folder) + 1:].replace("\\", "/")

def watch(home, er, nr):
    last = [0.0]; home = str(home); games = [("er", str(er)), ("nr", str(nr))]
    def hook(event, args):
        if event != "open" or not isinstance(args[0], (str, Path)): return
        now = time.monotonic()
        if now - last[0] < PAUSE: return
        try:
            found = place(str(args[0]), home, games)
            if not found: return
            last[0] = now; writes = found[0] in ("mod", "-") and isinstance(args[1], str) and any(c in args[1] for c in "wax+")
            os.write(1, f"\n~ {'write' if writes else 'read'} {found[0]} {found[1]}\n".encode("utf-8", "replace"))
        except (OSError, ValueError): pass      # only a comfort: it must never stop the work
    sys.addaudithook(hook)

if __name__ == "__main__":
    watch(os.getcwd(), os.environ["NIGHTREIGNPORT_ER"], os.environ["NIGHTREIGNPORT_NR"])
    sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name="__main__")
