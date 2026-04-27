#!/usr/bin/env python3
"""计算 judge_result 目录下各 JSON 文件的 answer_recall.recall 平均分"""

import argparse
import json
import sys
from pathlib import Path
from typing import Optional


def get_recall_from_file(path: Path) -> Optional[float]:
    """从单个 JSON 文件提取 recall 值，失败返回 None"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        recall = data.get("answer_recall", {}).get("recall")
        if recall is None:
            print(f"  [skip] {path.name}: missing answer_recall.recall", file=sys.stderr)
            return None
        return float(recall)
    except (json.JSONDecodeError, TypeError) as e:
        print(f"  [skip] {path.name}: {e}", file=sys.stderr)
        return None


def calc_avg_for_dir(dir_path: Path, label: str) -> tuple[int, float]:
    """统计目录下所有 JSON 的 recall 平均分"""
    values = []
    for p in sorted(dir_path.glob("*.json")):
        v = get_recall_from_file(p)
        if v is not None:
            values.append(v)
    n = len(values)
    avg = sum(values) / n if n else 0.0
    print(f"{label}: {n} samples, avg recall = {avg:.4f}")
    return n, avg


def main():
    parser = argparse.ArgumentParser(description="计算 judge_result 下 answer_recall.recall 平均分")
    parser.add_argument(
        "dir",
        type=Path,
        help="judge_result 目录（每次指定一个）",
    )
    args = parser.parse_args()
    dpath = args.dir
    if not dpath.exists():
        print(f"[error] 目录不存在: {dpath}", file=sys.stderr)
        sys.exit(1)
    if not dpath.is_dir():
        print(f"[error] 不是目录: {dpath}", file=sys.stderr)
        sys.exit(1)
    label = dpath.parent.name if dpath.is_dir() else str(dpath)
    calc_avg_for_dir(dpath, label)


if __name__ == "__main__":
    main()
