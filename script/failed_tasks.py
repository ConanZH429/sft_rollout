from pathlib import Path
import json
import shutil
from typing import Dict, Tuple, Set
from datetime import datetime
rollout_name_list = [
    "mixadd_glm-5_opencodecli_format_0318"
]

def select_failed_tasks():
    task_trajectory_result_dict: Dict[str, Dict[Tuple[str, str], float]] = {}
    failed_folder = Path("failed")
    failed_folder.mkdir(parents=True, exist_ok=True)
    failed_folder = failed_folder / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    failed_folder.mkdir(parents=True, exist_ok=True)
    print(f"Start select failed tasks.")
    for rollout_name in rollout_name_list:
        rollout_folder = Path("rollout") / rollout_name
        judge_result_folder = rollout_folder / "judge_result"
        trajectory_folder = rollout_folder / "trajectory"
        for judge_result_path in judge_result_folder.glob("*.json"):
            with open(judge_result_path, "r", encoding="utf-8") as f:
                judge_result = json.load(f)
            trajectory_path = trajectory_folder / judge_result_path.name
            if not trajectory_path.exists():
                continue
            with open(trajectory_path, "r", encoding="utf-8") as f:
                trajectory = json.load(f)
            traj_id = judge_result_path.stem
            task_id = trajectory["question"]["id"]
            key = (rollout_name, traj_id)
            task_trajectory_result_dict[task_id] = task_trajectory_result_dict.get(task_id, {})
            task_trajectory_result_dict[task_id][key] = judge_result["answer_recall"]["recall"]
    
    failed_tasks = []
    for task_id in task_trajectory_result_dict:
        judge_result = task_trajectory_result_dict[task_id].values()
        if all(recall < 0.8 for recall in judge_result):
            failed_tasks.append(task_id)
    
    total_failed_trajectory_count = 0
    total_failed_trajectory_diff_count = 0
    for task_id in failed_tasks:
        recall_result_set: Set[Tuple[str]] = set()
        failed_trajectory_count = 0
        failed_trajectory_diff_count = 0
        task_folder = failed_folder / f"{task_id}"
        task_folder.mkdir(parents=True, exist_ok=True)
        failed_trajectory_folder = task_folder / "failed_trajectory"
        failed_trajectory_folder.mkdir(parents=True, exist_ok=True)
        failed_judge_result_folder = task_folder / "failed_judge_result"
        failed_judge_result_folder.mkdir(parents=True, exist_ok=True)
        for rollout_traj_id in task_trajectory_result_dict[task_id]:
            rollout_name, traj_id = rollout_traj_id
            traj_path = Path("rollout") / rollout_name / "trajectory" / f"{traj_id}.json"
            judge_result_path = Path("rollout") / rollout_name / "judge_result" / f"{traj_id}.json"
            if not traj_path.exists() or not judge_result_path.exists():
                continue
            failed_trajectory_count += 1
            with open(judge_result_path, "r", encoding="utf-8") as f:
                judge_result = json.load(f)
            recall_result = judge_result["answer_recall"]["recall_result"]
            recall_result_list = [recall_result[str(num+1)] for num in range(len(recall_result))]
            recall_result_tuple = tuple(recall_result_list)
            if recall_result_tuple in recall_result_set:
                continue
            recall_result_set.add(recall_result_tuple)
            failed_trajectory_diff_count += 1
            shutil.copy(str(traj_path), str(failed_trajectory_folder / f"{rollout_name}_{traj_id}.json"))
            shutil.copy(str(judge_result_path), str(failed_judge_result_folder / f"{rollout_name}_{traj_id}.json"))
        total_failed_trajectory_count += failed_trajectory_count
        total_failed_trajectory_diff_count += failed_trajectory_diff_count
        print(f"Task {task_id} has {failed_trajectory_count} failed trajectories and {failed_trajectory_diff_count} different failed reason.")
    print(f"There are {len(failed_tasks)} failed tasks.")
    print(f"There are {total_failed_trajectory_count} failed trajectories and {total_failed_trajectory_diff_count} different failed reason.")

if __name__ == "__main__":
    select_failed_tasks()