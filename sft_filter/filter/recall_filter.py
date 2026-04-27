import asyncio
import traceback
from sft_rollout.type import Trajectory
from .filter import TrajectoryFilter
from .registry import register_filter
from typing import Dict, List, Literal
from ..type import JudgeResult

@register_filter("recall")
class RecallFilter(TrajectoryFilter):
    def __init__(
        self,
        parallel_n: int = 10,
        mode: str = "single",
        **kwargs
    ):
        super().__init__(parallel_n=parallel_n, mode=mode)
        self.name = "RecallFilter"
        self.recall_threshold = kwargs.get("recall_threshold", 0.8)
    
    async def filter_trajectory_single(self, trajectory: Trajectory, judge_result: JudgeResult | None, **kwargs) -> Dict:
        filter_result = {}
        if judge_result is None:
            return {trajectory.traj_id: {"state": "error", "reason": "Judge result is None"}}
        async with self.semaphore:
            try:
                answer_recall = judge_result["answer_recall"]
                if answer_recall["judge_succeed"]:
                    recall = judge_result["answer_recall"]["recall"]
                    if recall >= self.recall_threshold:
                        filter_result[trajectory.traj_id] = {
                            "state": "remain",
                            "reason": f"Recall = {recall} > {self.recall_threshold}"
                        }
                    else:
                        filter_result[trajectory.traj_id] = {
                            "state": "filtered",
                            "reason": f"Recall = {recall} < {self.recall_threshold}"
                        }
                else:
                    filter_result[trajectory.traj_id] = {
                        "state": "error",
                        "reason": answer_recall["judge_failed_reason"]
                    }
            except:
                error_msg = traceback.format_exc()
                filter_result[trajectory.traj_id] = {
                    "state": "error",
                    "reason": error_msg
                }
        return filter_result