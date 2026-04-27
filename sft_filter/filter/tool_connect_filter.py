import asyncio
import traceback
from sft_rollout.type import Trajectory
from .filter import TrajectoryFilter
from .registry import register_filter
from typing import Dict, List, Literal

@register_filter("tool_connect")
class ToolConnectFilter(TrajectoryFilter):
    def __init__(
        self,
        parallel_n: int = 10,
        mode: str = "single",
        **kwargs
    ):
        super().__init__(parallel_n=parallel_n, mode=mode)
        self.name = "ToolConnectFilter"
        self.tool_connect_error_content = "Is the computer able to access the url"
    
    async def filter_trajectory_single(self, trajectory: Trajectory, **kwargs) -> Dict:
        async with self.semaphore:
            try:
                traj = trajectory.traj
                for step in traj:
                    if step.role == "tool":
                        for tool_result in step.env_output.tool_results:
                            if self.tool_connect_error_content in tool_result.tool_result:
                                return {trajectory.traj_id: {"state": "filtered", "reason": "Tool connect error"}}
                return {trajectory.traj_id: {"state": "remain", "reason": ""}}
            except:
                error_msg = traceback.format_exc()
                return {trajectory.traj_id: {"state": "error", "reason": error_msg}}