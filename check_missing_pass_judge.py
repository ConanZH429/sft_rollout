#!/usr/bin/env python3
import json
import os
from collections import defaultdict

base_dir = "/data/zhouhang/sft_rollout/rollout/mixadd_glm-5_opencodecli_format_0318"
pass_judge_dir = os.path.join(base_dir, "pass_judge_result")
traj_result_dir = os.path.join(base_dir, "traj_result")

# 获取所有 pass_judge_result 中的 json 文件名
pass_judge_files = set([f for f in os.listdir(pass_judge_dir) if f.endswith('.json')])

# 获取所有 traj_result 中的 json 文件名
traj_result_files = set([f for f in os.listdir(traj_result_dir) if f.endswith('.json')])

print(f"pass_judge_result 目录: {len(pass_judge_files)} 个文件")
print(f"traj_result 目录: {len(traj_result_files)} 个文件")

# 检查 traj_result 中有但 pass_judge_result 中没有的文件
missing_in_pass_judge = traj_result_files - pass_judge_files

print(f"\n在 traj_result 中但不在 pass_judge_result 中的文件数量: {len(missing_in_pass_judge)}")

if missing_in_pass_judge:
    print("\n前20个缺少 pass_judge_result 的文件:")
    for i, filename in enumerate(list(missing_in_pass_judge)[:20]):
        print(f"  {i+1}. {filename}")

# 统计这些缺失文件中每个 question_id 的数量
if missing_in_pass_judge:
    question_id_count = defaultdict(int)

    for filename in missing_in_pass_judge:
        traj_path = os.path.join(traj_result_dir, filename)
        try:
            with open(traj_path, 'r', encoding='utf-8') as f:
                traj_data = json.load(f)
            question_id = traj_data.get("question", {}).get("id")
            if question_id:
                question_id_count[question_id] += 1
        except Exception as e:
            pass

    print(f"\n这些缺失文件涉及 {len(question_id_count)} 个不同的 question_id")
    print(f"\n部分 question_id 示例:")
    for i, qid in enumerate(list(question_id_count.keys())[:10]):
        print(f"  {qid}: {question_id_count[qid]} 个文件")

# 双向检查
missing_in_traj = pass_judge_files - traj_result_files
print(f"\n在 pass_judge_result 中但不在 traj_result 中的文件数量: {len(missing_in_traj)}")
