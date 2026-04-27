import os
import aiohttp
import httpx
from openai import AsyncOpenAI
from local_api_logger import log_completion
from openai.types.chat.chat_completion import ChatCompletion
from openai.types.chat import ChatCompletionMessage
from openai.types.chat.chat_completion_message_tool_call import ChatCompletionMessageFunctionToolCall, Function
from .llm import LLM

from ..type import LLMOutput, ToolCall
from typing import List, Dict, Literal, Tuple

class VLLM(LLM):
    def __init__(
        self,
        base_url: str | None,
        api_key: str,
        provider: Literal["Qwen"],
        model: str,
        temperature: int = 0.0,
        enable_thinking: bool = True,
        **kwargs
    ):
        super().__init__()
        self.type = "VLLM"
        self.model = model
        self.temperature = temperature
        self.extra_body = {}
        self.base_url = base_url
        if enable_thinking:
            self.extra_body = {"enable_thinking": True}
        else:
            self.extra_body = {"enable_thinking": False}
        self.extra_body["return_token_ids"] = True
        self.stream = False
        self.timeout = kwargs.get("timeout", 30)
        self.default_headers={
            "csb-token": api_key,
            "User-Agent":"PostmanRuntime/7.15.2",
            "Content-Type":"application/json"
        }
        self.provider = provider
        transport = httpx.AsyncHTTPTransport(proxy=None)  # 核心：设置proxy为None
        no_proxy_client = httpx.AsyncClient(
            transport=transport,  # 低版本用transport传递代理配置
            timeout=30
        )
        self.client = AsyncOpenAI(
            base_url=base_url,
            api_key="dummy-key",
            http_client=no_proxy_client,
            max_retries=kwargs.get("retry_limit", 3),
            default_headers=self.default_headers,
            timeout=self.timeout
        )
    
    async def chat(self, messages: List[Dict | ChatCompletionMessage], tools: List[Dict] = [], multi_tools: bool = False) -> Tuple[LLMOutput, ChatCompletionMessage]:
        if not self.stream:
            response: Dict = await self.get_response(messages=messages, tools=tools, multi_tools=multi_tools)
            think = response.choices[0].message.reasoning_content.strip() if hasattr(response.choices[0].message, "reasoning_content") and response.choices[0].message.reasoning_content else ""
            answer = response.choices[0].message.content.strip() if hasattr(response.choices[0].message, "content") and response.choices[0].message.content else ""
            usage = response.usage.model_dump()
            tool_calls = response.choices[0].message.tool_calls if hasattr(response.choices[0].message, "tool_calls") else []
            message = response.choices[0].message
            if hasattr(message, "content"):
                message.content = "" if message.content is None else message.content
        else:
            raise Exception("Only stream=False support now")
        return LLMOutput(
            response=await self.combine_response(think, answer),
            think=think,
            answer=answer,
            tool_calls=tool_calls if tool_calls else [],
            usage=usage,
            completion_token_ids=response.choices[0].token_ids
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
                    parallel_tool_calls=multi_tools,
                )
            else:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=self.temperature,
                    extra_body=self.extra_body,
                    stream=self.stream
                )
            return response
        except Exception as e:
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
            raise error_type(error_msg)
        
        return think, answer, tool_calls, usage, message
        
        
    async def combine_response(self, think: str, answer: str):
        return f"<think>\n{think}\n</think>\n\n{answer}" if think else f"{answer}"
    
    def transform_message2dict(self, message: Dict | ChatCompletionMessage):
        if isinstance(message, ChatCompletionMessage):
            return {
                "role": message.role,
                "content": message.content,
                "reasoning_content": message.reasoning_content
            }
        else:
            return message