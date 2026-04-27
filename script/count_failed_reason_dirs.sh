#!/usr/bin/env bash
# 统计指定目录下名为 failed_reason 的子目录个数（递归）。
# 用法: ./script/count_failed_reason_dirs.sh [根目录]
# 默认根目录: 仓库下的 failed/2026-04-02_17-59-21

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DEFAULT_ROOT="$REPO_ROOT/failed/2026-04-02_17-59-21"
ROOT="${1:-$DEFAULT_ROOT}"

if [[ ! -d "$ROOT" ]]; then
  echo "错误: 不是目录或不存在: $ROOT" >&2
  exit 1
fi

n="$(find "$ROOT" -type d -name 'failed_reason' | wc -l)"
echo "$n"
