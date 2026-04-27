#!/usr/bin/env python3
"""
后台数据生成器 - 每30秒自动更新 data.json
"""
import os
import json
import time
from datetime import datetime, timedelta

def get_file_timestamps(directory):
    timestamps = []
    if not os.path.exists(directory):
        return timestamps
    try:
        for filename in os.listdir(directory):
            if filename.endswith('.json'):
                filepath = os.path.join(directory, filename)
                mtime = os.path.getmtime(filepath)
                timestamps.append(mtime)
    except Exception as e:
        print(f"Error reading {directory}: {e}")
    return sorted(timestamps)

def generate_data():
    """扫描文件夹并生成数据"""
    base_dir = "/data/zhouhang/sft_rollout/rollout/mixadd_glm-5_opencodecli_format_0318"
    judge_dir = os.path.join(base_dir, "judge_result")
    pass_judge_dir = os.path.join(base_dir, "pass_judge_result")
    
    judge_timestamps = get_file_timestamps(judge_dir)
    pass_judge_timestamps = get_file_timestamps(pass_judge_dir)
    
    judge_datetimes = [datetime.fromtimestamp(ts) for ts in judge_timestamps]
    pass_judge_datetimes = [datetime.fromtimestamp(ts) for ts in pass_judge_timestamps]
    
    if not judge_datetimes and not pass_judge_datetimes:
        return None
    
    all_datetimes = judge_datetimes + pass_judge_datetimes
    min_time = min(all_datetimes)
    max_time = max(all_datetimes)
    
    # 按5分钟间隔生成时间点
    time_points = []
    current_time = min_time.replace(second=0, microsecond=0)
    while current_time <= max_time + timedelta(minutes=5):
        time_points.append(current_time)
        current_time += timedelta(minutes=5)
    
    def count_files_up_to_time(datetimes_list, time_points):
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
    time_labels = [tp.strftime('%H:%M') for tp in time_points]
    
    data = {
        'timeLabels': time_labels,
        'judgeCounts': judge_counts,
        'passJudgeCounts': pass_judge_counts,
        'totalGenerated': judge_counts[-1] if judge_counts else 0,
        'totalPassed': pass_judge_counts[-1] if pass_judge_counts else 0,
        'passRate': round((pass_judge_counts[-1] / judge_counts[-1] * 100), 1) if judge_counts and judge_counts[-1] > 0 else 0,
        'timeSpan': str(max_time - min_time)[:8] if all_datetimes else "00:00:00",
        'lastUpdated': datetime.now().isoformat()
    }
    
    output_path = '/data/zhouhang/sft_rollout/data.json'
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Data updated: "
          f"Generated={data['totalGenerated']}, "
          f"Passed={data['totalPassed']}, "
          f"Rate={data['passRate']}%")
    
    return data

def run_service():
    """持续运行服务"""
    print("Starting data generator service...")
    print("Press Ctrl+C to stop")
    
    # 首次立即更新
    generate_data()
    
    # 然后每30秒更新
    while True:
        try:
            time.sleep(30)
            generate_data()
        except KeyboardInterrupt:
            print("\nService stopped.")
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(30)

if __name__ == '__main__':
    run_service()
