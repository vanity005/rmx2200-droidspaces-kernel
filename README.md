# realme V3 5G (RMX2200) container-capable kernel · Droidspaces recipe

**English** | [简体中文](README.zh-CN.md)

A **4.14.141 kernel** for the realme V3 5G (`RMX2200` / `RMX2200CN`, MediaTek MT6853) that restores the container features the stock ColorOS kernel ships without, making [Droidspaces](https://github.com/ravindu644/Droidspaces-OSS) containers actually run on this device.

> **Read this first.** This is **not** a kernel written from scratch. The kernel source is Linux 4.14.141 plus MediaTek and OPPO/realme vendor code, taken from the upstream GPL-2.0 tree [realme-rmx2201/realme_v3_android10_kernel](https://github.com/realme-rmx2201/realme_v3_android10_kernel).
> **What this repository actually contributes:** the missing container config options, a fix for hardcoded include paths that break the build, the Droidspaces runtime patch, and a build / repack / flash pipeline that has been **verified end-to-end on real hardware**.
> See [CREDITS.md](CREDITS.md) for the exact split of authorship.

> ## ⚠️ Important warning (measured, 2026-12)
>
> On the test device for this project (realme V3 5G / RMX2200 / stock A.26) this kernel was
> found to break the **fuel gauge**:
>
> ```
> MTK_FG: GM3[fgauge_version_check] FG Version not match => get:9 10, set:1016 1016
> ```
>
> Symptoms: **battery permanently reads 1%** (`POWER_SUPPLY_CAPACITY` stuck at 1),
> `current_now` stays negative even while charging, and ColorOS raises its
> "device has a problem" warning at boot.
>
> The configuration is identical to stock (only 1 non-relevant difference across all 75
> battery/charger options), so the cause is the `mtk_battery` / `mtk_fg` **driver source**
> in the community tree targeting **RMX2201**, which does not match the gauge firmware
> in **RMX2200**.
>
> **Do not use this kernel for daily driving at present.** Flash your own stock `boot.img`
> to recover. Full diagnosis in [docs/VERIFICATION.md](docs/VERIFICATION.md).

---

## Why this exists

The stock ColorOS kernel has the entire **namespace subsystem** compiled out:

```
# Linux/arm64 4.14.141 Kernel Configuration
# CONFIG_NAMESPACES is not set      ← master switch is off
```

As a result `/proc/self/ns` only contains `cgroup` and `mnt`; `pid`, `ipc`, `uts`, `net` and `user` simply do not exist, and no container runtime (Droidspaces, LXC, Docker) can work.

After the fix:

```
$ su -c 'ls /proc/self/ns'
cgroup  ipc  mnt  net  pid  pid_for_children  user  uts
```

## Verified results

Measured on a real realme V3 5G (RMX2200, Android 10, stock `RMX2200_11_A.26`, bootloader unlocked):

**`droidspaces check` — every required feature passes**

```
[MUST HAVE]
  [✓] Root privileges      [✓] PID namespace        [✓] Mount namespace
  [✓] UTS namespace        [✓] IPC namespace        [✓] pivot_root syscall
  [✓] /proc filesystem     [✓] /sys filesystem      [✓] Seccomp support

[RECOMMENDED]
  [✓] epoll / signalfd / PTY / devpts / Loop device / ext4
  [✓] Cgroup v2 / Cgroup namespace / devtmpfs
  [✗] New mount API (fsopen(), kernel 5.2+; impossible on 4.14, harmless)

[OPTIONAL]
  [✓] FUSE / OverlayFS / Network namespace / Bridge / Veth
  [✓] Memory / Swap / CPU / Process limits, CPU accounting and pinning
  [✓] Sandboxing (user namespaces)
  [✗] TUN/TAP   [✗] Macvlan   [✗] IPv6 NAT       (three optional network extras)

Summary: [✓] All required features found!
```

**Container actually running** (Alpine 3.23.8, `--net=host`)

```
Container: alpine (RUNNING)   OS: Alpine Linux v3.23
$ droidspaces --name=alpine run 'uname -a'
Linux alpine 4.14.141+ #1 SMP PREEMPT ... aarch64 GNU/Linux

$ droidspaces --name=alpine run 'apk update'
OK: 27443 distinct packages available          ← real internet access

$ droidspaces --name=alpine run 'apk add --no-cache figlet'
(1/1) Installing figlet (2.2.5-r3)             ← writable rootfs
```

**Isolation is genuine** — the namespace inodes inside the container differ from the host, and `ps` only sees the container's own process tree:

| namespace | host | container |
|---|---|---|
| pid | `4026531836` | `4026535855` |
| ipc | `4026531839` | `4026535826` |
| uts | `4026531838` | `4026535818` |
| mnt | `4026531840` | `4026535857` |
| cgroup | `4026531835` | `4026535856` |

Full transcript in [docs/VERIFICATION.md](docs/VERIFICATION.md).

## Flashing

> **This is not a one-liner.** Read [docs/FLASH.md](docs/FLASH.md) first.

Prerequisites: unlocked bootloader; **you have backed up your own stock `boot.img`** (that is your only lifeline).

```bash
fastboot flash boot boot-4.14.141-rmx2200-droidspaces.img
fastboot reboot
```

The image in `release/` is a **clean kernel with no root patch applied** — patch it with your own root solution (APatch / Magisk / KernelSU) before flashing, or flash it as-is just to verify it boots.

**Rollback:**

```bash
fastboot flash boot <your own stock boot.img>
```

## Building it yourself

```bash
./scripts/build.sh prepare   # dependencies + AOSP clang-r353983c (~1.1 GB)
./scripts/build.sh kirin     # clone upstream tree + apply patches + merge config fragment
./scripts/build.sh build     # build Image.gz-dtb and modules
```

Then repack **against your own stock boot image** (important — never use someone else's):

```bash
# carve the ramdisk out of your stock boot
python3 - <<'PY'
import struct
d=open('your-stock-boot.img','rb').read()
ks,rs,page=struct.unpack_from('<I',d,8)[0],struct.unpack_from('<I',d,16)[0],struct.unpack_from('<I',d,36)[0]
off=page+((ks+page-1)//page)*page
open('stock-ramdisk','wb').write(d[off:off+rs])
PY

./scripts/get-avbtool.sh                # avbtool is Apache-2.0, fetched on demand

python3 scripts/repack-boot.py \
  --base your-stock-boot.img \
  --kernel out/arch/arm64/boot/Image.gz-dtb \
  --ramdisk stock-ramdisk \
  --output boot-new.img \
  --avbtool scripts/avbtool.py \
  --os-version 10 --security-patch 2022-08-05

python3 scripts/verify-boot.py boot-new.img \
  --stock your-stock-boot.img --ramdisk stock-ramdisk --avbtool scripts/avbtool.py
# must print VERIFY PASS before you flash anything
```

Build details — why the compiler must be this exact clang, which environment variables are mandatory, what bit us — are in [docs/BUILD.md](docs/BUILD.md).

## MediaTek boot layout constraints

Measured, not guessed. Get these wrong and the device stops at the bootloader or stays dark:

- boot header **v2**, page size **2048**, partition **32 MiB**
- the kernel segment must be **`Image.gz-dtb`** (`Image.gz` with the DTB appended — a bare `Image.gz` will not boot)
- the ramdisk and the vbmeta footer must have a **DTBO** section between them (151552 bytes here, magic `d7b7ab1e`); **it has to come from your own stock boot**, because the device-specific DTBO overlay (`mediatek/oppo6853_20625` here) lives inside it
- the **AVB footer must be re-signed**, with `original_image_size` / `vbmeta_offset` self-consistent

`scripts/verify-boot.py` checks every one of these.

## About vendor modules

The upstream `rmx2201_defconfig` builds the MediaTek connectivity drivers **built-in (`=y`)**, not as modules:

```
CONFIG_MTK_COMBO=y        CONFIG_MTK_COMBO_WIFI=y
CONFIG_MTK_COMBO_BT=y     CONFIG_MTK_COMBO_GPS=y
```

The upside: **Wi-Fi / Bluetooth / GPS need no change to `/vendor/lib/modules/`**. The stock `.ko` files fail to load because the `module_layout` CRC under `CONFIG_MODVERSIONS` no longer matches (`/proc/modules` ends up empty), and the built-in drivers take over cleanly.

> ⚠️ Conversely: if you build those same drivers as `=m`, you **must** replace `/vendor/lib/modules/` as well, or Wi-Fi breaks completely. This is the single biggest trap we hit while building this.

## Layout

```
config/container-support.fragment   the 11 config options upstream's defconfig is missing
patches/0001-fix-hardcoded-include-paths.patch   build fix
patches/0002-droidspaces-cgroup-prefix.patch     runtime fix (from Droidspaces)
scripts/build.sh                    reproducible build
scripts/repack-boot.py              MediaTek boot repack
scripts/verify-boot.py              pre-flash structural verification
scripts/get-avbtool.sh              fetch AOSP avbtool (Apache-2.0, not vendored)
docs/                               build / flash / verification notes
release/                            prebuilt kernel image
```

## Risk

- Flashing a custom kernel takes the device off the supported path. **Use at your own risk.**
- Several OPPO integrity checks are compiled out in this config (`CONFIG_OPPO_ROOT_CHECK`, `CONFIG_QIHOO*`, `CONFIG_OPPO_EXECVE_BLOCK`, …). They are off by default in the upstream defconfig too — good for root, but it means your device's integrity chain no longer matches the official one.
- Do not try this on a device holding data you have not backed up.

## License

The kernel is **GPL-2.0**, see [LICENSE](LICENSE). Vendor code is copyright MediaTek / OPPO.
The scripts and documentation added here are released under GPL-2.0 as well.
