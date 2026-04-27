from pydantic import BaseModel, Field
from .anwer_f1 import AnswerRecallResult, AnswerAccResult, AnswerF1Result

class JudgeResult(BaseModel):
    answer_recall_result: AnswerRecallResult | None = Field(default=None, description="回答的Recall评估结果")
    answer_acc_result: AnswerAccResult | None = Field(default=None, description="回答的Accuracy")
    f1_result: AnswerF1Result | None = Field(default=None, description="回答的F1分数评估结果")