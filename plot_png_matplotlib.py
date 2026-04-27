#!/usr/bin/env python3
import os
import json
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime, timedelta
from collections import defaultdict

base_dir = "/data/zhouhang/sft_rollout/rollout/mixadd_glm-5_opencodecli_format_0318"
judge_dir = os.path.join(base_dir, "judge_result")
pass_judge_dir = os.path.join(base_dir, "pass_judge_result")

def get_file_timestamps(directory):
    """获取目录中所有json文件的修改时间"""
    timestamps = []
    for filename in os.listdir(directory):
        if filename.endswith('.json'):
            filepath = os.path.join(directory, filename)
            mtime = os.path.getmtime(filepath)
            timestamps.append(mtime)
    return sorted(timestamps)

# 获取两个目录的时间戳
print("正在读取 judge_result 文件时间...")
judge_timestamps = get_file_timestamps(judge_dir)
print(f"  共 {len(judge_timestamps)} 个文件")

print("正在读取 pass_judge_result 文件时间...")
pass_judge_timestamps = get_file_timestamps(pass_judge_dir)
print(f"  共 {len(pass_judge_timestamps)} 个文件")

# 转换为datetime对象
judge_datetimes = [datetime.fromtimestamp(ts) for ts in judge_timestamps]
pass_judge_datetimes = [datetime.fromtimestamp(ts) for ts in pass_judge_timestamps]

# 找到时间范围
all_datetimes = judge_datetimes + pass_judge_datetimes
min_time = min(all_datetimes)
max_time = max(all_datetimes)

print(f"\n时间范围: {min_time.strftime('%Y-%m-%d %H:%M:%S')} 到 {max_time.strftime('%Y-%m-%d %H:%M:%S')}")

# 按5分钟间隔生成时间点
time_points = []
current_time = min_time.replace(second=0, microsecond=0)
while current_time <= max_time + timedelta(minutes=5):
    time_points.append(current_time)
    current_time += timedelta(minutes=5)

print(f"共 {len(time_points)} 个时间点（5分钟间隔）")

# 计算每个时间点的累积文件数量
def count_files_up_to_time(datetimes_list, time_points):
    """计算在每个时间点之前累积的文件数量"""
    counts = []
    idx = 0
    n = len(datetimes_list)
    for tp in time_points:
        while idx < n and datetimes_list[idx] <= tp:
            idx += 1
        counts.append(idx)
    return counts

judge_counts = count_files_up_to_time(judge_datetimes, time_points)
pass_judge_counts = count_files_up_to_time(pass_judge_datetimes, time_points)

# 创建图表
fig, ax = plt.subplots(figsize=(12, 6), dpi=150)

# 绘制生成轨迹数量线（实线，蓝色，圆点标记）
ax.plot(time_points, judge_counts,
        label=f'Generated Trajectories ({judge_counts[-1]})',
        color='#2E86AB',
        linestyle='-',
        marker='o',
        markersize=4,
        linewidth=2,
        alpha=0.9,
        markevery=3)  # 每隔3个点显示一个标记

# 绘制通过轨迹数量线（虚线，红色，三角标记）
ax.plot(time_points, pass_judge_counts,
        label=f'Passed Trajectories (recall>0.8) ({pass_judge_counts[-1]})',
        color='#F24236',
        linestyle='--',
        marker='^',
        markersize=5,
        linewidth=2,
        alpha=0.9,
        markevery=3)

# 设置图表属性
ax.set_xlabel('Time (HH:MM)', fontsize=12)
ax.set_ylabel('File Count', fontsize=12)
ax.set_title('File Count Over Time', fontsize=14, fontweight='bold')

# 设置x轴时间格式
ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
ax.xaxis.set_major_locator(mdates.HourLocator(interval=1))

# 旋转x轴标签
plt.xticks(rotation=30, ha='right')

# 添加网格
ax.grid(True, alpha=0.3, linestyle='--')

# 添加图例 - 放在左上角
ax.legend(loc='upper left', fontsize=10, framealpha=0.95, edgecolor='#ddd')

# 调整布局
plt.tight_layout()

# 保存为PNG
output_path = '/data/zhouhang/sft_rollout/file_count_over_time.png'
plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
print(f"\n✓ PNG图表已保存到: {output_path}")

# 关闭图表
plt.close()

print(f"\n========== Statistics ==========")
print(f"Generated Trajectories: {judge_counts[-1]}")
print(f"Passed Trajectories (recall>0.8): {pass_judge_counts[-1]}")
print(f"Time Span: {max_time - min_time}")
print(f"Time Points: {len(time_points)} (5-minute intervals)")
