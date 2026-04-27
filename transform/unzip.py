# 统一将 batches_dir/batch/run_artifacts/task_dir_bundle.tb1-aa1-sft1-llm1.zip__generated/task-dir-run-run-xxx.zip 解压到 batches_dir/batch/task 下

import zipfile
from argparse import ArgumentParser
from pathlib import Path

def unzip_file(zip_path, extract_to):
    """
    解压zip压缩包到指定路径

    参数:
    zip_path: str, zip文件的路径
    extract_to: str, 要解压到的目录
    """
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(extract_to)

def unzip_task_batch(task_batch_dir: Path):
    run_artifacts_dir = task_batch_dir / "run_artifacts"
    task_bundle_dir = run_artifacts_dir / "task_dir_bundle.tb1-aa1-sft1-llm1.zip__generated"
    task_zip_path = None
    for sub_zip_path in task_bundle_dir.glob("*.zip"):
        if "task-dir-run-run" in sub_zip_path.name:
            task_zip_path = sub_zip_path
    # 压到对应的batch_dir下的task文件夹
    unzip_file(task_zip_path, task_batch_dir / "task")

def unzip_task_batches(task_batches_dir: Path):
    for task_batch_dir in task_batches_dir.glob("*"):
        if task_batch_dir.is_dir():
            unzip_task_batch(task_batch_dir)

def parse_args():
    parser = ArgumentParser()
    parser.add_argument("--batches_dir", type=str, required=True)
    return parser.parse_args()

if __name__ == "__main__":
    args = parse_args()
    unzip_task_batches(Path(args.batches_dir))