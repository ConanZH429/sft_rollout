import traceback
import json
from asyncio import Semaphore
from json_repair import repair_json
from openai.types.chat import ChatCompletionMessage
from ..llm import LLM
from ..type import UserMessage, AgentOutput, LLMOutput, EnvOutput, ToolCall

from typing import Dict, List, Union, Tuple, Any


def parse_json_with_detailed_error(json_str: str):
    """
    Parse JSON string with detailed error message if the format is invalid.
    :param json_str: The JSON string to be parsed.
    :return: Parsed dict/list if success, detailed error string if failed.
    """
    try:
        # Attempt to parse the JSON string
        return json.loads(json_str)
    except json.JSONDecodeError as e:
        # Extract core error information from JSONDecodeError
        error_msg = e.msg
        error_line = e.lineno
        error_col = e.colno
        error_pos = e.pos
        
        # Format detailed error message (English only, no emojis)
        detailed_error = f"""Error reason: {error_msg}
Error position: Line {error_line}, Column {error_col} (Absolute position in string: {error_pos})
Relevant JSON snippet with error marker [ERROR:]:
{_get_json_error_snippet(json_str, error_line, error_col)}
""".strip()
        
        return detailed_error

def _get_json_error_snippet(json_str: str, line: int, col: int, context_lines: int = 2):
    """
    Extract the JSON snippet around the error position and mark the error in the current line.
    :param json_str: The JSON string to be parsed.
    :param line: Error line number (1-based).
    :param col: Error column number (1-based).
    :param context_lines: Number of context lines to keep before and after the error line.
    :return: JSON snippet with error marked in the current position.
    """
    # Split JSON string into lines
    json_lines = json_str.split('\n')
    total_lines = len(json_lines)
    
    # Calculate start and end line (avoid index out of bounds, convert to 0-based)
    start_line = max(0, line - 1 - context_lines)
    end_line = min(total_lines - 1, line - 1 + context_lines)
    
    # Build snippet with line numbers and error marker in current line
    snippet_lines = []
    for idx in range(start_line, end_line + 1):
        current_line_num = idx + 1  # Restore to 1-based line number
        line_content = json_lines[idx]
        
        # Mark error line and add error marker in the current position (same line)
        if current_line_num == line:
            # Insert error marker right after the error column (same line)
            if col <= len(line_content):
                # Split the line content at error column and insert error hint
                error_marked_content = f"{line_content[:col]}[ERROR: {json.JSONDecodeError.__name__}]{line_content[col:]}"
            else:
                # If column is beyond line length, append error marker at the end of the line
                error_marked_content = f"{line_content} [ERROR: {json.JSONDecodeError.__name__}]"
            snippet_lines.append(f"{current_line_num}: {error_marked_content}")
        else:
            snippet_lines.append(f"{current_line_num}: {line_content}")
    
    return '\n'.join(snippet_lines)


