from pydantic import BaseModel, Field, ConfigDict

from .agent_output import AgentOutput
from .observation import EnvOutput

from typing import List, Dict, Any, Literal, Union

class Question(BaseModel):
    model_config = ConfigDict(extra='allow')
    question: str = Field(default="", description="question")
    answer: str = Field(default="", description="ground truth")
    facts: List[str] = Field(default=[], description="ground truth answer facts")
    metadata: Dict[str, Any] = Field(default={}, description="metadata")
    instance_id: str = Field(default="", description="instance id，填入sample id")
    repo: str = Field(default="", description="repo")
    base_commit: str = Field(default="")
    id: str = Field(default="", description="question id")

class Step(BaseModel):
    step: int = Field(default=0, description="步数")
    role: Literal["", "system", "user", "assistant", "tool"] = Field(default="", description="角色")
    content: str = Field(default="", description="文本内容")
    agent_output: AgentOutput | None = Field(default=None, description="agent的输出")
    env_output: EnvOutput | None = Field(default=None, description="工具调用结果")
    time_cost: float = Field(default=0.0, description="耗费时长")

class Trajectory(BaseModel):
    model_config = ConfigDict(extra='allow')
    question: Question = Field(default=Question(), description="问题")
    tools: List[Dict] = Field(default=[], description="工具")
    traj: List[Step] = Field(default=[], description="轨迹")
    finish_reason: Union[Literal["", "ENV_DONE", "MAX_STEPS", "REQUESTS_ERROR", "PARSE_ANSWER_ERROR", "PARSE_TOOLS_ERROR", "MAX_LENGTH_ERROR", "MAX_TOKENS_ERROR", "TERMINATED_ERROR"], str] = "",
    traj_id: str = Field(default="", description="唯一traj id")
    time_cost: float = Field(default=0.0, description="耗费时长")
    extra: Dict[str, Any] = Field(default={}, description="轨迹需要保存的额外信息，比如unit test result")