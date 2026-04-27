import asyncio
import aiohttp
from aiohttp import ClientResponseError, ClientConnectionError, ClientError
from ..type import LLMOutput

from typing import List, Dict, Tuple, Type

class LLM:
    def __init__(self):
        pass
    
    async def chat(self, messages: List[Dict], tools: List[Dict] = [], **kwargs) -> LLMOutput:
        pass
    
    async def get_error(self, e: Exception, event: str) -> Tuple[Type, str]:
        if isinstance(e, asyncio.TimeoutError):
            return asyncio.TimeoutError, f"[{event}] 请求超时：{str(e)}"
        elif isinstance(e, ClientResponseError):
            return ClientResponseError, f"[{event}] HTTP 错误：状态码 {e.status}，原因 {e.message}"
        elif isinstance(e, ClientConnectionError):
            return ClientConnectionError, f"[{event}] 连接异常：{str(e)}"
        elif isinstance(e, ClientError):
            return ClientError, f"[{event}] 客户端请求异常：{str(e)}"
        elif isinstance(e, Exception):
            return Exception, f"[{event}] 未知异常：{type(e).__name__} - {str(e)}"