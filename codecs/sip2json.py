#!/usr/bin/env python3
"""
sip2json.py - Decrypt a SocksIP .sip file into a JSON representation
that json2sip.py can use to perfectly reconstruct the original file.

Usage:
    python sip2json.py input.sip [output.json]

Requires: pycryptodome
"""

import argparse
import base64
import hashlib
import json
import struct
import sys

from Crypto.Cipher import AES, CAST, Salsa20

# ---------------------------------------------------------------------------
# constants recovered from libgojni.so
# ---------------------------------------------------------------------------
XYZ_KEY = bytes([0x19, 0x2E, 0x04, 0x08, 0x08, 0x04, 0x04, 0x09,
                 0x05, 0x59, 0x29, 0x59, 0x38, 0x5F, 0x54, 0x17])
COMMON_IV = bytes.fromhex("a7734f9c12ac1b01a415f2c1fc78e66b")
SALTXOR = b"sH3CIVoF#rWLtJo6"
VER8_KEY_A = bytes.fromhex("4e67b09c9aba0aefad92a5e1e9ad765b17eda8779064975ac8979a48e7474220")
VER8_KEY_B = bytes.fromhex("2d06ddfef3db558adee6cabe99c204046398f71bfc05e13f97f3ff17d4751d42")
VER8_KEY = bytes(a ^ b for a, b in zip(VER8_KEY_A, VER8_KEY_B))

HANDLE_BASE = 0x7E0000


class SipError(Exception):
    pass


# ---------------------------------------------------------------------------
# CFB primitive (kcp-style)
# ---------------------------------------------------------------------------
def _cfb(data, block, encrypting):
    bs = block.block_size
    fb = bytearray(COMMON_IV[:bs])
    out = bytearray(len(data))
    for i in range(0, len(data), bs):
        n = min(bs, len(data) - i)
        ks = block.encrypt(bytes(fb))
        for j in range(n):
            out[i + j] = data[i + j] ^ ks[j]
        if n == bs:
            fb = bytearray((out if encrypting else data)[i:i + bs])
    return bytes(out)


def cfb_decrypt(data, block):
    return _cfb(data, block, False)


def _unpad(pt):
    return pt[:-pt[-1]]


# ---------------------------------------------------------------------------
# DECRYPT with full state capture
# ---------------------------------------------------------------------------
def decrypt_sip_capture(data):
    try:
        raw = base64.b64decode(b"".join(data.split()))
    except Exception:
        raise SipError("not valid base64 data")
    try:
        pt = _unpad(AES.new(XYZ_KEY, AES.MODE_ECB).decrypt(raw))
    except Exception:
        raise SipError("layer 1 (AES/ECB) failed - wrong file?")

    magic, payload = pt[:4], pt[4:]
    L = len(payload)

    if magic == b"VER8":
        if len(payload) < 12 + 16:
            raise SipError("VER8 payload too short")
        nonce, ct, tag = payload[:12], payload[12:-16], payload[-16:]
        try:
            stream = AES.new(VER8_KEY, AES.MODE_GCM, nonce=nonce).decrypt_and_verify(ct, tag)
        except ValueError as exc:
            raise SipError("VER8 AES-GCM authentication failed") from exc
        return stream, {"version": "VER8", "magic": magic, "nonce": nonce}

    tail_map = {b"VER2": 32, b"VER5": 52, b"VER7": 47}
    if magic not in tail_map:
        raise SipError(f"unsupported magic {magic!r}")
    tail_size = tail_map[magic]
    if L < tail_size + 32 + 64:
        raise SipError("payload too short")

    tail = bytearray(payload[L - tail_size:L])
    tail[16:tail_size] = tail[tail_size - 1:15:-1]
    aes_key1 = bytes(tail[0:32])

    p = bytearray(cfb_decrypt(payload, AES.new(aes_key1, AES.MODE_ECB)))

    salsa_key = bytes(p[0:32])
    S_init = bytearray(reversed(p[32:L - tail_size - 32]))
    S_salsa = bytearray(S_init)
    S_salsa[8:] = Salsa20.new(key=salsa_key, nonce=bytes(S_init[0:8])).encrypt(bytes(S_init[8:]))

    N = int.from_bytes(S_salsa[8:12], "big")
    if not (60 <= N <= len(S_salsa) - 12):
        raise SipError(f"bad length field N={N}")
    c5_key = bytes(S_salsa[12 + N + (N - 16):12 + N + (N - 16) + 16])
    region = bytes(S_salsa[12 + N:12 + N + (N - 16)])
    c5out = bytearray(cfb_decrypt(region, CAST.new(c5_key, CAST.MODE_ECB)))

    S_cast = bytearray(S_salsa)
    S_cast[12 + N:12 + N + (N - 16)] = c5out

    flag = c5out[0]
    h = (N - 17) >> 1
    SLEN = len(S_cast)
    if flag == 1:
        R = bytearray(reversed(c5out[1 + h:N - 16])) + bytearray(c5out[1:1 + h])
    else:
        R = bytearray(S_cast[12 + N + 1:12 + N + 1 + (SLEN - N - 13)])
    R_before_xor = bytes(R)

    salt = bytes(R[0:16])
    xkey = hashlib.pbkdf2_hmac("sha1", salt, SALTXOR, 32, 1500)
    for i in range(min(1500, len(R) - 16)):
        R[16 + i] ^= xkey[i]
    R_after_xor = bytes(R)

    v186 = N - 17
    aes_key2 = bytearray(R_after_xor[v186 - 32:v186])
    aes_key2[0], aes_key2[31] = aes_key2[31], aes_key2[0]
    buf = bytes(R_after_xor[v186 - 42:v186 - 32]) + bytes(reversed(R_after_xor[16:v186 - 42]))
    stream = cfb_decrypt(buf, AES.new(bytes(aes_key2), AES.MODE_ECB))
    if stream[:4] != b"\xac\xed\x00\x05":
        raise SipError("decrypted stream has no Java serialization magic")

    ctx = {
        "version": "legacy", "magic": magic, "tail_size": tail_size,
        "payload_len": L, "aes_key1": aes_key1, "salsa_key": salsa_key,
        "N": N, "c5_key": c5_key, "flag": flag, "SLEN": SLEN,
        "aes_key2": bytes(aes_key2),
        "p": bytes(p), "S_cast": bytes(S_cast), "c5out": bytes(c5out),
        "R_before_xor": R_before_xor, "R_after_xor": R_after_xor, "buf": buf,
    }
    return stream, ctx


