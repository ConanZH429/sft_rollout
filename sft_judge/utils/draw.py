import re
import asyncio
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
# 配置英文字体（选用美观的无衬线字体，适配英文显示）
# plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Helvetica']
# plt.rcParams['axes.unicode_minus'] = False
# 设置全局字体大小基准，提升整体可读性
# plt.rcParams['font.size'] = 10
plt.rcParams.update({
    # 字体设置 - 优先使用Arial（Windows/Mac/Linux大多自带）
    'font.family': ['serif'],
    'font.sans-serif': ['New Times Roman'],
    
    # 字体样式美化
    'axes.titleweight': 'bold',     # 标题加粗
    'axes.labelweight': 'normal',   # 坐标轴标签常规粗细
    'font.weight': 'normal',        # 常规文本粗细
    
    # 关闭LaTeX（确保不依赖外部LaTeX环境）
    'text.usetex': False,
    
    # 其他美化配置（可选）
    'axes.linewidth': 1.2,          # 坐标轴线条宽度
    'xtick.major.width': 1.2,       # x轴主刻度线宽度
    'ytick.major.width': 1.2,       # y轴主刻度线宽度
})

from copy import deepcopy
from datetime import datetime
from pathlib import Path

from sft_rollout.type import Trajectory
from sft_filter.type import TrajID, JudgeResult, QuestionID
from typing import List, Dict, Optional, Tuple



def create_result_folder(save_folder: Path | str) -> Path:
    if not save_folder.exists():
        save_folder.mkdir(parents=True, exist_ok=True)
    return save_folder

