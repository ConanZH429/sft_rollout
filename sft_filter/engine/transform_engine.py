import asyncio
import json
from pathlib import Path
from datetime import datetime
from ..data_transform import trajectory2sharegpt, trajectory2panguml_2_0
from sft_rollout.type import Trajectory

from typing import List

class TransformEngine:
    def __init__(
        self,
        transform_config,
        **kwargs
    ):
        self.config = transform_config
        self.semapher = asyncio.Semaphore(self.config.parallel_n)
        if self.config.format == "sharegpt":
            self.transform_method = self.transform2sharegpt
        elif self.config.format == "panguml_2_0":
            self.transform_method = self.transform2panguml_2_0
    
    async def transform(self, trajectories: List[Trajectory], filter_result_folder: Path | str):
        self.save_path = filter_result_folder / f"{self.config.format}_data.jsonl"
        tasks = [self.transform_method(trajectory) for trajectory in trajectories]
        results = await asyncio.gather(*tasks)
        with open(str(self.save_path), "w", encoding="utf-8") as f:
            for result in results:
                result_str = json.dumps(result, ensure_ascii=False)
                f.write(result_str + "\n")
    
    async def transform2sharegpt(self, trajectory: Trajectory):
        async with self.semapher:
            transformed_data = await trajectory2sharegpt(trajectory, self.config.from_model, self.config.thinking)
        return transformed_data
    
    async def transform2panguml_2_0(self, trajectory: Trajectory):
        async with self.semapher:
            transformed_data = await trajectory2panguml_2_0(trajectory, self.config.from_model, self.config.thinking)
        return transformed_data