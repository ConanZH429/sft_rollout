import json
from pathlib import Path

trajectory_folder = Path(r"rollout\deepcodebench_test_qwen3_0212_step_50\trajectory")

trajectory_path_list = list(trajectory_folder.glob("*.json"))
trajectory_path_list = sorted(trajectory_path_list, key=lambda f: f.stat().st_size)

del_count_dict = {}

for trajectory_path in trajectory_path_list:
    with open(str(trajectory_path), "r", encoding="utf-8") as f:
        trajectory = json.load(f)
    if "ERROR" in trajectory["finish_reason"]:
        del_count_dict[trajectory["finish_reason"]] = del_count_dict.get(trajectory["finish_reason"], 0)
        trajectory_path.unlink()
        print(f"remove {trajectory_path.name} cuase finish reason is {trajectory['finish_reason']}")
        del_count_dict[trajectory["finish_reason"]] += 1

print("-"*10)

for key in del_count_dict:
    print(f"{key}\t delete \t{del_count_dict[key]}")