import asyncio
import aiofiles
import json
import uuid
import time
import traceback
import shutil
import hydra
from pathlib import Path
from omegaconf import OmegaConf
from ..tools import get_tools
from ..llm import get_llm
from ..agent import CursorCloudAgent, Agent
from ..datasets import get_datasets
from ..enviroment import Environment, LocalEnvironment, LocalEnvironmentOpenCode
from sft_judge.judger import AnswerRecallJudger
from sft_judge.type import AnswerRecallResult

# from ..enviroment import SandboxEnvironment

from ..type import Trajectory, Question, UserMessage, Step, LLMOutput
from typing import Tuple, Dict, List, Any

from pydantic import BaseModel, Field

REGENERATE_FLAGS = {"REQUESTS_ERROR", "Traceback", "Init Failed", "REASONING_CONTENT_TYPE_ERROR", "CONTENT_TYPE_ERROR"}

def is_useless_trajectory(trajectory: Dict) -> Tuple[bool, Any]:
    if not isinstance(trajectory, dict):
        print(f"trajectory must be a dict but get {type(trajectory)}")
        return False, None
    
    if isinstance(trajectory, dict):
        finish_reason = trajectory["finish_reason"]
    else:
        finish_reason = trajectory.finish_reason
    
    for regenerate_flag in REGENERATE_FLAGS:
        if regenerate_flag in finish_reason:
            return True, f"remove trajectory {trajectory['traj_id']} cuase finish reason is {trajectory['finish_reason']}"
    
    # if isinstance(trajectory, dict):
    #     traj = trajectory["traj"]
    #     if traj[-1]["role"] == "assistant" and traj[-1]["content"] == "":
    #         return True, f"remove trajectory {trajectory['traj_id']} cuase last answer is empty"
    
    return False, None