def plot_histogram(
    title: str,
    data_group: List[List[float]], 
    save_folder: Path | str,
    subfig_num: Tuple[int, int],
    y_max_group: Tuple[int],
    xlabel_group: List[str],
    ylabel_group: List[str],
    subtitle_group: Optional[List[str]] = [],
    bin_width: float = 0.1,
) -> None:
    
    fig_width = 10
    fig_height = 8
    row_num, col_num = subfig_num
    
    # 创建图表并设置尺寸
    fig, axs = plt.subplots(subfig_num[0], subfig_num[1], figsize=(fig_width*col_num, fig_height*row_num))
    if row_num == 1 and col_num == 1:
        fig.suptitle(title, fontsize=30, fontweight='bold')
    else:
        fig.suptitle(title, fontsize=30, fontweight='bold', y=0.99)
    
    for i in range(row_num):
        for j in range(col_num):
    
            # 计算分箱边界
            data_min = 0
            data_max = 1
            bins = np.arange(
                np.floor(data_min / bin_width) * bin_width,
                (np.ceil(data_max / bin_width) + 1) * bin_width,
                bin_width
            )
            
            if row_num > 1:
                ax = axs[i, j]
            elif row_num == 1 and col_num == 1:
                ax = axs
            else:
                ax = axs[i*col_num+j]
            data = data_group[i*col_num+j]
            if subtitle_group:
                subtitle = subtitle_group[i*col_num+j]
            else:
                subtitle = None
            y_max = y_max_group[i*col_num+j]
            xlabel = xlabel_group[i*col_num+j]
            ylabel = ylabel_group[i*col_num+j]
    
            # 绘制直方图（自定义颜色和样式）
            counts, edges, patches = ax.hist(
                data, 
                bins=bins, 
                edgecolor='black',    # 柱子边框黑色
                alpha=0.8,            # 透明度降低，颜色更饱满
                color='#3498db'       # 柔和的蓝色系，更美观
            )
            
            ax.set_ylim(0, y_max)
    
            # 计算总样本数
            total_samples = len(data)
    
            # 为每个柱子添加数量和百分比标注（调整字体大小）
            for count, patch in zip(counts, patches):
                if count == 0:
                    continue
                x = patch.get_x() + patch.get_width() / 2
                y = patch.get_height() + max(counts) * 0.01
                percentage = (count / total_samples) * 100
                
                ax.text(
                    x, y,
                    f'{int(count)}\n({percentage:.2f}%)',
                    ha='center', va='bottom', 
                    fontsize=13,          # 标注字体放大
                    fontweight='medium'   # 标注加粗，更醒目
                )
    
            # 设置图表核心样式（重点放大标题和轴标签）
            if subtitle:
                ax.set_title(
                    subtitle, 
                    fontsize=20,            # 标题字体
                    fontweight='bold',      # 标题加粗
                    pad=13                  # 标题与图表间距增大，更美观
                )
            ax.set_ylabel(ylabel, fontsize=17, fontweight='bold')        # 纵轴改为Samples，放大到17号并加粗
            ax.set_xlabel(xlabel, fontsize=17, fontweight='bold')
            
            # 添加总样本数说明
            ax.text(
                0.02, 0.95,  # 位置改为左上角（相对坐标），远离柱子区域
                f'Total Samples: {total_samples}',
                transform=ax.transAxes,  # 使用轴相对坐标，适配不同尺寸
                ha='left', va='top',     # 左对齐、上对齐
                fontsize=17,
                fontstyle='italic',      # 斜体，区分主标签
                bbox=dict(               # 添加浅色背景框，突出说明
                    boxstyle='round,pad=0.3',
                    facecolor='#f8f9fa',
                    edgecolor='gray',
                    alpha=0.8
                )
            )
            
            # 美化网格和坐标轴
            ax.grid(axis='y', alpha=0.4, linestyle='--')  # 虚线网格，更柔和
            ax.spines['top'].set_visible(False)           # 隐藏顶部边框
            ax.spines['right'].set_visible(False)         # 隐藏右侧边框
            ax.set_xlim(0, 1)
            ax.set_xticks([0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
            ax.tick_params(axis='both', labelsize=15)     # 刻度字体放大
            
    # 自动调整布局，避免元素重叠
    plt.tight_layout()
    
    # 保存高清图片
    create_result_folder(Path(save_folder))
    title = title.replace("$", "")
    safe_filename = re.sub(r'[\\/:*?"<>|]', '_', title)
    save_path = Path(save_folder) / f'{safe_filename}.png'
    plt.savefig(
        str(save_path),
        dpi=300,
        bbox_inches='tight',
        facecolor='white',
        edgecolor='none'
    )
    print(f"Image saved as: {safe_filename}.png")
    
    # 关闭画布
    plt.close(fig)


def plot_line(
    title: str,
    x_data_group: List[List[float]], 
    y_data_group: List[List[float]],
    legend_group: List[List[str]],
    save_folder: Path | str,
    subfig_num: Tuple[int, int],
    xlim_group: List[Tuple[float, float]],
    ylim_group: List[Tuple[float, float]],
    xlabel_group: List[str],
    ylabel_group: List[str],
    subtitle_group: Optional[List[str]] = []
):
    fig_width = 10
    fig_height = 8
    row_num, col_num = subfig_num
    
    # 创建图表并设置尺寸
    fig, axs = plt.subplots(subfig_num[0], subfig_num[1], figsize=(fig_width*col_num, fig_height*row_num))
    if row_num == 1 and col_num == 1:
        fig.suptitle(title, fontsize=30, fontweight='bold')
    else:
        fig.suptitle(title, fontsize=30, fontweight='bold', y=0.99)
    
    colors = ["#ff6b6b", "#ffff6b", "#6bff6b", "#6bffff", "#6b6bff", "#ff6bff"]
    linestyles = ["-", "--", "-.", ":", (0, (5, 5)), (0, (3, 1, 1, 1))]
    markers = ["o", "s", "^", "D", "*", "x"]
    
    for i in range(row_num):
        for j in range(col_num):
            
            if row_num > 1:
                ax = axs[i, j]
            elif row_num == 1 and col_num == 1:
                ax = axs
            else:
                ax = axs[i*col_num+j]
            x_data = x_data_group[i*col_num+j]
            y_data = y_data_group[i*col_num+j]
            if subtitle_group:
                subtitle = subtitle_group[i*col_num+j]
            else:
                subtitle = None
            xlim = xlim_group[i*col_num+j]
            ylim = ylim_group[i*col_num+j]
            label = legend_group[i*col_num+j]
            xlabel = xlabel_group[i*col_num+j]
            ylabel = ylabel_group[i*col_num+j]
            
            for i in range(len(y_data)):
                ax.plot(x_data[i], y_data[i], color=colors[i%len(colors)], linestyle=linestyles[i%len(linestyles)], marker=markers[i%len(markers)], label=label[i])
            
            if subtitle:
                ax.set_title(
                    subtitle, 
                    fontsize=20,            # 标题字体
                    fontweight='bold',      # 标题加粗
                    pad=13                  # 标题与图表间距增大，更美观
                )
            
            ax.legend(loc="lower right")
            
            ax.set_xlim(xlim)
            ax.set_xlabel(xlabel, fontsize=17, fontweight='bold')
            
            ax.set_ylim(ylim)
            ax.set_ylabel(ylabel, fontsize=17, fontweight='bold')
            
            # 美化网格和坐标轴
            ax.grid(axis='y', alpha=0.4, linestyle='--')  # 虚线网格，更柔和
            ax.spines['top'].set_visible(False)           # 隐藏顶部边框
            ax.spines['right'].set_visible(False)         # 隐藏右侧边框
            ax.tick_params(axis='both', labelsize=15)     # 刻度字体放大
    
    # 自动调整布局，避免元素重叠
    plt.tight_layout()
    
    # 保存高清图片
    create_result_folder(Path(save_folder))
    title = title.replace("$", "")
    safe_filename = re.sub(r'[\\/:*?"<>|]', '_', title)
    save_path = Path(save_folder) / f'{safe_filename}.png'
    plt.savefig(
        str(save_path),
        dpi=300,
        bbox_inches='tight',
        facecolor='white',
        edgecolor='none'
    )
    print(f"Image saved as: {safe_filename}.png")
    
    # 关闭画布
    plt.close(fig)
            

def plot_pie(
    title: str,
    label_group: List[List[str]],
    sample_group: List[List[float]],
    save_folder: Path | str,
    subfig_num: Tuple[int, int],
    subtitle_group: Optional[List[str]] = []
):
    fig_width = 10
    fig_height = 8
    row_num, col_num = subfig_num
    
    # 创建图表并设置尺寸
    fig, axs = plt.subplots(subfig_num[0], subfig_num[1], figsize=(fig_width*col_num, fig_height*row_num))
    if row_num == 1 and col_num == 1:
        fig.suptitle(title, fontsize=30, fontweight='bold')
    else:
        fig.suptitle(title, fontsize=30, fontweight='bold', y=0.99)
    
    colors = ["#e28e8e", "#e4e48a", "#99df99", "#92e9e9", "#7f7feb", "#ec9aec"]

    for i in range(row_num):
        for j in range(col_num):
            
            if row_num > 1:
                ax = axs[i, j]
            elif row_num == 1 and col_num == 1:
                ax = axs
            else:
                ax = axs[i*col_num+j]
            
            label = label_group[i*col_num+j]
            sample = sample_group[i*col_num+j]
            if subtitle_group:
                subtitle = subtitle_group[i*col_num+j]
            else:
                subtitle = None
            
            total_samples = sum(sample)
            size = [num / total_samples for num in sample]
            
            color = colors * (len(label) // len(colors)) + colors[:len(label)%len(colors)]
            
            patches, texts, autotexts = ax.pie(
                size,
                labels=label,
                colors=color,
                autopct="%.1f%%",
            )

            for autotext in autotexts:
                autotext.set_color('black')
                autotext.set_fontsize(13)
                autotext.set_weight('bold')
            
            # 添加总样本数说明
            ax.text(
                0.02, 0.95,  # 位置改为左上角（相对坐标），远离柱子区域
                f'Total Samples: {total_samples}',
                transform=ax.transAxes,  # 使用轴相对坐标，适配不同尺寸
                ha='left', va='top',     # 左对齐、上对齐
                fontsize=17,
                fontstyle='italic',      # 斜体，区分主标签
                bbox=dict(               # 添加浅色背景框，突出说明
                    boxstyle='round,pad=0.3',
                    facecolor='#f8f9fa',
                    edgecolor='gray',
                    alpha=0.8
                )
            )
    
    # 自动调整布局，避免元素重叠
    plt.tight_layout()
    
    # 保存高清图片
    create_result_folder(Path(save_folder))
    title = title.replace("$", "")
    safe_filename = re.sub(r'[\\/:*?"<>|]', '_', title)
    save_path = Path(save_folder) / f'{safe_filename}.png'
    plt.savefig(
        str(save_path),
        dpi=300,
        bbox_inches='tight',
        facecolor='white',
        edgecolor='none'
    )
    print(f"Image saved as: {safe_filename}.png")
    
    # 关闭画布
    plt.close(fig)


async def draw_answer_recall_histogram(judge_results: List[JudgeResult], save_folder: Path | str, suffix: str = ""):
    answer_recall = []
    for judge_result in judge_results:
        answer_recall.append(judge_result["answer_recall"]["recall"])
    plot_histogram(
        data=answer_recall,
        title="Answer Recall" + (f" {suffix}" if suffix else ""),
        save_folder=save_folder
    )

async def draw_answer_accuracy_histogram(judge_results: List[JudgeResult], save_folder: Path | str, suffix: str = ""):
    answer_accuracy = []
    for judge_result in judge_results:
        answer_accuracy.append(judge_result["answer_acc"]["acc"])
    plot_histogram(
        data=answer_accuracy,
        title="Answer Accuracy" + (f" {suffix}" if suffix else ""),
        save_folder=save_folder
    )

async def draw_answer_f1_histogram(judge_results: List[JudgeResult], save_folder: Path | str, suffix: str = ""):
    answer_f1 = []
    for judge_result in judge_results:
        answer_f1.append(judge_result["answer_f1"]["f1_score"])
    plot_histogram(
        data=answer_f1,
        title="Answer F1" + (f" {suffix}" if suffix else ""),
        save_folder=save_folder
    )

async def draw_judge_result_histogram(trajectory_dict: Dict[TrajID, Trajectory], judge_result_dict: Dict[TrajID, JudgeResult], group_name: str = f'{datetime.now().strftime("%Y-%m-%d_%H%M%S")}'):
    save_folder = create_result_folder(group_name)
    judge_result_list = []
    for traj_id in trajectory_dict:
        if traj_id in judge_result_dict:
            if judge_result_dict[traj_id]["answer_recall"]["judge_succeed"] or trajectory_dict[traj_id].finish_reason == "MAX_STEPS":
                judge_result_list.append(judge_result_dict[traj_id])
    # judge_result_list = list(judge_result_dict.values())
    draw_tasks = [
        draw_answer_accuracy_histogram(judge_result_list, save_folder),
        draw_answer_recall_histogram(judge_result_list, save_folder),
        draw_answer_f1_histogram(judge_result_list, save_folder)
    ]
    await asyncio.gather(*draw_tasks)

async def draw_judge_result_histogram_difficulty(trajectory_dict: Dict[TrajID, Trajectory], judge_result_dict: Dict[TrajID, JudgeResult], group_name: str = f'{datetime.now().strftime("%Y-%m-%d_%H%M%S")}'):
    save_folder = create_result_folder(group_name)
    result = {
        "easy": [],
        "moderate": [],
        "hard": []
    }
    for traj_id in trajectory_dict:
        if traj_id in judge_result_dict:
            trajectory = trajectory_dict[traj_id]
            if trajectory.finish_reason == "MAX_STEPS" or judge_result_dict[traj_id]["answer_recall"]["judge_succeed"]:
                question = trajectory.question
                difficulty = question.metadata["difficulty"]
                result[difficulty].append(judge_result_dict[traj_id])
    draw_tasks = [
        draw_answer_recall_histogram(result["easy"], save_folder, suffix="easy"),
        draw_answer_recall_histogram(result["moderate"], save_folder, suffix="moderate"),
        draw_answer_recall_histogram(result["hard"], save_folder, suffix="hard"),
        draw_answer_accuracy_histogram(result["easy"], save_folder, suffix="easy"),
        draw_answer_accuracy_histogram(result["moderate"], save_folder, suffix="moderate"),
        draw_answer_accuracy_histogram(result["hard"], save_folder, suffix="hard"),
        draw_answer_f1_histogram(result["easy"], save_folder, suffix="easy"),
        draw_answer_f1_histogram(result["moderate"], save_folder, suffix="moderate"),
        draw_answer_f1_histogram(result["hard"], save_folder, suffix="hard")
    ]
    await asyncio.gather(*draw_tasks)

async def draw_judge_result_histogram_sample_worst_best_avg(trajectory_dict: Dict[TrajID, Trajectory], judge_result_dict: Dict[TrajID, JudgeResult], group_name: str = f'{datetime.now().strftime("%Y-%m-%d_%H%M%S")}'):
    save_folder = create_result_folder(group_name)
    result = {
        "recall best": [],
        "recall worst": [],
        "accuracy best": [],
        "accuracy worst": []
    }
    recall_best: Dict[QuestionID, JudgeResult] = {}
    recall_worst: Dict[QuestionID, JudgeResult] = {}
    recall_avg: Dict[QuestionID, int] = {}
    acc_best: Dict[QuestionID, JudgeResult] = {}
    acc_worst: Dict[QuestionID, JudgeResult] = {}
    acc_avg: Dict[QuestionID, int] = {}
    question_count: Dict[QuestionID, int] = {}
    
    for traj_id in trajectory_dict:
        if traj_id in judge_result_dict:
            trajectory = trajectory_dict[traj_id]
            question_id = trajectory.question.id
            judge_result = judge_result_dict[traj_id]
            if judge_result["answer_recall"]["judge_succeed"] or trajectory.finish_reason == "MAX_STEPS":
                question_count[question_id] = question_count.get(question_id, 0)
                question_count[question_id] += 1
                recall_best[question_id] = recall_best.get(question_id, judge_result)
                recall_worst[question_id] = recall_worst.get(question_id, judge_result)
                recall_avg[question_id] = recall_avg.get(question_id, 0)
                if judge_result["answer_recall"]["recall"] > recall_best[question_id]["answer_recall"]["recall"]:
                    recall_best[question_id] = judge_result
                if judge_result["answer_recall"]["recall"] < recall_worst[question_id]["answer_recall"]["recall"]:
                    recall_worst[question_id] = judge_result
                recall_avg[question_id] += judge_result["answer_recall"]["recall"]
                
            if judge_result["answer_acc"]["judge_succeed"] or trajectory.finish_reason == "MAX_STEPS":
                acc_best[question_id] = acc_best.get(question_id, judge_result)
                acc_worst[question_id] = acc_worst.get(question_id, judge_result)
                acc_avg[question_id] = acc_avg.get(question_id, 0)
                if judge_result["answer_acc"]["acc"] > acc_best[question_id]["answer_acc"]["acc"]:
                    acc_best[question_id] = judge_result
                if judge_result["answer_acc"]["acc"] < acc_worst[question_id]["answer_acc"]["acc"]:
                    acc_worst[question_id] = judge_result
                acc_avg[question_id] += judge_result["answer_acc"]["acc"]
    
    for question_id in recall_avg:
        recall_avg[question_id] /= question_count[question_id]
        acc_avg[question_id] /= question_count[question_id]
    
    draw_tasks = [
        draw_answer_recall_histogram(list(recall_best.values()), save_folder, suffix="sample bset recall"),
        draw_answer_recall_histogram(list(recall_worst.values()), save_folder, suffix="sample worst recall"),
        draw_answer_accuracy_histogram(list(acc_best.values()), save_folder, suffix="sample best accuracy"),
        draw_answer_accuracy_histogram(list(acc_worst.values()), save_folder, suffix="sample worst accuracy"),
    ]
    plot_histogram(list(recall_avg.values()), "Answer Recall sample avg recall", save_folder)
    plot_histogram(list(acc_avg.values()), "Answer Accuracy sample avg recall", save_folder)
    await asyncio.gather(*draw_tasks)

async def draw_judge_result_histogram_facts_number(trajectory_dict: Dict[TrajID, Trajectory], judge_result_dict: Dict[TrajID, JudgeResult], group_name: str = f'{datetime.now().strftime("%Y-%m-%d_%H%M%S")}'):
    save_folder = create_result_folder(group_name)
    min_facts_number = 1e9
    max_facts_number = -1
    for trajectory in trajectory_dict.values():
        facts_number = len(trajectory.question.facts)
        if facts_number > max_facts_number:
            max_facts_number = facts_number
        if facts_number < min_facts_number:
            min_facts_number = facts_number
        
    facts_group = [
        [0, 5, []],
        [5, 10, []],
        [10, 15, []],
        [15, 20, []],
        [20, 25, []],
        [25, 30, []],
        [30, 35, []]
    ]
    
    for traj_id in trajectory_dict:
        if traj_id in judge_result_dict:
            trajectory = trajectory_dict[traj_id]
            judge_result = judge_result_dict[traj_id]
            if trajectory.finish_reason == "MAX_STEPS" or judge_result["answer_acc"]["judge_succeed"]:
                for group in facts_group:
                    if group[0] < len(trajectory.question.facts) <= group[1]:
                        group[-1].append(judge_result)
                        break
    
    draw_tasks = [
        draw_answer_recall_histogram(group[-1], save_folder, suffix=f"facts num ∈ [{group[0]+1}, {group[1]}]")
        for group in facts_group if group[-1]
    ]
    await asyncio.gather(*draw_tasks)