import os
import uuid
import json
import time
import asyncio
import aiofiles
import traceback

from litellm_server import LiteLLMServerManager
from pathlib import Path
from .rollout_engine import RolloutEngine
from ..datasets import get_datasets
from ..enviroment import OpenCodeCLIEnvironment, ClaudeCodeCLIEnvironment
from ..type import Question, Trajectory, Step

from typing import Dict, List

class CLIRolloutEngine(RolloutEngine):
    
    def __init__(self, config):
        super().__init__(config)
        self.trajectory_temp_save_folder = Path(self.config.rollout.save_folder) / "traj_temp"
        if not self.trajectory_temp_save_folder.exists():
            self.trajectory_temp_save_folder.mkdir(parents=True, exist_ok=True)
        
        self.trajectory_result_save_folder = Path(self.config.rollout.save_folder) / "traj_result"
        if not self.trajectory_result_save_folder.exists():
            self.trajectory_result_save_folder.mkdir(parents=True, exist_ok=True)

        
        host, port = self.config.litellm.host, self.config.litellm.port
        self.litellm_server_manager = LiteLLMServerManager(host=host, port=port)
    
    async def init_env(self, data: Question | None = None):
        if self.config.env.name == "OpenCodeCLI":
            env = OpenCodeCLIEnvironment(
                data=data,
                litellm_host=self.config.litellm.host,
                litellm_port=self.config.litellm.port,
                **self.config.env
            )
        elif self.config.env.name == "ClaudeCodeCLI":
            env = ClaudeCodeCLIEnvironment(
                data=data,
                **self.config.env
            )
        else:
            raise ValueError(f"[ERROR] CLI Environment {self.config.env.name} is not supported now.")
    
        await env.reset()
        return env
    
    async def start_litellm_server(self) -> bool:
        await self.litellm_server_manager.start_server(save_folder=self.trajectory_temp_save_folder)
        
        ready = await self.litellm_server_manager.wait_server_ready()
        
        return ready
    
    async def stop_litellm_server(self):
        if self.litellm_server_manager:
            await self.litellm_server_manager.stop_server()
    

    async def read_relevant_litellm_trajectory(self) -> List[List[str]]:
        relevant_litellm_trajectory_path = Path(self.config.rollout.save_folder) / "relevant_litellm_trajectory.json"
        if not relevant_litellm_trajectory_path.exists():
            return []
        with open(str(relevant_litellm_trajectory_path), "r", encoding="utf-8") as f:
            relevant_litellm_trajectory = json.load(f)
        return relevant_litellm_trajectory

    async def generate(self):
        if self.config.rollout.judge_recall:
            if not self.litellm_server_manager.started:
                await self.start_litellm_server()
            print("=" * 60)
            await self.remove_and_create_mirror_folder()
            await self.get_data_pass_num_dict()
            self.data_generate_times = {data_id: 0 for data_id in self.data_dict}
            self._judge_rollout_pipeline_ids: set = set()
            self._judge_rollout_shutdown_sent = False
            self._judge_rollout_shutdown_lock = asyncio.Lock()
            input("Press Enter to generate tasks...")
            task_queue = asyncio.Queue()
            task_num = await self._schedule_eligible_judge_tasks(task_queue)
            await self._maybe_finish_judge_rollout_queue(task_queue)
            print(f"There are {task_num} tasks in the initial batch (one eligible data id at most once).")
            input("Press Enter to rollout trajectories...")
            workers = [
                asyncio.create_task(self.rollout_from_judge_result(task_queue)) for _ in range(self.config.rollout.parallel_n)
            ]

            await task_queue.join()
            await asyncio.gather(*workers)
        else:
            # 开始采样
            generate_times = 0
            relevant_litellm_trajectory = await self.read_relevant_litellm_trajectory()
            while True:
                print("=" * 60)
                input("Press Enter to remove error litellm trajectory...")
                await self.remove_error_litellm_trajectory(relevant_litellm_trajectory)        # 移除错误的litellm轨迹
                await self.remove_and_create_mirror_folder()
                input("Press Enter to generate tasks...")
                tasks = await self.generate_tasks_from_resume(trajectory_save_folder=self.trajectory_result_save_folder)
                print(f"There are {len(tasks)} trajectories to be rollout.")
                input("Press Enter to rollout trajectories...")
                if tasks:
                    # 启动 litellm server
                    if not self.litellm_server_manager.started:
                        await self.start_litellm_server()
                    await asyncio.gather(*tasks)
                    # relevant_litellm_trajectory = await self.combiner.unin_relevant_litellm_trajectory()
                    await self.remove_error_litellm_trajectory(relevant_litellm_trajectory)        # 移除错误的litellm轨迹                
                else:
                    break
                generate_times += 1
                if generate_times >= self.config.rollout.retime:
                    break
        # 停止 litellm server
        await self.stop_litellm_server()
        # await self.transform_litellm_trajectories()
    
    async def rollout_trajectory(self, data: Question) -> str | None:
        trajectory_start_time = time.time()
        async with self.semaphore:
            # init trajectory result
            traj_id = uuid.uuid4().hex

            print(f"[rollout][{traj_id}] Start rollout trajectory.")
            
            # agent and env
            try:
                env = await self.init_env(data=data)
                await env.modify_config(self.config)
            except:
                finish_reason = f"Error. Environment Init Failed\n{traceback.format_exc()}"
                print(finish_reason)
                return None

            result: str = await env.run(query=data.question)
            
            print(f"[rollout][{traj_id}] Rollout trajectory done.")
            
            await env.close()

            formatted_trajectory = await self.format_cli_result(data, result)
            
            if formatted_trajectory:
                await self.save_result_trajectory(formatted_trajectory)

            return formatted_trajectory
    
    # async def transform_litellm_trajectories(self):
    #     print(f"Start transform litellm trajectories.")
    #     datasets = get_datasets(self.config)
    #     self.data_map: Dict[str, Question] = {data.question: data for data in datasets}
        
    #     async def read_json(json_path: Path | str, semaphore: asyncio.Semaphore) -> Dict:
    #         async with semaphore:
    #             async with aiofiles.open(str(Path(json_path)), "r", encoding="utf-8") as f:
    #                 f_content = await f.read()
    #                 json_dict = json.loads(f_content)
    #         return json_dict
        
    #     semaphore = asyncio.Semaphore(100)
    #     transformed_file = {json_path.stem for json_path in self.trajectory_save_folder.glob("*.json")}
    #     read_tasks = []
    #     for json_path in self.trajectory_temp_save_folder.glob("*.json"):
    #         if json_path.stem not in transformed_file:
    #             read_tasks.append(read_json(json_path, semaphore))
    #     litellm_trajectories = await asyncio.gather(*read_tasks)
        
    #     transform_trajectory_tasks = [self.transform_litellm_trajectory(litellm_trajectory, semaphore) for litellm_trajectory in litellm_trajectories]
    #     await asyncio.gather(*transform_trajectory_tasks)
    #     print(f"Transform litellm trajectories done.")
    
    async def remove_error_litellm_trajectory(self, relevant_litellm_trajectory: List[List[str]]):
        for trajectory_path in self.trajectory_temp_save_folder.glob("*.json"):
            if not trajectory_path.exists():
                continue
            with open(str(trajectory_path), "r", encoding="utf-8") as f:
                try:
                    litellm_trajectory = json.load(f)
                except Exception as e:
                    trajectory_path.unlink()
                    print(f"remove {trajectory_path.name} cuase {e}")
                    continue
                try:
                    if "error" in litellm_trajectory:
                        trajectory_path.unlink()
                        print(f"remove litellm trajectory {trajectory_path.name} cause error {litellm_trajectory['error']}")
                        for relevant_trajectory_set in relevant_litellm_trajectory:
                            if litellm_trajectory["traj_id"] in relevant_trajectory_set:
                                for relevant_trajectory_id in relevant_trajectory_set:
                                    relevant_trajectory_path = self.trajectory_temp_save_folder / f"{relevant_trajectory_id}.json"
                                    if relevant_trajectory_path.exists():
                                        relevant_trajectory_path.unlink()
                                        print(f"remove relevant trajectory {relevant_trajectory_path.name} cause relevant litellm trajectory {trajectory_path.name} is error")
                    if litellm_trajectory["messages"][-1]["role"] == "assistant" and "tool_calls" in litellm_trajectory["messages"][-1]:
                        trajectory_path.unlink()
                        print(f"remove litellm trajectory {trajectory_path.name} cause assistant last step is tool calls")
                        for relevant_trajectory_set in relevant_litellm_trajectory:
                            if litellm_trajectory["traj_id"] in relevant_trajectory_set:
                                for relevant_trajectory_id in relevant_trajectory_set:
                                    relevant_trajectory_path = self.trajectory_temp_save_folder / f"{relevant_trajectory_id}.json"
                                    if relevant_trajectory_path.exists():
                                        relevant_trajectory_path.unlink()
                                        print(f"remove relevant trajectory {relevant_trajectory_path.name} cause relevant litellm trajectory {trajectory_path.name} is assistant last step is tool calls")
                    if litellm_trajectory["messages"][-1]["role"] == "assistant" and "tool_calls" not in litellm_trajectory["messages"][-1] and "content" in litellm_trajectory["messages"][-1] and litellm_trajectory["messages"][-1]["content"] == "":
                        trajectory_path.unlink()
                        print(f"remove litellm trajectory {trajectory_path.name} cause assistant last step is empty")
                        for relevant_trajectory_set in relevant_litellm_trajectory:
                            if litellm_trajectory["traj_id"] in relevant_trajectory_set:
                                for relevant_trajectory_id in relevant_trajectory_set:
                                    relevant_trajectory_path = self.trajectory_temp_save_folder / f"{relevant_trajectory_id}.json"
                                    if relevant_trajectory_path.exists():
                                        relevant_trajectory_path.unlink()
                                        print(f"remove relevant trajectory {relevant_trajectory_path.name} cause relevant litellm trajectory {trajectory_path.name} is assistant last step is empty")
                except Exception as e:
                    trajectory_path.unlink()
                    print(f"remove {trajectory_path.name} cuase {e}")
                    for relevant_trajectory_set in relevant_litellm_trajectory:
                        if litellm_trajectory["traj_id"] in relevant_trajectory_set:
                            for relevant_trajectory_id in relevant_trajectory_set:
                                relevant_trajectory_path = self.trajectory_temp_save_folder / f"{relevant_trajectory_id}.json"
                                if relevant_trajectory_path.exists():
                                    relevant_trajectory_path.unlink()
                                    print(f"remove relevant trajectory {relevant_trajectory_path.name} cause relevant litellm trajectory {trajectory_path.name} is error")

    async def save_result_trajectory(self, trajectory: Trajectory):
        with open(self.trajectory_result_save_folder / f"{trajectory.traj_id}.json", "w", encoding="utf-8") as f:
            json.dump(trajectory.model_dump(), f, indent=2, ensure_ascii=False)