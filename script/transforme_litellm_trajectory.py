import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import asyncio
import json
from pathlib import Path
from omegaconf import OmegaConf
from sft_rollout.datasets import get_datasets
from sft_rollout.type import Question, Trajectory, Step, ToolCall, ToolResult, AgentOutput, LLMOutput, EnvOutput
from litellm2traj_temp import get_tasks
from openai.types.chat.chat_completion_message_tool_call import ChatCompletionMessageFunctionToolCall

from typing import Dict, List

rollout_name_list = [
    "task-dir-run-6857"
]

datasets_config = {
    "datasets": {
        "name": "langcodebench",
        "path": "datasets/langcodebench",
        "split": "train",
        "args": {
            "version": ["deepcodebench", "v1"],
            "repo": "all",
            "max_num": -1,
            "down_sample": False
        }
    }
}
datasets_config = OmegaConf.create(datasets_config)
datasets = get_datasets(datasets_config)
data_map = {data.question: data for data in datasets}

task_bundles_folder = Path("task-dir-run-6857/task_bundles")
data_map = get_tasks(task_bundles_folder)

async def transform_litellm_trajectory(litellm_trajectory: Dict, data_map: Dict[str, Question] = data_map) -> Trajectory:
    def content2str(content: List[Dict] | str) -> str:
        if isinstance(content, str):
            return content
        content_str = ""
        for content_block in content:
            if content_block["type"] == "text":
                content_str += content_block["text"]
        return content_str
    
    # tools
    litellm_tools = litellm_trajectory["tools"]
    # messages
    litellm_messages = litellm_trajectory["messages"]
    # traj_id
    traj_id = litellm_trajectory["traj_id"]
    # question
    user_content = litellm_messages[1]["content"][0]["text"] if isinstance(litellm_messages[1]["content"], list) else litellm_messages[1]["content"]
    finded = False
    for question in data_map.keys():
        if question in user_content:
            finded = True
            break
    
    question = data_map[question] if finded else None
    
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
    )

    return trajectory

async def transform_litellm_trajectories(data_map: Dict[str, Question] = data_map):
    print(f"Start transform litellm trajectory.")
    
    for rollout_name in rollout_name_list:
        litellm_trajectory_folder = Path("rollout") / rollout_name / "traj_temp"
        trajectory_folder = Path("rollout") / rollout_name / "trajectory"
        trajectory_folder.mkdir(parents=True, exist_ok=True)
        for litellm_trajectory_path in litellm_trajectory_folder.glob("*.json"):
            trajectory_path = trajectory_folder / litellm_trajectory_path.name
            if trajectory_path.exists():
                continue
            with open(litellm_trajectory_path, "r", encoding="utf-8") as f:
                litellm_trajectory = json.load(f)
            try:
                trajectory = await transform_litellm_trajectory(litellm_trajectory, data_map=data_map)
            except Exception as e:
                print(f"Error transform litellm trajectory {litellm_trajectory_path}: {e}")
                continue
            with open(trajectory_path, "w", encoding="utf-8") as f:
                json.dump(trajectory.model_dump(), f, indent=2, ensure_ascii=False)
    print(f"Transform litellm trajectory done.")

if __name__ == "__main__":
    asyncio.run(transform_litellm_trajectories())