# ---------------------------------------------------------------------------
# Java serialization parser (mirrors Java handle order exactly)
# ---------------------------------------------------------------------------
class SerialParser:
    def __init__(self, data):
        self.data = data
        self.pos = 0
        self.objects = []

    def _rd(self, n):
        b = self.data[self.pos:self.pos + n]
        if len(b) != n:
            raise SipError(f"stream truncated at offset {self.pos}")
        self.pos += n
        return b

    def u1(self): return self._rd(1)[0]
    def u2(self): return struct.unpack(">H", self._rd(2))[0]
    def u4(self): return struct.unpack(">I", self._rd(4))[0]
    def utf(self): return self._rd(self.u2()).decode("utf-8", "replace")

    def _store_string(self, s):
        self.objects.append(s)

    def _resolve(self, handle):
        idx = handle - HANDLE_BASE
        if 0 <= idx < len(self.objects) and isinstance(self.objects[idx], str):
            return self.objects[idx]
        return f"<ref {handle}>"

    def classdesc(self, names, types):
        tag = self.u1()
        if tag == 0x70:
            return None
        if tag == 0x71:
            self.u4()
            return "<ref>"
        if tag != 0x72:
            raise SipError(f"unexpected classDesc tag {tag:#x} at {self.pos - 1}")
        self.objects.append(None)          # classDesc handle FIRST
        cname = self.utf()
        self._rd(8); self.u1()
        nf = self.u2()
        for _ in range(nf):
            tc = self.u1()
            fname = self.utf()
            if tc in (ord('L'), ord('[')):
                t = self.u1()
                if t == 0x71:
                    self.u4()
                elif t == 0x74:
                    self.objects.append(self.utf())
                else:
                    self.pos -= 1
                    self.utf()
            names.append(fname)
            types.append(chr(tc))
        if self.u1() != 0x78:
            raise SipError("missing TC_ENDBLOCKDATA")
        self.classdesc(names, types)
        return cname

    def value(self, tc):
        if tc == 'B': return self.u1()
        if tc == 'Z': return self.u1() != 0
        if tc == 'C': return chr(self.u1())
        if tc == 'I': return struct.unpack(">i", self._rd(4))[0]
        if tc == 'J': return struct.unpack(">q", self._rd(8))[0]
        if tc == 'S': return struct.unpack(">h", self._rd(2))[0]
        if tc == 'F': return struct.unpack(">f", self._rd(4))[0]
        if tc == 'D': return struct.unpack(">d", self._rd(8))[0]
        if tc == 'L':
            tag = self.u1()
            if tag == 0x70:
                return None
            if tag == 0x71:
                return self._resolve(self.u4())
            if tag == 0x74:
                s = self.utf()
                self._store_string(s)
                return s
            if tag in (0x72, 0x73):
                self.pos -= 1
                if tag == 0x73:
                    self.u1()                  # consume TC_OBJECT byte
                names, types = [], []
                cname = self.classdesc(names, types)   # classDesc handle FIRST
                if tag == 0x73:
                    self.objects.append(None)          # object handle SECOND
                vals = [self.value(t) for t in types]
                if len(vals) == 1:
                    return vals[0]
                return {"__class__": cname, "fields": dict(zip(names, vals))}
            raise SipError(f"unexpected object tag {tag:#x} at {self.pos}")
        raise SipError(f"unsupported field type {tc!r}")

    def parse(self):
        if self._rd(4) != b"\xac\xed\x00\x05":
            raise SipError("missing Java serialization magic")
        if self.u1() != 0x73:
            raise SipError("expected TC_OBJECT")
        names, types = [], []
        cname = self.classdesc(names, types)   # classDesc + type strings
        self.objects.append(None)              # root object handle
        config = {}
        for n, t in zip(names, types):
            config[n] = self.value(t)
        for n, v in config.items():
            if isinstance(v, str) and v.startswith("<ref "):
                try:
                    config[n] = self._resolve(int(v[5:-1]))
                except ValueError:
                    pass
        return cname, config


