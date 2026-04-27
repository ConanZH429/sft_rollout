import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import asyncio
import argparse
from pathlib import Path
from sft_rollout.engine.opencodecli_rollout_engine import OpenCodeCombiner
import json

parser = argparse.ArgumentParser()
parser.add_argument("--task-run-folder", type=str, required=True)
args = parser.parse_args()

task_run_folder = Path(args.task_run_folder)
task_name = task_run_folder.name
rollout_name = task_name

async def unit_relevant_litellm_trajectory():
    print(f"Start unit relevant litellm trajectory.")
    litellm_trajectory_folder = Path("/data/zhouhang/sft_rollout/rollout") / rollout_name / "traj_temp"
    combiner = OpenCodeCombiner(litellm_trajectory_folder)
    await combiner.unin_relevant_litellm_trajectory()
    relevant_litellm_trajectory = combiner.uf.get_result()
    with open(litellm_trajectory_folder.parent / "relevant_litellm_trajectory.json", "w", encoding="utf-8") as f:
        json.dump(relevant_litellm_trajectory, f, indent=4, ensure_ascii=False)
    print(f"Unit relevant litellm trajectory {rollout_name} done.")
    print(f"Unit relevant litellm trajectory done.")
    
if __name__ == "__main__":
    asyncio.run(unit_relevant_litellm_trajectory())