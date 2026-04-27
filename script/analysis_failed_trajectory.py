import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import shutil
import json
import asyncio
from pathlib import Path
from sft_rollout.enviroment import CursorCLIEnvironment
from sft_rollout.type import Question

from typing import Dict

def format_template(template: str, args: Dict) -> str:
    for key, value in args.items():
        if isinstance(value, (list, dict)):
            value = json.dumps(value, ensure_ascii=False, indent=2)
        template = template.replace(f"{{{key}}}", str(value))
    return template


task_template_path = Path("sft_rollout/enviroment/cursor_cli_environment/task.md")
with open(str(task_template_path), "r", encoding="utf-8") as f:
    task_template = f.read()
failed_folder = Path("failed")
failed_project_name = "2026-04-02_17-59-21"
failed_project_folder = failed_folder / failed_project_name

config = {
    "model": "composer-2",
    "api_key": "crsr_14f69cea8609e79cbf9242c5c4042e691df8d4d7eca50ddd5ed19109744e5f3d",
    "repo_folder": "/data/zhouhang/repos",
    "mirror_folder": "/data/mirror",
    "platform": "linux",
}

mirror_folder = Path(config["mirror_folder"])
if mirror_folder.exists():
    shutil.rmtree(str(mirror_folder))
    print(f"remove old mirror {str(mirror_folder)}")
mirror_folder.mkdir(parents=True, exist_ok=True)

async def analysis_failed_trajectory(question_id: str, semaphore: asyncio.Semaphore):
    async with semaphore:
        print(f"Start analyzing failed trajectory {question_id}...")
        failed_task_folder = failed_project_folder / question_id
        failed_trajectory_folder = failed_task_folder / "failed_trajectory"
        failed_judge_result_folder = failed_task_folder / "failed_judge_result"
        trajectory_path = list(failed_trajectory_folder.glob("*.json"))[0]
        with open(str(trajectory_path), "r", encoding="utf-8") as f:
            trajectory = json.load(f)
        question = Question(**trajectory["question"])
        environment = CursorCLIEnvironment(
            data=question,
            **config
        )
        await environment.reset()
        repo_mirror_folder = environment.terminal.cwd
        task = format_template(task_template, {
            "question": question.question,
            "repo_mirror_folder": repo_mirror_folder,
            "failed_trajectory_folder": str(failed_trajectory_folder.resolve()),
            "failed_judge_result_folder": str(failed_judge_result_folder.resolve()),
            "failed_task_folder": str(failed_task_folder.resolve()),
        })
        result = await environment.run(task)
        await environment.close()
        print(f"End analyzing failed trajectory {question_id}...")
    return result

async def analysis_failed_trajectories(failed_project_folder: Path, parallel_n: int = 10):
    semaphore = asyncio.Semaphore(parallel_n)
    analysis_tasks = []
    for task_folder in failed_project_folder.iterdir():
        if task_folder.is_dir():
            failed_reason_folder = task_folder / "failed_reason"
            if failed_reason_folder.exists():
                continue
            question_id = task_folder.name
            analysis_tasks.append(analysis_failed_trajectory(question_id, semaphore))
    analysis_results = await asyncio.gather(*analysis_tasks)
    # for task in analysis_tasks:
    #     await task
    return analysis_results

if __name__ == "__main__":
    analysis_results = asyncio.run(analysis_failed_trajectories(failed_project_folder, parallel_n=20))