# ---------------------------------------------------------------------------
# base64 layout detection
# ---------------------------------------------------------------------------
def detect_b64_style(data):
    text = data.decode("ascii", "replace")
    crlf = "\r\n" in text
    nl = "\r\n" if crlf else "\n"
    raw_lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    trailing_nl = bool(raw_lines) and raw_lines[-1] == ""
    if trailing_nl:
        raw_lines = raw_lines[:-1]
    widths = [len(l) for l in raw_lines if l]
    if not widths:
        return {"wrap": 0, "nl": nl, "trailing_nl": trailing_nl}
    if len(widths) == 1:
        wrap = 0
    else:
        body = widths[:-1]
        wrap = body[0] if body and all(w == body[0] for w in body) else 0
    return {"wrap": wrap, "nl": nl, "trailing_nl": trailing_nl}


# ---------------------------------------------------------------------------
# ctx <-> JSON
# ---------------------------------------------------------------------------
_BYTES_MARKER = "__bytes_b64__"


def serialize_ctx(ctx):
    out = {}
    for k, v in ctx.items():
        if isinstance(v, bytes):
            out[k] = {_BYTES_MARKER: base64.b64encode(v).decode("ascii")}
        elif isinstance(v, (str, int, float, bool)) or v is None:
            out[k] = v
        else:
            raise SipError(f"cannot serialize ctx[{k!r}] of type {type(v).__name__}")
    return out


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(
        prog="sip2json.py",
        description="Decrypt a SocksIP .sip file into JSON.")
    ap.add_argument("input", help="path to the .sip file")
    ap.add_argument("output", nargs="?", default=None,
                    help="output JSON path (default: <input>.json)")
    args = ap.parse_args()

    out_path = args.output or (args.input.rsplit(".", 1)[0] + ".json")

    try:
        with open(args.input, "rb") as f:
            data = f.read()
        if not data.strip():
            raise SipError("empty input file")

        style = detect_b64_style(data)
        stream, ctx = decrypt_sip_capture(data)
        cname, config = SerialParser(stream).parse()

        fmt = ctx["version"] if ctx["version"] != "legacy" \
            else ctx["magic"].decode("latin1")

        result = {
            "format": fmt,
            "class": cname,
            "base64_style": {
                "wrap": style["wrap"],
                "newline": style["nl"],
                "trailing_newline": style["trailing_nl"],
            },
            "config": config,
            "crypto": serialize_ctx(ctx),
            "stream_b64": base64.b64encode(stream).decode("ascii"),
        }

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        print(f"[+] decrypted '{args.input}' ({fmt})")
        print(f"[+] class   : {cname}")
        print(f"[+] stream  : {len(stream)} bytes")
        print(f"[+] fields  : {len(config)}")
        for k, v in config.items():
            print(f"    {k} = {v!r}")
        print(f"[+] JSON written to '{out_path}'")

    except SipError as e:
        print(f"[!] error: {e}", file=sys.stderr); sys.exit(1)
    except OSError as e:
        print(f"[!] file error: {e}", file=sys.stderr); sys.exit(1)


if __name__ == "__main__":
    main()