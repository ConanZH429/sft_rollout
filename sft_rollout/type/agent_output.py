from openai.types.chat import ChatCompletionMessage
from openai.types.chat.chat_completion_message_tool_call import ChatCompletionMessageFunctionToolCall
from pydantic import BaseModel, Field, ConfigDict

from typing import Dict, List, Any

class ToolCall(BaseModel):
    tool_id: str = Field(description="工具调用id")
    name: str = Field(description="工具名称")
    arguments: Dict[str, Any] | str = Field(default={}, description="工具参数")

class LLMOutput(BaseModel):
    model_config = ConfigDict(extra='allow')
    response: str = Field(default="", description="模型原始回复（包括think和content）")
    think: str = Field(default="", description="思考过程")
    answer: str = Field(default="", description="模型回答")
    tool_calls: List[ChatCompletionMessageFunctionToolCall] = Field(default=[], description="模型调用工具")
    usage: Dict = Field(default={}, description="模型token用量")

class AgentOutput(BaseModel):
    llm_output: LLMOutput | None = Field(default=None, desciption="LLM输出")
    parsed_answer: Any = Field(default=None, description="answer的解析值")
    tool_calls: List[ToolCall] = Field(default=[], desciption="解析后的toolcall")
    request_succeed: bool = Field(default=False, description="是否请求成功")
    request_failed_reason: str = Field(default="", description="请求失败原因")
    parse_tools_succeed: bool = Field(default=False, description="解析toolcall是否成功")
    parse_answer_succeed: bool = Field(default=False, description="是否成功解析模型answer中需要解析的内容")
    parse_answer_failed_reason: str = Field(default="", description="解析失败原因")