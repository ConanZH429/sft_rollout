import os
import sys
import argparse

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from pathlib import Path
from litellm2traj_temp import get_tasks, get_trajectories, transform_trajectory
import json

parser = argparse.ArgumentParser()
parser.add_argument("--task-run-folder", type=str, required=True)
args = parser.parse_args()

task_run_folder = Path(args.task_run_folder)
save_folder = Path("/data/zhouhang/sft_rollout/rollout") / task_run_folder.name
temp_traj_folder = save_folder / "traj_temp"
temp_traj_folder.mkdir(parents=True, exist_ok=True)
agent_runs_folder = task_run_folder / "agent_runs"

total_token = 0
total_trajectory_num = 0

for agent_run_folder in agent_runs_folder.iterdir():
    for run_folder in agent_run_folder.iterdir():
        litellm_folder = run_folder / "litellm"
        trajectories = get_trajectories(litellm_folder, save_folder=temp_traj_folder)
        if not trajectories:
            print(f"{agent_run_folder} has no finished trajectory.")
            continue
        total_trajectory_num += len(trajectories)
        for trajectory in trajectories:
            transformed_trajectory = transform_trajectory(trajectory)
            if transformed_trajectory["messages"][-1]["content"]:
                with open(temp_traj_folder / f"{transformed_trajectory['traj_id']}.json", "w", encoding="utf-8") as f:
                    json.dump(transformed_trajectory, f, indent=4, ensure_ascii=False)
            total_token += transformed_trajectory["usage"]["total_tokens"]

print(f"[{args.task_run_folder}] Total trajectory num: {total_trajectory_num}")
print(f"[{args.task_run_folder}] Total token: {total_token}")