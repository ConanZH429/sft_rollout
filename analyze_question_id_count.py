#!/usr/bin/env python3
import json
import os
from collections import defaultdict

base_dir = "/data/zhouhang/sft_rollout/rollout/mixadd_glm-5_opencodecli_format_0318"
pass_judge_dir = os.path.join(base_dir, "pass_judge_result")
traj_result_dir = os.path.join(base_dir, "traj_result")

# 统计每个 question_id 对应的 pass_judge_result 文件数量
question_id_count = defaultdict(int)

# 获取所有 pass_judge_result 中的 json 文件
pass_judge_files = [f for f in os.listdir(pass_judge_dir) if f.endswith('.json')]

print(f"pass_judge_result 目录共有 {len(pass_judge_files)} 个 JSON 文件")

missing_traj = 0
processed = 0

for filename in pass_judge_files:
    traj_path = os.path.join(traj_result_dir, filename)

    # 检查对应的 traj_result 文件是否存在
    if not os.path.exists(traj_path):
        missing_traj += 1
        continue

    # 读取 traj_result 文件获取 question_id
    try:
        with open(traj_path, 'r', encoding='utf-8') as f:
            traj_data = json.load(f)

        question_id = traj_data.get("question", {}).get("id")
        if question_id:
            question_id_count[question_id] += 1
            processed += 1
        else:
            print(f"警告: {filename} 中没有找到 question.id")
    except Exception as e:
        print(f"错误处理文件 {filename}: {e}")

print(f"\n处理完成:")
print(f"- 成功处理: {processed} 个文件")
print(f"- 缺少对应的 traj_result 文件: {missing_traj} 个")

# 统计结果
print(f"\n========== 统计结果 ==========")
print(f"共有 {len(question_id_count)} 个不同的 question_id")

# 按 count 排序
sorted_counts = sorted(question_id_count.items(), key=lambda x: x[1], reverse=True)

print(f"\n每个 question_id 对应的 pass_judge_result 文件数量 (按数量降序):")
print("-" * 60)
for question_id, count in sorted_counts[:20]:  # 显示前20个
    print(f"  {question_id}: {count} 个")

# 统计分布
from collections import Counter
count_distribution = Counter(question_id_count.values())
print(f"\n数量分布统计:")
print("-" * 60)
for count, num_questions in sorted(count_distribution.items(), reverse=True):
    print(f"  有 {num_questions} 个 question_id 对应 {count} 个 pass_judge_result 文件")
