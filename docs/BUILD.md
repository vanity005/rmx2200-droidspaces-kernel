# 构建说明

## 为什么必须用这个特定版本的 clang

原厂内核的版本字符串里能看到它用的编译器：

```
Linux version 4.14.141+ (nobody@android-build)
(Android (5484270 based on r353983c) clang version 9.0.3
 (https://android.googlesource.com/toolchain/clang 745b335211bb9eadfa6aa6301f84715cee4b37c5) ...)
```

`toolchain/clang` 的提交号 `745b3352...` 对应 **AOSP clang-r353983c**。`scripts/build.sh` 从 GitHub 镜像取同源工具链（`P-Salik/clang-r353983c1`，版本串 `based on r353983c1`，clang 仓库哈希完全一致）。

**不要用发行版自带的 gcc/clang。** 这套 2019–2022 年的厂商代码会被新编译器的告警在 `-Werror` 下打成编译错误。

## 必需的环境变量

```bash
export ARCH=arm64
export CC=clang
export CLANG_TRIPLE=aarch64-linux-gnu-
export CROSS_COMPILE=aarch64-linux-android-     # 注意是 android 不是 gnu
export PATH=$TC/bin:$PATH
export HOSTCFLAGS=-fcommon                      # gcc>=10 默认 -fno-common，会打断 dtc 的 bison 解析器
export HOSTCXXFLAGS=-fcommon
export TARGET_PRODUCT=full_oppo6853             # 缺了会走高通分支，报缺 <soc/qcom/smem.h>
export OPPO_TARGET_DEVICE=oppo6853_20625
```

另外两件容易被忽略的事：

- clang-r353983c 的 `bin/clang` 是个 `#!/usr/bin/env python` 的包装脚本，需要 `python` 指向 python3。
- 内核用 `aarch64-linux-android-` 前缀调 binutils，而 Debian/Ubuntu 提供的是 `aarch64-linux-gnu-`，需要建别名符号链接。

`scripts/build.sh prepare` 会把这两件事都做掉。

## 两个编译期坑

### 1. OPPO 驱动里的硬编码路径

`drivers/power/oppo/charger_ic/` 下 5 个头文件和 `include/linux/power/power_helper.h` 把 include 写成了：

```c
#include "../../../../kernel-4.14/drivers/misc/mediatek/typec/tcpc/inc/tcpm.h"
```

也就是说它们**假设源码目录叫 `kernel-4.14`**。目录名不符时编译直接 `fatal error: ... file not found`。`patches/0001-fix-hardcoded-include-paths.patch` 改成正确的相对路径（4 层深的用 `../../../../`，3 层深的用 `../../../`）。

> 树里还有一些 `kernel-4.9/`、`kernel/msm-4.x/` 的同类引用（mtk6779、高通平台的电池驱动），那些文件在 RMX2200 的 defconfig 下**不参与编译**，无需处理。

### 2. defconfig 缺容器配置

上游 `rmx2201_defconfig` 已经开了 `CONFIG_NAMESPACES` 那一组，但还差 11 项，其中 `CONFIG_DEVTMPFS` 是硬性的（容器里的 `/dev` 依赖它）。`config/container-support.fragment` 就是这份差额，`build.sh kirin` 会合并并跑 `olddefconfig`。

## 产物

- `out/arch/arm64/boot/Image.gz-dtb` —— 内核（`Image.gz` + 追加的 DTB，缺 DTB 不会启动）
- `out/**/*.ko` —— 模块

本例中只有 `lcd.ko`、`tcp_htcp.ko`、`tcp_westwood.ko` 三个非关键模块；
MediaTek 连接性驱动全部 `=y` 内建，**不需要动 `/vendor/lib/modules/`**。

## 可复现构建（可选）

默认会把构建者的 `user@host` 与当前时间写进内核版本字符串。想让它中性且可复现，编译前设置：

```bash
export KBUILD_BUILD_USER=builder
export KBUILD_BUILD_HOST=reproducible
export KBUILD_BUILD_TIMESTAMP="Thu Jan  1 00:00:00 UTC 2026"
```

`release/` 里的镜像是在未设置这些变量的情况下构建的，所以它的版本字符串里带有构建机的主机名。
