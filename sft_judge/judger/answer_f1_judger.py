import aiofiles
import traceback
import asyncio
from pathlib import Path
from .judger import Judger
from .registry import register_judger
from ..agent import JudgeFactsAgent, SplitFactsAgent
from ..type import AnswerRecallResult, AnswerAccResult, AnswerF1Result
from sft_rollout.llm import get_llm
from sft_rollout.type import UserMessage, Trajectory, Step

from typing import List, Tuple, ClassVar, Dict

async def get_split_facts_agent(config) -> SplitFactsAgent:
    llm = await get_llm(config.judge.llm)
    prompt_folder = Path(config.prompt_folder)
    async with aiofiles.open(str(prompt_folder / "split_facts_agent_system.md"), "r", encoding="utf-8") as f:
        split_facts_agent_system_prompt = await f.read()
    async with aiofiles.open(str(prompt_folder / "split_facts_agent_user.md"), "r", encoding="utf-8") as f:
        split_facts_agent_user_prompt = await f.read()
    split_facts_agent = SplitFactsAgent(
        llm=llm,
        system_prompt=split_facts_agent_system_prompt,
        user_prompt=split_facts_agent_user_prompt
    )
    return split_facts_agent

async def get_facts_judge_agent(config) -> JudgeFactsAgent:
    llm = await get_llm(config.judge.llm)
    prompt_folder = Path(config.prompt_folder)
    async with aiofiles.open(str(prompt_folder / "facts_judge_agent_system_rubric.md"), "r", encoding="utf-8") as f:
        facts_judge_agent_system_prompt = await f.read()
    async with aiofiles.open(str(prompt_folder / "facts_judge_agent_user_rubric.md"), "r", encoding="utf-8") as f:
        facts_judge_agent_user_prompt = await f.read()
    facts_judge_agent = JudgeFactsAgent(
        llm=llm,
        system_prompt=facts_judge_agent_system_prompt,
        user_prompt=facts_judge_agent_user_prompt
    )
    return facts_judge_agent

def preprocess_facts(facts: List[str]):
    return "\n".join([f"{i+1}. {fact}" for i, fact in enumerate(facts)])

@register_judger("answer_recall")
class AnswerRecallJudger(Judger):
    def __init__(self, config):
        super().__init__(config)
    
    async def judge(self, trajectory: Trajectory, last_result: Dict[str, Dict]) -> Dict[str, AnswerRecallResult]:
        try:
            print(f"[judge recall][{trajectory.traj_id}] Judge answer recall start.")
            if "answer_recall" in last_result and last_result["answer_recall"]["judge_succeed"]:
                print(f"[judge recall][{trajectory.traj_id}] Hvae judged answer recall.")
                return {"answer_recall": AnswerRecallResult(**last_result["answer_recall"])}
            assistant_final_step: Step = trajectory.traj[-1]
            await self.check_trajectory(trajectory)
            # chat to llm
            judge_recall_agent = await get_facts_judge_agent(self.config)
            judge_recall_input = UserMessage(args={
                "question": trajectory.question.question,
                "facts": preprocess_facts(trajectory.question.facts),
                "generated_response": assistant_final_step.content
            })
            await judge_recall_agent.update_from_environment(judge_recall_input)
            output, message = await judge_recall_agent.act()
            await judge_recall_agent.update_from_response(message)
            if not (output.request_succeed and output.parse_answer_succeed):
                error_msg = output.request_failed_reason or output.parse_answer_failed_reason
                print(f"[judge recall][{trajectory.traj_id}] {error_msg}")
                result = AnswerRecallResult(
                    judge_recall_messages=judge_recall_agent.messages,
                    judge_failed_reason=error_msg
                )
                return {"answer_recall": result}
            # compute recall
            recall = 0
            for result in output.parsed_answer.values():
                if result == "correct":
                    recall += 1
            recall /= len(output.parsed_answer)
            result = AnswerRecallResult(
                judge_recall_messages=judge_recall_agent.messages,
                recall_result=output.parsed_answer,
                recall=recall,
                judge_succeed=True
            )
            print(f"[judge recall][{trajectory.traj_id}] Judge answer recall done.")
            return {"answer_recall": result}
        except:
            error_msg = f"Judge recall failed:\n{traceback.format_exc()}"
            print(f"[judge recall][{trajectory.traj_id}] {error_msg}")
            result = AnswerRecallResult(judge_failed_reason=error_msg)
            return {"answer_recall": result}

