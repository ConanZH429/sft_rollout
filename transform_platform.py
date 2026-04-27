from argparse import ArgumentParser
from pathlib import Path

from transform import get_task_map_from_jsonl
from transform import get_task_batches_temp_trajectories, transform_task_batches_temp_trajectories2trajectories
from transform import write_task_batches_trajectories

def parse_args():
    parser = ArgumentParser()
    parser.add_argument("task_batches_dir", type=Path, help="The directory of task batches", required=True)
    parser.add_argument("task_dataset_path", type=Path, help="The path of task dataset", required=True)

    return parser.parse_args()

def main():
    args = parse_args()
    task_batches_dir = Path(args.task_batches_dir)
    task_dataset_path = Path(args.task_dataset_path)

    task_map = get_task_map_from_jsonl(task_dataset_path)
    task_batches_temp_trajectories = get_task_batches_temp_trajectories(
        task_batches_dir=task_batches_dir,
        task_map=task_map,
    )
    task_batches_trajectories = transform_task_batches_temp_trajectories2trajectories(task_batches_temp_trajectories)
    write_task_batches_trajectories(task_batches_dir, task_batches_trajectories)