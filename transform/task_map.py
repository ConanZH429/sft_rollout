import os
import sys

PROJECT_ROOT = "/data/cwm_data/codeqa/sft_rollout"
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import json
from pathlib import Path

from sft_rollout.type import Question

from typing import Dict

try:
    import orjson  # type: ignore[reportMissingImports]
except ImportError:
    orjson = None

def get_task_name(task_dir: Path) -> str:
    agent_run_json_path = task_dir / "agent_run.json"
    with open(str(agent_run_json_path), "r", encoding="utf-8") as f:
        agent_run = json.load(f)
    return agent_run["task_name"]

def get_task_map_from_jsonl(task_dataset_path: Path) -> Dict[str, Question]:
    task_map = {}

    def loads_line(line: str):
        if orjson is not None:
            return orjson.loads(line)
        return json.loads(line)

    with open(str(task_dataset_path), "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            task = loads_line(line)
            context_payload = task["context_payload"]
            task_map[task["task_name"]] = Question(
                question=context_payload["question"],
                answer=context_payload["answer"],
                facts=context_payload["facts"],
            )
    return task_map