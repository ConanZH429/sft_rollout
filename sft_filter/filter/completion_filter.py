import asyncio
import traceback
from sft_rollout.type import Trajectory
from .filter import TrajectoryFilter
from .registry import register_filter
from typing import Dict, List, Literal

@register_filter("completion")
class CompletionFilter(TrajectoryFilter):
    def __init__(
        self,
        parallel_n: int = 10,
        mode: str = "single",
        **kwargs
    ):
        super().__init__(parallel_n=parallel_n, mode=mode)
        self.name = "CompletionFilter"
    
    async def filter_trajectory_single(self, trajectory: Trajectory, **kwargs) -> Dict:
        async with self.semaphore:
            try:
                finish_reason = trajectory.finish_reason
                if finish_reason == "ENV_DONE":
                    last_assistant_step = trajectory.traj[-1]
                    if last_assistant_step.content:
                        return {trajectory.traj_id: {"state": "remain", "reason": ""}}
                    else:
                        return {trajectory.traj_id: {"state": "filtered", "reason": "Assistant answer is empty"}}
                else:
                    return {trajectory.traj_id: {"state": "filtered", "reason": f"The trajectory finish reason is {finish_reason}"}}
            except:
                error_msg = traceback.format_exc()
                return {trajectory.traj_id: {"state": "error", "reason": error_msg}}