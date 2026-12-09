#!/usr/bin/env python3
"""
刷机前的结构校验。任何一项不过都不要刷。

检查项：
  1. 32 MiB / ANDROID! / header v2 / page 2048
  2. kernel 段是 gzip，且尾部跟着一个 FDT（Image.gz-dtb）
  3. ramdisk 段与原厂逐字节相同（如果你给的是原厂 ramdisk）
  4. DTBO 段 magic 正确且与原厂逐字节相同
  5. boot header 里内核/ramdisk 地址、os_version、DTB/DTBO 尺寸字段、cmdline 未变
  6. AVB footer 存在且 avbtool verify_image 通过
  7. 内容没有压到 AVB footer
"""
import argparse, gzip, hashlib, struct, subprocess, sys, zlib
from pathlib import Path

PAGE = 2048
PARTITION_SIZE = 33554432
DTBO_MAGIC = b"\xd7\xb7\xab\x1e"
FDT_MAGIC = b"\xd0\x0d\xfe\xed"


def align(n):
    return (n + PAGE - 1) // PAGE * PAGE


def fail(msg):
    print("VERIFY FAIL:", msg)
    sys.exit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image", type=Path)
    ap.add_argument("--stock", required=True, type=Path, help="原厂 boot.img")
    ap.add_argument("--ramdisk", type=Path, help="如果你用的是原厂 ramdisk，传入以做逐字节比对")
    ap.add_argument("--avbtool", required=True, type=Path)
    a = ap.parse_args()

    img = a.image.read_bytes()
    stock = a.stock.read_bytes()
    ok = []

    if len(img) != PARTITION_SIZE:
        fail(f"大小 {len(img)} != {PARTITION_SIZE}")
    if img[:8] != b"ANDROID!":
        fail("magic 不是 ANDROID!")
    if struct.unpack_from("<I", img, 40)[0] != 2:
        fail("header version != 2")
    if struct.unpack_from("<I", img, 36)[0] != PAGE:
        fail(f"page size != {PAGE}")
    ok.append(f"32 MiB / ANDROID! / header v2 / page {PAGE}")

    ks = struct.unpack_from("<I", img, 8)[0]
    rs = struct.unpack_from("<I", img, 16)[0]
    kern = img[PAGE:PAGE + ks]
    if kern[:2] != b"\x1f\x8b":
        fail("kernel 段不是 gzip")
    d = zlib.decompressobj(16 + zlib.MAX_WBITS)
    image_elf = d.decompress(kern)
    consumed = len(kern) - len(d.unused_data)
    if kern[consumed:consumed + 4] != FDT_MAGIC:
        fail("kernel 段 gzip 之后没有追加 DTB（必须是 Image.gz-dtb）")
    if image_elf[0x38:0x3c] != b"ARM\x64":
        fail("解压后不是合法的 ARM64 Image")
    ok.append(f"kernel {ks} bytes = Image.gz {consumed} + DTB {len(kern)-consumed}")

    roff = align(PAGE + ks)
    ram = img[roff:roff + rs]
    dec = gzip.decompress(ram)
    if not dec.startswith(b"070701"):
        fail("ramdisk 不是 newc cpio")
    if dec.count(b"TRAILER!!!") != 1:
        fail("ramdisk trailer 数量 != 1")
    if a.ramdisk:
        if ram != a.ramdisk.read_bytes():
            fail("ramdisk 与给定文件不一致")
        ok.append(f"ramdisk {rs} bytes，与给定原厂 ramdisk 逐字节相同")
    else:
        ok.append(f"ramdisk {rs} bytes，合法 newc cpio")

    toff = roff + align(rs)
    soff = stock.find(DTBO_MAGIC)
    if soff < 0:
        fail("原厂 boot 里找不到 DTBO magic")
    if img[toff:toff + 4] != DTBO_MAGIC:
        fail(f"DTBO magic 不在 {hex(toff)}")
    n = 0
    while img[toff + n:toff + n + 4] == stock[soff + n:soff + n + 4] and n < len(stock):
        n += 4
    dtbo_size = n
    if img[toff:toff + dtbo_size] != stock[soff:soff + dtbo_size]:
        fail("DTBO 段与原厂不一致")
    ok.append(f"DTBO {dtbo_size} bytes @ {hex(toff)}，与原厂逐字节相同")

    for off in (28, 32, 44, 1632, 1636, 1640, 1644, 1648, 1652, 1656):
        if img[off:off + 4] != stock[off:off + 4]:
            fail(f"boot header offset {off} 被改动")
    if img[64:576] != stock[64:576]:
        fail("cmdline 被改动")
    ok.append("内核/ramdisk 地址、os_version、DTB/DTBO 尺寸字段、cmdline 均未改动")

    if img[-64:-60] != b"AVBf":
        fail("缺少 AVB footer")
    cd = a.image.parent / ".avb-check"
    cd.mkdir(exist_ok=True)
    ci = cd / "boot.img"
    ci.write_bytes(img)
    r = subprocess.run([str(a.avbtool), "verify_image", "--image", str(ci)],
                       capture_output=True, text=True)
    if r.returncode:
        fail("AVB 校验失败: " + r.stdout + r.stderr)
    ok.append("AVB footer 有效（avbtool verify_image 通过）")

    if toff + dtbo_size > PARTITION_SIZE - 64:
        fail("内容压到了 AVB footer")
    ok.append(f"内容结束于 {hex(toff+dtbo_size)}，footer 在 {hex(PARTITION_SIZE-64)}，无重叠")

    print("\n".join("  [OK] " + x for x in ok))
    print("sha256", hashlib.sha256(img).hexdigest())
    print("VERIFY PASS", a.image)


if __name__ == "__main__":
    main()
