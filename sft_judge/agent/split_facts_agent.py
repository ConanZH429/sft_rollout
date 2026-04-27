import traceback

from sft_rollout.agent import Agent

from sft_rollout.type import LLMOutput
from typing import Any

class SplitFactsAgent(Agent):
    
    async def parse_answer(self, response: LLMOutput) -> Any:
        parsed_answer = await self._parse_json(response.answer)
        return parsed_answer