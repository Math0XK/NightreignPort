"""Reads and writes regulation.bin (parameters) and FMG texts. Requires Node.js 22.15+ for ZSTD."""
import struct, subprocess
from pathlib import Path
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from convert import read_bnd, write_bnd

KEYS = {"er": "99BFFC366A6BC8C6F5827D093602D676C42892A01C207FB024D3AF4E493FEF99",
        "nr": "9A8EE90C4C01A43168A17D9D75E4A7D02107EBCF43D5ACB0554F941601B57918"}

def _node(code, data):
    js = ("const z=require('zlib'),c=z.constants,d=[];process.stdin.on('data',x=>d.push(x)).on('end',()=>"
          "process.stdout.write(" + code + "))")
    return subprocess.run(["node", "-e", js], input=data, stdout=subprocess.PIPE, check=True).stdout

def _aes(game, iv):
    return Cipher(algorithms.AES(bytes.fromhex(KEYS[game])), modes.CBC(iv))

def read(path, game):
    """Returns (DCX header, BND header, files [[id, path, data], ...])."""
    raw = Path(path).read_bytes()
    d = _aes(game, raw[:16]).decryptor()
    dcx = d.update(raw[16:]) + d.finalize()
    assert dcx[:4] == b"DCX\0" and dcx[0x28:0x2C] == b"ZSTD", "regulation.bin: unexpected key or compression"
    size, comp = struct.unpack_from(">II", dcx, 0x1C)
    bnd = _node("z.zstdDecompressSync(Buffer.concat(d))", dcx[0x4C:0x4C + comp])
    assert len(bnd) == size, "regulation.bin: incomplete decompression"
    return (dcx[:0x4C], *read_bnd(bnd))

def write(path, dcx_head, bnd_head, files):
    raw = write_bnd(bnd_head, files)
    # 64 KiB window: it limits blocks to 64 KiB, otherwise Elden Ring crashes at startup.
    comp = _node("z.zstdCompressSync(Buffer.concat(d),{params:{[c.ZSTD_c_compressionLevel]:12,"
                 "[c.ZSTD_c_contentSizeFlag]:0,[c.ZSTD_c_windowLog]:16}})", raw)
    head = bytearray(dcx_head); struct.pack_into(">II", head, 0x1C, len(raw), len(comp))
    dcx = bytes(head) + comp
    dcx += b"\0" * (-len(dcx) % 16)
    iv = bytes(16)  # like the original file; the result is reproducible
    e = _aes("er", iv).encryptor()
    Path(path).write_bytes(iv + e.update(dcx) + e.finalize())

def table(data):
    """{ID: bytes} of a table, read-only."""
    count, = struct.unpack_from("<H", data, 0xA); t = [struct.unpack_from("<i4xqq", data, 0x40 + i * 24) for i in range(count)]
    return {i: data[p:p + t[1][1] - t[0][1]] for i, p, _ in t}

class Param:
    """Parameter table: `rows` maps each ID to its bytes, which can be changed."""
    def __init__(self, data):
        self.head = data[:0x40]
        count, = struct.unpack_from("<H", data, 0xA)
        table = [struct.unpack_from("<i4xqq", data, 0x40 + i * 24) for i in range(count)]
        self.size = table[1][1] - table[0][1]
        self.end, = struct.unpack_from("<q", data, 0x10)
        self.gap = struct.unpack_from("<I", data, 0)[0] - self.end
        self.tail = data[self.end:]; self.step = 1 if self.end % 8 else 8        # some tables are not padded to 8 bytes
        names = {n - self.end for *_, n in table}
        assert len(names) == 1, "row names not supported"
        self.name, = names
        self.rows = {i: bytearray(data[p:p + self.size]) for i, p, _ in table}
        self.order = sorted if list(self.rows) == sorted(self.rows) else list          # PhantomParam is not sorted: keep its order
        assert len(self.rows) == count, "duplicate IDs"
        assert self.pack() == data, "parameter table not reproduced identically"
    def pack(self):
        assert all(len(r) == self.size for r in self.rows.values()), "row of another size"
        start = 0x40 + 24 * len(self.rows)
        body = b"".join(bytes(self.rows[i]) for i in self.order(self.rows))
        end = start + len(body); end += -end % self.step
        body += b"\0" * (end - start - len(body))
        head = bytearray(self.head)
        struct.pack_into("<I", head, 0, end + self.gap); struct.pack_into("<H", head, 0xA, len(self.rows))
        struct.pack_into("<q", head, 0x10, end); struct.pack_into("<q", head, 0x30, start)
        table = b"".join(struct.pack("<i4xqq", i, start + k * self.size, end + self.name) for k, i in enumerate(self.order(self.rows)))
        return bytes(head) + table + body + self.tail
    def add(self, new, source):
        assert new not in self.rows, f"ID {new} already in use"
        self.rows[new] = bytearray(self.rows[source])
        return self.rows[new]

def fmg_read(d):
    assert d[2] == 2, "unsupported FMG version"
    groups, = struct.unpack_from("<i", d, 0xC)
    table, = struct.unpack_from("<q", d, 0x18)
    out = {}
    for g in range(groups):
        k, first, last = struct.unpack_from("<3i", d, 0x28 + g * 16)
        for j in range(last - first + 1):
            p, = struct.unpack_from("<q", d, table + (k + j) * 8)
            if not p: out[first + j] = None; continue
            e = p
            while d[e:e + 2] != b"\0\0": e += 2
            out[first + j] = d[p:e].decode("utf-16-le")
    return out

def fmg_write(head, texts):
    ids, groups = sorted(texts), []
    for k, i in enumerate(ids):
        if groups and groups[-1][2] == i - 1: groups[-1][2] = i
        else: groups.append([k, i, i])
    table = 0x28 + 16 * len(groups)
    pos, offsets, strings = table + 8 * len(ids), [], bytearray()
    for i in ids:
        if texts[i] is None: offsets.append(0); continue
        offsets.append(pos + len(strings)); strings += texts[i].encode("utf-16-le") + b"\0\0"
    strings += b"\0" * (-(pos + len(strings)) % 4)
    out = bytearray(head[:0x28])
    struct.pack_into("<i", out, 4, pos + len(strings))
    struct.pack_into("<2i", out, 0xC, len(groups), len(ids)); struct.pack_into("<q", out, 0x18, table)
    for g in groups: out += struct.pack("<4i", *g, 0)
    return bytes(out) + struct.pack(f"<{len(offsets)}q", *offsets) + bytes(strings)
