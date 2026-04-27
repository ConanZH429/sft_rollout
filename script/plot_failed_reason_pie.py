import json
from pathlib import Path

failed_folder = Path("failed")
failed_project_name = "2026-04-02_17-59-21"
failed_project_folder = failed_folder / failed_project_name

deepcodebench_path = Path("datasets/langcodebench/deepcodebench/deepcodebench_train.jsonl")
v1_path = Path("datasets/langcodebench/v1/v1_train.jsonl")

deepcodebench_question_ids = set()
v1_question_ids = set()

with open(str(deepcodebench_path), "r", encoding="utf-8") as f:
    for line in f:
        data = json.loads(line)
        deepcodebench_question_ids.add(data["id"])

with open(str(v1_path), "r", encoding="utf-8") as f:
    for line in f:
        data = json.loads(line)
        v1_question_ids.add(data["id"])

deepcodebench_failed_reason_count = {}
v1_failed_reason_count = {}

task_count = 0
count = 0
deepcodebench_task_count = 0
deepcodebench_count = 0
v1_count_task_count = 0
v1_count = 0

for failed_task_folder in failed_project_folder.iterdir():
    task_count += 1
    task_id = failed_task_folder.name
    if task_id in deepcodebench_question_ids:
        deepcodebench_task_count += 1
    elif task_id in v1_question_ids:
        v1_count_task_count += 1
    else:
        print(task_id)
    if failed_task_folder.is_dir():
        failed_reason_folder = failed_task_folder / "failed_reason"
        if failed_reason_folder.exists():
            for failed_reason_file in failed_reason_folder.glob("*.md"):
                count += 1
                with open(str(failed_reason_file), "r", encoding="utf-8") as f:
                    failed_reason = f.readlines()
                failed_reason = failed_reason[0]
                failed_reason_list = failed_reason.split("&")
                for i in range(len(failed_reason_list)):
                    failed_reason_list[i] = failed_reason_list[i].replace(" ", "").strip().lower()
                if task_id in deepcodebench_question_ids:
                    deepcodebench_count += 1
                    for failed_reason_item in failed_reason_list:
                        if failed_reason_item == "评价模型错误" and "答案不唯一，agent回答角度不同" in failed_reason_list:
                            continue
                        if failed_reason_item in deepcodebench_failed_reason_count:
                            deepcodebench_failed_reason_count[failed_reason_item] += 1
                        else:
                            deepcodebench_failed_reason_count[failed_reason_item] = 1
                elif task_id in v1_question_ids:
                    v1_count += 1
                    for failed_reason_item in failed_reason_list:
                        if failed_reason_item == "评价模型错误" and "答案不唯一，agent回答角度不同" in failed_reason_list:
                            continue
                        if failed_reason_item in v1_failed_reason_count:
                            v1_failed_reason_count[failed_reason_item] += 1
                        else:
                            v1_failed_reason_count[failed_reason_item] = 1
                else:
                    print(task_id)

print(deepcodebench_failed_reason_count)
print(v1_failed_reason_count)
print(task_count)
print(count)
print(deepcodebench_task_count)
print(deepcodebench_count)
print(v1_count_task_count)
print(v1_count)