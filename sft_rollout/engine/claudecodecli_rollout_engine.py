import json
import asyncio

from .cli_rollout_engine import CLIRolloutEngine
from ..type import Question, Trajectory, Step, ToolCall, ToolResult, AgentOutput, LLMOutput, EnvOutput
from openai.types.chat.chat_completion_message_tool_call import ChatCompletionMessageFunctionToolCall

from typing import Dict, List


class ClaudeCodeCLIRolloutEngine(CLIRolloutEngine):

    async def transform_litellm_trajectory(self, litellm_trajectory: Dict, semaphore: asyncio.Semaphore):
        
        def list2str(content: str | List[Dict]):
            if isinstance(content, str):
                return content
            elif isinstance(content, List):
                text_content = [item["text"] if item["type"] == "text" else "" for item in content]
                return "".join(text_content)
        
        async with semaphore:
        
            # tools
            litellm_tools = litellm_trajectory["tools"]
            # messages
            litellm_messages = litellm_trajectory["messages"]
            ## process content
            for message in litellm_messages:
                if "content" in message:
                    message["content"] = list2str(message["content"])
            # traj_id
            traj_id = litellm_trajectory["traj_id"]
            # question
            user_content = litellm_messages[1]["content"]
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
                        content=message["content"]
                    )
                elif message["role"] == "user":
                    step = Step(
                        step=0,
                        role=message["role"],
                        content=message["content"]
                    )
                elif message["role"] == "assistant":
                    step_num += 1
                    step = Step(
                        step=step_num,
                        role=message["role"],
                        content=message["content"],
                        agent_output=AgentOutput(
                            llm_output=LLMOutput(
                                think=message["reasoning_content"] if "reasoning_content" in message and message["reasoning_content"] else "",
                                answer=message["content"],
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
                elif message["role"] == "tool":
                    tool_index = index + 1
                    while litellm_messages[tool_index]["role"] == "tool":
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
                                    tool_result=tool_message["content"],
                                    succeed=True
                                ) for tool_call, tool_message in zip(tool_calls, tool_messages)
                            ],
                            succeed=True
                        )
                    )
                traj.append(step)
                index += 1
                while index < len(litellm_messages) and litellm_messages[index]["role"] == litellm_messages[index-1]["role"]:
                    index += 1
            
            trajectory = Trajectory(
                question=question if question else Question(),
                tools=litellm_tools,
                traj=traj,
                finish_reason="ENV_DONE",
                traj_id=traj_id,
            )
        
            with open(self.trajectory_save_folder / f"{traj_id}.json", "w", encoding="utf-8") as f:
                json.dump(trajectory.model_dump(), f, indent=2, ensure_ascii=False)