class Agent:
    def __init__(
        self,
        llm: LLM,
        system_prompt: str = "",
        user_prompt: str = "",
        tools: List[Dict] = [],
        **kwargs
    ):
        self.llm = llm
        self.system_prompt = system_prompt
        self.user_prompt_template = user_prompt
        self.tools = tools
        self.messages = [
            {
                "role": "system",
                "content": system_prompt
            }
        ]
        self.step_num = 0
        self.max_step = kwargs.get("max_step", 30)
        self.multi_tools = kwargs.get("multi_tools", False)
        self.ori_message = kwargs.get("ori_message", True)
        self.fuse_reasoning = kwargs.get("fuse_reasoning", True)
    
    async def reset(self):
        self.messages = [
            {
                "role": "system",
                "content": self.system_prompt
            }
        ]
        self.step_num = 0
    
    async def update_from_environment(self, observation: Union[UserMessage, EnvOutput]):
        if isinstance(observation, UserMessage):
            if not observation.prompt_template:
                observation.prompt_template = self.user_prompt_template
            content = await self._format_prompt(observation)
            self.messages.append(
                {
                    "role": "user",
                    "content": content
                }
            )
            # 按照deepseek官方建议，下一个user content进来后，将之前的所有reasoning删除节省带宽
            if self.llm.provider in {"DeepSeek", "GLM"}:
                await self._clear_reasoning_content()
        else:
            for tool_result in observation.tool_results:
                self.messages.append(
                    {
                        "role": "tool",
                        "content": tool_result.tool_result,
                        "tool_call_id": tool_result.tool_call.tool_id,
                    }
                )
    
    async def update_from_response(self, message: ChatCompletionMessage):
        if self.llm.type == "OpenAI":
            if self.ori_message:
                self.messages.append(message)
            else:
                raise ValueError("ori_message must be True when using OpenAI LLM")
        else:
            reasoning_content = message.reasoning_content if hasattr(message, "reasoning_content") and message.reasoning_content else ""
            content = message.content if hasattr(message, "content") and message.content else ""
            if self.fuse_reasoning:
                self.messages.append(
                    {
                        "role": message.role,
                        "content": f"<think>\n{reasoning_content}\n</think>\n\n\n{content}",
                        "tool_calls": message.tool_calls
                    }
                )
            else:
                self.messages.append(
                    {
                        "role": message.role,
                        "reasoning": reasoning_content,
                        "content": content,
                        "tool_calls": message.tool_calls
                    }
                )
    
    async def act(self) -> Tuple[AgentOutput, ChatCompletionMessage | None]:
        self.step_num += 1
        try:
            response, message = await self.llm.chat(messages=self.messages, tools=self.tools, multi_tools=self.multi_tools)
        except:
            return AgentOutput(
                llm_output=LLMOutput(),
                request_failed_reason=str(traceback.format_exc()),
            ), None
        # parse tools
        try:
            parsed_tool_calls, parse_tools_succeed = await self.parse_tools(response=response)
        except:
            return AgentOutput(
                llm_output=response,
                request_succeed=True,
                parse_tools_succeed=False
            ), message
        # parse answer
        try:
            parsed_answer = await self.parse_answer(response=response)
        except:
            return AgentOutput(
                llm_output=response,
                tool_calls=parsed_tool_calls,
                request_succeed=True,
                parse_tools_succeed=parse_tools_succeed,
                parse_answer_succeed=False,
                parse_answer_failed_reason=str(traceback.format_exc())
            ), message
        
        return AgentOutput(
            llm_output=response,
            parsed_answer=parsed_answer,
            tool_calls=parsed_tool_calls,
            request_succeed=True,
            parse_tools_succeed=parse_tools_succeed,
            parse_answer_succeed=True,
        ), message
    
    async def response2agent(self, response: LLMOutput) -> AgentOutput:
        return AgentOutput(
            response=response.response,
            think=response.think,
            answer=response.answer,
            usage=response.usage,
            request_succeed=True
        )
    
    async def parse_tools(self, response: LLMOutput) -> Tuple[List[ToolCall], bool]:
        tool_calls = response.tool_calls
        parsed_tool_calls = []
        parse_tools_succeed = True
        for tool_call in tool_calls:
            try:
                arguments = json.loads(tool_call.function.arguments)
            except:
                parse_tools_succeed = False
                arguments=parse_json_with_detailed_error(tool_call.function.arguments)
            parsed_tool_calls.append(
                ToolCall(
                    tool_id=tool_call.id,
                    name=tool_call.function.name,
                    arguments=arguments
                )
            )
        return parsed_tool_calls, parse_tools_succeed
    
    async def parse_answer(self, response: LLMOutput) -> Any:
        return response.answer
    
    async def _parse_json(self, answer: str):
        answer = repair_json(answer)
        return json.loads(answer)
    
    async def _format_prompt(self, message: UserMessage) -> str:
        prompt = message.prompt_template
        for key, value in message.args.items():
            if isinstance(value, (list, dict)):
                value = json.dumps(value, ensure_ascii=False, indent=2)
            prompt = prompt.replace(f"{{{key}}}", str(value))
        return prompt
    
    async def _clear_reasoning_content(self):
        for message in self.messages:
            if "reasoning_content" in message:
                message["reasoning_content"] = None
    