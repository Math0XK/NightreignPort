"""Extrait des fichiers des archives .bhd/.bdt d'Elden Ring ou de Nightreign.
Lecture seule sur le dossier du jeu : tout est ecrit dans le dossier de sortie.

  python extract.py nr "<dossier Game>" <sortie> <regex de chemin> [--list]
"""
import argparse, os, re, struct, sys
from pathlib import Path
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.serialization import load_pem_public_key

KEYS = Path(__file__).resolve().parent / "keys"
ARCHIVES = {"nr": ["data0", "data1", "data2", "data3", "dlc01"],
            "er": ["Data0", "Data1", "Data2", "Data3", "DLC"]}

def decrypt_header(raw, pem):
    n = load_pem_public_key(pem).public_numbers()
    size = (n.n.bit_length() + 7) // 8
    return b"".join(pow(int.from_bytes(raw[i:i + size], "big"), n.e, n.n).to_bytes(size, "big")[1:]
                    for i in range(0, len(raw), size))

def path_hash(path):
    h = 0
    for c in path.lower().replace("\\", "/"):
        h = (h * 133 + ord(c)) & 0xFFFFFFFFFFFFFFFF
    return h

def read_entries(bhd):
    if bhd[:4] != b"BHD5":
        raise ValueError("en-tete BHD5 invalide (mauvaise cle ou nouveau format)")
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
        raise ValueError("fichier tronque")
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
    p.add_argument("--list", action="store_true")
    a = p.parse_args()
    out = a.out.resolve()
    if out.is_relative_to(a.gamedir.resolve()):
        sys.exit("Refus : la sortie ne doit pas etre dans le dossier du jeu.")
    rx, found, missing = re.compile(a.pattern, re.I), 0, []
    for name in ARCHIVES[a.game]:
        listing = (KEYS / f"{a.game}_{name}.txt").read_text("utf-8").splitlines()
        wanted = sorted({l.strip() for l in listing if l.startswith("/") and rx.search(l)})
        if not wanted:
            continue
        bhd = decrypt_header((a.gamedir / f"{name}.bhd").read_bytes(), (KEYS / f"{a.game}_{name}.pem").read_bytes())
        entries = read_entries(bhd)
        with open(a.gamedir / f"{name}.bdt", "rb") as bdt:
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
    print(f"{found} fichier(s), {len(missing)} absent(s) des archives")
    for m in missing: print("  absent :", m)

if __name__ == "__main__":
    main()
