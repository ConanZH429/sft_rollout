import json
from ..llm import Cursor

from .agent import Agent
from ..type import UserMessage, AgentOutput, LLMOutput

class CursorCloudAgent(Agent):
    def __init__(
        self,
        llm: Cursor,
        user_prompt: str = "",
        **kwargs
    ):
        super().__init__(llm=llm, **kwargs)
    
    async def update_from_environment(self, observation: UserMessage):
        self.messages.append(
            {
                "role": "user",
                "content": observation.args["question"],
                "repo": observation.args["repo"]
            }
        )
    
    async def parse_answer(self, output: AgentOutput) -> AgentOutput:
        output.parsed_answer = json.loads(output.response)
        output.parse_answer_succeed = True
        return output