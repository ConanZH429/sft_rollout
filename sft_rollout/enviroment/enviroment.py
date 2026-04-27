import os
import asyncio
import uuid
import time
import shlex
import json
from ..type import AgentOutput, Question, EnvOutput, ToolResult, ToolCall
from typing import List, Dict, Tuple


class Environment:
    def __init__(
        self,
        data: Question,
        **kwargs
    ):
        self.done: bool | None = None
        self.repo = data.repo
        self.repo_name = self.repo
        self.base_commit = data.base_commit
        self.trajectory_id: str | None = None
        self.step_num = 0
        self.max_step = kwargs.get("max_step", 30)
    
    async def reset(self):
        self.done = False
        self.step_num = 0
        self.trajectory_id = uuid.uuid4().hex
    
    async def upload_tools(self, tool_files: Dict):
        pass
    
    async def step(self, agent_output: AgentOutput) -> Tuple[EnvOutput, Dict]:
        self.step_num += 1
        if self.done:
            return EnvOutput(
                message="[environment] Trajectory has already finished.",
                trajectory_id=self.trajectory_id,
                succeed=False,
            ), {}
        
        if not agent_output.tool_calls:
            self.done = True
            return EnvOutput(
                message="[environment] Received empty tool calls. Assistant has answered the question.",
                trajectory_id=self.trajectory_id,
                succeed=True,
            ), {}
        
        start = time.time()
        # tasks = [self.run_tool(tool_call) for tool_call in agent_output.tool_calls]
        # tool_call_results: List[ToolResult] = await asyncio.gather(*tasks)
        tool_call_results: List[ToolResult] = []
        for tool_call in agent_output.tool_calls:
            tool_call_result = await self.run_tool(tool_call)
            tool_call_results.append(tool_call_result)
        time_cost = time.time() - start
        env_output: EnvOutput = await self.format_env_output(tool_call_results)
        env_output.time = time_cost
        return env_output, {}
    
    async def run_tool(self, tool_call: ToolCall) -> ToolResult:
        if isinstance(tool_call.arguments, str):
            stderr = '\n'.join([
                "Arguments parsing error: Tool call arguments must be a valid JSON string.",
                "Error details:",
                tool_call.arguments
            ])
            tool_result = await self.format_tool_result(stdout=None, stderr=stderr)
            print(f"[run tool][{tool_call.name}]\n{tool_result}")
            return ToolResult(
                tool_call=tool_call,
                tool_result=tool_result,
                succeed=True
            )
        else:
            return await self.custom_run_tool(tool_call)
    
    async def custom_run_tool(self, tool_call: ToolCall) -> str:
        raise NotImplementedError("You must override the function `custom_run_tool`")
    
    async def format_tool_result(self, stdout: str, stderr: str):
        if stdout and stderr:
            result = "\n".join([stdout, stderr])
        else:
            result = stdout or stderr
        if self.step_num < self.max_step - 1:
            return result + f"\n\nThere are {self.max_step - self.step_num} steps remaining."
        else:
            return result + f"\n\nYou have only one step left to answer the user's question. Now answer the question exclusively based on your search results and do not use any tools further. If no information relevant to the question was found, explicitly that 'no relevant information was found' and under no circumstances make any inferences. You **must** either answer the question or state that you have not found the answer."
    
    async def format_env_output(self, tool_call_results: List[ToolResult]):
        failed_tool_call = []
        for tool_call_result in tool_call_results:
            if not tool_call_result.succeed:
                failed_tool_call.append(f"[tool call][{tool_call_result.tool_call.name}] {tool_call_result.failed_reason}")
        failed_reason = "\n".join(failed_tool_call)
        if failed_reason:
            return EnvOutput(
                tool_results=tool_call_results,
                message="[environment] Some tools execute failed.",
                trajectory_id=self.trajectory_id,
                succeed=False,
                failed_reason=failed_reason,
            )
        
        return EnvOutput(
            tool_results=tool_call_results,
            trajectory_id=self.trajectory_id,
            succeed=True,
            message="[environment] All tool execute succeed."
        )
    
