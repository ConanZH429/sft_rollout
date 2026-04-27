import asyncio
import aiofiles
import json
import time
from pathlib import Path
from copy import deepcopy
from pydantic import BaseModel
from ..judger import get_judger

from sft_rollout.type import Trajectory
from typing import List, Dict, Type, Tuple

class JudgeEngine:
    def __init__(self, config):
        self.config = config
        self.judge_methods = config.judge.methods
        self.override()
        self.semaphore = asyncio.Semaphore(self.config.judge.parallel_n)
        self.judge_result_folder = None
    
    def override(self):
        methods = deepcopy(self.judge_methods)
        for method in methods:
            MethodCls = get_judger(method)
            if hasattr(MethodCls, "override_methods"):
                for override_method in MethodCls.override_methods:
                    if override_method in self.judge_methods:
                        self.judge_methods.remove(override_method)
    
    def remove_isolated_judge_result(self, judge_result_folder: Path | str):
        isolated_judge_result_count = 0
        for judge_result_path in Path(judge_result_folder).glob("*.json"):
            judge_result_name = judge_result_path.name
            trajectory_folder = Path(judge_result_folder).parent / "traj_result"
            if not trajectory_folder.exists():
                trajectory_folder = Path(judge_result_folder).parent / "trajectory"
            trajectory_path = trajectory_folder / judge_result_name
            if not trajectory_path.exists():
                judge_result_path.unlink()
                print(f"remove isolated judge result {judge_result_path.name} because trajectory not found.")
                isolated_judge_result_count += 1
        print(f"There are {isolated_judge_result_count} isolated judge results.")

    def create_result_folder(self, trajectory_folder: Path | str):
        log_folder = Path(trajectory_folder).parent
        self.judge_result_folder = log_folder / "judge_result"
        if not self.judge_result_folder.exists():
            self.judge_result_folder.mkdir(parents=True, exist_ok=True)
            
    async def create_judge_tasks_from_resume(self, trajectory: Trajectory) -> Tuple[List, Dict]:
        traj_id = trajectory.traj_id
        result_path = self.judge_result_folder / f"{traj_id}.json"
        judge_tasks = []
        if result_path.exists():
            async with aiofiles.open(str(result_path), "r", encoding="utf-8") as f:
                f_content = await f.read()
            last_result = json.loads(f_content) if f_content else {}
        else:
            last_result = {}
        for judge_method in self.judge_methods:
            judge_cls = get_judger(judge_method)
            judge_tasks.append(self.judger_judge(judge_cls, trajectory, last_result))
        return judge_tasks, last_result
    
    async def judge(self, trajectory_folder: Path | str):
        self.create_result_folder(trajectory_folder=trajectory_folder)
        self.remove_isolated_judge_result(judge_result_folder=self.judge_result_folder)
        judge_tasks = [self.judge_trajectory(trajectory_path) for trajectory_path in Path(trajectory_folder).glob("*.json")]
        print(f"There are {len(judge_tasks)} trajectories to be judged.")
        await asyncio.gather(*judge_tasks)
    
    async def judge_trajectory(self, trajectory_path: Path):
        async with self.semaphore:
            start = time.time()
            trajectory: Trajectory = await self.read_trajectory(trajectory_path)
            if not trajectory.question.facts:
                return
            judge_tasks, last_result = await self.create_judge_tasks_from_resume(trajectory)
            results = await asyncio.gather(*judge_tasks)
            merged_result = last_result
            for result in results:
                for key in result:
                    result[key] = result[key].model_dump()
                merged_result.update(result)
            await self.save_judge_result(trajectory, merged_result, trajectory_path.parent)
            print(time.time() - start)
            print()
        
    async def judger_judge(self, judger_cls: Type, trajectory: Trajectory, last_result: Dict[str, Dict]) -> Dict:
        judger = judger_cls(self.config)
        judge_result = await judger.judge(trajectory, last_result)
        return judge_result
    
    async def save_judge_result(self, trajectory: Trajectory, judge_result: Dict[str, BaseModel], trajectory_folder: Path | str):
        judge_result["traj_id"] = trajectory.traj_id
        async with aiofiles.open(str(self.judge_result_folder / f"{trajectory.traj_id}.json"), "w", encoding="utf-8") as f:
            await f.write(json.dumps(judge_result, indent=2, ensure_ascii=False))
    
    async def read_trajectory(self, trajectory_path: Path) -> Trajectory:
        async with aiofiles.open(str(trajectory_path), "r", encoding="utf-8") as f:
            trajectory_content = await f.read()
            trajectory_json = json.loads(trajectory_content)
        trajectory: Trajectory = Trajectory(**trajectory_json)
        return trajectory