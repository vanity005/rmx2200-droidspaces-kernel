#!/usr/bin/env bash
#
# 可复现构建：realme V3 5G (RMX2200 / MT6853) 4.14.141 容器支持内核
#
# 用法：
#   ./build.sh prepare   # 装依赖 + 取工具链（只需一次）
#   ./build.sh kirin     # 拉内核树并应用补丁 + 配置片段
#   ./build.sh build     # 编译 Image.gz-dtb 与模块
#
# 环境：Linux x86_64，约 16 核 / 16 GB 内存 / 30 GB 磁盘
set -euo pipefail

TOP="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="${SRC:-$TOP/kernel}"          # 内核树位置
OUT="${OUT:-$TOP/out}"             # 构建输出
TC="${TC:-$TOP/toolchain/clang-r353983c}"

# 上游内核树（GPL-2.0，非本仓库作者作品）
UPSTREAM="${UPSTREAM:-https://github.com/realme-rmx2201/realme_v3_android10_kernel}"
UPSTREAM_BRANCH="${UPSTREAM_BRANCH:-rmx2201-radio-bringup}"
UPSTREAM_COMMIT="${UPSTREAM_COMMIT:-a7bc45c2e}"

# AOSP clang-r353983c（与原厂内核同一个编译器：toolchain/clang 745b3352...）
CLANG_MIRROR="${CLANG_MIRROR:-https://github.com/P-Salik/clang-r353983c1}"

prepare() {
  echo "==> 安装宿主机依赖"
  sudo apt-get update
  sudo apt-get install -y --no-install-recommends \
    build-essential bc bison flex libssl-dev libelf-dev libncurses-dev \
    python3 python-is-python3 cpio kmod device-tree-compiler \
    lz4 zstd patch rsync git curl xz-utils unzip zip \
    binutils-aarch64-linux-gnu

  # clang 的包装脚本是 python2 时代的 #!/usr/bin/env python
  sudo ln -sf "$(command -v python3)" /usr/local/bin/python

  # 内核用 CROSS_COMPILE=aarch64-linux-android-，Debian/Ubuntu 的 binutils 叫 aarch64-linux-gnu-
  for t in as ld ar objcopy objdump nm ranlib readelf strip strings addr2line cpp gcc g++ size elfedit gprof ld.bfd; do
    [ -e "/usr/bin/aarch64-linux-gnu-$t" ] && \
      sudo ln -sf "/usr/bin/aarch64-linux-gnu-$t" "/usr/local/bin/aarch64-linux-android-$t"
  done

  echo "==> 获取 clang-r353983c（约 1.1 GB）"
  if [ ! -x "$TC/bin/clang" ]; then
    mkdir -p "$(dirname "$TC")"
    git clone --depth 1 "$CLANG_MIRROR" "$TC"
  fi
  "$TC/bin/clang" --version | head -1
}

kirin() {
  echo "==> 克隆上游内核树 $UPSTREAM ($UPSTREAM_BRANCH)"
  if [ ! -d "$SRC/.git" ]; then
    git clone --depth 1 -b "$UPSTREAM_BRANCH" "$UPSTREAM" "$SRC"
  fi
  cd "$SRC"
  echo "==> 应用补丁"
  for p in "$TOP"/patches/*.patch; do
    git apply --check "$p" 2>/dev/null && git apply "$p" && echo "   applied $(basename "$p")" \
      || echo "   SKIP $(basename "$p")（可能已应用或与上游版本不匹配）"
  done
  echo "==> 生成 defconfig 并叠加容器配置片段"
  mkdir -p "$OUT"
  make O="$OUT" ARCH=arm64 CC=clang CLANG_TRIPLE=aarch64-linux-gnu- \
       CROSS_COMPILE=aarch64-linux-android- \
       HOSTCFLAGS=-fcommon HOSTCXXFLAGS=-fcommon rmx2201_defconfig
  cat "$TOP/config/container-support.fragment" >> "$OUT/.config"
  make O="$OUT" ARCH=arm64 CC=clang CLANG_TRIPLE=aarch64-linux-gnu- \
       CROSS_COMPILE=aarch64-linux-android- \
       HOSTCFLAGS=-fcommon HOSTCXXFLAGS=-fcommon olddefconfig
  echo "==> 校验关键项"
  for k in CONFIG_NAMESPACES CONFIG_PID_NS CONFIG_IPC_NS CONFIG_UTS_NS CONFIG_NET_NS \
           CONFIG_USER_NS CONFIG_SYSVIPC CONFIG_POSIX_MQUEUE CONFIG_DEVTMPFS \
           CONFIG_CFS_BANDWIDTH CONFIG_CGROUP_PIDS CONFIG_TMPFS_XATTR CONFIG_VETH; do
    grep -q "^$k=y" "$OUT/.config" && echo "   [OK] $k=y" || echo "   [!!] $k 未开启"
  done
}

build() {
  export ARCH=arm64 CC=clang CLANG_TRIPLE=aarch64-linux-gnu- CROSS_COMPILE=aarch64-linux-android-
  export PATH="$TC/bin:$PATH"
  export HOSTCFLAGS=-fcommon HOSTCXXFLAGS=-fcommon
  # OPPO 的指纹 Makefile 靠这两个变量选平台，缺了会走高通分支编译失败
  export TARGET_PRODUCT=full_oppo6853
  export OPPO_TARGET_DEVICE=oppo6853_20625
  cd "$SRC"
  echo "==> 编译 Image.gz-dtb"
  make O="$OUT" ARCH=arm64 CC=clang CLANG_TRIPLE=aarch64-linux-gnu- \
       CROSS_COMPILE=aarch64-linux-android- \
       HOSTCFLAGS=-fcommon HOSTCXXFLAGS=-fcommon -j"$(nproc)" Image.gz-dtb
  echo "==> 编译模块"
  make O="$OUT" ARCH=arm64 CC=clang CLANG_TRIPLE=aarch64-linux-gnu- \
       CROSS_COMPILE=aarch64-linux-android- \
       HOSTCFLAGS=-fcommon HOSTCXXFLAGS=-fcommon -j"$(nproc)" modules
  ls -l "$OUT/arch/arm64/boot/Image.gz-dtb"
  echo "==> 完成。下一步：scripts/repack-boot.py 用你机器上的原厂 boot.img 重打包"
}

case "${1:-}" in
  prepare) prepare ;;
  kirin)   kirin ;;
  build)   build ;;
  *) echo "用法: $0 {prepare|kirin|build}"; exit 1 ;;
esac
