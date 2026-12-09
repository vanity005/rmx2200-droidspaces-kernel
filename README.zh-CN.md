# realme V3 5G (RMX2200) 容器支持内核 · Droidspaces 配方

[English](README.md) | **简体中文**

为 realme V3 5G（`RMX2200` / `RMX2200CN`，MediaTek MT6853）构建的 **4.14.141 内核**，补上了官方内核缺失的容器能力，使 [Droidspaces](https://github.com/ravindu644/Droidspaces-OSS) 可以在这台机器上真正运行 Linux 容器。

> **先说清楚**：本仓库**不是**一个从零编写的内核。内核源码是 Linux 4.14.141 + MediaTek + OPPO 厂商代码，来自上游开源树 [realme-rmx2201/realme_v3_android10_kernel](https://github.com/realme-rmx2201/realme_v3_android10_kernel)，按 GPL-2.0 发布。
> **本仓库真正的贡献**是：开启容器所需的配置项、修掉上游源码里导致编译失败的硬编码路径、应用 Droidspaces 的运行时补丁，以及一套**在真机上完整验证过**的构建 / 重打包 / 刷机流程。
> 详细分工见 [CREDITS.md](CREDITS.md)。

> ## ⚠️ 重要警告（实测发现，2026-12）
>
> 在本项目测试机（realme V3 5G / RMX2200 / 官方 A.26）上实测发现，本内核会导致
> **电量计（Fuel Gauge）失效**：
>
> ```
> MTK_FG: GM3[fgauge_version_check] FG Version not match => get:9 10, set:1016 1016
> ```
>
> 表现为**电量固定显示 1%**（`POWER_SUPPLY_CAPACITY` 恒为 1）、充电时
> `current_now` 仍为负值，并触发 ColorOS 的「设备出现问题」告警。
>
> 配置层面与原厂完全一致（电量/充电相关 75 项中仅 1 项无关键差异），
> 差异来自社区树（面向 **RMX2201**）的 `mtk_battery` / `mtk_fg` 驱动源码
> 与 **RMX2200** 机内电量计固件协议不匹配。
>
> **目前不建议日常使用本内核。** 刷回你自己的原厂 `boot.img` 即可恢复正常。
> 完整诊断记录见 [docs/VERIFICATION.md](docs/VERIFICATION.md)。

---

## 为什么需要这个

官方 ColorOS 内核把整个**命名空间子系统**裁掉了：

```
# Linux/arm64 4.14.141 Kernel Configuration
# CONFIG_NAMESPACES is not set      ← 总开关关闭
```

后果是 `/proc/self/ns` 里只有 `cgroup` 和 `mnt` 两项，`pid` / `ipc` / `uts` / `net` / `user` 全部不存在 —— 任何容器方案（Droidspaces / LXC / Docker）都无从谈起。

补上之后：

```
$ su -c 'ls /proc/self/ns'
cgroup  ipc  mnt  net  pid  pid_for_children  user  uts
```

## 已验证的实测结果

在一台真实的 realme V3 5G（RMX2200，Android 10，官方 `RMX2200_11_A.26`，Bootloader 已解锁）上：

**`droidspaces check` —— 全部必需项通过**

```
[MUST HAVE]
  [✓] Root privileges      [✓] PID namespace        [✓] Mount namespace
  [✓] UTS namespace        [✓] IPC namespace        [✓] pivot_root syscall
  [✓] /proc filesystem     [✓] /sys filesystem      [✓] Seccomp support

[RECOMMENDED]
  [✓] epoll / signalfd / PTY / devpts / Loop device / ext4
  [✓] Cgroup v2 / Cgroup namespace / devtmpfs
  [✗] New mount API（fsopen()，内核 5.2+ 才有，4.14 上无法实现，不影响使用）

[OPTIONAL]
  [✓] FUSE / OverlayFS / Network namespace / Bridge / Veth
  [✓] Memory / Swap / CPU / Process 限制，CPU 统计与绑核
  [✓] Sandboxing (user namespaces)
  [✗] TUN/TAP   [✗] Macvlan   [✗] IPv6 NAT        （三个可选的网络增强）

Summary: [✓] All required features found!
```

**容器实际运行**（Alpine 3.23.8，`--net=host`）

```
Container: alpine (RUNNING)   OS: Alpine Linux v3.23
$ droidspaces --name=alpine run 'uname -a'
Linux alpine 4.14.141+ #1 SMP PREEMPT ... aarch64 GNU/Linux

$ droidspaces --name=alpine run 'apk update'
OK: 27443 distinct packages available          ← 真实互联网

$ droidspaces --name=alpine run 'apk add --no-cache figlet'
(1/1) Installing figlet (2.2.5-r3)             ← 可写的 rootfs
```

**隔离是真的**（容器内命名空间 inode 与宿主机完全不同，`ps` 只看到自己的进程树）：

| 命名空间 | 宿主机 | 容器内 |
|---|---|---|
| pid | `4026531836` | `4026535855` |
| ipc | `4026531839` | `4026535826` |
| uts | `4026531838` | `4026535818` |
| mnt | `4026531840` | `4026535857` |
| cgroup | `4026531835` | `4026535856` |

完整记录见 [docs/VERIFICATION.md](docs/VERIFICATION.md)。

## 刷入

> **这不是一条命令就能搞定的事。** 请先读完 [docs/FLASH.md](docs/FLASH.md)。

前提：Bootloader 已解锁；**已备份你自己的原厂 `boot.img`**（这是唯一的救命稻草）。

```bash
fastboot flash boot boot-4.14.141-rmx2200-droidspaces.img
fastboot reboot
```

`release/` 里的镜像是**干净的、未打任何 root 补丁**的内核 —— 请用你自己的 root 方案（APatch / Magisk / KernelSU）修补后再刷，或者干脆只刷它来先验证能否开机。

**回滚**：

```bash
fastboot flash boot <你自己的原厂 boot.img>
```

## 自己构建

```bash
./scripts/build.sh prepare   # 装依赖 + 取 AOSP clang-r353983c（约 1.1 GB）
./scripts/build.sh kirin     # 克隆上游内核树 + 应用补丁 + 叠加配置片段
./scripts/build.sh build     # 编译 Image.gz-dtb 与模块
```

然后**用你机器自己的原厂 boot 做基底**重打包（关键，别用别人的）：

```bash
# 从原厂 boot 里切出 ramdisk
python3 - <<'PY'
import struct
d=open('你的原厂boot.img','rb').read()
ks,rs,page=struct.unpack_from('<I',d,8)[0],struct.unpack_from('<I',d,16)[0],struct.unpack_from('<I',d,36)[0]
off=page+((ks+page-1)//page)*page
open('stock-ramdisk','wb').write(d[off:off+rs])
PY

./scripts/get-avbtool.sh        # avbtool 是 Apache-2.0，按需获取，不内置

python3 scripts/repack-boot.py \
  --base 你的原厂boot.img \
  --kernel out/arch/arm64/boot/Image.gz-dtb \
  --ramdisk stock-ramdisk \
  --output boot-new.img \
  --avbtool scripts/avbtool.py \
  --os-version 10 --security-patch 2022-08-05

python3 scripts/verify-boot.py boot-new.img \
  --stock 你的原厂boot.img --ramdisk stock-ramdisk --avbtool scripts/avbtool.py
# 必须打印 VERIFY PASS 才刷
```

构建细节（工具链为何必须是这个版本的 clang、必须的环境变量、踩过的坑）见 [docs/BUILD.md](docs/BUILD.md)。

## MediaTek boot 布局的几个硬约束

这些是实测出来的，踩错了设备会停在 Bootloader 或直接黑屏：

- boot header **v2**、page size **2048**、分区 **32 MiB**
- kernel 段必须是 **`Image.gz-dtb`**（`Image.gz` 后面追加 DTB，只有 `Image.gz` 不会启动）
- ramdisk 与 vbmeta footer 之间必须有一段 **DTBO**（本机 151552 字节，magic `d7b7ab1e`）；**这段必须取自你自己的原厂 boot**，因为设备专属的 DTBO overlay（本机是 `mediatek/oppo6853_20625`）在里面
- **AVB footer 必须重签**，`original_image_size` / `vbmeta_offset` 字段要自洽

`scripts/verify-boot.py` 会把这些逐项验一遍。

## 关于 vendor 模块

上游 `rmx2201_defconfig` 把 MediaTek 连接性驱动编成 **`=y`（内建）** 而不是 `=m`：

```
CONFIG_MTK_COMBO=y        CONFIG_MTK_COMBO_WIFI=y
CONFIG_MTK_COMBO_BT=y     CONFIG_MTK_COMBO_GPS=y
```

好处是 **Wi-Fi / 蓝牙 / GPS 不需要动 `/vendor/lib/modules/`** —— 原厂那些 `.ko` 会因为 `CONFIG_MODVERSIONS` 的 `module_layout` CRC 不匹配而加载失败（`/proc/modules` 为空），但内建驱动会正常接管。

> ⚠️ 反过来说：如果你把同样的驱动编成 `=m`，**必须**连同 `/vendor/lib/modules/` 一起替换，否则 Wi-Fi 会彻底失效。这是本项目踩过的最大的坑。

## 目录结构

```
config/container-support.fragment   上游 defconfig 之外需要叠加的 11 项配置
patches/0001-fix-hardcoded-include-paths.patch   修复构建
patches/0002-droidspaces-cgroup-prefix.patch     运行时修复（来自 Droidspaces）
scripts/build.sh                    可复现构建
scripts/repack-boot.py              MediaTek boot 布局重打包
scripts/verify-boot.py              刷机前结构校验
scripts/get-avbtool.sh              获取 AOSP avbtool（Apache-2.0，不内置）
docs/                               构建 / 刷机 / 验证记录
release/                            预编译内核镜像
```

## 风险

- 刷自定义内核会让设备脱离官方支持路径。**风险自负。**
- 本内核已关闭 OPPO 的若干安全检查（`CONFIG_OPPO_ROOT_CHECK`、`CONFIG_QIHOO*`、`CONFIG_OPPO_EXECVE_BLOCK` 等）——这些在上游 defconfig 里默认关闭，对 root 是好事，但意味着设备的完整性校验链路与官方不一致。
- 不要在有重要数据且没有备份的设备上尝试。

## 许可证

内核部分为 **GPL-2.0**，见 [LICENSE](LICENSE)。厂商代码版权归 MediaTek / OPPO 所有。
本仓库新增的脚本与文档同样以 GPL-2.0 发布。
