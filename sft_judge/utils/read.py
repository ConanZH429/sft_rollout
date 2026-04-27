import json
import asyncio
import aiofiles
from pathlib import Path

from sft_rollout.type import Trajectory
from sft_filter.type import TrajID, JudgeResult

from typing import Dict, List


async def trajectory_list2dict(trajectory_list: List[Trajectory]) -> Dict[TrajID, Trajectory]:
    trajectory_dict = {}
    for trajectory in trajectory_list:
        trajectory_dict[trajectory.traj_id] = trajectory
    return trajectory_dict

async def judge_result_list2dict(judge_result_list: List[JudgeResult]) -> Dict[TrajID, JudgeResult]:
    judge_result_dict = {}
    for judge_result in judge_result_list:
        judge_result_dict[judge_result["traj_id"]] = judge_result
    return judge_result_dict

async def read_trajectory_from_file(trajectory_path: Path | str, semaphore: asyncio.Semaphore) -> Trajectory:
    async with semaphore:
        async with aiofiles.open(str(Path(trajectory_path)), "r", encoding="utf-8") as f:
            f_content = await f.read()
        trajectory_json = json.loads(f_content)
        trajectory = Trajectory(**trajectory_json)
        return trajectory

async def read_trajectory_from_folder(trajectory_folder: Path | str, read_parallel_n: int = 20) -> Dict[TrajID, Trajectory]:
    print(f"[Read trajectories] Start reading trajectories.")
    semaphore = asyncio.Semaphore(read_parallel_n)
    tasks = [read_trajectory_from_file(trajectory_path, semaphore) for trajectory_path in Path(trajectory_folder).glob("*.json")]
    trajectories = await asyncio.gather(*tasks)
    print(f"[Read trajectories] Read {len(trajectories)} trajectories.")
    trajectory_dict = await trajectory_list2dict(trajectories)
    return trajectory_dict

async def read_judge_result_from_file(judge_result_path: Path | str, semaphore: asyncio.Semaphore) -> Dict:
    async with semaphore:
        async with aiofiles.open(str(Path(judge_result_path)), "r", encoding="utf-8") as f:
            f_content = await f.read()
        judge_result_json = json.loads(f_content)
        return judge_result_json

async def read_judge_result_from_folder(judge_result_folder: Path | str, read_parallel_n: int = 20) -> Dict[TrajID, JudgeResult]:
    print(f"[Read judge results] Start reading judge results.")
    semaphore = asyncio.Semaphore(read_parallel_n)
    tasks = [read_judge_result_from_file(judge_result_path, semaphore) for judge_result_path in Path(judge_result_folder).glob("*.json")]
    judge_results = await asyncio.gather(*tasks)
    print(f"[Read judge results] Read {len(judge_results)} judge results.")
    judge_result_dict = await judge_result_list2dict(judge_results)
    return judge_result_dict