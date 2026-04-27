#!/usr/bin/env python3
"""Rollout Dashboard - Flask based."""

import json
import os
import time
from datetime import datetime
from flask import Flask, render_template, jsonify, request

app = Flask(__name__)

ROLLOUT_BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rollout")


@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


def get_file_timestamps(folder_path):
    if not os.path.isdir(folder_path):
        return []
    results = []
    for fname in os.listdir(folder_path):
        if fname.endswith(".json"):
            fpath = os.path.join(folder_path, fname)
            try:
                results.append(os.path.getmtime(fpath))
            except OSError:
                continue
    results.sort()
    return results


def resolve_traj_data_dir(base_path):
    """优先 traj_result，否则 trajectory。"""
    tr = os.path.join(base_path, "traj_result")
    if os.path.isdir(tr):
        return tr, "traj_result"
    tc = os.path.join(base_path, "trajectory")
    if os.path.isdir(tc):
        return tc, "trajectory"
    return None, None


def _read_pass_traj_id(pass_json_path):
    stem = os.path.splitext(os.path.basename(pass_json_path))[0]
    try:
        with open(pass_json_path, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d.get("traj_id") or stem
    except (OSError, json.JSONDecodeError):
        return stem


def _read_question_id_from_traj(traj_dir, traj_id):
    if not traj_dir or not traj_id:
        return None
    path = os.path.join(traj_dir, f"{traj_id}.json")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d.get("question", {}).get("id")
    except (OSError, json.JSONDecodeError):
        return None


def collect_pass_judge_events(base_path):
    """
    每个 pass_judge 文件: (mtime, traj_id, question_id|None)。
    question_id 在存在 traj_result 或 trajectory 时从对应 {traj_id}.json 读取。
    """
    traj_dir, traj_source = resolve_traj_data_dir(base_path)
    pass_dir = os.path.join(base_path, "pass_judge_result")
    if not os.path.isdir(pass_dir):
        return [], traj_dir, traj_source

    events = []
    for fname in os.listdir(pass_dir):
        if not fname.endswith(".json"):
            continue
        fpath = os.path.join(pass_dir, fname)
        try:
            mtime = os.path.getmtime(fpath)
        except OSError:
            continue
        tid = _read_pass_traj_id(fpath)
        qid = _read_question_id_from_traj(traj_dir, tid) if traj_dir else None
        events.append((mtime, tid, qid))

    events.sort(key=lambda x: x[0])
    return events, traj_dir, traj_source


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/folders")
def list_folders():
    if not os.path.isdir(ROLLOUT_BASE):
        return jsonify({"folders": []})
    folders = []
    for name in sorted(os.listdir(ROLLOUT_BASE)):
        full = os.path.join(ROLLOUT_BASE, name)
        if os.path.isdir(full) and os.path.isdir(os.path.join(full, "judge_result")):
            folders.append(name)
    return jsonify({"folders": folders})


@app.route("/api/stats")
def get_stats():
    folder = request.args.get("folder", "")
    if not folder:
        return jsonify({"error": "folder parameter required"}), 400

    base = os.path.join(ROLLOUT_BASE, folder)
    judge_ts = get_file_timestamps(os.path.join(base, "judge_result"))
    pass_ts = get_file_timestamps(os.path.join(base, "pass_judge_result"))

    jc, pc = len(judge_ts), len(pass_ts)
    rate = round(pc / jc * 100, 2) if jc > 0 else 0

    def fmt_range(ts):
        if not ts:
            return "", ""
        r = (f"{datetime.fromtimestamp(ts[0]).strftime('%Y-%m-%d %H:%M:%S')}"
             f" ~ {datetime.fromtimestamp(ts[-1]).strftime('%Y-%m-%d %H:%M:%S')}")
        return r, fmt_duration(ts[-1] - ts[0])

    def fmt_duration(seconds):
        seconds = int(seconds)
        d, seconds = divmod(seconds, 86400)
        h, seconds = divmod(seconds, 3600)
        m, seconds = divmod(seconds, 60)
        parts = []
        if d > 0:
            parts.append(f"{d}天")
        if h > 0:
            parts.append(f"{h}小时")
        if m > 0:
            parts.append(f"{m}分钟")
        if seconds > 0 or not parts:
            parts.append(f"{seconds}秒")
        return "".join(parts)

    jr, jd = fmt_range(judge_ts)
    pr, pd = fmt_range(pass_ts)

    events, _, traj_source = collect_pass_judge_events(base)
    distinct_q = len({e[2] for e in events if e[2]}) if events else 0
    traj_source_label = {
        "traj_result": "traj_result",
        "trajectory": "trajectory",
        None: "无 traj_result / trajectory",
    }.get(traj_source, traj_source or "无")

    return jsonify({
        "judge_count": jc,
        "pass_count": pc,
        "pass_rate": rate,
        "judge_time_range": jr,
        "judge_duration": jd,
        "pass_time_range": pr,
        "pass_duration": pd,
        "pass_distinct_question": distinct_q,
        "traj_source": traj_source_label,
    })


@app.route("/api/history")
def get_history():
    folder = request.args.get("folder", "")
    if not folder:
        return jsonify({"error": "folder parameter required"}), 400

    base = os.path.join(ROLLOUT_BASE, folder)
    judge_ts = get_file_timestamps(os.path.join(base, "judge_result"))
    pass_ts = get_file_timestamps(os.path.join(base, "pass_judge_result"))
    pass_events, _, _ = collect_pass_judge_events(base)

    all_ts = judge_ts + pass_ts
    if not all_ts:
        return jsonify({
            "labels": [],
            "judge_series": [],
            "pass_series": [],
            "rate_series": [],
            "pass_distinct_question_series": [],
            "time_range_min": None,
            "time_range_max": None,
        })

    data_start = min(all_ts)
    data_end = max(all_ts)

    req_start = request.args.get("start")
    req_end = request.args.get("end")
    global_start = float(req_start) if req_start else data_start
    end = float(req_end) if req_end else time.time()
    interval = 30

    labels, j_counts, p_counts = [], [], []
    dq_counts = []
    t = global_start

    ji = pi = ei = 0
    q_seen = set()
    while ji < len(judge_ts) and judge_ts[ji] < global_start:
        ji += 1
    while pi < len(pass_ts) and pass_ts[pi] < global_start:
        pi += 1
    while ei < len(pass_events) and pass_events[ei][0] < global_start:
        _, _, qid = pass_events[ei]
        if qid:
            q_seen.add(qid)
        ei += 1
    base_ji, base_pi, base_dq = ji, pi, len(q_seen)

    while t <= end + interval:
        while ji < len(judge_ts) and judge_ts[ji] <= t:
            ji += 1
        while pi < len(pass_ts) and pass_ts[pi] <= t:
            pi += 1
        while ei < len(pass_events) and pass_events[ei][0] <= t:
            _, _, qid = pass_events[ei]
            if qid:
                q_seen.add(qid)
            ei += 1
        labels.append(t)
        j_counts.append(ji - base_ji)
        p_counts.append(pi - base_pi)
        dq_counts.append(len(q_seen) - base_dq)
        t += interval

    rate_series = [round(p / j * 100, 2) if j > 0 else 0 for j, p in zip(j_counts, p_counts)]

    MAX_POINTS = 2000
    if len(labels) > MAX_POINTS:
        step = len(labels) // MAX_POINTS
        labels = labels[::step]
        j_counts = j_counts[::step]
        p_counts = p_counts[::step]
        rate_series = rate_series[::step]
        dq_counts = dq_counts[::step]

    str_labels = [datetime.fromtimestamp(tp).strftime("%m-%d %H:%M:%S") for tp in labels]
    return jsonify({
        "labels": str_labels,
        "judge_series": j_counts,
        "pass_series": p_counts,
        "rate_series": rate_series,
        "pass_distinct_question_series": dq_counts,
        "time_range_min": datetime.fromtimestamp(data_start).strftime("%Y-%m-%dT%H:%M"),
        "time_range_max": datetime.fromtimestamp(data_end).strftime("%Y-%m-%dT%H:%M"),
    })


if __name__ == "__main__":
    print(f"Rollout base: {ROLLOUT_BASE}")
    app.run(host="0.0.0.0", port=5678, debug=False)
