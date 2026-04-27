import asyncio
import random
import numpy as np
from datetime import datetime
from pathlib import Path
from scipy.special import comb

from sft_judge.utils import read_trajectory_from_folder, read_judge_result_from_folder
from sft_judge.utils import plot_histogram, plot_line

def calculate_pass_at_k(n, c, k):
    """
    计算 pass@k 的无偏估计。
    
    参数:
    n (int): 每个问题生成的候选代码总数
    c (int): 通过测试的候选代码数量
    k (int): 评估的 pass@k 中的 k 值
    
    返回:
    float: pass@k 的概率估计
    """
    if n - c < k:
        return 1.0
    
    # 组合数公式计算: 1 - comb(n-c, k) / comb(n, k)
    # 使用 comb(n, k) 计算组合数
    
    # 直接使用 scipy 的组合数函数，注意处理大数情况
    numerator = comb(n - c, k, exact=False)
    denominator = comb(n, k, exact=False)
    
    pass_k = 1.0 - (numerator / denominator)
    return pass_k

async def main():
    name = "deepseek_deepcodebench_downsample"
    trajectory_dict = await read_trajectory_from_folder(r"rollout\rollout_downsample_deepseek\trajectory")
    judge_result_dict = await read_judge_result_from_folder(r"rollout\rollout_downsample_deepseek\judge_result")
    
    name = f'{datetime.now().strftime("%Y-%m-%d_%H%M%S")}_{name}'
    save_folder = Path("visualization_result") / name
    
    # 随着采样次数增多，Recall的分布变化
    ## 每个问题采样2，4，8，10，12，16次，每次采样的样本包含前面的样本
    question_trajectory_dict = {}
    for traj_id in trajectory_dict:
        trajectory = trajectory_dict[traj_id]
        question_id = trajectory.question.id
        question_trajectory_dict[question_id] = question_trajectory_dict.get(question_id, [])
        question_trajectory_dict[question_id].append(traj_id)
    # 随机打乱
    for question_id in question_trajectory_dict:
        random.shuffle(question_trajectory_dict[question_id])
    
    sample_nums = [2, 4, 8, 10, 12, 16]
    
    recall_data_group = []
    for sample_num in sample_nums:
        recall = []
        for question_id in question_trajectory_dict:
            sample_traj_id = question_trajectory_dict[question_id][:sample_num]
            recall.extend([
                judge_result_dict[traj_id]["answer_recall"]["recall"]
                for traj_id in sample_traj_id
            ])
        recall_data_group.append(recall)
    
    plot_histogram(
        "Answer Recall",
        recall_data_group,
        save_folder=save_folder,
        subfig_num=(2, 3),
        y_max_group=[sample_num * 300 for sample_num in sample_nums],
        xlabel_group=["Recall"] * len(sample_nums),
        ylabel_group=["Sample"] * len(sample_nums),
        subtitle_group=[f"sample {sample_num} trajectories per question" for sample_num in sample_nums],
    )
    
    # 不同diff的问题，Recall的分布
    diff_recall_data_group = {
        "easy": [],
        "moderate": [],
        "hard": []
    }
    for traj_id in trajectory_dict:
        trajectory = trajectory_dict[traj_id]
        question_diff = trajectory.question.metadata["difficulty"]
        recall = judge_result_dict[traj_id]["answer_recall"]["recall"]
        diff_recall_data_group[question_diff].append(recall)
    
    plot_histogram(
        "Answer Recall for different question difficulty",
        [diff_recall_data_group["easy"], diff_recall_data_group["moderate"], diff_recall_data_group["hard"]],
        save_folder=save_folder,
        subfig_num=(1, 3),
        y_max_group=[len(diff_recall_data_group["easy"]), len(diff_recall_data_group["moderate"]), len(diff_recall_data_group["hard"])],
        xlabel_group=["Recall"] * 3,
        ylabel_group=["Sample"] * 3,
        subtitle_group=["easy", "moderate", "hard"],
    )
    
    # 不同scope的问题，Recall的分布
    scope_recall_data_group = {
        "deep": [],
        "broad": [],
    }
    for traj_id in trajectory_dict:
        trajectory = trajectory_dict[traj_id]
        question_scope = trajectory.question.metadata["scope"]
        recall = judge_result_dict[traj_id]["answer_recall"]["recall"]
        scope_recall_data_group[question_scope].append(recall)
    
    plot_histogram(
        "Answer Recall for different question scope",
        [scope_recall_data_group["deep"], scope_recall_data_group["broad"]],
        save_folder=save_folder,
        subfig_num=(1, 2),
        y_max_group=[len(scope_recall_data_group["deep"]), len(scope_recall_data_group["broad"])],
        xlabel_group=["Recall"] * 2,
        ylabel_group=["Sample"] * 2,
        subtitle_group=["deep", "broad"],
    )
    
    # best trajectory的分布
    sample_nums = [2, 4, 8, 10, 12, 16]
    
    best_recall_data_group = []
    for sample_num in sample_nums:
        best_recall_data = []
        for question_id in question_trajectory_dict:
            sample_traj_id = question_trajectory_dict[question_id][:sample_num]
            best_recall_data.append(max([
                judge_result_dict[traj_id]["answer_recall"]["recall"]
                for traj_id in sample_traj_id
            ]))
        best_recall_data_group.append(best_recall_data)
    
    plot_histogram(
        "Answer Recall for best trajectory",
        best_recall_data_group,
        save_folder=save_folder,
        subfig_num=(2, 3),
        y_max_group=[300] * len(best_recall_data_group),
        xlabel_group=["Recall"] * len(best_recall_data_group),
        ylabel_group=["Sample"] * len(best_recall_data_group),
        subtitle_group=[f"sample {sample_num} trajectories per question" for sample_num in sample_nums],
    )
    
    # worst trajectory的分布
    sample_nums = [2, 4, 8, 10, 12, 16]
    
    worst_recall_data_group = []
    for sample_num in sample_nums:
        worst_recall_data = []
        for question_id in question_trajectory_dict:
            sample_traj_id = question_trajectory_dict[question_id][:sample_num]
            worst_recall_data.append(min([
                judge_result_dict[traj_id]["answer_recall"]["recall"]
                for traj_id in sample_traj_id
            ]))
        worst_recall_data_group.append(worst_recall_data)
    
    plot_histogram(
        "Answer Recall for worst trajectory",
        worst_recall_data_group,
        save_folder=save_folder,
        subfig_num=(2, 3),
        y_max_group=[300] * len(worst_recall_data_group),
        xlabel_group=["Recall"] * len(worst_recall_data_group),
        ylabel_group=["Sample"] * len(worst_recall_data_group),
        subtitle_group=[f"sample {sample_num} trajectories per question" for sample_num in sample_nums],
    )
    
    # mean trajectory的分布
    sample_nums = [2, 4, 8, 10, 12, 16]
    
    mean_recall_data_group = []
    for sample_num in sample_nums:
        mean_recall_data = []
        for question_id in question_trajectory_dict:
            sample_traj_id = question_trajectory_dict[question_id][:sample_num]
            mean_recall_data.append(np.mean([
                judge_result_dict[traj_id]["answer_recall"]["recall"]
                for traj_id in sample_traj_id
            ]))
        mean_recall_data_group.append(mean_recall_data)
    
    plot_histogram(
        "Mean Answer Recall for each question",
        mean_recall_data_group,
        save_folder=save_folder,
        subfig_num=(2, 3),
        y_max_group=[300] * len(mean_recall_data_group),
        xlabel_group=["Recall"] * len(mean_recall_data_group),
        ylabel_group=["Sample"] * len(mean_recall_data_group),
        subtitle_group=[f"sample {sample_num} trajectories per question" for sample_num in sample_nums],
    )
    
    # pass@k曲线
    question_recall_dict = {}
    for traj_id in trajectory_dict:
        trajectory = trajectory_dict[traj_id]
        question_id = trajectory.question.id
        question_recall_dict[question_id] = question_recall_dict.get(question_id, [])
        recall = judge_result_dict[traj_id]["answer_recall"]["recall"]
        question_recall_dict[question_id].append(recall)
    
    k_list = [1, 2, 4, 8, 12, 16]
    threshold_list = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    passk_group = []
    for threshold in threshold_list:
        question_pass = [
            len(list(filter(lambda x: x>=threshold, recall)))
            for recall in question_recall_dict.values()
        ]
        passk = []
        for k in k_list:
            passk_sum = 0
            for c in question_pass:
                passk_sum += calculate_pass_at_k(16, c, k)
            passk.append(passk_sum / len(question_recall_dict))
        passk_group.append(passk)
    
    plot_line(
        title=r"Pass@K",
        x_data_group=[[k_list for _ in range(len(passk_group))]],
        y_data_group=[passk_group],
        legend_group=[[f"threshold = {threshold}" for threshold in threshold_list]],
        save_folder=save_folder,
        subfig_num=(1, 1),
        xlim_group=[[0, 17]],
        ylim_group=[[0, 1]],
        xlabel_group=["K"],
        ylabel_group=[r"Pass@K"],
    )
    

if __name__ == "__main__":
    asyncio.run(main())