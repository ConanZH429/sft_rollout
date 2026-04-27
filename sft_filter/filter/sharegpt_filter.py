import asyncio
import traceback
from sft_rollout.type import Trajectory
from .filter import TrajectoryFilter, TrajID
from .registry import register_filter
from typing import Dict

@register_filter("sharegpt")
class ShareGPTFilter(TrajectoryFilter):
    def __init__(
        self,
        parallel_n: int = 10,
        mode: str = "single",
        **kwargs
    ):
        super().__init__(parallel_n=parallel_n, mode=mode)
        self.name = "ShareGPTFilter"
    
    async def filter_trajectory_single(self, trajectory: Trajectory, **kwargs) -> Dict[TrajID, Dict]:
        async with self.semaphore:
            try:
                last_step = trajectory.traj[-1]
                if last_step.role == "assistant":
                    return {trajectory.traj_id: {"state": "remain", "reason": ""}}
                else:
                    return {trajectory.traj_id: {"state": "filtered", "reason": f"Last step is {last_step.role}. Finish reason is {trajectory.finish_reason}"}}
            except:
                error_msg = traceback.format_exc()
                return {trajectory.traj_id: {"state": "error", "reason": error_msg}}