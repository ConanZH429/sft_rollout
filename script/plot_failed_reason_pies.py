#!/usr/bin/env python3
"""统计 failed 目录下 failed_reason 首行失败原因占比，并绘制 deepcodebench / v1 / 总计 三张饼图。"""
from __future__ import annotations

import json
import os
import re
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.ft2font import FT2Font


def normalize_reason(s: str) -> str:
    """去掉首尾与中间空白，并统一小写，避免 agent/Agent 等被拆成两类。"""
    return re.sub(r"\s+", "", s.strip().lower())


def load_id_sources(repo_root: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    deep_path = repo_root / "datasets/langcodebench/deepcodebench/deepcodebench_train.jsonl"
    v1_path = repo_root / "datasets/langcodebench/v1/v1_train.jsonl"
    for path, tag in ((deep_path, "deepcodebench"), (v1_path, "v1")):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                mapping[json.loads(line)["id"]] = tag
    return mapping


def setup_chinese_font() -> str | None:
    """在已安装字体中查找可渲染「中」的 TTF/TTC，不下载字体。"""
    seen: set[str] = set()
    paths: list[str] = []

    env_font = os.environ.get("SFT_ROLLOUT_CJK_FONT", "").strip()
    if env_font and os.path.isfile(env_font):
        paths.insert(0, env_font)

    prefix = os.environ.get("CONDA_PREFIX", "")
    if prefix:
        fonts_dir = os.path.join(prefix, "fonts")
        if os.path.isdir(fonts_dir):
            for name in os.listdir(fonts_dir):
                if name.lower().endswith((".ttf", ".ttc", ".otf")):
                    paths.append(os.path.join(fonts_dir, name))

    for extra in (
        os.path.expanduser("~/.local/share/fonts"),
        os.path.expanduser("~/.fonts"),
        "/usr/local/share/fonts",
    ):
        if os.path.isdir(extra):
            for root, _dirs, files in os.walk(extra):
                for name in files:
                    if name.lower().endswith((".ttf", ".ttc", ".otf")):
                        paths.append(os.path.join(root, name))

    try:
        import subprocess

        r = subprocess.run(
            ["fc-list", ":", "file"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if r.returncode == 0:
            for line in r.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                # fc-list : file -> "/path:file" or path only
                p = line.split(":")[0].strip()
                if p.endswith((".ttf", ".ttc", ".otf", ".TTF", ".TTC", ".OTF")):
                    paths.append(p)
    except Exception:
        pass

    for p in fm.findSystemFonts(fontext="ttf"):
        if p not in seen:
            seen.add(p)
            paths.append(p)
    for p in fm.findSystemFonts(fontext="otf"):
        if p not in seen:
            seen.add(p)
            paths.append(p)

    for path in paths:
        if not os.path.isfile(path):
            continue
        try:
            font = FT2Font(path)
            gid = font.get_char_index(ord("中"))
            if gid == 0 or font.get_glyph_name(gid) == ".notdef":
                continue
        except Exception:
            continue
        try:
            fm.fontManager.addfont(path)
        except Exception:
            pass
        name = fm.FontProperties(fname=path).get_name()
        plt.rcParams["font.sans-serif"] = [name, *plt.rcParams["font.sans-serif"]]
        plt.rcParams["font.family"] = "sans-serif"
        plt.rcParams["axes.unicode_minus"] = False
        return path
    plt.rcParams["axes.unicode_minus"] = False
    return None


def collect_counts(
    failed_root: Path, id_source: dict[str, str], skip_normalized: str
) -> tuple[Counter[str], Counter[str], Counter[str], int, int]:
    deep_c: Counter[str] = Counter()
    v1_c: Counter[str] = Counter()
    total_c: Counter[str] = Counter()
    n_md = 0
    n_skipped_all_judge = 0

    for qdir in sorted(failed_root.iterdir()):
        if not qdir.is_dir():
            continue
        qid = qdir.name
        src = id_source.get(qid)
        fr = qdir / "failed_reason"
        if not fr.is_dir():
            continue
        for md in sorted(fr.glob("*.md")):
            n_md += 1
            with open(md, encoding="utf-8", errors="replace") as f:
                first = f.readline()
            parts = [normalize_reason(p) for p in first.split("&")]
            parts = [p for p in parts if p and p != skip_normalized]
            if not parts:
                n_skipped_all_judge += 1
                continue
            for p in parts:
                total_c[p] += 1
                if src == "deepcodebench":
                    deep_c[p] += 1
                elif src == "v1":
                    v1_c[p] += 1
    return deep_c, v1_c, total_c, n_md, n_skipped_all_judge


def counter_to_pie_data(cnt: Counter[str], top_n: int = 14) -> tuple[list[str], list[int]]:
    if not cnt:
        return [], []
    items = cnt.most_common()
    if len(items) <= top_n:
        return [a for a, _ in items], [b for _, b in items]
    head = items[: top_n - 1]
    rest = items[top_n - 1 :]
    other_sum = sum(c for _, c in rest)
    labels = [a for a, _ in head] + (["其他"] if other_sum else [])
    sizes = [b for _, b in head] + ([other_sum] if other_sum else [])
    return labels, sizes


def plot_pie(
    labels: list[str],
    sizes: list[int],
    title: str,
    out_path: Path,
    font_note: str | None,
) -> None:
    if not sizes or sum(sizes) == 0:
        fig, ax = plt.subplots(figsize=(9, 6), dpi=150)
        ax.text(0.5, 0.5, "无有效失败原因计数", ha="center", va="center", fontsize=14)
        ax.set_axis_off()
        fig.savefig(out_path, bbox_inches="tight", facecolor="#fafafa")
        plt.close(fig)
        return

    colors = plt.cm.Spectral_r([0.05 + 0.85 * i / max(len(labels), 1) for i in range(len(labels))])
    explode = [0.02 + 0.01 * (i % 3) for i in range(len(labels))]

    fig, ax = plt.subplots(figsize=(11, 8), dpi=150, facecolor="#f6f7fb")
    ax.set_facecolor("#f6f7fb")

    def autopct_fmt(pct: float) -> str:
        return f"{pct:.1f}%" if pct >= 3 else ""

    wedges, texts, autotexts = ax.pie(
        sizes,
        labels=None,
        autopct=autopct_fmt,
        startangle=90,
        colors=colors,
        explode=explode,
        pctdistance=0.72,
        wedgeprops=dict(edgecolor="white", linewidth=1.2),
        textprops=dict(color="#1a1a1a"),
    )
    for t in autotexts:
        t.set_fontsize(9)
        t.set_fontweight("bold")

    ax.legend(
        wedges,
        [f"{lb} ({sz})" for lb, sz in zip(labels, sizes, strict=True)],
        title="失败原因（次数）",
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        fontsize=9,
        frameon=True,
        fancybox=True,
        shadow=False,
    )
    subtitle = f"有效原因条目 {sum(sizes)}"
    if font_note:
        subtitle += f" | {font_note}"
    ax.set_title(f"{title}\n{subtitle}", fontsize=15, pad=16, color="#111")
    fig.savefig(out_path, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    failed_root = repo_root / "failed/2026-04-02_17-59-21"
    out_dir = failed_root / "failed_reason_plots"
    out_dir.mkdir(parents=True, exist_ok=True)

    skip = normalize_reason("评价模型错误")
    id_source = load_id_sources(repo_root)
    font_path = setup_chinese_font()
    font_note = f"字体: {Path(font_path).name}" if font_path else "未检测到CJK字体，中文可能显示为方框"

    deep_c, v1_c, total_c, n_md, n_skip = collect_counts(failed_root, id_source, skip)

    # 控制台摘要
    print(f"扫描 md 文件数: {n_md}")
    print(f"首行仅含「评价模型错误」或空的文件数: {n_skip}")
    print(f"deepcodebench 原因条目数: {sum(deep_c.values())}")
    print(f"v1 原因条目数: {sum(v1_c.values())}")
    print(f"总计原因条目数: {sum(total_c.values())}")
    print(font_note)

    for name, cnt, fname in (
        ("DeepCodeBench 训练集", deep_c, "pie_failed_reasons_deepcodebench.png"),
        ("LangCodeBench v1 训练集", v1_c, "pie_failed_reasons_v1.png"),
        ("全部（deep + v1 + 未匹配 question）", total_c, "pie_failed_reasons_total.png"),
    ):
        labels, sizes = counter_to_pie_data(cnt)
        plot_pie(labels, sizes, name, out_dir / fname, font_note)

    # 保存原始计数 JSON 便于复查
    summary = {
        "deepcodebench": dict(deep_c.most_common()),
        "v1": dict(v1_c.most_common()),
        "total": dict(total_c.most_common()),
        "meta": {
            "n_md_files": n_md,
            "n_first_line_only_judge_error_or_empty": n_skip,
            "font_path": font_path,
        },
    }
    with open(out_dir / "failed_reason_counts.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"输出目录: {out_dir}")


if __name__ == "__main__":
    main()
