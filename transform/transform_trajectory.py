import os
import sys

PROJECT_ROOT = "/data/cwm_data/codeqa/sft_rollout"
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import json
import concurrent.futures
from tqdm import tqdm
from pathlib import Path
from openai.types.chat.chat_completion_message_tool_call import ChatCompletionMessageFunctionToolCall

from .io import load_json_from_gz
from .task_map import get_task_name
from sft_rollout.type import Trajectory, Question, Step, AgentOutput, LLMOutput, ToolCall, ToolResult, EnvOutput, trajectory

from typing import Dict, List, Any, Literal, Tuple

TempTrajectory = Dict[str, Any]
TaskName = str
TaskDir = str
TaskBatchDir = str
TaskBatchTempTrajectories = Dict[TaskDir, List[TempTrajectory]]
TaskBatchesTempTrajectories = Dict[TaskBatchDir, TaskBatchTempTrajectories]
TaskBatchTrajectories = Dict[TaskDir, List[Trajectory]]
TaskBatchesTrajectories = Dict[TaskBatchDir, TaskBatchTrajectories]

MAIN_TRAJECTORY_SYSTEM_PROMPT_PART = "You are opencode, an interactive CLI tool" 

def extract_litellm_trajectory(litellm_json: Dict) -> TempTrajectory:
    complete_input_dict = litellm_json["kwargs"]["additional_args"]["complete_input_dict"]

    # transform tools
    tools = complete_input_dict["tools"]
    
    # assistant message
    assistant_message = litellm_json["response_obj"]["choices"][0]["message"]
    if "tool_calls" in assistant_message and not assistant_message["tool_calls"]:
        del assistant_message["tool_calls"]
    if "function_call" in assistant_message:
        del assistant_message["function_call"]
    
    # messages
    messages = complete_input_dict["messages"]

    messages = [*messages, assistant_message]

    # traj id
    traj_id = litellm_json["response_obj"]["id"]
     
    return {
        "tools": tools,
        "messages": messages,
        "traj_id": traj_id,
        "usage": litellm_json["response_obj"]["usage"]
    }

def get_trajectory_identif_with_tool_id(temp_trajectory: TempTrajectory) -> str:
    tool_id_identif = ""
    for message in temp_trajectory["messages"]:
        if message["role"] == "tool":
            tool_id_identif += message["tool_call_id"][-10:] + "-"
    return tool_id_identif

def is_finished_trajectory(temp_trajectory: TempTrajectory) -> bool:
    if temp_trajectory["messages"][-1]["role"] != "assistant":
        return False
    last_assistant_message = temp_trajectory["messages"][-1]
    if "tool_calls" in last_assistant_message:
        return False
    return True

def get_slow_remain(temp_trajectories: List[TempTrajectory], remain: List[bool]) -> List[bool]:
    for i in range(len(temp_trajectories)):
        if not remain[i]:
            continue
        for message in temp_trajectories[i]["messages"]:
            if message["role"] == "assistant":
                if "reasoning_content" not in message:
                    remain[i] = False
                elif not message["reasoning_content"]:
                    remain[i] = False
    return remain

def get_fast_remain(temp_trajectories: List[TempTrajectory], remain: List[bool]) -> List[bool]:
    for i in range(len(temp_trajectories)):
        if not remain[i]:
            continue
        for message in temp_trajectories[i]["messages"]:
            if message["role"] == "assistant":
                if "reasoning_content" in message and message["reasoning_content"]:
                    remain[i] = False
    return remain

def filter_temp_trajectory(temp_trajectories: List[TempTrajectory], think_type: Literal["slow", "fast", None] = None) -> List[TempTrajectory]:
    temp_trajectories = sorted(temp_trajectories, key=lambda x: len(x["messages"]))
    for temp_trajectory in temp_trajectories:
        temp_trajectory["tool_id_identif"] = get_trajectory_identif_with_tool_id(temp_trajectory)
    remain = [True] * len(temp_trajectories)
    # 先标记不是最后一条轨迹的为False
    for i in range(len(temp_trajectories)):
        if not is_finished_trajectory(temp_trajectories[i]):
            remain[i] = False
    # 从后往前（长轨迹在后面），标记前面的子轨迹
    i = len(temp_trajectories) - 1
    for i in range(len(temp_trajectories) - 1, -1, -1):
        if not remain[i]:
            continue
        trajectory_identif = temp_trajectories[i]["tool_id_identif"]
        for j in range(i):
            if not remain[j]:
                continue
            pre_trajectory_identif = temp_trajectories[j]["tool_id_identif"]
            if pre_trajectory_identif in trajectory_identif:
                remain[j] = False
    # 是否提前过滤快思考或慢思考
    if think_type == "slow":
        remain = get_slow_remain(temp_trajectories, remain)
    elif think_type == "fast":
        remain = get_fast_remain(temp_trajectories, remain)
    return [temp_trajectories[i] for i in range(len(temp_trajectories)) if remain[i]]

