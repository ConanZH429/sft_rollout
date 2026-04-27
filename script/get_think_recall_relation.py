import os
from re import T
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


import json
from pathlib import Path
from sft_rollout.type import Trajectory
from matplotlib import pyplot as plt
from typing import Dict

rollout_filter_folder_list = [
    "rollout/deepcodebench_glm-5_opencodecli_0313/filter_result/2026-03-31_110832",
    # "rollout/deepcodebench_glm5_tool1_0312/filter_result/2026-03-31_111150",
    # "rollout/deepcodebench_glm5_tool2_0312/filter_result/2026-03-31_111201",
    "rollout/v1_glm-5_opencodecli_0313/filter_result/2026-03-31_111342",
    # "rollout/v1_glm5_tool1_0311/filter_result/2026-03-31_111401",
    # "rollout/v1_glm5_tool2_0312/filter_result/2026-03-31_111410",
    "rollout/mixadd_glm-5_opencodecli_0317/filter_result/2026-03-31_111217",
    # "rollout/mixadd_glm5_tool2_0317/filter_result/2026-03-31_111314",
    "rollout/mixadd_glm-5_opencodecli_format_0318_send/filter_result/2026-03-31_112230",
]

think_remain_list = []
mixthink_remain_list = []
think_filtered_list = []
mixthink_filtered_list = []


def judge_mix_think(trajectory: Dict):
    trajectory = Trajectory.model_validate(trajectory)
    for step in trajectory.traj:
        if step.role == "assistant" and not step.agent_output.llm_output.think:
            return True
    return False

for rollout_filter_folder in rollout_filter_folder_list:
    rollout_filter_folder = Path(rollout_filter_folder)
    recall_filter_result_path = rollout_filter_folder / "recall.json"
    with open(recall_filter_result_path, "r", encoding="utf-8") as f:
        recall_filter_result = json.load(f)
    remain_traj_id_list = []
    for traj_id in recall_filter_result["remain"]:
        if "Recall" in recall_filter_result["remain"][traj_id]:
            remain_traj_id_list.append(traj_id)
    filtered_traj_id_list = []
    for traj_id in remain_traj_id_list:
        trajectory_path = rollout_filter_folder.parent.parent / "trajectory" / f"{traj_id}.json"
        with open(trajectory_path, "r", encoding="utf-8") as f:
            trajectory = json.load(f)
        if judge_mix_think(trajectory):
            mixthink_remain_list.append(traj_id)
        else:
            think_remain_list.append(traj_id)
    for traj_id in recall_filter_result["filtered"]:
        if "Recall" in recall_filter_result["filtered"][traj_id]:
            filtered_traj_id_list.append(traj_id)
    for traj_id in filtered_traj_id_list:
        trajectory_path = rollout_filter_folder.parent.parent / "trajectory" / f"{traj_id}.json"
        with open(trajectory_path, "r", encoding="utf-8") as f:
            trajectory = json.load(f)
        if judge_mix_think(trajectory):
            mixthink_filtered_list.append(traj_id)
        else:
            think_filtered_list.append(traj_id)

# mix_think和think饼图
mix_think = len(mixthink_remain_list) + len(mixthink_filtered_list)
think = len(think_remain_list) + len(think_filtered_list)
plt.pie([mix_think, think], labels=["mix_think", "think"], autopct="%1.1f%%")
plt.savefig("think_recall_relation.png")
plt.show()