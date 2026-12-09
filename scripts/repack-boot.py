#!/usr/bin/env python3
"""
把新编译的 Image.gz-dtb 装回 MediaTek boot 镜像。

MediaTek 的 LK 只接受特定布局（以下约束来自实测，缺一项就不启动）：
  - boot header v2，page size 2048，分区 32 MiB
  - kernel 段必须是 Image.gz-dtb（Image.gz + 追加的 DTB）
  - ramdisk 与 vbmeta footer 之间有一段 DTBO（本机为 151552 字节，magic d7b7ab1e）
  - AVB footer 需按原有参数重签

DTBO 段直接从你的原厂 boot 镜像里取，所以设备专属的 DTBO overlay
（本机是 mediatek/oppo6853_20625）不会被换成别人的。
"""
import argparse, struct, subprocess, sys
from pathlib import Path

PAGE = 2048
PARTITION_SIZE = 33554432          # 32 MiB
DTBO_MAGIC = b"\xd7\xb7\xab\x1e"


def align(n, a=PAGE):
    return (n + a - 1) // a * a


def parse(image: bytes):
    if len(image) != PARTITION_SIZE:
        sys.exit(f"base 大小 {len(image)} != {PARTITION_SIZE}")
    if image[:8] != b"ANDROID!":
        sys.exit("base 不是 Android boot 镜像")
    if struct.unpack_from("<I", image, 40)[0] != 2:
        sys.exit("base 不是 boot header v2")
    if struct.unpack_from("<I", image, 36)[0] != PAGE:
        sys.exit("base page size 不是 2048")
    ks = struct.unpack_from("<I", image, 8)[0]
    rs = struct.unpack_from("<I", image, 16)[0]
    dtbo_off = align(PAGE + ks) + align(rs)
    if image[dtbo_off:dtbo_off + 4] != DTBO_MAGIC:
        sys.exit(f"base 在 {hex(dtbo_off)} 处没有 DTBO magic d7b7ab1e")
    if image[-64:-60] != b"AVBf":
        sys.exit("base 末尾没有 AVB footer")
    # AVB footer 布局（末尾 64 字节，大端）：
    #   -64 magic "AVBf" | -60 ver_major | -56 ver_minor
    #   -52 original_image_size | -44 vbmeta_offset | -36 vbmeta_size | -28 reserved
    # original_image_size 就是 DTBO 段的结束位置（DTBO 之后才补齐到 vbmeta）
    orig_size = struct.unpack_from(">Q", image, len(image) - 52)[0]
    vbmeta_off = struct.unpack_from(">Q", image, len(image) - 44)[0]
    dtbo_size = orig_size - dtbo_off
    if dtbo_size <= 0 or dtbo_size % PAGE:
        sys.exit(f"推导出的 DTBO 长度异常: {dtbo_size}")
    if align(orig_size) != vbmeta_off:
        sys.exit(f"footer 字段不自洽: original_image_size={orig_size} vbmeta_offset={vbmeta_off}")
    return ks, rs, dtbo_off, dtbo_size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, type=Path,
                    help="你手机原厂的 boot.img（必须能开机的那份）")
    ap.add_argument("--kernel", required=True, type=Path, help="Image.gz-dtb")
    ap.add_argument("--ramdisk", required=True, type=Path,
                    help="ramdisk（gzip cpio）。想保留原厂 ramdisk 就从 base 里切出来")
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--avbtool", required=True, type=Path)
    ap.add_argument("--os-version", default="10")
    ap.add_argument("--security-patch", default=None,
                    help="形如 2022-08-05；建议与 base 的 ro.build.version.security_patch 一致")
    args = ap.parse_args()

    base = args.base.read_bytes()
    ks, rs, dtbo_off, dtbo_size = parse(base)
    kernel = args.kernel.read_bytes()
    ramdisk = args.ramdisk.read_bytes()

    header = bytearray(base[:PAGE])
    struct.pack_into("<I", header, 8, len(kernel))
    struct.pack_into("<I", header, 16, len(ramdisk))

    out = bytearray(header)
    out += kernel
    out += bytes(align(len(out)) - len(out))
    out += ramdisk
    out += bytes(align(len(out)) - len(out))
    new_dtbo_off = len(out)
    out += base[dtbo_off:dtbo_off + dtbo_size]      # 原厂 DTBO，逐字节照搬
    out += bytes(align(len(out)) - len(out))

    if len(out) > PARTITION_SIZE - 64:
        sys.exit(f"内容 {len(out)} 字节超出分区可用空间")

    args.output.write_bytes(out)

    cmd = [str(args.avbtool), "add_hash_footer",
           "--image", str(args.output),
           "--partition_name", "boot",
           "--partition_size", str(PARTITION_SIZE),
           "--salt", "00000000",
           "--prop", f"com.android.build.boot.os_version:{args.os_version}"]
    if args.security_patch:
        cmd += ["--prop", f"com.android.build.boot.security_patch:{args.security_patch}"]
    subprocess.run(cmd, check=True)

    final = args.output.read_bytes()
    if len(final) != PARTITION_SIZE:
        sys.exit(f"签名后大小 {len(final)} != {PARTITION_SIZE}")
    args.output.write_bytes(final)
    print(f"kernel   = {len(kernel)} bytes")
    print(f"ramdisk  = {len(ramdisk)} bytes")
    print(f"DTBO     = {dtbo_size} bytes @ {hex(new_dtbo_off)} (取自原厂 base)")
    print(f"output   = {args.output} ({len(final)} bytes)")
    print("下一步：scripts/verify-boot.py 校验，必须 VERIFY PASS 才刷")


if __name__ == "__main__":
    main()