@register_judger("answer_acc")
class AnswerAccJudger(Judger):
    def __init__(self, config):
        super().__init__(config)
    
    async def judge(self, trajectory: Trajectory, last_result: Dict) -> Dict[str, AnswerAccResult]:
        result = AnswerAccResult(judge_failed_reason="not supprot now")
        return {"answer_acc": result}
        try:
            print(f"[judge accuracy][{trajectory.traj_id}] Judge answer accuracy start.")
            if "answer_acc" in last_result and last_result["answer_acc"]["judge_succeed"]:
                print(f"[judge accuracy][{trajectory.traj_id}] Hvae judged answer accuracy.")
                return {"answer_acc": AnswerAccResult(**last_result["answer_acc"])}
            await self.check_trajectory(trajectory)
            # chat to llm
            ## split facts
            split_messages, answer_facts = await self.split_facts(trajectory)
            ## compute accuracy
            judge_acc_agent = await get_facts_judge_agent(self.config)
            judge_acc_input = UserMessage(args={
                "question": trajectory.question.question,
                "answer": preprocess_facts(answer_facts),
                "ground_truth": trajectory.question.answer
            })
            await judge_acc_agent.update_from_environment(judge_acc_input)
            output, message = await judge_acc_agent.act()
            await judge_acc_agent.update_from_response(message)
            if not (output.request_succeed and output.parse_answer_succeed):
                error_msg = output.request_failed_reason or output.parse_answer_failed_reason
                print(f"[judge accuracy][{trajectory.traj_id}] {error_msg}")
                result = AnswerAccResult(
                    split_messages=split_messages,
                    answer_facts=answer_facts,
                    judge_acc_messages=judge_acc_agent.messages,
                    judge_failed_reason=error_msg
                )
                return {"answer_acc": result}
            # compute accuracy
            acc = 0
            relevant = 0
            for result in output.parsed_answer.values():
                if result == "correct":
                    acc += 1
                    relevant += 1
                elif result == "incorrect":
                    relevant += 1
            acc = acc / relevant if relevant else 0.0
            result = AnswerAccResult(
                split_messages=split_messages,
                answer_facts=answer_facts,
                judge_acc_messages=judge_acc_agent.messages,
                acc_result=output.parsed_answer,
                acc=acc,
                judge_succeed=True
            )
            print(f"[judge accuracy][{trajectory.traj_id}] Judge answer accuracy done.")
            return {"answer_acc": result}
        except:
            error_msg = f"Judge accuracy failed:\n{traceback.format_exc()}"
            print(f"[judge accuracy][{trajectory.traj_id}] {error_msg}")
            result = AnswerAccResult(judge_failed_reason=error_msg)
            return {"answer_acc": result}
    
    async def split_facts(self, trajectory: Trajectory) -> Tuple[List, List]:
        try:
            assistant_final_step = trajectory.traj[-1]
            split_facts_agent = await get_split_facts_agent(self.config)
            split_input = UserMessage(args={"answer": assistant_final_step.content})
            await split_facts_agent.update_from_environment(split_input)
            output, message = await split_facts_agent.act()
            await split_facts_agent.update_from_response(message)
            if not (output.request_succeed and output.parse_answer_succeed):
                error_msg = output.request_failed_reason or output.parse_answer_failed_reason
                raise(f"[split facts][{trajectory.traj_id}] {error_msg}")
            return split_facts_agent.messages, output.parsed_answer
        except:
            raise Exception(traceback.format_exc())

@register_judger("answer_f1")
class AnswerF1Judger(Judger):
    override_methods: ClassVar[List[str]] = ["answer_acc", "answer_recall"]
    
    def __init__(self, config):
        super().__init__(config)
    
    async def judge(self, trajectory: Trajectory, last_result: Dict) -> Dict[str, AnswerAccResult | AnswerRecallResult | AnswerF1Result]:
        print(f"[judge f1][{trajectory.traj_id}] Judge answer f1 start.")
        # get accuracy and recall result
        answer_acc_judger = AnswerAccJudger(self.config)
        answer_recall_judger = AnswerRecallJudger(self.config)
        answer_acc_result, answer_recall_result = await asyncio.gather(
            answer_acc_judger.judge(trajectory, last_result),
            answer_recall_judger.judge(trajectory, last_result)
        )
        answer_acc_result = answer_acc_result["answer_acc"]
        answer_recall_result = answer_recall_result["answer_recall"]
        if not (answer_acc_result.judge_succeed and answer_recall_result.judge_succeed):
            error_msg = f"Judge f1 failed:\nJudge accuracy or recall failed."
            answer_f1_result = AnswerF1Result(judge_failed_reason=error_msg)
            print(f"[judge f1][{trajectory.traj_id}] {error_msg}")
            return {
                "answer_acc": answer_acc_result,
                "answer_recall": answer_recall_result,
                "answer_f1": answer_f1_result
            }
        
        if "answer_f1" in last_result and last_result["answer_f1"]["judge_succeed"]:
            print(f"[judge f1][{trajectory.traj_id}] Have judged answer f1.")
            return {
                "answer_acc": answer_acc_result,
                "answer_recall": answer_recall_result,
                "answer_f1": AnswerF1Result(**last_result["answer_f1"])
            }
        
        try:
            acc = answer_acc_result.acc
            recall = answer_recall_result.recall
            if answer_acc_result.acc == 0 or answer_recall_result.recall == 0:
                f1_score = 0
            else:
                f1_score = 2 * acc * recall / (acc + recall)
            print(f"[judge f1][{trajectory.traj_id}] Judge answer f1 done.")
            answer_f1_result = AnswerF1Result(f1_score=f1_score, judge_succeed=True)
        except:
            error_msg = f"Judge f1 failed:\n{traceback.format_exc()}"
            print(f"[judge f1][{trajectory.traj_id}] {error_msg}")
            answer_f1_result = AnswerF1Result(judge_failed_reason=error_msg)
        
        return {
            "answer_acc": answer_acc_result,
            "answer_recall": answer_recall_result,
            "answer_f1": answer_f1_result
        }
            