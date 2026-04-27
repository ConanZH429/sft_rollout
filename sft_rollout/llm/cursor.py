import aiohttp
import asyncio
import json
from aiohttp import BasicAuth
from .llm import LLM

from ..type import LLMOutput
from typing import List, Dict, Literal

class Cursor(LLM):
    def __init__(
        self,
        api_key: str = "",
        model: Literal["claude-4.5-opus-high-thinking", "gpt-5.2-codex-high", "gpt-5.2", "gpt-5.2-high", "gemini-3-pro"] = "claude-4.5-opus-high-thinking",
        **kwargs
    ):
        super().__init__()
        assert api_key, "You must set cursor Cloud Agents api key. You can get your Cloud Agents api key in https://cursor.com/cn/dashboard?tab=cloud-agents"
        self.provider = "Cursor"
        self.api_key = api_key
        self.model = model
        self.agent_start_url = "https://api.cursor.com/v0/agents"
        self.agent_url = "https://api.cursor.com/v0/agents/{agent_id}"
        self.agent_conversation_url = "https://api.cursor.com/v0/agents/{agent_id}/conversation"
        self.headers = {
            "Content-Type": "application/json"
        }
        self.payload = {
            "prompt": {
                "text": ""
            },
            "source": {
                "repository": "https://github.com/ConanZH429/transformers"
            },
            "model": model
        }
        self.session = aiohttp.ClientSession()
        self.retry_limit = kwargs.get("retry_limit", 5)
    
    async def chat(self, messages: List[Dict], tools: List[Dict]) -> LLMOutput:
        text = messages[-1]["content"]
        repo = messages[-1]["repo"]
        conversation = {}
        agent_id = await self.start_agent(text=text, repo=repo)
        
        try:
            finish = await asyncio.wait_for(self.wait_for_finish(agent_id=agent_id), timeout=300)
        except asyncio.TimeoutError:
            raise asyncio.TimeoutError("[wait agent] 等待agent结束超时")
        
        if finish:
            conversation = await self.get_agent_conversation(agent_id=agent_id)
        
        deleted = await self.delet_agent(agent_id=agent_id)
        if not deleted:
            raise Exception("[delet agent] Delet Agent failed!")
        
        return LLMOutput(
            response=json.dumps(conversation)
        )
    
    async def start_agent(self, text: str, repo: str) -> str:
        self.payload["prompt"]["text"] = text
        self.payload["source"]["repository"] = repo
        retry_time = 0
        while True:
            async with self.session.post(self.agent_start_url, json=self.payload, headers=self.headers, auth=BasicAuth(login=self.api_key, password="")) as response:
                try:
                    response.raise_for_status()
                    result = await response.json()
                    return result["id"]
                except Exception as error_type:
                    retry_time += 1
                    error_msg = await self.get_error(error_type, "start agent")
                    if retry_time >= self.retry_limit:
                        raise error_type(error_msg)
                    await asyncio.sleep(1)
    
    async def wait_for_finish(self, agent_id: str) -> bool:
        agent_url = self.agent_url.format(agent_id=agent_id)
        retry_time = 0
        while True:
            async with self.session.get(agent_url, auth=BasicAuth(login=self.api_key, password="")) as response:
                try:
                    response.raise_for_status()
                    result = await response.json()
                    if result["status"] == "FINISHED":
                        return True
                    else:
                        await asyncio.sleep(2)
                        continue
                except Exception as error_type:
                    error_msg = await self.get_error(error_type, "wait agent")
                    retry_time += 1
                    if retry_time >= self.retry_limit:
                        raise error_type(error_msg)
                    await asyncio.sleep(1)
    
    async def get_agent_conversation(self, agent_id: str) -> dict:
        agent_conversation_url = self.agent_conversation_url.format(agent_id=agent_id)
        error_time = 0
        while True:
            async with self.session.get(agent_conversation_url, auth=BasicAuth(login=self.api_key, password="")) as response:
                try:
                    response.raise_for_status()
                    result = await response.json()
                    return result
                except Exception as error_type:
                    error_msg = await self.get_error(error_type, "[get conversation]")
                    error_time += 1
                    if error_time >= self.error_limit:
                        raise error_type(error_msg)
                    await asyncio.sleep(1)
    
    async def delet_agent(self, agent_id: str):
        agent_url = self.agent_url.format(agent_id=agent_id)
        error_time = 0
        while True:
            async with self.session.delete(agent_url, auth=BasicAuth(login=self.api_key, password="")) as response:
                try:
                    response.raise_for_status()
                    result = await response.json()
                    if result["id"] == agent_id:
                        return True
                except Exception as error_type:
                    error_msg = await self.get_error(error_type, "delet agent")
                    error_time += 1
                    if error_time >= self.error_limit:
                        raise error_type(error_msg)
                    await asyncio.sleep(1)
            