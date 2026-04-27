from pydantic import BaseModel, Field
from sft_rollout.type import AgentOutput

from typing import List, Dict, Any

class RetrievalF1Result(BaseModel):
    judge_agent_messages: List[Any] = Field(default_factory=list)
    precision: float = Field(default=0.0)
    recall: float = Field(default=0.0)
    f1: float = Field(default=0.0)
    gt_count: int = Field(default=0)
    agent_count: int = Field(default=0)
    gt_matched: int = Field(default=0)
    agent_matched: int = Field(default=0)
    gt_details: list[dict] = Field(default=[])
    agent_details: list[dict] = Field(default=[])
    judge_succeed: bool = Field(default=False)
    judge_failed_reason: str = Field(default="")