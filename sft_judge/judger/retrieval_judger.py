import aiofiles
import traceback
import asyncio
import re
import json
from pathlib import Path
from .judger import Judger
from .registry import register_judger
from ..type import RetrievalF1Result
from sft_rollout.llm import get_llm
from sft_rollout.type import UserMessage, Trajectory, Step
from sft_rollout.agent import Agent

from typing import List, Tuple, ClassVar, Dict

def _parse_json_response(response: str) -> dict:
    """Parse a JSON response, handling markdown code blocks."""
    json_str = response.strip()
    if json_str.startswith("```"):
        json_str = re.sub(r"```json?\n?", "", json_str)
        json_str = re.sub(r"\n?```$", "", json_str)
    return json.loads(json_str)


def normalize_file_path(path: str) -> str:
    """Normalize file paths for consistent comparison."""
    prefixes_to_remove = ["/workspace/", "workspace/", "./"]
    for prefix in prefixes_to_remove:
        if path.startswith(prefix):
            path = path[len(prefix):]
    path = path.replace("\\", "/")
    path = path.lstrip("/")
    return path


def _compute_prf(gt_matched: int, gt_count: int, agent_matched: int, agent_count: int) -> tuple[float, float, float]:
    """Compute precision, recall, F1 from match counts."""
    recall = gt_matched / gt_count if gt_count > 0 else 1.0
    precision = agent_matched / agent_count if agent_count > 0 else 1.0
    if precision + recall > 0:
        f1 = 2 * (precision * recall) / (precision + recall)
    else:
        f1 = 0.0
    return precision, recall, f1


# ============================================================================
# File-level comparison
# ============================================================================


FILE_COMPARISON_PROMPT = '''You are comparing two answers about code to determine if they reference the same files.

Ground truth answer:
"""
{ground_truth_answer}
"""

Agent's answer:
"""
{agent_answer}
"""

Your task:
1. Extract all file paths mentioned in the GROUND TRUTH answer. For each, determine if the AGENT's answer also references the same file.
2. Extract all file paths mentioned in the AGENT's answer. For each, determine if the GROUND TRUTH also references the same file.

Use semantic matching — paths do not need to be identical. Paths like "/workspace/src/foo.py", "src/foo.py", and "./src/foo.py" all refer to the same file. The agent may reference a file by its full path, partial path, or filename in context.

Respond with valid JSON only, no other text:
{{
  "gt_files": [
    {{"path": "path/to/file.py", "found_in_agent": true}},
    {{"path": "path/to/other.py", "found_in_agent": false}}
  ],
  "agent_files": [
    {{"path": "path/to/file.py", "found_in_gt": true}},
    {{"path": "path/to/extra.py", "found_in_gt": false}}
  ]
}}

Rules:
- Normalize file paths (remove /workspace/ or ./ prefix)
- Only include actual source file paths, not directory names or module names without extensions
- found_in_agent/found_in_gt should be true ONLY if the other answer clearly references the same file
- Return empty arrays if no file paths are mentioned'''


