import asyncio
import traceback
from sft_rollout.type import Trajectory
from .filter import TrajectoryFilter
from .registry import register_filter
from typing import Dict, List, Literal

@register_filter("slow_reasoning")
class SlowReasoningFilter(TrajectoryFilter):
    def __init__(
        self,
        parallel_n: int = 10,
        mode: str = "single",
        **kwargs
    ):
        super().__init__(parallel_n=parallel_n, mode=mode)
        self.name = "SlowReasoningFilter"
    
    async def filter_trajectory_single(self, trajectory: Trajectory, **kwargs) -> Dict:
        async with self.semaphore:
            try:
                traj = trajectory.traj
                for step in traj:
                    if step.role == "assistant":
                        if not step.agent_output.llm_output.think:
                            return {trajectory.traj_id: {"state": "filtered", "reason": "Assistant thinking is empty"}}
                return {trajectory.traj_id: {"state": "remain", "reason": ""}}
            except:
                error_msg = traceback.format_exc()
                return {trajectory.traj_id: {"state": "error", "reason": error_msg}}