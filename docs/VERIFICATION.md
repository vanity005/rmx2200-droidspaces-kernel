# 实测记录

环境：realme V3 5G `RMX2200` / `RMX2200CN`，MediaTek MT6853，Android 10，
官方固件 `RMX2200_11_A.26`（`RMX2200_11.A.26_0260_202208231809`，安全补丁 2022-08-05），
Bootloader 已解锁（`ro.boot.flash.locked=0`，`verifiedbootstate=orange`），TWRP recovery。

## 1. 刷入前的镜像结构校验

```
[OK] 32 MiB / ANDROID! / header v2 / page 2048
[OK] kernel 12582166 bytes = Image.gz 12414143 + DTB 168023
[OK] ramdisk 813350 bytes，与给定原厂 ramdisk 逐字节相同
[OK] DTBO 151552 bytes @ 0xcc7800，与原厂逐字节相同
[OK] 内核/ramdisk 地址、os_version、DTB/DTBO 尺寸字段、cmdline 均未改动
[OK] AVB footer 有效（avbtool verify_image 通过）
[OK] 内容结束于 0xcec800，footer 在 0x1ffffc0，无重叠
VERIFY PASS
```

## 2. 启动后

```
ro.build.display.id         = RMX2200_11_A.26
sys.boot_completed          = 1
ro.boot.flash.locked        = 0

/proc/version
Linux version 4.14.141+ (root@MECHREVO-16) (Android (6052599 based on r353983c1)
clang version 9.0.3 ...) #1 SMP PREEMPT Wed Dec 9 11:36:49 UTC 2026

/proc/self/ns
cgroup  ipc  mnt  net  pid  pid_for_children  user  uts
```

Wi-Fi 接口（内建驱动，`/proc/modules` 为空）：

```
ap0  p2p0  wlan0  wlan1
```

蓝牙服务 `init.svc.bluetooth-1-0 = running`。

## 3. `droidspaces check`

```
[MUST HAVE]
  [✓] Root privileges      [✓] Linux version
  [✓] PID namespace        [✓] Mount namespace
  [✓] UTS namespace        [✓] IPC namespace
  [✓] pivot_root syscall   [✓] /proc filesystem
  [✓] /sys filesystem      [✓] Seccomp support

[RECOMMENDED]
  [✓] epoll support        [✓] signalfd support
  [✓] PTY support          [✓] devpts support
  [✓] Loop device          [✓] ext4 filesystem
  [✓] Cgroup v2 support    [✓] Cgroup namespace
  [✗] New mount API        （fsopen()，内核 5.2+；4.14 无法实现）
  [✓] devtmpfs support

[OPTIONAL]
  [✓] FUSE support         [✗] TUN/TAP support
  [✓] OverlayFS support    [✓] Network namespace
  [✓] Bridge device        [✓] Veth pair
  [✗] Macvlan support      [✗] IPv6 NAT support
  [✓] Memory limit         [✓] Swap limit
  [✓] CPU limit            [✓] CPU usage accounting
  [✓] Process limit        [✓] CPU pinning
  [✓] Sandboxing (user namespaces)

Summary: [✓] All required features found!
```

三个 `✗` 都是可选项：`TUN/TAP`（容器内跑 VPN）、`Macvlan`（`--net=macvlan`）、`IPv6 NAT`（`--net=nat` 的 IPv6）。
想补齐只需在片段里加 `CONFIG_TUN` / `CONFIG_MACVLAN` / `CONFIG_IP6_NF_NAT` 等重编。

## 4. 容器实际运行

```
$ droidspaces --name=alpine --rootfs=/data/local/Droidspaces/rootfs/alpine --net=host start
[+] Auto-mounted cgroup2 on /sys/fs/cgroup.
[+] Container started with PID 9004 (Monitor: 9001)
[+] Booting 'alpine' (init: /sbin/init)...
Container: alpine (RUNNING)
  OS: Alpine Linux v3.23
  Hostname: alpine
  Networking: host
  SELinux: Enforcing
```

容器内：

```
$ droidspaces --name=alpine run 'uname -a'
Linux alpine 4.14.141+ #1 SMP PREEMPT Wed Dec 9 11:36:49 UTC 2026 aarch64 GNU/Linux

$ droidspaces --name=alpine run 'cat /etc/os-release'
NAME="Alpine Linux"   ID=alpine   VERSION_ID=3.23.8

$ droidspaces --name=alpine run 'id'
uid=0(root) gid=0(root) groups=0(root)

$ droidspaces --name=alpine run 'ps -o pid,ppid,user,args'
  PID  PPID USER     COMMAND
  162     1 root     /sbin/getty 38400 console
  167     0 root     ps -o pid,ppid,user,args        ← 只有自己的进程树

$ droidspaces --name=alpine run 'apk update'
OK: 27443 distinct packages available                ← 真实互联网

$ droidspaces --name=alpine run 'apk add --no-cache figlet'
(1/1) Installing figlet (2.2.5-r3)                   ← 可写 rootfs
OK: 60.1 MiB in 96 packages

$ droidspaces --name=alpine run 'nproc; head -2 /proc/meminfo'
8
MemTotal:        5671072 kB
```