async def compare_files(
    ground_truth_answer: str,
    agent_answer: str,
    llm,
) -> RetrievalF1Result:
    """
    Compare file references between ground truth and agent answer.

    Sends both answers to the LLM in one call and asks it to semantically
    match file paths from both sides.
    """
    agent = Agent(
        llm=llm,
        system_prompt="You are a helpful and precise assistant for checking if two answers reference the same files.",
        user_prompt=FILE_COMPARISON_PROMPT
    )
    input = UserMessage(args={
        "ground_truth_answer": ground_truth_answer,
        "agent_answer": agent_answer
    })
    await agent.update_from_environment(input)
    output, message = await agent.act()
    await agent.update_from_response(message)
    if not (output.request_succeed and output.parse_answer_succeed):
        error_msg = output.request_failed_reason or output.parse_answer_failed_reason
        print(f"[judge recall] {error_msg}")
        raise Exception(error_msg)
    data = _parse_json_response(output.parsed_answer)

    gt_details = []
    for f in data.get("gt_files", []):
        gt_details.append({
            "path": normalize_file_path(f["path"]),
            "found_in_agent": bool(f.get("found_in_agent", False)),
        })

    agent_details = []
    for f in data.get("agent_files", []):
        agent_details.append({
            "path": normalize_file_path(f["path"]),
            "found_in_gt": bool(f.get("found_in_gt", False)),
        })

    gt_count = len(gt_details)
    agent_count = len(agent_details)
    gt_matched = sum(1 for d in gt_details if d["found_in_agent"])
    agent_matched = sum(1 for d in agent_details if d["found_in_gt"])
    precision, recall, f1 = _compute_prf(gt_matched, gt_count, agent_matched, agent_count)

    return RetrievalF1Result(
        judge_agent_messages=agent.messages,
        precision=precision, recall=recall, f1=f1,
        gt_count=gt_count, agent_count=agent_count,
        gt_matched=gt_matched, agent_matched=agent_matched,
        gt_details=gt_details, agent_details=agent_details,
        judge_succeed=True
    )

# ============================================================================
# Function-level comparison
# ============================================================================

FUNCTION_COMPARISON_PROMPT = '''You are comparing two answers about code to determine if they reference the same functions.

Ground truth answer:
"""
{ground_truth_answer}
"""

Agent's answer:
"""
{agent_answer}
"""

Your task:
1. Extract all functions/methods mentioned in the GROUND TRUTH answer, each with its file path. For each, determine if the AGENT's answer also references it.
2. Extract all functions/methods mentioned in the AGENT's answer, each with its file path. For each, determine if the GROUND TRUTH also references it.

Use semantic matching — names do not need to be identical. The agent may refer to a function by name, describe its behavior, show code from it, or reference it indirectly. However, the file path must match (or be a clearly equivalent path) for a match to count.

Respond with valid JSON only, no other text:
{{
  "gt_functions": [
    {{"file": "path/to/file.py", "name": "function_name", "found_in_agent": true}},
    {{"file": "path/to/file.py", "name": "ClassName.method_name", "found_in_agent": false}}
  ],
  "agent_functions": [
    {{"file": "path/to/file.py", "name": "function_name", "found_in_gt": true}},
    {{"file": "path/to/file.py", "name": "other_function", "found_in_gt": false}}
  ]
}}

Rules:
- Normalize file paths (remove /workspace/ prefix)
- Each function MUST have an associated file path. If a function is mentioned without a clear file path, do NOT include it
- found_in_agent/found_in_gt should be true ONLY if the other answer references both the same function AND the same file
- Do not include variable names, only callable functions/methods
- Return empty arrays if no functions with clear file paths are mentioned'''


async def compare_functions(
    ground_truth_answer: str,
    agent_answer: str,
    llm,
) -> RetrievalF1Result:
    """
    Compare functions between ground truth and agent answer.

    Extracts functions from both answers and cross-matches them semantically,
    enabling computation of precision, recall, and F1.
    """
    agent = Agent(
        llm=llm,
        system_prompt="You are a helpful and precise assistant for checking if two answers reference the same functions.",
        user_prompt=FUNCTION_COMPARISON_PROMPT
    )
    input = UserMessage(args={
        "ground_truth_answer": ground_truth_answer,
        "agent_answer": agent_answer
    })
    await agent.update_from_environment(input)
    output, message = await agent.act()
    await agent.update_from_response(message)
    if not (output.request_succeed and output.parse_answer_succeed):
        error_msg = output.request_failed_reason or output.parse_answer_failed_reason
        print(f"[judge recall] {error_msg}")
        raise Exception(error_msg)
    data = _parse_json_response(output.parsed_answer)

    gt_details = []
    for fn in data.get("gt_functions", []):
        gt_details.append({
            "file": normalize_file_path(fn["file"]),
            "name": fn["name"],
            "found_in_agent": bool(fn.get("found_in_agent", False)),
        })

    agent_details = []
    for fn in data.get("agent_functions", []):
        agent_details.append({
            "file": normalize_file_path(fn["file"]),
            "name": fn["name"],
            "found_in_gt": bool(fn.get("found_in_gt", False)),
        })

    gt_count = len(gt_details)
    agent_count = len(agent_details)
    gt_matched = sum(1 for d in gt_details if d["found_in_agent"])
    agent_matched = sum(1 for d in agent_details if d["found_in_gt"])
    precision, recall, f1 = _compute_prf(gt_matched, gt_count, agent_matched, agent_count)

    return RetrievalF1Result(
        judge_agent_messages=agent.messages,
        precision=precision, recall=recall, f1=f1,
        gt_count=gt_count, agent_count=agent_count,
        gt_matched=gt_matched, agent_matched=agent_matched,
        gt_details=gt_details, agent_details=agent_details,
        judge_succeed=True
    )



