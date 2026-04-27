from pydantic import BaseModel, Field
from sft_rollout.type import AgentOutput

from typing import List, Dict, Any

class AnswerRecallResult(BaseModel):
    judge_recall_messages: List[Any] = Field(default=[], description="judge recall的messages")                      # 用来查看judge recall agent的所有信息，主要是检查system prompt和user prompt
    recall_result: Dict[str, str] | None = Field(default={}, description="每个ground truth fact被召回的结果")       # 保存关键的每个ground truth fact是否正确
    recall: float = Field(default=0, description="ground truth中被召回的结果")                                      # 保存关键的召回率recall
    judge_succeed: bool = Field(default=False)
    judge_failed_reason: str = Field(default="")

class AnswerAccResult(BaseModel):
    split_messages: List[Any] = Field(default=[], description="split agent的messages")                              # 用来查看split agent输入的所有信息，主要是检查system prompt和user prompt
    answer_facts: List[str] = Field(default=[], description="模型最终回答转化为facts list")                         # 保存关键的answer facts list
    judge_acc_messages: List[Any] = Field(default=[], description="judge acc的messages")                            # 用来查看judge accuracy agent的所有信息，主要是检查system prompt和user prompt
    acc_result: Dict[str, str] | None = Field(default={}, description="每个answer fact是否正确")                    # 保存关键的每个answer fact是否正确
    acc: float = Field(default=0.0, description="answer facts中正确的结果")                                         # 保存关键的准确率acc
    judge_succeed: bool = Field(default=False)
    judge_failed_reason: str = Field(default="")
    
class AnswerF1Result(BaseModel):
    f1_score: float = Field(default=0.0, description="F1分数")                                                      # f1分数
    judge_succeed: bool = Field(default=False)
    judge_failed_reason: str = Field(default="")