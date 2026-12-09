# 来源与致谢

本仓库**不是**一个从零编写的内核。分清楚谁做了什么，对 GPL 项目很重要。

## 内核源码（GPL-2.0）

| 来源 | 内容 |
|---|---|
| [Linux 4.14.141](https://www.kernel.org/) | 主线内核 |
| [realme-rmx2201/realme_v3_android10_kernel](https://github.com/realme-rmx2201/realme_v3_android10_kernel) | realme V3 / RMX2201 Android 10 厂商内核树（含 MediaTek 与 OPPO/realme 厂商代码），分支 `rmx2201-radio-bringup`，基线提交 `a7bc45c2e` |

所有厂商代码版权归 MediaTek / 广东欧珀移动通信有限公司（OPPO）所有，按 GPL-2.0 发布。

## 本仓库的实际贡献

1. **配置**：`config/container-support.fragment` —— 上游 `rmx2201_defconfig` 缺少的 11 项容器必需配置（`CONFIG_DEVTMPFS`、`CONFIG_SYSVIPC`、`CONFIG_CFS_BANDWIDTH`、`CONFIG_CGROUP_PIDS`、`CONFIG_TMPFS_XATTR` 等）。
2. **构建修复**：`patches/0001-fix-hardcoded-include-paths.patch` —— OPPO 充电驱动里有 6 个头文件把 include 写成 `../../../../kernel-4.14/...`，硬编码假设源码目录名为 `kernel-4.14`，目录名不符时编译直接失败。此补丁改为正确的相对路径。
3. **运行时修复**：`patches/0002-droidspaces-cgroup-prefix.patch` —— 来自 Droidspaces 项目。
4. **工具**：`scripts/repack-boot.py`（MediaTek boot 布局重打包）、`scripts/verify-boot.py`（刷机前结构校验）、`scripts/build.sh`（可复现构建）。
5. **验证**：在一台真实的 realme V3 5G (RMX2200) 上完成了完整实测，结果见 `docs/VERIFICATION.md`。

## 第三方

- [Droidspaces](https://github.com/ravindu644/Droidspaces-OSS) by ravindu644 —— 容器运行时，以及其 `non-GKI` 内核补丁与 `Kernel-Configuration.md` 配置要求。
- [AOSP prebuilts/clang](https://android.googlesource.com/platform/prebuilts/clang/host/linux-x86/) `clang-r353983c` —— 与原厂内核完全相同的编译器。
- [avbtool](https://android.googlesource.com/platform/external/avb/) —— AVB footer 签名。**注意它是 Apache-2.0**，与内核的 GPL-2.0 许可证不同，所以本仓库不内置它，只提供 `scripts/get-avbtool.sh` 用于获取。

## 免责声明

刷写自定义内核会使你的设备脱离官方支持路径。**风险自负。** 详见 `docs/FLASH.md`。
