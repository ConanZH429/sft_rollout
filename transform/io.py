import gzip
import json
import concurrent.futures
from pathlib import Path

from sft_rollout.type import Trajectory
from tqdm import tqdm

from typing import List, Dict, Union, Any

TempTrajectory = Dict[str, Any]
TaskName = str
TaskDir = str
TaskBatchDir = str
TaskBatchTempTrajectories = Dict[TaskDir, List[TempTrajectory]]
TaskBatchesTempTrajectories = Dict[TaskBatchDir, TaskBatchTempTrajectories]
TaskBatchTrajectories = Dict[TaskDir, List[Trajectory]]
TaskBatchesTrajectories = Dict[TaskBatchDir, TaskBatchTrajectories]

def load_json(json_file_path: Path):
    with open(json_file_path, "r", encoding="utf-8") as f:
        return json.load(f)

def load_json_from_gz(gz_file_path: Path):
    # 从gz文件中加载平台的litellm轨迹json
    with gzip.open(gz_file_path, "rt", encoding="utf-8") as f:
        return json.load(f)

def write_json(json_file_path: Path, json_data: Union[List, Dict]):
    with open(json_file_path, "w", encoding="utf-8") as f:
        json.dump(json_data, f, ensure_ascii=False, indent=4)

def write_trajectory(trajectory_dir: Path, trajectory: Trajectory):
    trajectory_file_path = trajectory_dir / f"{trajectory.traj_id}.json"
    write_json(trajectory_file_path, trajectory.model_dump())

def write_task_batches_trajectories(task_batches_dir: Path, task_batches_trajectories: TaskBatchesTrajectories):
    trajectory_dir = task_batches_dir / "trajectory"
    trajectory_dir.mkdir(parents=True, exist_ok=True)

    all_trajectories: List[Trajectory] = []
    for task_batch_trajectories in task_batches_trajectories.values():
        for trajectories in task_batch_trajectories.values():
            all_trajectories.extend(trajectories)

    if not all_trajectories:
        return

    max_workers = min(32, len(all_trajectories)) or 1
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [
            executor.submit(write_trajectory, trajectory_dir, trajectory)
            for trajectory in all_trajectories
        ]
        for future in tqdm(
            concurrent.futures.as_completed(futures),
            total=len(futures),
            desc="Writing trajectories",
        ):
            future.result()

def write_relevant_trajectory(task_batches_dir: Path, relevant_trajectory: List[List[str]]):
    relevant_trajectory_file_path = task_batches_dir / "relevant_litellm_trajectory.json"
    write_json(relevant_trajectory_file_path, relevant_trajectory)

def write_usage_dict(task_batches_dir: Path, usage_dict: Dict[str, Dict[str, int]]):
    usage_dict_file_path = task_batches_dir / "usage_dict.json"
    write_json(usage_dict_file_path, usage_dict)