@register_judger("retrieval_f1")
class RetrievalF1Judger(Judger):
    def __init__(self, config):
        super().__init__(config)
    
    async def judge(self, trajectory: Trajectory, last_result: Dict) -> Dict[str, RetrievalF1Result]:
        print(f"[judge retrieval][{trajectory.traj_id}] Judge retrieval start.")
        try:
            await self.check_trajectory(trajectory)
        except:
            error_msg = f"Judge retrieval failed:\n{traceback.format_exc()}"
            return {
                "file_retrieval": RetrievalF1Result(judge_failed_reason=error_msg),
                "function_retrieval": RetrievalF1Result(judge_failed_reason=error_msg)
            }
        
        assistant_final_step: Step = trajectory.traj[-1]
        llm = await get_llm(self.config.judge.llm)

        # --- file level ---
        try:
            print(f"[judge retrieval][{trajectory.traj_id}] Judge file retrieval start.")
            if "file_retrieval" in last_result and last_result["file_retrieval"]["judge_succeed"]:
                print(f"[judge retrieval][{trajectory.traj_id}] Have judged file retrieval.")
                file_level = RetrievalF1Result(**last_result["file_retrieval"])
            else:
                file_level = await compare_files(
                    trajectory.question.answer,
                    assistant_final_step.content,
                    llm
                )
                print(f"[judge retrieval][{trajectory.traj_id}] Judge file retrieval done.")
        except Exception:
            error_msg = f"File-level retrieval judge failed:\n{traceback.format_exc()}"
            print(f"[judge retrieval][{trajectory.traj_id}] {error_msg}")
            file_level = RetrievalF1Result(judge_failed_reason=error_msg)

        # --- function level ---
        try:
            if file_level.judge_succeed:
                if file_level.gt_count > 0:
                    print(f"[judge retrieval][{trajectory.traj_id}] Judge function retrieval start.")
                    if "function_retrieval" in last_result and last_result["function_retrieval"]["judge_succeed"]:
                        print(f"[judge retrieval][{trajectory.traj_id}] Have judged function retrieval.")
                        function_level = RetrievalF1Result(**last_result["function_retrieval"])
                    else:
                        function_level = await compare_functions(
                            trajectory.question.answer,
                            assistant_final_step.content,
                            llm
                        )
                        print(f"[judge retrieval][{trajectory.traj_id}] Judge function retrieval done.")
                else:
                    # 如果是因为 file_level.gt_count==0 那不用评估function level，但也算judge成功
                    function_level = RetrievalF1Result(judge_succeed=True)
            else:
                function_level = RetrievalF1Result(judge_succeed=False, judge_failed_reason="judge file retrieval failed.")
        except Exception:
            error_msg = f"Function-level retrieval judge failed:\n{traceback.format_exc()}"
            print(f"[judge retrieval][{trajectory.traj_id}] {error_msg}")
            function_level = RetrievalF1Result(judge_failed_reason=error_msg, judge_succeed=False)

        print(f"[judge retrieval][{trajectory.traj_id}] Judge retrieval done.")
        return {
            "file_retrieval": file_level,
            "function_retrieval": function_level
        }