def is_main_trajectory(temp_trajectory: TempTrajectory) -> bool:
    if temp_trajectory["messages"][0]["role"] == "system":
        if MAIN_TRAJECTORY_SYSTEM_PROMPT_PART in temp_trajectory["messages"][0]["content"]:
            return True
    return False

def mark_main_sub_trajectory(temp_trajectories: List[TempTrajectory]) -> List[TempTrajectory]:
    for temp_trajectory in temp_trajectories:
        temp_trajectory["is_main_trajectory"] = is_main_trajectory(temp_trajectory)
    return temp_trajectories

def match_task(temp_trajectories: List[TempTrajectory], task_name: str, task: Question) -> List[TempTrajectory]:
    for temp_trajectory in temp_trajectories:
        if temp_trajectory["is_main_trajectory"]:
            temp_trajectory["question"] = task.model_dump()
        temp_trajectory["task_name"] = task_name
    return temp_trajectories

def get_task_temp_trajectories(task_dir: Path, task_map: Dict[str, Question], think_type: Literal["slow", "fast", None] = None) -> List[TempTrajectory]:
    for traj_dir in task_dir.glob("*"):     # 下面还有一层目录
        if traj_dir.is_dir():
            task_name = get_task_name(traj_dir)
            if task_name not in task_map:
                return []                   # 没有找到对应的task，返回空列表
            litellm_dir = traj_dir / "litellm"
            
            success_gz_files = [
                litellm_gz_file
                for litellm_gz_file in litellm_dir.glob("*.gz")
                if "success" in litellm_gz_file.name
            ]

            def load_and_extract(litellm_gz_file: Path) -> TempTrajectory:
                litellm_json = load_json_from_gz(litellm_gz_file)
                return extract_litellm_trajectory(litellm_json)

            # gz 读取和 json 解析是 I/O + CPU 混合开销，并发读取可显著减少等待时间。
            max_workers = min(32, len(success_gz_files)) or 1
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                temp_trajectories = list(executor.map(load_and_extract, success_gz_files))

            temp_trajectories = filter_temp_trajectory(temp_trajectories, think_type=think_type)
            temp_trajectories = mark_main_sub_trajectory(temp_trajectories)
            temp_trajectories = match_task(temp_trajectories, task_name, task_map[task_name])
            return temp_trajectories

def get_task_batch_temp_trajectories(task_batch_dir: Path, task_map: Dict[str, Question], think_type: Literal["slow", "fast", None] = None) -> TaskBatchTempTrajectories:
    task_batch_temp_trajectories = {}
    agent_runs_dir = task_batch_dir / "agent_runs"
    task_dirs = [task_dir for task_dir in agent_runs_dir.glob("*") if task_dir.is_dir()]

    def process_task_dir(task_dir):
        temp_trajectories = get_task_temp_trajectories(task_dir, task_map, think_type=think_type)
        for temp_trajectory in temp_trajectories:
            temp_trajectory["task_dir"] = task_dir.name
        return (task_dir.name, temp_trajectories)

    max_workers = min(64, len(task_dirs)) or 1
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(process_task_dir, task_dir) for task_dir in task_dirs]
        for future in tqdm(
            concurrent.futures.as_completed(futures),
            total=len(futures),
            desc=f"Processing tasks ({task_batch_dir.name})",
            position=1,
            leave=False,
        ):
            task_dir_name, temp_trajectories = future.result()
            task_batch_temp_trajectories[task_dir_name] = temp_trajectories

    # 赋值task_batch_dir
    for temp_trajectories in task_batch_temp_trajectories.values():
        for temp_trajectory in temp_trajectories:
            temp_trajectory["task_batch_dir"] = task_batch_dir.name

    return task_batch_temp_trajectories

def get_task_batches_temp_trajectories(task_batches_dir: Path, task_map: Dict[str, Question], think_type: Literal["slow", "fast", None] = None) -> Tuple[TaskBatchesTempTrajectories, List[List[str]], Dict[str, Dict[str, int]]]:
    task_batches_temp_trajectories = {}
    task_batch_dirs = [d for d in task_batches_dir.glob("*") if d.is_dir() and d.name != "trajectory" and d.name != "judge_result" and d.name != "filter_result"]
    pbar = tqdm(task_batch_dirs, desc=f"Processing Task Batches {task_batches_dir.name}", position=0)
    relevant_trajectory = []
    usage_dict = {}
    for task_batch_dir in pbar:
        pbar.set_postfix_str(f"Processing: {task_batch_dir.name}")
        task_batch_temp_trajectories = get_task_batch_temp_trajectories(
            task_batch_dir, task_map, think_type=think_type
        )
        task_batches_temp_trajectories[task_batch_dir.name] = task_batch_temp_trajectories
        for temp_trajectories in task_batch_temp_trajectories.values():
            if temp_trajectories:
                relevant_trajectory.append(
                    [temp_trajectory["traj_id"] for temp_trajectory in temp_trajectories]
                )
        usage_dict[task_batch_dir.name] = {}
        for temp_trajectories in task_batch_temp_trajectories.values():
            for temp_trajectory in temp_trajectories:
                usage_dict[task_batch_dir.name][temp_trajectory["traj_id"]] = temp_trajectory["usage"]["total_tokens"] if "total_tokens" in temp_trajectory["usage"] else 0
    return task_batches_temp_trajectories, relevant_trajectory, usage_dict

