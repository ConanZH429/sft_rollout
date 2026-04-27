import json
from pathlib import Path
import gzip
import tqdm
from typing import List, Dict

def load_json_from_gz(gz_file_path: Path):
    """
    读取一个.gz文件（内容为JSON），并返回解析后的JSON对象。
    
    :param gz_file_path: Path对象，指向.gz文件
    :return: 解析后的JSON数据
    """
    with gzip.open(gz_file_path, 'rt', encoding='utf-8') as f:
        data = json.load(f)
    return data

def filter_trajectory(trajectories: List[Dict]):
    i = len(trajectories) - 1
    remain = [True for _ in range(len(trajectories))]
    while i >= 0:
        if not remain[i]:
            i -= 1
            continue
        for j in range(i):
            if not remain[j]:
                continue
            if trajectories[j]["messages_str"] in trajectories[i]["messages_str"]:
                remain[j] = False
        if trajectories[i]["response_obj"]["choices"][0]["message"]["tool_calls"]:
            remain[i] = False
            i -= 1
            continue
        i -= 1
    return [trajectories[i] for i in range(len(trajectories)) if remain[i]]

def get_trajectories(litellm_folder: Path, save_folder: Path | str):
    trajectories = []
    for gz_file_path in litellm_folder.glob("*.gz"):
        if "failure" in gz_file_path.name:
            continue
        data = load_json_from_gz(gz_file_path)
        output_traj_path = Path(save_folder) / f"{data["response_obj"]["id"]}.json"
        if not output_traj_path.exists():
            trajectories.append(data)
        else:
            print(f"Trajectory {data['response_obj']['id']} already exists.")
    for trajectory in trajectories:
        trajectory["messages_str"] = json.dumps(trajectory["kwargs"]["additional_args"]["complete_input_dict"]["messages"],
                                                    ensure_ascii=False, sort_keys=True, separators=(',', ':')).replace(" ", "")
    trajectories = sorted(trajectories, key=lambda x: len(x["messages_str"]))
    trajectories = filter_trajectory(trajectories)
    return trajectories