import asyncio
from heapq import merge
from sft_rollout.type import Trajectory

from ..type import TrajID, JudgeResult, FilterState
from typing import Tuple, Dict, List, Literal

class TrajectoryFilter:
    def __init__(
        self,
        parallel_n: int,
        mode: Literal["single", "group", "global"],
        **kwargs
    ):
        self.semaphore = asyncio.Semaphore(parallel_n)
        self.mode = mode
    
    async def filter(self, trajectory_dict: Dict[TrajID, Trajectory], judge_result_dict: Dict[TrajID, JudgeResult], **kwargs) -> Dict[FilterState, Dict[TrajID, str]]:
        merge_result = {
            "remain": {},
            "filtered": {},
            "error": {}
        }
        if self.mode == "single":
            tasks = [self.filter_trajectory_single(trajectory=trajectory_dict[traj_id], judge_result=judge_result_dict[traj_id] if traj_id in judge_result_dict.keys() else None, **kwargs) for traj_id in trajectory_dict.keys()]
            filter_result = await asyncio.gather(*tasks)
        elif self.mode == "group":
            trajectory_groups, judge_result_groups = await self.split2group(trajectory_dict, judge_result_dict)
            tasks = [self.filter_trajectory_group(trajectory_group=trajectory_group, judge_result_group=judge_result_group) for trajectory_group, judge_result_group in zip(trajectory_groups, judge_result_groups)]
            filter_result = await asyncio.gather(*tasks)
        elif self.mode == "global":
            tasks = [self.filter_trajectory_global(trajectories=trajectory_group, judge_results=judge_result_group) for trajectory_group, judge_result_group in zip(trajectory_groups, judge_result_groups)]
            filter_result = await asyncio.gather(*tasks)
        
        if self.mode in {"group", "single"}:
            for result in filter_result:
                for traj_id, state in result.items():
                    merge_result[state["state"]][traj_id] = state["reason"]
        
        if self.name == "RecallFilter":
            relevant_litellm_trajectory = kwargs.get("relevant_litellm_trajectory", None)
            add_remain_traj_ids = []
            if relevant_litellm_trajectory:
                for traj_id in merge_result["remain"].keys():
                    for relevant_trajectory_set in relevant_litellm_trajectory:
                        if traj_id in relevant_trajectory_set:
                            for relevant_traj_id in relevant_trajectory_set:
                                if relevant_traj_id in merge_result["error"].keys():
                                    add_remain_traj_ids.append(relevant_traj_id)
                                    merge_result["error"].pop(relevant_traj_id)
            
            for add_remain_traj_id in add_remain_traj_ids:
                merge_result["remain"][add_remain_traj_id] = {
                    "state": "remain",
                    "reason": f"Relevant traj {add_remain_traj_id} is remain"
                }
        return merge_result
    
    async def filter_trajectory_single(self, trajectory: Trajectory, judge_result: JudgeResult, **kwargs) -> Dict[TrajID, str]:
        pass
    
    async def filter_trajectory_group(self, trajectory_group: List[Trajectory], judge_result_group: List[JudgeResult], **kwargs) -> Dict[TrajID, str]:
        pass
    
    async def filter_trajectory_global(self, trajectories: List[Trajectory], judge_results: List[JudgeResult], **kwargs) -> Dict[TrajID, str]:
        pass
    
    async def split2group(self, trajectory_dict: Dict[TrajID, Trajectory], judge_result_dict: Dict[TrajID, JudgeResult], **kwargs) -> Tuple[List[List[Trajectory]], List[List[JudgeResult]]]:
        pass
    