def transform_temp_trajectory2trajectory(temp_trajectory: TempTrajectory) -> Trajectory:
    def content2str(content: List[Dict] | str) -> str:
        if isinstance(content, str):
            return content
        content_str = ""
        for content_block in content:
            if content_block["type"] == "text":
                content_str += content_block["text"]
        return content_str
    
    # tools
    litellm_tools = temp_trajectory["tools"]
    # messages
    litellm_messages = temp_trajectory["messages"]
    # traj_id
    traj_id = temp_trajectory["traj_id"]
    # question
    question = temp_trajectory["question"] if "question" in temp_trajectory else None
    
    traj: List[Step] = []
    step_num = 0
    index = 0
    while index < len(litellm_messages):
        message = litellm_messages[index]
        if message["role"] == "system":
            step = Step(
                step=0,
                role=message["role"],
                content=content2str(message["content"])
            )
            index += 1
        elif message["role"] == "user":
            step = Step(
                step=0,
                role=message["role"],
                content=content2str(message["content"])
            )
            index += 1
        elif message["role"] == "assistant":
            step_num += 1
            step = Step(
                step=step_num,
                role=message["role"],
                content=content2str(message["content"]),
                agent_output=AgentOutput(
                    llm_output=LLMOutput(
                        think=message["reasoning_content"] if "reasoning_content" in message and message["reasoning_content"] else "",
                        answer=content2str(message["content"]),
                        tool_calls=[
                            ChatCompletionMessageFunctionToolCall.model_validate(tool_call)
                            for tool_call in message["tool_calls"]
                        ] if "tool_calls" in message and message["tool_calls"] else [],
                    ),
                    tool_calls=[
                        ToolCall(
                            tool_id=tool_call["id"],
                            name=tool_call["function"]["name"],
                            arguments=json.loads(tool_call["function"]["arguments"])
                        ) for tool_call in message["tool_calls"]
                    ] if "tool_calls" in message and message["tool_calls"] else [],
                    request_succeed=True,
                    parse_tools_succeed=True,
                    parse_answer_succeed=True
                )
            )
            index += 1
        elif message["role"] == "tool":
            tool_index = index + 1
            while tool_index < len(litellm_messages) and litellm_messages[tool_index]["role"] == "tool":
                tool_index += 1
            tool_messages = litellm_messages[index:tool_index]
            tool_calls: List[ToolCall] = traj[-1].agent_output.tool_calls
            step = Step(
                step=step_num,
                role="tool",
                env_output=EnvOutput(
                    tool_results=[
                        ToolResult(
                            tool_call=tool_call,
                            tool_result=content2str(tool_message["content"]),
                            succeed=True
                        ) for tool_call, tool_message in zip(tool_calls, tool_messages)
                    ],
                    succeed=True
                )
            )
            index = tool_index
        traj.append(step)
    
    trajectory = Trajectory(
        question=question if question else Question(),
        tools=litellm_tools,
        traj=traj,
        finish_reason="ENV_DONE",
        traj_id=traj_id,
        usage=temp_trajectory["usage"],
        is_main_trajectory=temp_trajectory["is_main_trajectory"],
        task_name=temp_trajectory["task_name"],
        task_batch_dir=temp_trajectory["task_batch_dir"],
        task_dir=temp_trajectory["task_dir"],
    )

    return trajectory

def transform_task_temp_trajectories2trajectories(temp_trajectories: List[TempTrajectory]) -> List[Trajectory]:
    return list(map(transform_temp_trajectory2trajectory, temp_trajectories))

def transform_task_batch_temp_trajectories2trajectories(task_batch_temp_trajectories: TaskBatchTempTrajectories) -> TaskBatchTrajectories:
    task_batch_trajectories = {}

    def process_task(task_tuple):
        task_dir, temp_trajectories = task_tuple
        return task_dir, transform_task_temp_trajectories2trajectories(temp_trajectories)

    max_workers = min(64, len(task_batch_temp_trajectories)) or 1
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        results = list(executor.map(process_task, task_batch_temp_trajectories.items()))
        for task_dir, trajectories in results:
            task_batch_trajectories[task_dir] = trajectories

    return task_batch_trajectories

def transform_task_batches_temp_trajectories2trajectories(task_batches_temp_trajectories: TaskBatchesTempTrajectories) -> TaskBatchesTrajectories:
    task_batches_trajectories = {}
    items = list(task_batches_temp_trajectories.items())
    with tqdm(total=len(items), desc="Transforming Task Batches Temp Trajectory to Trajectory") as pbar:
        for task_batch_dir, task_batch_temp_trajectories in items:
            pbar.set_postfix_str(f"Transforming ({task_batch_dir})")
            task_batches_trajectories[task_batch_dir] = transform_task_batch_temp_trajectories2trajectories(task_batch_temp_trajectories)
            pbar.update(1)
    return task_batches_trajectories