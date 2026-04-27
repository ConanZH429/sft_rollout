import json
from pathlib import Path

slow_reasoning_path = Path("rollout/task-dir-run-6782/filter_result/2026-04-10_165106/slow_reasoning.json")
trajectory_folder = slow_reasoning_path.parent.parent.parent / "trajectory"

with open(slow_reasoning_path, "r", encoding="utf-8") as f:
    slow_reasoning_dict = json.load(f)

fast_reasoning_step_num_list = []
total_step_num_list = []
for traj_id in slow_reasoning_dict:
    for traj_id in slow_reasoning_dict["filtered"].keys():
        trajectory_path = trajectory_folder / f"{traj_id}.json"
        with open(trajectory_path, "r", encoding="utf-8") as f:
            trajectory = json.load(f)
        fast_reasoning_step_num = 0
        for step in trajectory["traj"]:
            if step["role"] == "assistant":
                if not step["agent_output"]["llm_output"]["think"]:
                    fast_reasoning_step_num += 1
        fast_reasoning_step_num_list.append(fast_reasoning_step_num)
        total_step_num_list.append(trajectory["traj"][-1]["step"])

print(f"fast_reasoning_step_num: {sum(fast_reasoning_step_num_list)}")
print(f"total_step_num: {sum(total_step_num_list)}")
print(f"fast_reasoning_step_num_rate: {sum(fast_reasoning_step_num_list) / sum(total_step_num_list)}")