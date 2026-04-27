import json
import asyncio

from .combiner import Combiner
from .cli_rollout_engine import CLIRolloutEngine
from ..type import Question, Trajectory, Step, ToolCall, ToolResult, AgentOutput, LLMOutput, EnvOutput
from openai.types.chat.chat_completion_message_tool_call import ChatCompletionMessageFunctionToolCall

from typing import Dict, List

COMPACTION_PROMPT = "Provide a detailed prompt for continuing our conversation above"

class OpenCodeCombiner(Combiner):

    def find_subagent_trajectory(self, subagent_prompt: str, traj_id: str) -> Dict:
        for trajectory in self.litellm_trajectories:
            if trajectory["traj_id"] == traj_id:
                continue
            messages = trajectory.get("messages", [])
            for message in messages:
                if message["role"] == "user":
                    user_content = message.get("content", None)
                    if isinstance(user_content, str) and subagent_prompt in user_content:
                        return trajectory
                    if isinstance(user_content, list):
                        for content_block in user_content:
                            if content_block["type"] == "text" and subagent_prompt in content_block["text"]:
                                return trajectory
        return None
    
    def find_compaction_trajectory(self, compaction_prompt: str, traj_id: str) -> Dict:
        for trajectory in self.litellm_trajectories:
            if trajectory["traj_id"] == traj_id:
                continue
            messages = trajectory.get("messages", [])
            for message in messages:
                content = message.get("content", None)
                if isinstance(content, str) and compaction_prompt in content:
                    return trajectory
                if isinstance(content, list):
                    for content_block in content:
                        if content_block["type"] == "text" and compaction_prompt in content_block["text"]:
                            return trajectory
        return None

    def find_relevant_litellm_trajectoy(self, litellm_trajectory: Dict, relevant_trajectory_id_list: List[str]):
        # 找 subagent 的轨迹
        for message in litellm_trajectory["messages"]:
            if message["role"] == "assistant":
                tool_calls = message.get("tool_calls", [])
                for tool_call in tool_calls:
                    if tool_call["function"]["name"] == "task":
                        try:
                            task_arguments = json.loads(tool_call["function"]["arguments"])
                            subagent_prompt = task_arguments["prompt"]
                            subagent_trajectory = self.find_subagent_trajectory(subagent_prompt, litellm_trajectory["traj_id"])
                            if subagent_trajectory:
                                relevant_trajectory_id_list.append(subagent_trajectory["traj_id"])
                                self.find_relevant_litellm_trajectoy(subagent_trajectory, relevant_trajectory_id_list)
                        except Exception as e:
                            pass
        # 该轨迹是 compaction 之前的轨迹
        messages = litellm_trajectory["messages"]
        for index in range(len(messages) - 1, -1, -1):
            if messages[index]["role"] == "user":
                content = messages[index]["content"]
                if isinstance(content, str) and COMPACTION_PROMPT in content:
                    compaction_trajectory = self.find_compaction_trajectory(
                        messages[index+1]["content"] if isinstance(messages[index+1]["content"], str) \
                            else messages[index+1]["content"][0]["text"], litellm_trajectory["traj_id"]
                    )
                    if compaction_trajectory:
                        relevant_trajectory_id_list.append(compaction_trajectory["traj_id"])
                        self.find_relevant_litellm_trajectoy(compaction_trajectory, relevant_trajectory_id_list)
        return relevant_trajectory_id_list

            

class OpenCodeCLIRolloutEngine(CLIRolloutEngine):

    def __init__(self, config):
        super().__init__(config)

    async def transform_litellm_trajectory(self, litellm_trajectory: Dict, semaphore: asyncio.Semaphore):

        def content2str(content: List[Dict] | str) -> str:
            if isinstance(content, str):
                return content
            content_str = ""
            for content_block in content:
                if content_block["type"] == "text":
                    content_str += content_block["text"]
            return content_str  
        
        async with semaphore:
            
            # tools
            litellm_tools = litellm_trajectory["tools"]
            # messages
            litellm_messages = litellm_trajectory["messages"]
            # traj_id
            traj_id = litellm_trajectory["traj_id"]
            # question
            user_content = litellm_messages[1]["content"][0]["text"] if isinstance(litellm_messages[1]["content"], list) else litellm_messages[1]["content"]
            finded = False
            for question in self.data_map.keys():
                if question in user_content:
                    finded = True
                    break
            
            question = self.data_map[question] if finded else None
            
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
        
            with open(self.trajectory_save_folder / f"{traj_id}.json", "w", encoding="utf-8") as f:
                json.dump(trajectory.model_dump(), f, indent=2, ensure_ascii=False)
    
    async def format_cli_result(self, data: Question, result: str) -> Trajectory:
        result_lines = result.split("\n")
        index = len(result_lines) - 1
        answer = None
        while index >= 0:
            if result_lines[index]:
                try:
                    step = json.loads(result_lines[index])
                    if step["type"] == "text":
                        answer = step["part"]["text"]
                        break
                except Exception as e:
                    pass
            index -= 1
        if not answer:
            with open(f"temp/{data.id}.json", "w", encoding="utf-8") as f:
                f.write(result)
            return None
        
        for temp_traj_path in self.trajectory_temp_save_folder.glob("*.json"):
            with open(str(temp_traj_path), "r", encoding="utf-8") as f:
                try:
                    temp_traj = json.load(f)
                    if answer in temp_traj["messages"][-1]["content"]:
                        trajectory = await self.generate_trajectory_only_last_step(data, answer, temp_traj)
                        return trajectory
                except Exception as e:
                    pass
        
        return None
    
    async def generate_trajectory_only_last_step(self, data: Question, answer: str, temp_traj: Dict) -> Trajectory:
        traj_id = temp_traj["traj_id"]
        trajectory = Trajectory(
            question=data,
            traj_id=traj_id,
            finish_reason="ENV_DONE",
        )
        last_step = Step(
            role="assistant",
            content=answer,
        )
        trajectory.traj.append(last_step)
        return trajectory