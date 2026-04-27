import asyncio
import aiofiles
import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from pydantic import BaseModel
from .transform_engine import TransformEngine
from ..filter import get_filter
from ..data_transform import trajectory2sharegpt
from ..type import TrajID, JudgeResult, FilterState
from sft_rollout.type import Trajectory
from typing import List, Dict, Type, Tuple

async def read_json(path: Path) -> Dict:
    try:
        with open(str(path), "r", encoding="utf-8") as f:
            content = f.read()
        return json.loads(content)
    except Exception as e:
        print(f"Error reading JSON file {path}: {e}. Return empty dictionary.")
        return {}
    
class FilterEngine:
    def __init__(self, config):
        self.config = config
        self.filter_methods = self.config.filter_methods
        self.filter_cls = [get_filter(method) for method in self.filter_methods]
        self.filter_result_folder = None
        sharegpt_transform_config = deepcopy(config.transform)
        sharegpt_transform_config.format = "sharegpt"
        panguml_2_0_transform_config = deepcopy(config.transform)
        panguml_2_0_transform_config.format = "panguml_2_0"
        self.share_gpt_transform_engine = TransformEngine(sharegpt_transform_config)
        self.panguml_2_0_transform_engine = TransformEngine(panguml_2_0_transform_config)
    
    def create_result_folder(self, trajectory_folder: Path | str):
        current_time = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        self.filter_result_folder = Path(trajectory_folder).parent / "filter_result" / current_time
        if not self.filter_result_folder.exists():
            self.filter_result_folder.mkdir(parents=True, exist_ok=True)
    
    async def read_trajectory(self, trajectory_path: Path) -> Trajectory:
        trajectory_json = await read_json(trajectory_path)
        return Trajectory(**trajectory_json)
    
    async def read_judge_result(self, judge_result_path: Path) -> JudgeResult:
        judge_result_json = await read_json(judge_result_path)
        return judge_result_json
    
    async def read_trajectory_and_judge_result(self, trajectory_folder: Path | str, judge_result_folder: Path | str) -> Tuple[Dict[TrajID, Trajectory], Dict[TrajID, JudgeResult]]:
        read_trajectory_tasks = [self.read_trajectory(trajectory_path) for trajectory_path in Path(trajectory_folder).glob("*.json")]
        read_results_tasks = [self.read_judge_result(judge_result_path) for judge_result_path in Path(judge_result_folder).glob("*.json")]
        trajectory_list = await asyncio.gather(*read_trajectory_tasks)
        judge_result_list = await asyncio.gather(*read_results_tasks)
        trajectory_list = [trajectory for trajectory in trajectory_list if trajectory is not None]
        judge_result_list = [judge_result for judge_result in judge_result_list if judge_result is not None]
        trajectory_dict = {trajectory.traj_id: trajectory for trajectory in trajectory_list}
        judge_result_dict = {judge_result["traj_id"]: judge_result for judge_result in judge_result_list}
        return trajectory_dict, judge_result_dict
    
    async def read_relevant_litellm_trajectory(self, relevant_litellm_trajectory_path: Path) -> List[List[str]]:
        if relevant_litellm_trajectory_path.exists():
            with open(str(relevant_litellm_trajectory_path), "r", encoding="utf-8") as f:
                relevant_litellm_trajectory = json.load(f)
            return relevant_litellm_trajectory
        return []

    async def filter_from_result(self, filter_result: Dict[FilterState, Dict[TrajID, str]], trajectories_dict: Dict[TrajID, Trajectory], judge_result_dict: Dict[TrajID, JudgeResult]) -> Tuple[Dict[TrajID, Trajectory], Dict[TrajID, JudgeResult]]:
        remain_trajectory_dict = {traj_id: trajectories_dict[traj_id] for traj_id in filter_result["remain"].keys() if traj_id in trajectories_dict}
        remain_judge_result_dict = {traj_id: judge_result_dict[traj_id] for traj_id in filter_result["remain"].keys() if traj_id in judge_result_dict}
        return remain_trajectory_dict, remain_judge_result_dict
    
    async def filter(self, rollout_folder: Path | str):
        trajectory_folder = Path(rollout_folder) / "trajectory"
        judge_result_folder = Path(rollout_folder) / "judge_result"
        relevant_litellm_trajectory_path = Path(rollout_folder) / "relevant_litellm_trajectory.json"
        self.create_result_folder(trajectory_folder)
        trajectory_dict, judge_result_dict = await self.read_trajectory_and_judge_result(trajectory_folder, judge_result_folder)
        relevant_litellm_trajectory = await self.read_relevant_litellm_trajectory(relevant_litellm_trajectory_path)
        print(f"There are {len(trajectory_dict)} trajectories to be filtered.")
        for filter_cls, method in zip(self.filter_cls, self.filter_methods):
            args = self.config[method].args if self.config[method].args else {}
            filter = filter_cls(parallel_n=self.config[method].parallel_n, mode=self.config[method].mode, **args)
            filter_result = await filter.filter(trajectory_dict, judge_result_dict, relevant_litellm_trajectory=relevant_litellm_trajectory)
            await self.save_filter_result(method, filter_result, trajectory_folder)
            trajectory_dict, judge_result_dict = await self.filter_from_result(filter_result, trajectory_dict, judge_result_dict)
            print(f"{len(trajectory_dict)} trajectories left after {method}.")
        await self.share_gpt_transform_engine.transform(list(trajectory_dict.values()), self.filter_result_folder)
        await self.panguml_2_0_transform_engine.transform(list(trajectory_dict.values()), self.filter_result_folder)
    
    async def save_filter_result(self, filter_name: str, filter_result: Dict[FilterState, Dict[TrajID, str]], trajectory_folder: Path | str):
        filter_result_path = self.filter_result_folder / f"{filter_name}.json"
        async with aiofiles.open(str(filter_result_path), "w", encoding="utf-8") as f:
            await f.write(json.dumps(filter_result, indent=2, ensure_ascii=False))