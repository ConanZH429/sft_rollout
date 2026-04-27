from pydantic import BaseModel, Field
from .agent_output import ToolCall
from typing import Dict, List

class ToolResult(BaseModel):
    cmd: str = Field(default="", description="运行的命令")
    tool_call: ToolCall | str | None = Field(default=None)
    tool_result: str = Field(default="", description="工具调用结果")
    time: float = Field(default=.0, description="工具运行时间")
    succeed: bool = Field(default=False, description="工具是否成功运行（运行时错误不算失败）")
    failed_reason: str = Field(default="", description="工具运行失败原因")

class UserMessage(BaseModel):
    prompt_template: str = Field(default="", description="user prompt template")
    args: Dict = Field(default={}, description="user prompt中占位符对应的值")

class EnvOutput(BaseModel):
    tool_results: List[ToolResult] = Field(default=[], description="工具运行的结果")
    time: float = Field(default=0.0)
    trajectory_id: str = Field(default="")
    succeed: bool = Field(default=False, description="环境是否运行成功")
    failed_reason: str = Field(default="", description="环境运行失败原因")