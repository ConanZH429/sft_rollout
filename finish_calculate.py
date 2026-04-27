import os
import json
from collections import defaultdict
from typing import Dict, List, Optional
import matplotlib.pyplot as plt

# 设置中文字体（避免可视化时中文乱码）
plt.rcParams["font.sans-serif"] = ["SimHei"]  # 黑体
plt.rcParams["axes.unicode_minus"] = False

def get_all_json_files(folder_path: str, recursive: bool = True) -> List[str]:
    """
    获取指定路径下所有.json文件的路径
    :param folder_path: 目标文件夹路径
    :param recursive: 是否递归读取子文件夹
    :return: 所有.json文件的路径列表
    """
    json_files = []
    if not os.path.exists(folder_path):
        print(f"警告：路径 {folder_path} 不存在！")
        return json_files
    
    for root, dirs, files in os.walk(folder_path):
        for file in files:
            if file.lower().endswith(".json"):
                json_files.append(os.path.join(root, file))
        if not recursive:
            break  # 不递归则只读取当前文件夹
    return json_files

def count_finish_reason(json_files: List[str]) -> Dict[str, int]:
    """
    统计所有json文件中finish_reason字段的分布
    :param json_files: json文件路径列表
    :return: 字段值->次数的字典
    """
    finish_reason_count = defaultdict(int)
    total_files = len(json_files)
    error_files = 0  # 记录解析失败的文件数
    missing_field_files = 0  # 记录无finish_reason字段的文件数

    for idx, file_path in enumerate(json_files, 1):
        print(f"正在处理 [{idx}/{total_files}]：{file_path}")
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            # 提取finish_reason（支持嵌套结构，比如data["choices"][0]["finish_reason"]）
            finish_reason = None
            # 场景1：字段直接在根层级
            if "finish_reason" in data:
                finish_reason = data["finish_reason"]
            # 场景2：字段在choices列表中（OpenAI/vLLM格式）
            elif "choices" in data and isinstance(data["choices"], list) and len(data["choices"]) > 0:
                finish_reason = data["choices"][0].get("finish_reason")
            # 场景3：字段在outputs列表中（自定义格式）
            elif "outputs" in data and isinstance(data["outputs"], list) and len(data["outputs"]) > 0:
                finish_reason = data["outputs"][0].get("finish_reason")

            if finish_reason is not None:
                # 统一转为字符串，避免类型不一致（如None/str）
                finish_reason_str = str(finish_reason).lower()  # 小写统一（如stop/Stop）
                finish_reason_count[finish_reason_str] += 1
            else:
                missing_field_files += 1
                finish_reason_count["missing"] += 1  # 标记字段缺失
        
        except json.JSONDecodeError:
            print(f"  ❌ 解析失败：{file_path} 不是合法JSON格式")
            error_files += 1
            finish_reason_count["json_error"] += 1  # 标记JSON格式错误
        except Exception as e:
            print(f"  ❌ 处理失败：{file_path} → {str(e)}")
            error_files += 1
            finish_reason_count["other_error"] += 1  # 标记其他错误

    # 输出基础统计信息
    print("\n=== 基础统计结果 ===")
    print(f"总文件数：{total_files}")
    print(f"解析成功文件数：{total_files - error_files}")
    print(f"字段缺失文件数：{missing_field_files}")
    print(f"解析失败文件数：{error_files}")
    
    return finish_reason_count

def visualize_distribution(count_dict: Dict[str, int], save_path: Optional[str] = None):
    """
    可视化finish_reason分布（柱状图）
    :param count_dict: 统计字典
    :param save_path: 图表保存路径（None则不保存，仅显示）
    """
    if not count_dict:
        print("无统计数据，跳过可视化")
        return
    
    # 提取数据
    labels = list(count_dict.keys())
    values = list(count_dict.values())
    
    # 绘制柱状图
    fig, ax = plt.subplots(figsize=(5, 6))
    bars = ax.bar(labels, values, color=["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd"])
    
    # 添加数值标签
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height + 0.1,
                f"{int(height)}", ha="center", va="bottom")
    
    # 设置标题和标签
    ax.set_title("finish_reason 字段分布统计", fontsize=14)
    ax.set_xlabel("finish_reason 值", fontsize=12)
    ax.set_ylabel("出现次数", fontsize=12)
    plt.xticks(rotation=45, ha="right")  # 旋转x轴标签，避免重叠
    plt.tight_layout()  # 调整布局
    
    # 保存/显示图表
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches="tight")
        print(f"\n图表已保存至：{save_path}")
    plt.show()

# ------------------- 主函数调用 -------------------
if __name__ == "__main__":
    # 1. 配置目标路径（替换为你的文件夹路径）
    TARGET_FOLDER = r"/home/zhouhang/sft_rollout/rollout/eval_0303_iter_40/trajectory"  # Windows路径示例
    # TARGET_FOLDER = "/home/user/model_responses"  # Linux/Mac路径示例
    
    # 2. 获取所有JSON文件
    json_files = get_all_json_files(TARGET_FOLDER, recursive=True)
    if not json_files:
        print("未找到任何.json文件！")
    else:
        print(f"共找到 {len(json_files)} 个.json文件")
        
        # 3. 统计finish_reason分布
        reason_count = count_finish_reason(json_files)
        
        # 4. 输出详细分布
        print("\n=== finish_reason 详细分布 ===")
        print(f"目标路径：{TARGET_FOLDER}")
        total_valid = sum(v for k, v in reason_count.items() if k not in ["json_error", "other_error"])
        for reason, count in sorted(reason_count.items(), key=lambda x: x[1], reverse=True):
            ratio = count / total_valid if total_valid > 0 else 0
            print(f"{reason}: {count} 次（占比：{ratio:.2%}）")
        
        # 5. 可视化分布（可选）
        visualize_distribution(reason_count, save_path="finish_reason_distribution.png")