## 5. 命名空间隔离（关键证据）

`/proc/self/ns` 的符号链接目标含命名空间 inode。容器内与宿主机不同，即证明是真正独立的命名空间，而不是 chroot：

| 命名空间 | 宿主机 | 容器内 |
|---|---|---|
| `pid` | `pid:[4026531836]` | `pid:[4026535855]` |
| `pid_for_children` | `pid:[4026531836]` | `pid:[4026535855]` |
| `ipc` | `ipc:[4026531839]` | `ipc:[4026535826]` |
| `uts` | `uts:[4026531838]` | `uts:[4026535818]` |
| `mnt` | `mnt:[4026531840]` | `mnt:[4026535857]` |
| `cgroup` | `cgroup:[4026531835]` | `cgroup:[4026535856]` |
| `net` | `net:[4026531929]` | `net:[4026531929]` ← 相同，因为用了 `--net=host` |
| `user` | `user:[4026531837]` | `user:[4026531837]` ← user ns 未切换 |

## 6. 已知的非问题

- **容器内 `ping` 报 `prctl: Operation not permitted`** —— Android 容器常见现象（SELinux/prctl 限制），不影响 `apk`/`wget`/DNS 等真实网络访问，已实测 `apk update` 与 HTTPS 下载均成功。
- **`/proc/modules` 为空** —— MediaTek 连接性驱动是内建的（`=y`），本就不需要 `.ko`。
- **`CONFIG_OPPO_ROOT_CHECK` / `CONFIG_QIHOO*` 等未启用** —— 上游 defconfig 默认关闭的 OPPO 安全检查，对 root 反而友好。


---

## ⚠️ 已知硬件回归：电量计（Fuel Gauge）

**发现时间**：2026-12，测试机 RMX2200 / 官方 A.26。
**严重程度**：高 —— 影响日常使用，因此当前不建议把本内核用于主力机。

### 现象

- 状态栏电量**固定显示 1%**，长时间不变化
- 插着 USB 充电时 `current_now` 仍为**负值**（-258 左右）
- 开机后 ColorOS 弹出「设备出现问题」告警

### 证据

```
$ cat /sys/class/power_supply/battery/capacity
1
$ cat /sys/class/power_supply/battery/uevent
POWER_SUPPLY_CAPACITY=1
POWER_SUPPLY_VOLTAGE_NOW=3898
POWER_SUPPLY_CURRENT_NOW=-258
POWER_SUPPLY_CHARGE_FULL=4000
POWER_SUPPLY_CHARGE_COUNTER=50000
```

内核日志每约 6 秒重复一次：

```
MTK_FG: GM3[fgauge_version_check] FG Version not match =>
        cmds:86 87  table:664 664  kcmds:14 14  get:9 10  set:1016 1016
```

`CAPACITY` 恒为 1、`CHARGE_COUNTER` 与 `CHARGE_FULL` 量级不符，说明电量计算链路
已经从数据源头就错了，不是 UI 显示问题。

### 定位过程：排除了配置因素

把原厂 A.26 的内核 `.config`（从 `boot.img` 的 `IKCFG_ST`/`IKCFG_ED` 内嵌配置中提取）
与本内核逐项对比，电量/充电相关共 **75 项**，差异只有 1 项：

```
CONFIG_OPPO_CHARGER_PD_SVOOC_SUPPORT   原厂=n   本内核=（符号不存在）
```

双方都是"关闭"，且本内核树里根本没有这个符号，**完全无影响**。

**结论：不是配置问题，是驱动源码层面的差异。** 上游社区树
`realme-rmx2201/realme_v3_android10_kernel`（分支 `rmx2201-radio-bringup`）
面向 **RMX2201**，其 `mtk_battery` / `mtk_fg` 驱动所实现的电量计通信协议
（日志里的 `cmds 86/87`、`table 664`、`kcmds 14`、`set 1016` 这一套版本表）
与 **RMX2200** 机内的电量计固件版本对不上。

### 其它已验证正常的部分（不受此问题影响）

启动、Wi-Fi（内建驱动）、蓝牙、SELinux、命名空间、Droidspaces 容器与
容器内联网，均实测正常。**电量计是唯一的硬件回归。**

### 恢复方法

刷回原厂 `boot.img`：

```bash
fastboot flash boot your-stock-boot.img
```

如果你的原厂 boot 已用 APatch/Magisk 打过补丁，刷那个即可同时恢复 root。

### 想彻底修好需要什么

| 方案 | 可行性 |
|---|---|
| 取得 OPPO/realme 的 RMX2200 厂商内核源码 | 最正确，但 RMX2200 的源码未公开 |
| 按 RMX2200 的电量计协议修改社区树的 `mtk_fg` | 需要逆向协议、重写版本表，难度高 |
| 只移植命名空间相关代码到原厂内核 | 需要原厂源码，同样受阻 |

现实结论：**在拿到 RMX2200 的真正厂商源码之前，本内核不适合日常使用。**
