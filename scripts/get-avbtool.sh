#!/usr/bin/env bash
#
# 取 AOSP 的 avbtool.py（Apache-2.0，不内置于本 GPL-2.0 仓库，避免许可证混用）
#
# 用途：scripts/repack-boot.py 与 scripts/verify-boot.py 的 --avbtool 参数
set -euo pipefail
DEST="${1:-$(dirname "${BASH_SOURCE[0]}")/avbtool.py}"

echo "==> 从 AOSP 镜像获取 avbtool.py"
# 官方源（若可访问）：
#   https://android.googlesource.com/platform/external/avb/+/refs/heads/master/avbtool.py?format=TEXT
# 下面用 LineageOS 的 GitHub 镜像，同样来自 AOSP external/avb
URL="https://raw.githubusercontent.com/LineageOS/android_external_avb/lineage-19.1/avbtool.py"

curl -fsSL "$URL" -o "$DEST"
chmod +x "$DEST"

echo "   已保存到 $DEST"
"$DEST" version 2>/dev/null || python3 "$DEST" version 2>/dev/null || true
echo
echo "注意：avbtool 是 Apache-2.0，与内核的 GPL-2.0 不同，因此不随本仓库分发。"
