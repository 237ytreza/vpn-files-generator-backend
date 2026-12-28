#!/usr/bin/env python3
"""
json2sip.py - Re-encrypt a JSON produced by sip2json.py back into a .sip file.

Two modes:
  (default)   reuse stream_b64 as-is        -> byte-perfect roundtrip
  --rebuild   rebuild stream from 'config'  -> reflects edits to 'config'

Usage:
    python json2sip.py input.json [output.sip]
    python json2sip.py input.json [output.sip] --rebuild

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
# constants
# ---------------------------------------------------------------------------
XYZ_KEY = bytes([0x19, 0x2E, 0x04, 0x08, 0x08, 0x04, 0x04, 0x09,
                 0x05, 0x59, 0x29, 0x59, 0x38, 0x5F, 0x54, 0x17])
COMMON_IV = bytes.fromhex("a7734f9c12ac1b01a415f2c1fc78e66b")
SALTXOR = b"sH3CIVoF#rWLtJo6"
VER8_KEY_A = bytes.fromhex("4e67b09c9aba0aefad92a5e1e9ad765b17eda8779064975ac8979a48e7474220")
VER8_KEY_B = bytes.fromhex("2d06ddfef3db558adee6cabe99c204046398f71bfc05e13f97f3ff17d4751d42")
VER8_KEY = bytes(a ^ b for a, b in zip(VER8_KEY_A, VER8_KEY_B))

HANDLE_BASE = 0x7E0000

# field_type_char -> struct format (None = special handling)
BOXED_TYPES = {
    "java.lang.Long":      ('J', 'q'),
    "java.lang.Integer":   ('I', 'i'),
    "java.lang.Short":     ('S', 'h'),
    "java.lang.Byte":      ('B', 'b'),
    "java.lang.Boolean":   ('Z', None),
    "java.lang.Character": ('C', None),
    "java.lang.Float":     ('F', 'f'),
    "java.lang.Double":    ('D', 'd'),
}

# Fallback suids (used only if not present in the original stream)
DEFAULT_BOXED_SUIDS = {
    "java.lang.Long":    bytes.fromhex("8b84f48a30a5f3ba"),
    "java.lang.Integer": bytes.fromhex("12e2a0a4f7818738"),
    "java.lang.Boolean": bytes.fromhex("cd1e64a9e19f1a96"),
}


class SipError(Exception):
    pass


# ---------------------------------------------------------------------------
# CFB primitive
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


def cfb_encrypt(data, block):
    return _cfb(data, block, True)


def _pad(pt):
    padlen = 16 - (len(pt) % 16)
    if padlen == 0:
        padlen = 16
    return pt + bytes([padlen]) * padlen


# ---------------------------------------------------------------------------
# ENCRYPT (returns RAW AES bytes; caller base64-encodes)
# ---------------------------------------------------------------------------
def encrypt_sip(stream, ctx):
    if ctx["version"] == "VER8":
        nonce = ctx["nonce"]
        cipher = AES.new(VER8_KEY, AES.MODE_GCM, nonce=nonce)
        ct, tag = cipher.encrypt_and_digest(stream)
        payload = nonce + ct + tag
        magic = b"VER8"
    else:
        payload = _encrypt_legacy(stream, ctx)
        magic = ctx["magic"]
    pt = _pad(magic + payload)
    return AES.new(XYZ_KEY, AES.MODE_ECB).encrypt(pt)


def _encrypt_legacy(stream, ctx):
    buf = cfb_encrypt(stream, AES.new(ctx["aes_key2"], AES.MODE_ECB))
    if buf != ctx["buf"]:
        raise SipError("roundtrip: buf mismatch after reversing final AES-CFB")

    R = bytearray(ctx["R_after_xor"])
    xkey = hashlib.pbkdf2_hmac("sha1", bytes(R[0:16]), SALTXOR, 32, 1500)
    for i in range(min(1500, len(R) - 16)):
        R[16 + i] ^= xkey[i]
    if bytes(R) != ctx["R_before_xor"]:
        raise SipError("roundtrip: R mismatch after reversing XOR")

    N, flag, SLEN = ctx["N"], ctx["flag"], ctx["SLEN"]
    if flag == 1:
        h = (N - 17) >> 1
        c5out = bytearray(N - 16)
        c5out[0] = 1
        c5out[1:1 + h] = R[N - 17 - h:]
        c5out[1 + h:N - 16] = bytes(reversed(R[:N - 17 - h]))
    else:
        c5out = bytearray(ctx["c5out"])
        c5out[1:1 + (SLEN - N - 13)] = R
    if bytes(c5out) != ctx["c5out"]:
        raise SipError("roundtrip: c5out mismatch after reversing layout")

    region_enc = cfb_encrypt(bytes(c5out), CAST.new(ctx["c5_key"], CAST.MODE_ECB))

    S_salsa = bytearray(ctx["S_cast"])
    S_salsa[12 + N:12 + N + (N - 16)] = region_enc

    S_init = bytearray(S_salsa)
    S_init[8:] = Salsa20.new(key=ctx["salsa_key"],
                             nonce=bytes(S_salsa[0:8])).encrypt(bytes(S_salsa[8:]))

    L, tail_size = ctx["payload_len"], ctx["tail_size"]
    p = bytearray(ctx["p"])
    p[0:32] = ctx["salsa_key"]
    p[32:L - tail_size - 32] = bytes(reversed(S_init))
    if bytes(p) != ctx["p"]:
        raise SipError("roundtrip: p mismatch after reverse of Salsa20")

    return cfb_encrypt(bytes(p), AES.new(ctx["aes_key1"], AES.MODE_ECB))


# ---------------------------------------------------------------------------
# base64 output
# ---------------------------------------------------------------------------
def format_b64(raw, style):
    b64 = base64.b64encode(raw).decode("ascii")
    wrap = style.get("wrap", 0)
    nl = style.get("newline", "\n")
    trailing = style.get("trailing_newline", False)
    if not wrap:
        out = b64
    else:
        out = nl.join(b64[i:i + wrap] for i in range(0, len(b64), wrap))
    if trailing:
        out += nl
    return out.encode("ascii")


# ---------------------------------------------------------------------------
# ctx deserialization
# ---------------------------------------------------------------------------
_BYTES_MARKER = "__bytes_b64__"


def deserialize_ctx(d):
    return {k: base64.b64decode(v[_BYTES_MARKER])
            if isinstance(v, dict) and _BYTES_MARKER in v else v
            for k, v in d.items()}


# ===========================================================================
# Extract classDesc + boxed suids from the original stream
# ===========================================================================
def extract_classdesc(data):
    """Return (cname, suid, flags, fields) for the root object.
    fields = [(type_char, name, declared_type_string_or_None), ...]"""
    pos = 0

    def rd(n):
        nonlocal pos
        b = data[pos:pos + n]
        if len(b) != n:
            raise SipError("truncated stream in extract_classdesc")
        pos += n
        return b

    def u1(): return rd(1)[0]
    def u2(): return struct.unpack(">H", rd(2))[0]
    def u4(): return struct.unpack(">I", rd(4))[0]

    def utf():
        n = u2()
        return rd(n).decode("utf-8", "replace")

    if rd(4) != b"\xac\xed\x00\x05":
        raise SipError("not a Java serialized stream")
    if u1() != 0x73:
        raise SipError("expected TC_OBJECT")
    if u1() != 0x72:
        raise SipError("expected TC_CLASSDESC")

    handles = [None]                    # 0x7E0000 = classDesc

    cname = utf()
    suid = rd(8)
    flags = u1()
    nf = u2()

    fields = []
    for _ in range(nf):
        tc = u1()
        fname = utf()
        tstr = None
        if tc in (ord('L'), ord('[')):
            t = u1()
            if t == 0x74:
                tstr = utf()
                handles.append(tstr)
            elif t == 0x71:
                h = u4()
                idx = h - HANDLE_BASE
                if not (0 <= idx < len(handles)) or not isinstance(handles[idx], str):
                    raise SipError(f"unresolvable type reference {h:#x}")
                tstr = handles[idx]
            else:
                raise SipError(f"unexpected type tag {t:#x}")
        fields.append((chr(tc), fname, tstr))

    if u1() != 0x78:
        raise SipError("missing TC_ENDBLOCKDATA")
    if u1() != 0x70:
        raise SipError("superclass chain not supported in rebuild mode")

    return cname, suid, flags, fields


def extract_boxed_suids(data):
    """Scan the stream for boxed-type classDescs and return their suids."""
    suids = dict(DEFAULT_BOXED_SUIDS)
    for type_name in BOXED_TYPES:
        name_bytes = type_name.encode("utf-8")
        pattern = bytes([0x72]) + len(name_bytes).to_bytes(2, "big") + name_bytes
        idx = data.find(pattern)
        if idx >= 0:
            suid_off = idx + 1 + 2 + len(name_bytes)
            suids[type_name] = data[suid_off:suid_off + 8]
    return suids


# ===========================================================================
# Writer
# ===========================================================================
class JavaSerializer:
    def __init__(self, boxed_suids):
        self.buf = bytearray()
        self.handles = []              # None=object/classDesc, str=String
        self.classdesc_handles = {}    # type_name -> handle index
        self.boxed_suids = boxed_suids

    # -- primitives -------------------------------------------------------
    def u1(self, v): self.buf.append(v & 0xFF)
    def u2(self, v): self.buf += struct.pack(">H", v)
    def u4(self, v): self.buf += struct.pack(">I", v)
    def i2(self, v): self.buf += struct.pack(">h", v)
    def i4(self, v): self.buf += struct.pack(">i", v)
    def i8(self, v): self.buf += struct.pack(">q", v)
    def f4(self, v): self.buf += struct.pack(">f", v)
    def f8(self, v): self.buf += struct.pack(">d", v)

    def utf(self, s):
        b = s.encode("utf-8")
        self.u2(len(b))
        self.buf += b

    # -- Strings (TC_STRING or TC_REFERENCE) -----------------------------
    def write_string(self, s):
        for idx, existing in enumerate(self.handles):
            if isinstance(existing, str) and existing == s:
                self.u1(0x71); self.u4(HANDLE_BASE + idx); return
        self.handles.append(s)
        self.u1(0x74); self.utf(s)

    # -- Boxed types -----------------------------------------------------
    def write_boxed(self, type_name, value):
        if type_name not in BOXED_TYPES:
            raise SipError(f"unsupported boxed type: {type_name}")
        if type_name not in self.boxed_suids:
            raise SipError(f"no suid for {type_name}")
        field_type, fmt = BOXED_TYPES[type_name]

        self.u1(0x73)                          # TC_OBJECT
        if type_name in self.classdesc_handles:
            self.u1(0x71)                      # TC_REFERENCE
            self.u4(HANDLE_BASE + self.classdesc_handles[type_name])
        else:
            self.classdesc_handles[type_name] = len(self.handles)
            self.handles.append(None)
            self.u1(0x72)                      # TC_CLASSDESC
            self.utf(type_name)
            self.buf += self.boxed_suids[type_name]
            self.u1(0x02)                      # SC_SERIALIZABLE
            self.u2(1)                         # one field
            self.u1(ord(field_type))
            self.utf("value")
            self.u1(0x78); self.u1(0x70)       # TC_ENDBLOCKDATA + TC_NULL

        self.handles.append(None)              # object handle

        if field_type == 'Z':
            self.u1(1 if value else 0)
        elif field_type == 'C':
            self.u2(ord(value))
        else:
            self.buf += struct.pack(">" + fmt, value)

    # -- classDesc --------------------------------------------------------
    def write_classdesc(self, cname, suid, flags, fields):
        self.handles.append(None)
        self.u1(0x72)
        self.utf(cname)
        self.buf += suid
        self.u1(flags)
        self.u2(len(fields))
        for tc, fname, tstr in fields:
            self.u1(ord(tc))
            self.utf(fname)
            if tc in ('L', '['):
                if tstr is None:
                    raise SipError(f"missing type string for {fname}")
                self.write_string(tstr)
        self.u1(0x78); self.u1(0x70)

    # -- values ----------------------------------------------------------
    def write_value(self, tc, v, declared_type=None):
        if tc == 'B':   self.u1(int(v))
        elif tc == 'Z': self.u1(1 if v else 0)
        elif tc == 'C': self.u1(ord(v))
        elif tc == 'I': self.i4(int(v))
        elif tc == 'J': self.i8(int(v))
        elif tc == 'S': self.i2(int(v))
        elif tc == 'F': self.f4(float(v))
        elif tc == 'D': self.f8(float(v))
        elif tc == 'L':
            if declared_type == "Ljava/lang/String;":
                if v is None:
                    self.u1(0x70)
                else:
                    self.write_string(str(v))
                return
            if declared_type and declared_type.startswith("Ljava/lang/"):
                if v is None or v == "":
                    self.u1(0x70)
                    return
                cls_name = declared_type[1:-1].replace("/", ".")
                self.write_boxed(cls_name, v)
                return
            raise SipError(f"unsupported L field type {declared_type!r}")
        else:
            raise SipError(f"unsupported field type {tc!r}")

    # -- top level --------------------------------------------------------
    def serialize_object(self, cname, suid, flags, fields, values):
        self.buf += b"\xac\xed\x00\x05"
        self.u1(0x73)                                  # TC_OBJECT
        self.write_classdesc(cname, suid, flags, fields)
        self.handles.append(None)                      # root object handle
        for tc, fname, tstr in fields:
            if fname not in values:
                raise SipError(f"config missing field '{fname}'")
            self.write_value(tc, values[fname], declared_type=tstr)
        return bytes(self.buf)


def rebuild_stream(original_stream, new_config):
    cname, suid, flags, fields = extract_classdesc(original_stream)
    suids = extract_boxed_suids(original_stream)
    return JavaSerializer(suids).serialize_object(cname, suid, flags, fields, new_config)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(
        prog="json2sip.py",
        description="Re-encrypt a JSON produced by sip2json.py back into a .sip.")
    ap.add_argument("input", help="path to the .json file")
    ap.add_argument("output", nargs="?", default=None,
                    help="output .sip path. Defaults:\n"
                         "  default mode : <input>.sip\n"
                         "  --rebuild    : <input>.rebuilt.sip")
    ap.add_argument("--rebuild", action="store_true",
                    help="rebuild the Java serialized stream from 'config'.")
    args = ap.parse_args()

    if args.output:
        out_path = args.output
        if not out_path.lower().endswith(".sip"):
            out_path += ".sip"
    else:
        base = args.input.rsplit(".", 1)[0]
        out_path = base + (".rebuilt.sip" if args.rebuild else ".sip")

    try:
        with open(args.input, "r", encoding="utf-8") as f:
            doc = json.load(f)
    except OSError as e:
        print(f"[!] cannot read {args.input}: {e}", file=sys.stderr); sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"[!] invalid JSON: {e}", file=sys.stderr); sys.exit(1)

    for key in ("format", "base64_style", "crypto", "stream_b64"):
        if key not in doc:
            print(f"[!] missing required field '{key}'", file=sys.stderr); sys.exit(1)

    try:
        original_stream = base64.b64decode(doc["stream_b64"])
        ctx = deserialize_ctx(doc["crypto"])

        if args.rebuild:
            if "config" not in doc:
                raise SipError("--rebuild requires 'config'")
            stream = rebuild_stream(original_stream, doc["config"])
            print(f"[*] mode     : rebuild from config")
            print(f"[*] stream   : {len(original_stream)} -> {len(stream)} bytes")
        else:
            stream = original_stream
            print(f"[*] mode     : reuse stream_b64 (byte-perfect roundtrip)")
            print(f"[*] stream   : {len(stream)} bytes")

        raw = encrypt_sip(stream, ctx)
        out_bytes = format_b64(raw, doc["base64_style"])
    except SipError as e:
        print(f"[!] error: {e}", file=sys.stderr); sys.exit(1)
    except Exception as e:
        print(f"[!] unexpected: {e}", file=sys.stderr); sys.exit(1)

    try:
        with open(out_path, "wb") as f:
            f.write(out_bytes)
    except OSError as e:
        print(f"[!] cannot write {out_path}: {e}", file=sys.stderr); sys.exit(1)

    print(f"[+] format   : {doc['format']}")
    print(f"[+] .sip out : '{out_path}' ({len(out_bytes)} bytes)")


if __name__ == "__main__":
    main()