class RolloutEngine:
    def __init__(self, config):
        self.config = config
        self.semaphore = asyncio.Semaphore(self.config.rollout.parallel_n)
        self.worker_semaphore = asyncio.Semaphore(self.config.rollout.parallel_n)
        self.trajectory_save_folder = Path(self.config.rollout.save_folder) / "trajectory"
        if not self.trajectory_save_folder.exists():
            self.trajectory_save_folder.mkdir(parents=True, exist_ok=True)
        if self.config.rollout.judge_recall:
            self.judge_result_folder = self.trajectory_save_folder.parent / "judge_result"
            if not self.judge_result_folder.exists():
                self.judge_result_folder.mkdir(parents=True, exist_ok=True)
            self.pass_judge_result_folder = self.trajectory_save_folder.parent / "pass_judge_result"
            if not self.pass_judge_result_folder.exists():
                self.pass_judge_result_folder.mkdir(parents=True, exist_ok=True)
        judge_config = {
            "prompt_folder": "sft_judge/prompt",
            "judge": {
                "llm": {
                    "SDK": "OpenAI",
                    "provider": "DeepSeek",
                    "base_url": self.config.agent.llm.base_url,
                    "api_key": self.config.agent.llm.api_key,
                    "model": "deepseek-v3.2",
                    "args": {
                        "temperature": 0.0,
                        "enable_thinking": True,
                        "retry_limit": 3,
                        "timeout": 1800,
                        "stream": False,
                    },
                },
            },
        }
        judge_config = OmegaConf.create(judge_config)
        self.answer_recall_judger = AnswerRecallJudger(config=judge_config)

    async def load_prompt(self) -> Tuple[str, str]:
        prompt_folder = Path(self.config.prompt_folder)
        try:
            async with aiofiles.open(str(prompt_folder / "actor_system.md"), "r", encoding="utf-8") as f:
                actor_system_prompt = await f.read()
            async with aiofiles.open(str(prompt_folder / "actor_user.md"), "r", encoding="utf-8") as f:
                actor_user_prompt = await f.read()
        except Exception as e:
            print(e)
        return actor_system_prompt, actor_user_prompt

    async def init_env_and_agent(self, traj_id: str, data: Question | None = None):
        # tools
        tools = get_tools(self.config.agent.tools)
        # prompts
        actor_system_prompt, actor_user_prompt = await self.load_prompt()
        # llm
        llm = await get_llm(self.config.agent.llm)
        # agent
        if self.config.agent.name == "CursorCloudAgent":
            agent = CursorCloudAgent(
                llm=llm,
                **self.config.agent.args
            )
        elif self.config.agent.name == "Actor":
            agent = Agent(
                llm=llm,
                system_prompt=actor_system_prompt,
                user_prompt=actor_user_prompt,
                tools=tools,
                max_step=self.config.rollout.max_step,
                **self.config.agent.args
            )

        # environment
        if self.config.env.name == "CursorCloud":
            env = None
        elif self.config.env.name == "LocalEnvironment":
            env = LocalEnvironment(
                data=data,
                max_step=self.config.rollout.max_step,
                tool_name=self.config.agent.tools.tool_name,
                **self.config.env
            )
        elif self.config.env.name == "LocalEnvironmentOpenCode":
            env = LocalEnvironmentOpenCode(
                data=data,
                max_step=self.config.rollout.max_step,
                tool_name=self.config.agent.tools.tool_name,
                **self.config.env
            )
        # elif self.config.env.name == "SandboxEnvironment":
        #     env = SandboxEnvironment(
        #         data=data,
        #         max_step=self.config.rollout.max_step,
        #         tool_name=self.config.agent.tools.tool_name,
        #         **self.config.env
        #     )

        # reset
        await agent.reset()
        if not env is None:
            await env.reset()
        return agent, env
    
    async def generate_tasks_from_resume(self, trajectory_save_folder: Path = None):
        datasets = get_datasets(self.config)
        data_list = [data for data in datasets]
        self.data_exists_num = {data.id: 0 for data in data_list}
        tasks = []
        async def read_single_file(file_path: Path, data_exists_num: dict):
            async with aiofiles.open(str(file_path), "r", encoding="utf-8") as f:
                content = await f.read()
            try:
                trajectory = json.loads(content)
            except Exception as e:
                raise Exception(f"{e}: {str(file_path)}")
            question_id = trajectory["question"]["id"]
            useless, info = is_useless_trajectory(trajectory)
            if not useless and question_id in data_exists_num:
                data_exists_num[question_id] += 1
        trajectory_save_folder = trajectory_save_folder if trajectory_save_folder else self.trajectory_save_folder
        read_tasks = [read_single_file(file, self.data_exists_num) for file in trajectory_save_folder.glob("*.json")]
        await asyncio.gather(*read_tasks)
        for data_id in self.data_exists_num:
            if self.config.rollout.n_per_data - self.data_exists_num[data_id]:
                print(f"{data_id}: {self.config.rollout.n_per_data - self.data_exists_num[data_id]}")                
        tasks.extend([self.rollout_trajectory(data) for data in data_list for _ in range(self.config.rollout.n_per_data - self.data_exists_num[data.id])])
        return tasks
    
    async def get_data_pass_num_dict(self):
        datasets = get_datasets(self.config)
        self.data_dict = {data.id: data for data in datasets}
        self.data_pass_num_dict = {data_id: 0 for data_id in self.data_dict}
        
        async def read_json(judge_result_path: Path):
            async with aiofiles.open(str(judge_result_path), "r", encoding="utf-8") as f:
                content = await f.read()
            try:
                judge_result = json.loads(content)
            except Exception as e:
                raise Exception(f"{e}: {str(judge_result_path)}")
            return judge_result

        for judge_result_folder in self.config.rollout.resume_judge_results:
            judge_result_folder = "rollout" / Path(judge_result_folder) / "judge_result"
            if not judge_result_folder.exists():
                continue
            read_tasks = [read_json(judge_result_path) for judge_result_path in judge_result_folder.glob("*.json")]
            judge_results = await asyncio.gather(*read_tasks)
            traj_result_folder = judge_result_folder.parent / "traj_result"
            if traj_result_folder.exists():
                trajectory_folder = traj_result_folder
            else:
                trajectory_folder = judge_result_folder.parent / "trajectory"
            for judge_result in judge_results:
                traj_id = judge_result["traj_id"]
                try:
                    trajectory = await read_json(trajectory_folder / f"{traj_id}.json")
                except Exception as e:
                    continue
                question_id = trajectory["question"]["id"]
                if judge_result["answer_recall"]["recall"] >= self.config.rollout.recall_threshold:
                    self.data_pass_num_dict[question_id] += 1
        
        return self.data_pass_num_dict


    async def generate(self):
        if self.config.rollout.judge_recall:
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
            generate_times = 0
            while True:
                print("=" * 60)
                input("Press Enter to remove error trajectory...")
                await self.remove_error_trajectory()
                await self.remove_and_create_mirror_folder()
                input("Press Enter to generate tasks...")
                tasks = await self.generate_tasks_from_resume()
                print(f"There are {len(tasks)} trajectories to be rollout.")
                input("Press Enter to rollout trajectories...")
                await asyncio.gather(*tasks)
                generate_times += 1
                if generate_times >= self.config.rollout.retime:
                    break
                all_down = await self.remove_error_trajectory()
                if all_down:
                    break
    
    async def judge_trajectory(self, trajectory: Trajectory) -> Dict[str, Any]:
        traj_id = trajectory.traj_id
        try:
            judge_result = await self.answer_recall_judger.judge(trajectory=trajectory, last_result={})
            judge_result = {"answer_recall": judge_result["answer_recall"].model_dump(), "traj_id": traj_id}
        except:
            error_msg = f"Judge trajectory failed:\n{traceback.format_exc()}"
            print(f"[judge][{trajectory.traj_id}] {error_msg}")
            judge_result = {"answer_recall": AnswerRecallResult(judge_failed_reason=error_msg).model_dump(), "traj_id": traj_id}
        judge_result_path = self.judge_result_folder / f"{traj_id}.json"
        async with aiofiles.open(str(judge_result_path), "w", encoding="utf-8") as f:
            await f.write(json.dumps(judge_result, ensure_ascii=False, indent=2))
        if judge_result["answer_recall"]["recall"] >= self.config.rollout.recall_threshold:
            pass_judge_result_path = self.pass_judge_result_folder / f"{traj_id}.json"
            async with aiofiles.open(str(pass_judge_result_path), "w", encoding="utf-8") as f:
                await f.write(json.dumps(judge_result, ensure_ascii=False, indent=2))
        return judge_result

    def _all_judge_rollout_data_terminal(self) -> bool:
        n_per = self.config.rollout.n_per_data
        pass_need = self.config.rollout.pass_num_per_data
        for data_id in self.data_dict:
            if self.data_generate_times[data_id] < n_per and self.data_pass_num_dict[data_id] < pass_need:
                return False
        return True

    async def _schedule_eligible_judge_tasks(self, task_queue: asyncio.Queue) -> int:
        """Enqueue at most one pending task per data id: under n_per_data, under pass_num, and not already queued/running."""
        n_per = self.config.rollout.n_per_data
        pass_need = self.config.rollout.pass_num_per_data
        scheduled = 0
        for data_id in self.data_dict:
            if self.data_generate_times[data_id] >= n_per:
                continue
            if self.data_pass_num_dict[data_id] >= pass_need:
                continue
            if data_id in self._judge_rollout_pipeline_ids:
                continue
            await task_queue.put(self.data_dict[data_id])
            self._judge_rollout_pipeline_ids.add(data_id)
            scheduled += 1
        return scheduled

    async def _maybe_finish_judge_rollout_queue(self, task_queue: asyncio.Queue) -> None:
        if not self._all_judge_rollout_data_terminal():
            return
        if self._judge_rollout_pipeline_ids:
            return
        if task_queue.qsize() > 0:
            return
        async with self._judge_rollout_shutdown_lock:
            if self._judge_rollout_shutdown_sent:
                return
            self._judge_rollout_shutdown_sent = True
            for _ in range(self.config.rollout.parallel_n):
                await task_queue.put(None)

    async def rollout_from_judge_result(self, task_queue: asyncio.Queue) -> None:
        while True:
            async with self.worker_semaphore:
                data = await task_queue.get()
                if data is None:
                    task_queue.task_done()
                    break
                try:
                    self.data_generate_times[data.id] += 1
                    trajectory = await self.rollout_trajectory(data=data)
                    if trajectory:
                        judge_result = await self.judge_trajectory(trajectory=trajectory)
                        if judge_result["answer_recall"]["recall"] >= self.config.rollout.recall_threshold:
                            self.data_pass_num_dict[data.id] += 1
                except Exception:
                    traceback.print_exc()
                finally:
                    self._judge_rollout_pipeline_ids.discard(data.id)
                    await self._schedule_eligible_judge_tasks(task_queue)
                    await self._maybe_finish_judge_rollout_queue(task_queue)
                    task_queue.task_done()

    async def rollout_trajectory(self, data: Question) -> Trajectory:
        # generate trajectory
        trajectory = await self.generate_trajecory(data=data)
        # format trajectory
        formatted_trajectory: Trajectory = await self.format_trajectory(trajectory)
        # save trajectory
        await self.save_trajectory(formatted_trajectory)
        return trajectory

    async def generate_trajecory(self, data: Question) -> Trajectory:
        trajectory_start_time = time.time()
        async with self.semaphore:
            # init trajectory result
            traj_id = uuid.uuid4().hex
            print(f"[rollout][{traj_id}] Start rollout trajectory.")
            trajectory = Trajectory(
                question=data,
                traj_id=traj_id
            )
            
            # agent and env
            try:
                agent, env = await self.init_env_and_agent(traj_id=traj_id, data=data)
            except:
                trajectory.finish_reason = f"Error. Agent or Environment Init Failed\n{traceback.format_exc()}"
                return trajectory
            
            trajectory.tools = agent.tools

            # start
            traj = []
            traj.append(Step(
                role="system",
                content=agent.system_prompt,
                step=0
            ))
            ## question
            question = UserMessage(args={"question": data.question, "workspace": str(env.mirror_repo_workspace_folder)})
            await agent.update_from_environment(observation=question)
            traj.append(Step(
                role="user",
                content=agent.messages[1]["content"],
                step=0
            ))
            ## start loop
            step_num = 0
            while True:
                try:
                    step_num += 1
                    ## agent act
                    start = time.time()
                    agent_output, message = await agent.act()
                    time_cost = time.time() - start
                    traj.append(Step(
                        role="assistant",
                        content=agent_output.llm_output.answer,
                        agent_output=agent_output,
                        step=step_num,
                        time_cost=time_cost
                    ))
                    if not agent_output.request_succeed:
                        if "Range of input length" in agent_output.request_failed_reason:
                            trajectory.finish_reason = "MAX_LENGTH_ERROR"
                        elif "Range of max_tokens" in agent_output.request_failed_reason:
                            trajectory.finish_reason = "MAX_TOKENS_ERROR"
                        else:
                            trajectory.finish_reason = "REQUESTS_ERROR"
                        break
                    if not agent_output.parse_answer_succeed:
                        trajectory.finish_reason = "PARSE_ANSWER_ERROR"
                        break
                    if not agent_output.parse_tools_succeed:                # 轨迹中是否可以包含无法解析的tools
                        if not self.config.rollout.tool_error_tolerate:
                            trajectory.finish_reason = "PARSE_TOOLS_ERROR"
                            break
                    if "<tool>" in agent_output.llm_output.answer or "</tool>" in agent_output.llm_output.answer:
                        trajectory.finish_reason = "TOOL_CALL_FORMAT_ERROR"
                        break
                    ## update from agent, add agent output to messages list
                    if message:
                        # if hasattr(message, "reasoning_content") and not isinstance(message.reasoning_content, str):
                        #     trajectory.finish_reason = f"REASONING_CONTENT_TYPE_ERROR: {type(message.reasoning_content)}"
                        #     break
                        # if hasattr(message, "content") and not isinstance(message.content, str):
                        #     trajectory.finish_reason = f"CONTENT_TYPE_ERROR: {type(message.content)}"
                        #     break
                        await agent.update_from_response(message=message)
                    ## environment step
                    start = time.time()
                    env_output, extra = await env.step(agent_output=agent_output)
                    time_cost = time.time() - start
                    if env.done:
                        if extra:
                            trajectory.extra.update(extra)
                        trajectory.finish_reason = "ENV_DONE"
                        break
                    ## update agent state from environment
                    await agent.update_from_environment(observation=env_output)
                    traj.append(Step(
                        role="tool",
                        env_output=env_output,
                        step=step_num,
                        time_cost=time_cost
                    ))
                    if step_num >= self.config.rollout.max_step:
                        trajectory.finish_reason = "MAX_STEPS"          # 超出了长度，在第max_step次仍然调用工具没有回答问题
                        break
                except Exception as e:
                    trajectory.finish_reason = f"ERROR\n{e}"
                    break
            print(f"[rollout][{traj_id}] Rollout trajectory done.")
            if isinstance(env, LocalEnvironment):
                await env.close()
            trajectory.traj = traj
            trajectory.time_cost = time.time() - trajectory_start_time
            return trajectory

    async def format_trajectory(self, trajectory: Trajectory) -> Trajectory:
        if not trajectory:
            return trajectory
        else:
            return trajectory

    async def save_trajectory(self, trajectory: Trajectory):
        if not trajectory:
            return
        save_path = self.trajectory_save_folder / f"{str(trajectory.traj_id)}.json"
        async with aiofiles.open(str(save_path), "w", encoding="utf-8") as f:
            await f.write(trajectory.model_dump_json(indent=2, ensure_ascii=False))
    
    async def remove_and_create_mirror_folder(self):
        mirror_folder = Path(self.config.env.mirror_folder).resolve()
        if mirror_folder.exists():
            shutil.rmtree(str(mirror_folder))
            print(f"remove old mirror {str(mirror_folder)}")
        mirror_folder.mkdir(parents=True, exist_ok=True)
    
    async def remove_error_trajectory(self) -> bool:
        all_down = True
        for trajectory_path in self.trajectory_save_folder.glob("*.json"):
            with open(str(trajectory_path), "r", encoding="utf-8") as f:
                try:
                    trajectory = json.load(f)
                    useless, info = is_useless_trajectory(trajectory)
                    if useless:
                        trajectory_path.unlink()
                        print(info)
                        all_down = False
                except Exception as e:
                    trajectory_path.unlink()
                    print(f"remove {trajectory_path.name} cuase {e}")
        return all_down