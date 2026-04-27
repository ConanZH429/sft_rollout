import json
import shutil
from pathlib import Path

rollout_folder = Path("rollout")
temp_rollout_folder = Path("temp_rollout")
exp_name = "deepcodebench_glm5_tool1_0312"

trajectory_folder = rollout_folder / exp_name / "trajectory"
judge_result_folder = rollout_folder / exp_name / "judge_result"

temp_trajectory_folder = temp_rollout_folder / exp_name / "trajectory"
temp_judge_result_folder = temp_rollout_folder / exp_name / "judge_result"

temp_trajectory_folder.mkdir(parents=True, exist_ok=True)
temp_judge_result_folder.mkdir(parents=True, exist_ok=True)
zero_sample_count = 0
for trajectory_path in trajectory_folder.glob("*.json"):
    judge_result_path = judge_result_folder / trajectory_path.name
    with open(str(judge_result_path), "r", encoding="utf-8") as f:
        judge_result = json.load(f)
    if judge_result["answer_recall"]["recall"] == 0:
        shutil.copy(str(trajectory_path), str(temp_trajectory_folder / trajectory_path.name))
        shutil.copy(str(judge_result_path), str(temp_judge_result_folder / judge_result_path.name))
        zero_sample_count += 1
        print(trajectory_path.name)

print(f"There are {zero_sample_count} zero sample trajectories.")