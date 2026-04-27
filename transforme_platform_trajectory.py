from pathlib import Path

import json
import subprocess

def run_bash_command(cmd: str) -> str:
    """
    执行bash命令，并实时输出中间的标准输出，同时返回完整输出结果字符串。
    """
    from subprocess import Popen, PIPE

    process = Popen(cmd, shell=True, stdout=PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    output = []
    for line in process.stdout:
        print(line, end="", flush=True)  # 实时输出到终端
        output.append(line)
    process.wait()
    if process.returncode != 0:
        raise RuntimeError(f"Command failed with exit code {process.returncode}: {cmd}")
    return output

task_batch_folder = Path("/data/cwm_data/tmp")

# 解压压缩包
# for zip_path in task_batch_folder.glob("*.zip"):
#     # 解压到task_batch_folder下
#     unzip_bash_cmd = f'unzip -o "{zip_path}" -d "{task_batch_folder}"'
#     run_bash_command(unzip_bash_cmd)

success_trajectory_num = 0
total_tokens = 0

for task_folder in task_batch_folder.iterdir():
    if not task_folder.is_dir() or "codeqa" not in task_folder.name:
        continue
    
    # 将平台litellm轨迹转化为本地traj_temp
    transform_bash_cmd = f"python script/transform_platform_litellm_trajectory.py --task-run-folder {task_folder}"
    output = run_bash_command(transform_bash_cmd)

    # 将traj_temp转化为trajectory
    transform_bash_cmd = f"python script/transform_platform_litellm_trajectory2trajectory.py --task-run-folder {task_folder}"
    run_bash_command(transform_bash_cmd)

    # 合并相关的轨迹
    unit_bash_cmd = f"python script/unit_relevant_platform_litellm_trajectory.py --task-run-folder {task_folder}"
    run_bash_command(unit_bash_cmd)

    # # judge
    # judge_bash_cmd = f"python judge_platform_rollout.py --task-run-folder {task_folder}"
    # run_bash_command(judge_bash_cmd)

    # filter
    filter_bash_cmd = f"python filter_platform_trajectory.py task_run_folder={task_folder}"
    run_bash_command(filter_bash_cmd)

    output_folder = Path("/data/zhouhang/sft_rollout/rollout") / task_folder.name
    temp_traj_folder = output_folder / "traj_temp"
    for temp_traj_path in temp_traj_folder.glob("*.json"):
        with open(temp_traj_path, "r", encoding="utf-8") as f:
            temp_traj = json.load(f)
        success_trajectory_num += 1
        total_tokens += temp_traj["usage"]["total_tokens"]

print(f"Success trajectory num: {success_trajectory_num}")
print(f"Total tokens: {total_tokens}")