from pathlib import Path
import json
from sft_rollout.type import Question
from typing import List, Dict

def get_tasks(task_bundles: Path) -> Dict[str, Dict]:
    task_dict = {}
    for expected_answer_file in task_bundles.rglob("expected_answer.json"):
        with open(expected_answer_file, "r", encoding="utf-8") as f:
            expected_answer = json.load(f)
        question = expected_answer["question"]
        task_dict[question] = Question(
            question=question,
            answer=expected_answer["canonical_answer"],
            facts=expected_answer["facts"],
            repo=expected_answer["repo"]["repo_full_name"],
            head_commit=expected_answer["repo"]["head_commit"],
            merge_commit=expected_answer["repo"]["merge_commit"],
            id=expected_answer_file.parent.parent.name,
        )
    return task_dict