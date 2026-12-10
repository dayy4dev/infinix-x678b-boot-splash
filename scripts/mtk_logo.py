#!/usr/bin/env python3
"""MTK "LOGO" partition tool: info / extract / repack / selftest.

Container layout documented in ../references/mtk-logo-format.md.

    python mtk_logo.py info      STOCK.bin
    python mtk_logo.py extract   STOCK.bin OUTDIR
    python mtk_logo.py repack    STOCK.bin NEW.bin INDEX=PATH.png [INDEX=PATH.png ...]
    python mtk_logo.py selftest  STOCK.bin

Repack copies untouched entries as opaque zlib blobs; only the replaced entry is
recompressed. Run selftest on a fresh dump before building a replacement image.
"""
import argparse
import os
import struct
import sys
import zlib

from PIL import Image

HDR = 0x200
MAGIC = 0x58881688

# pixels -> (w, h); extend per device after inspecting a dump
KNOWN_DIMS = {
    1080 * 2400: (1080, 2400),
    8 * 360: (8, 360),
    8 * 336: (8, 336),
    8 * 315: (8, 315),
    8 * 28: (8, 28),
}


def read_container(data):
    magic, payload = struct.unpack_from("<II", data, 0)
    if magic != MAGIC:
        raise SystemExit(f"bad magic {magic:#010x} (expected {MAGIC:#010x})")
    count = struct.unpack_from("<I", data, HDR)[0]
    tbl_end = HDR + 8 + 4 * count
    offs = list(struct.unpack_from("<%dI" % count, data, HDR + 8))
    blobs = []
    for i, off in enumerate(offs):
        start = HDR + off
        end = HDR + offs[i + 1] if i + 1 < count else HDR + payload
        blobs.append(data[start:end])
    if HDR + offs[0] != tbl_end:
        print(f"warning: first stream at 0x{HDR+offs[0]:x}, table ends 0x{tbl_end:x}", file=sys.stderr)
    return data[:tbl_end], blobs, payload


def build_container(header, blobs):
    """payload_size and offsets are measured from HDR (0x200), header table included."""
    hdr = bytearray(header)
    body = bytearray()
    offs = []
    base = len(hdr) - HDR  # 8 + 4*count: first stream starts right after the table
    for blob in blobs:
        offs.append(base + len(body))
        body += blob
    end = base + len(body)
    struct.pack_into("<I", hdr, 4, end)
    struct.pack_into("<I", hdr, HDR, len(blobs))
    struct.pack_into("<I", hdr, HDR + 4, end)
    for i, off in enumerate(offs):
        struct.pack_into("<I", hdr, HDR + 8 + 4 * i, off)
    return bytes(hdr) + bytes(body)


def dims_for(px):
    if px in KNOWN_DIMS:
        return KNOWN_DIMS[px]
    for w in (1080, 720, 1440, 8, 16, 32, 64):
        if px % w == 0 and px // w <= 4000:
            return w, px // w
    for w in range(2, 2001):
        if px % w == 0 and px // w <= 4000:
            return w, px // w
    raise SystemExit(f"cannot infer geometry for {px} pixels")


def cmd_info(path):
    data = open(path, "rb").read()
    header, blobs, payload = read_container(data)
    print(f"file={path} len={len(data)} entries={len(blobs)} payload={payload} (0x{payload:x})")
    print(f"header table ends 0x{len(header):x}; zero padding after payload {len(data) - HDR - payload} bytes")
    for i, blob in enumerate(blobs):
        try:
            px = len(zlib.decompress(blob)) // 4
            geo = f"{dims_for(px)[0]}x{dims_for(px)[1]}" if px in KNOWN_DIMS else f"?({px}px)"
        except zlib.error:
            geo = "zlib-error"
        print(f"[{i:02d}] enc={len(blob):7d} raw_px={geo}")


def cmd_extract(path, outdir):
    data = open(path, "rb").read()
    _, blobs, _ = read_container(data)
    os.makedirs(outdir, exist_ok=True)
    written = 0
    for i, blob in enumerate(blobs):
        raw = zlib.decompress(blob)
        if len(raw) % 4:
            print(f"[{i:02d}] skip: {len(raw)} bytes not RGBA8888", file=sys.stderr)
            continue
        w, h = dims_for(len(raw) // 4)
        Image.frombytes("RGBA", (w, h), raw).save(os.path.join(outdir, f"e{i:02d}_{w}x{h}.png"))
        written += 1
    print(f"wrote {written} PNG to {outdir}")


def cmd_repack(path, dst, replaces):
    data = open(path, "rb").read()
    header, blobs, _ = read_container(data)
    out_blobs = []
    for i, blob in enumerate(blobs):
        if i not in replaces:
            out_blobs.append(blob)
            continue
        px = len(zlib.decompress(blob)) // 4
        w, h = dims_for(px)
        im = Image.open(replaces[i]).convert("RGBA")
        if im.size != (w, h):
            raise SystemExit(f"entry {i}: replacement must be {w}x{h}, got {im.size[0]}x{im.size[1]}")
        new = zlib.compress(im.tobytes(), 9)
        print(f"[{i:02d}] {len(blob)} -> {len(new)} bytes")
        out_blobs.append(new)
    out = build_container(header, out_blobs)
    if len(out) > len(data):
        raise SystemExit(f"payload {len(out)} exceeds partition {len(data)}; use a simpler image")
    open(dst, "wb").write(out)
    print(f"wrote {dst} ({len(out)} bytes, {len(data) - len(out)} bytes of padding omitted)")


def cmd_selftest(path):
    data = open(path, "rb").read()
    header, blobs, _payload = read_container(data)
    out = build_container(header, blobs)
    if out == data[: len(out)]:
        tail = data[len(out):]
        tail_ok = tail == b"\x00" * len(tail)
        print(f"PASS round trip identical, {len(out)} bytes payload + {len(tail)} tail bytes ({'all zero' if tail_ok else 'NON-ZERO tail - inspect'})")
        return 0
    for i in range(len(out)):
        if out[i] != data[i]:
            print(f"FAIL first diff at 0x{i:x}: rebuilt {out[i]:#04x} vs original {data[i]:#04x}")
            return 1
    return 1


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("info", "selftest"):
        p = sub.add_parser(name)
        p.add_argument("src")
    p = sub.add_parser("extract")
    p.add_argument("src")
    p.add_argument("outdir")
    p = sub.add_parser("repack")
    p.add_argument("src")
    p.add_argument("dst")
    p.add_argument("replaces", nargs="+", help="INDEX=PATH.png")

    a = ap.parse_args()
    if a.cmd == "info":
        cmd_info(a.src)
    elif a.cmd == "selftest":
        sys.exit(cmd_selftest(a.src))
    elif a.cmd == "extract":
        cmd_extract(a.src, a.outdir)
    else:
        cmd_repack(a.src, a.dst, {int(k): v for k, v in (p.split("=", 1) for p in a.replaces)})


if __name__ == "__main__":
    main()
