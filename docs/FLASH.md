# 刷机说明

## 刷之前必须做的事

1. **备份你自己的原厂 `boot.img`。** 这是唯一的救命稻草，没有它就别往下走。
   ```bash
   adb reboot bootloader
   # 如果你的 bootloader 支持 fetch：
   fastboot fetch boot my-stock-boot.img
   ```
   不支持 `fetch` 的话，用 recovery 或 root 权限 dd：
   ```bash
   su -c 'dd if=/dev/block/by-name/boot of=/sdcard/stock-boot.img'
   ```
2. Bootloader 必须已解锁（`fastboot getvar unlocked` 返回 `yes`）。
3. 确认设备型号与固件版本与本仓库验证环境一致或相近（realme V3 5G / RMX2200 / Android 10 / A.26）。

## 刷入

```bash
adb reboot bootloader
fastboot flash boot boot-4.14.141-rmx2200-droidspaces.img
fastboot reboot
```

**首次启动会明显慢一些**（约 2 分钟），`adb devices` 可能先出现又消失再回来，属正常。

## 刷完怎么确认成功

```bash
adb shell cat /proc/version        # 应显示你自己的构建时间
adb shell 'ls /proc/self/ns'       # 应该有 pid / ipc / uts / net / user
```

`/proc/self/ns` 里出现 `pid` 就说明命名空间已经回来了。

## 如果起不来

典型表现：卡在 bootloader、或停在厂商 logo、或反复重启。

```bash
# 进 bootloader（关机后按住 音量下 + 电源）
fastboot flash boot my-stock-boot.img
fastboot reboot
```

如果连 bootloader 都进不去，可能需要 MediaTek 的 SP Flash Tool / mtkclient 走底层恢复。

## 关于 root

`release/` 里的镜像是**干净内核**，不含任何 root 补丁。

- **APatch**：用 APatch 管理器「选择一个启动镜像并修补」选这个 img，产物再 `fastboot flash boot`。
- **Magisk**：同样流程（Magisk 修补 boot 镜像）。
- **KernelSU**：本内核是非 GKI（4.14），**不支持 LKM 模式**，需要源码级集成后重新编译。

## 关于 vendor 模块

本内核把 MediaTek 连接性驱动编成了内建（`=y`），所以**不要**替换 `/vendor/lib/modules/`。
原厂 `.ko` 加载失败是预期行为（`CONFIG_MODVERSIONS` 的 `module_layout` CRC 不匹配），Wi-Fi / 蓝牙 / GPS 由内建驱动接管。

如果你自己改成了 `=m`，那就必须把新编出来的 `.ko` 同步替换进 `/vendor/lib/modules/`，否则 Wi-Fi 会彻底失效。

## 进阶：容器运行时

内核搞定后，装 [Droidspaces](https://github.com/ravindu644/Droidspaces-OSS)：

1. 装 APK，在 root 管理器里给它授权
2. 打开 App → **Get Started** → **Next** → **Check Root Access**
3. 后端会装到 `/data/local/Droidspaces/bin`
4. 重启一次（应用 SELinux 规则、启动守护进程）
5. 用 App 的 **Containers → + → Repository** 装发行版，或用 CLI：

```bash
su -c '/data/local/Droidspaces/bin/droidspaces check'
su -c '/data/local/Droidspaces/bin/droidspaces --name=alpine --rootfs=/path/to/rootfs --net=host start'
su -c '/data/local/Droidspaces/bin/droidspaces --name=alpine run "uname -a"'
```

官方 rootfs 镜像在 [Droidspaces/Droidspaces-rootfs-builder](https://github.com/Droidspaces/Droidspaces-rootfs-builder/releases) 的 Release 里（选 `aarch64`）。
注意 `.tar.xz` 需要手机上能解 xz；Android 自带 `tar` 只支持 gzip，可以先在电脑上 `xz -dc | gzip > x.tar.gz` 再传过去。
