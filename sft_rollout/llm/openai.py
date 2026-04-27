import os
import re
import httpx
from openai import AsyncOpenAI
from openai.types.chat.chat_completion import ChatCompletion
from openai.types.chat import ChatCompletionMessage
from openai.types.chat.chat_completion_message_tool_call import ChatCompletionMessageFunctionToolCall, Function
from local_api_logger import log_completion
from .llm import LLM

from ..type import LLMOutput, ToolCall
from typing import List, Dict, Literal, Tuple

USER = os.environ.get("USER", None)
if not USER:
    print("[ERROR] 必须设置环境变量USER为自己的名称才可以使用API！！")
    print("[ERROR] 必须设置环境变量USER为自己的名称才可以使用API！！")
    print("[ERROR] 必须设置环境变量USER为自己的名称才可以使用API！！")
    raise ValueError("[ERROR] 必须设置环境变量USER为自己的名称才可以使用API！！")

class OpenAI(LLM):
    def __init__(
        self,
        base_url: str | None,
        api_key: str,
        provider: Literal["DeepSeek", "GLM", "Minimax"],
        model: str,
        temperature: int = 0.0,
        enable_thinking: bool = True,
        **kwargs
    ):
        super().__init__()
        self.type = "OpenAI"
        self.provider = provider
        self.model = model
        self.temperature = temperature
        self.extra_body = {}
        if provider == "DeepSeek":
            if enable_thinking:
                if "deepseek" in base_url:
                    self.extra_body = {"thinking": {"type": "enabled"}}     # 官网
                else:
                    self.extra_body = {"enable_thinking": True}
            else:
                if "deepseek" in base_url:
                    self.extra_body = {"thinking": {"type": "disabled"}}    # 官网
                else:
                    self.extra_body = {"enable_thinking": True}
        elif provider == "GLM":
            if enable_thinking:
                self.extra_body = {"thinking": {"type": "enabled", "clear_thinking": False}}
            else:
                self.extra_body = {"thinking": {"type": "disabled"}}
        elif provider == "Minimax":
            self.extra_body = {"enable_thinking": True}
            self.thinking_start_token = "<think>"
            self.thinking_end_token = "</think>"
        self.stream = kwargs.get("stream", False)
        self.timeout = kwargs.get("timeout", 30)
        self.client = AsyncOpenAI(
            base_url=base_url,
            api_key=api_key,
            http_client=httpx.AsyncClient(verify=False),
            max_retries=kwargs.get("retry_limit", 3),
            timeout=self.timeout
        )
        self.payload = {
            "model": model,
            "temperature": temperature,
            "stream": self.stream,
            "timeout": kwargs.get("timeout", 30),
            "messages": [],
            "extra_body": self.extra_body
        }
    
    def extra_thinking_and_answer(self, message: ChatCompletionMessage) -> Dict:
        thinking = ""
        answer = ""
        if hasattr(message, "reasoning_content"):
            if message.reasoning_content:
                thinking = message.reasoning_content.strip()
            else:
                thinking = ""
        if hasattr(message, "content"):
            if message.content:
                answer = message.content.strip()
            else:
                answer = ""
        if self.provider == "Minimax":
            if answer:
                model_output_parts = answer.partition(self.thinking_start_token)
                model_output = model_output_parts[2] if model_output_parts[1] else model_output_parts[0]

                if self.thinking_end_token not in model_output:
                    thinking = model_output.strip()
                    answer = ""
                else:
                    thinking, _, answer = model_output.partition(self.thinking_end_token)
            else:
                thinking = ""
                answer = ""
        
        return thinking.strip(), answer.strip()

    async def chat(self, messages: List[Dict | ChatCompletionMessage], tools: List[Dict] = [], multi_tools: bool = False) -> Tuple[LLMOutput, ChatCompletionMessage]:
        self.payload["messages"] = list(map(self.transform_message2dict, messages))
        if not self.stream:
            response: ChatCompletion = await self.get_response(messages=messages, tools=tools, multi_tools=multi_tools)
            message = response.choices[0].message
            think, answer = self.extra_thinking_and_answer(message)
            # think = response.choices[0].message.reasoning_content.strip() if hasattr(response.choices[0].message, "reasoning_content") and response.choices[0].message.reasoning_content else ""
            # answer = response.choices[0].message.content.strip() if hasattr(response.choices[0].message, "content") and response.choices[0].message.content else ""
            usage = response.usage.model_dump()
            tool_calls = message.tool_calls if hasattr(message, "tool_calls") else []
        else:
            think, answer, tool_calls, usage, message = await self.get_response_stream(messages=messages, tools=tools, multi_tools=multi_tools)
        return LLMOutput(
            response=await self.combine_response(think, answer),
            think=think,
            answer=answer,
            tool_calls=tool_calls if tool_calls else [],
            usage=usage
        ), message
    
    async def get_response(self, messages: List[Dict], tools: List[Dict], multi_tools: bool = False) -> ChatCompletion:
        response = None
        try:
            if tools:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=self.temperature,
                    extra_body=self.extra_body,
                    stream=self.stream,
                    tools=tools,
                    parallel_tool_calls=multi_tools
                )
            else:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=self.temperature,
                    extra_body=self.extra_body,
                    stream=self.stream
                )
            log_completion(
                model=self.model,
                request_data=self.payload,
                response_data=response.model_dump(),
                user=USER,
                success=True
            )
            return response
        except Exception as e:
            # log_completion(
            #     model=self.model,
            #     request_data=self.payload,
            #     response_data={},
            #     user=USER,
            #     success=False,
            #     error=str(e)
            # )
            error_type, error_msg = await self.get_error(e, "get response")
            raise error_type(error_msg)
    
    async def get_response_stream(self, messages: List[Dict], tools: List[Dict], multi_tools: bool = False) -> Tuple[str, str, List, Dict, ChatCompletionMessage]:
        think, answer = "", ""
        usage = dict
        tool_calls = {}
        try:
            if tools:
                stream = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=self.temperature,
                    extra_body=self.extra_body,
                    stream=self.stream,
                    tools=tools,
                    parallel_tool_calls=multi_tools,
                    stream_options={"include_usage": True}
                )
            else:
                stream = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=self.temperature,
                    extra_body=self.extra_body,
                    stream=self.stream,
                    stream_options={"include_usage": True}
                )
            
            async for chunk in stream:
                if chunk:
                    if chunk.choices:
                        delta = chunk.choices[0].delta
                        if hasattr(delta, "reasoning_content") and delta.reasoning_content is not None:
                            think += delta.reasoning_content
                        if hasattr(delta, "content") and delta.content:
                            answer += delta.content
                        if hasattr(delta, "tool_calls") and delta.tool_calls:
                            for tool_call_chunk in delta.tool_calls:
                                call_index = tool_call_chunk.index
                                tool_call_chunk.function.arguments = tool_call_chunk.function.arguments or ""
                                if call_index not in tool_calls:
                                    tool_calls[call_index] = tool_call_chunk
                                else:
                                    tool_calls[call_index].function.arguments += tool_call_chunk.function.arguments
                    if hasattr(chunk, "usage") and chunk.usage:
                        usage = chunk.usage.model_dump()
            
            log_completion(
                model=self.model,
                request_data=self.payload,
                response_data={"content": answer + think, "usage": usage},
                user=USER,
                success=True
            )
            
            tool_calls = [
                ChatCompletionMessageFunctionToolCall(
                    type="function",
                    id=tool_call.id,
                    function=Function(
                        name=tool_call.function.name,
                        arguments=tool_call.function.arguments
                    )
                ) for tool_call in tool_calls.values()
            ]
            
            message = ChatCompletionMessage(
                content=answer,
                role="assistant",
                tool_calls=tool_calls,
                reasoning_content=think
            )
        except Exception as e:
            error_type, error_msg = await self.get_error(e, "get response")
            # log_completion(
            #     model=self.model,
            #     request_data=self.payload,
            #     response_data={},
            #     user=USER,
            #     success=False,
            #     error=str(e)
            # )
            raise error_type(error_msg)
        
        return think, answer, tool_calls, usage, message
        
        
    async def combine_response(self, think: str, answer: str):
        return f"<think>\n{think}\n</think>\n\n{answer}" if think else f"{answer}"
    
    def transform_message2dict(self, message: Dict | ChatCompletionMessage):
        if isinstance(message, ChatCompletionMessage):
            return {
                "role": message.role,
                "content": message.content if hasattr(message, "content") and message.content else "",
                "reasoning_content": message.reasoning_content if hasattr(message, "reasoning_content") and message.reasoning_content else ""
            }
        else:
            return message