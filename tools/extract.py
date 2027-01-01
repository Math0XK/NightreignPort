"""Extracts files from the .bhd/.bdt archives of Elden Ring or Nightreign.
Read-only on the game folder: everything is written to the output folder.

  python extract.py nr "<Game folder>" <output> <path regex> [--list] [--fresh]

--fresh reads the drive itself, not the copy Windows keeps in memory: for a file that came out damaged the first time.
"""
import argparse, ctypes, mmap, os, re, struct, sys
from pathlib import Path
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.serialization import load_pem_public_key

KEYS = Path(__file__).resolve().parent / "keys"          # complete path lists, optional
PATHS = Path(__file__).resolve().parent / "paths.txt"    # paths useful to the mod: enough for install.py
ARCHIVES = {"nr": ["data0", "data1", "data2", "data3", "dlc01"],
            "er": ["Data0", "Data1", "Data2", "Data3", "DLC"]}

def decrypt_header(raw, pem):
    n = load_pem_public_key(pem).public_numbers()
    size = (n.n.bit_length() + 7) // 8
    return b"".join(pow(int.from_bytes(raw[i:i + size], "big"), n.e, n.n).to_bytes(size, "big")[1:]
                    for i in range(0, len(raw), size))

def keys(gamedir):
    """Keys to read the archives: the game carries them in plain sight in its executable."""
    exe = next(p for p in (Path(gamedir) / "eldenring.exe", Path(gamedir) / "nightreign.exe") if p.exists()).read_bytes()
    return [m.group() for m in re.finditer(rb"-----BEGIN RSA PUBLIC KEY-----.{200,700}?-----END RSA PUBLIC KEY-----", exe, re.S)]

class Fresh:
    """File read straight from the drive (FILE_FLAG_NO_BUFFERING), by whole pages into aligned memory, as Windows requires."""
    PAGE = 4096
    def __init__(self, path):
        k = self.k = ctypes.WinDLL("kernel32", use_last_error=True); k.CreateFileW.restype = ctypes.c_void_p
        self.h = ctypes.c_void_p(k.CreateFileW(str(path), 0x80000000, 7, None, 3, 0x20000000, None)); self.at = 0
        if self.h.value in (None, ctypes.c_void_p(-1).value): raise ctypes.WinError(ctypes.get_last_error())
    def seek(self, at): self.at = at
    def read(self, size):
        first = self.at // self.PAGE * self.PAGE; whole = -(-(self.at + size - first) // self.PAGE) * self.PAGE; got = ctypes.c_uint32()
        with mmap.mmap(-1, whole) as m:
            page = (ctypes.c_char * whole).from_buffer(m)
            try:
                if not self.k.SetFilePointerEx(self.h, ctypes.c_int64(first), None, 0) or not self.k.ReadFile(self.h, page, whole, ctypes.byref(got), None): raise ctypes.WinError(ctypes.get_last_error())
            finally: del page
            return m[self.at - first:min(self.at - first + size, got.value)]
    def __enter__(self): return self
    def __exit__(self, *_): self.k.CloseHandle(self.h)

def archive(gamedir, name, pems=None, fresh=False):
    """(decrypted header, {path hash: entry}, open file) of archive `name` ("data0", "sd/sd"...)."""
    raw = (Path(gamedir) / f"{name}.bhd").read_bytes()
    pem = next(k for k in pems or keys(gamedir) if decrypt_header(raw[:512], k)[:4] == b"BHD5")
    bhd = decrypt_header(raw, pem)
    return bhd, read_entries(bhd), (Fresh if fresh else lambda p: open(p, "rb"))(Path(gamedir) / f"{name}.bdt")

def listing(game, name, short=False):
    """Known paths of an archive; `short`: only those distributed with the mod."""
    full = KEYS / f"{game}_{name}.txt"
    if full.exists() and not short: return full.read_text("utf-8").splitlines()
    return [l.split(" ", 2)[2] for l in PATHS.read_text("utf-8").splitlines() if l.startswith(f"{game} {name} ")]

def path_hash(path):
    h = 0
    for c in path.lower().replace("\\", "/"):
        h = (h * 133 + ord(c)) & 0xFFFFFFFFFFFFFFFF
    return h

def read_entries(bhd):
    if bhd[:4] != b"BHD5":
        raise ValueError("invalid BHD5 header (wrong key or new format)")
    count, offset = struct.unpack_from("<ii", bhd, 16)
    out = {}
    for b in range(count):
        n, first = struct.unpack_from("<ii", bhd, offset + b * 8)
        for i in range(n):
            h, padded, size, pos, _sha, aes = struct.unpack_from("<Qiiqqq", bhd, first + i * 40)
            out[h] = (padded, size, pos, aes)
    return out

def read_file(bdt, bhd, entry):
    padded, size, pos, aes = entry
    bdt.seek(pos)
    data = bytearray(bdt.read(padded))
    if len(data) != padded:
        raise ValueError("truncated file")
    if aes:
        key = bhd[aes:aes + 16]
        for i in range(struct.unpack_from("<i", bhd, aes + 16)[0]):
            a, b = struct.unpack_from("<qq", bhd, aes + 20 + i * 16)
            if a != -1 and b != -1 and a != b:
                d = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
                data[a:b] = d.update(bytes(data[a:b])) + d.finalize()
    return bytes(data[:size] if size > 0 else data)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("game", choices=ARCHIVES)
    p.add_argument("gamedir", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("pattern")
    p.add_argument("--list", action="store_true"); p.add_argument("--short", action="store_true"); p.add_argument("--fresh", action="store_true")
    a = p.parse_args()
    out = a.out.resolve()
    if out.is_relative_to(a.gamedir.resolve()):
        sys.exit("Refused: the output must not be inside the game folder.")
    pems = keys(a.gamedir)
    rx, found, missing = re.compile(a.pattern, re.I), 0, []
    for name in ARCHIVES[a.game]:
        wanted = sorted({l.strip() for l in listing(a.game, name, a.short) if l.startswith("/") and rx.search(l)})
        if not wanted:
            continue
        bhd, entries, file = archive(a.gamedir, name, pems, a.fresh)
        with file as bdt:
            for w in wanted:
                e = entries.get(path_hash(w))
                if e is None:
                    missing.append(w); continue
                found += 1
                if a.list:
                    print(f"{name:6} {e[1] or e[0]:>11} {w}"); continue
                dest = Path("\\\\?\\" + str(out / w.lstrip("/").replace("/", "\\"))) if os.name == "nt" else out / w.lstrip("/")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(read_file(bdt, bhd, e))
    print(f"{found} file(s), {len(missing)} missing from the archives")
    for m in missing: print("  missing:", m)

if __name__ == "__main__":
    main()
