from pathlib import Path
import numpy as np
import networkx as nx
from .graph import Graph
from .type import Action

from typing import List

def calculate_slope_through_first_point(x_list, y_list):
    """
    计算强制经过第一个点的线性回归斜率
    :param x_list: 横坐标列表
    :param y_list: 纵坐标列表
    :return: 斜率 k
    """
    # 取第一个点
    x0 = x_list[0]
    y0 = y_list[0]
    
    numerator = 0.0  # 分子
    denominator = 0.0  # 分母
    
    # 遍历所有点计算求和
    for xi, yi in zip(x_list, y_list):
        dx = xi - x0
        dy = yi - y0
        numerator += dx * dy
        denominator += dx ** 2
    
    # 避免分母为 0
    if denominator == 0:
        raise ValueError("所有横坐标都相同，无法计算斜率")
    
    # 计算斜率
    slope = numerator / denominator
    return slope

def judge_slope(golden_files: List[str], steps: List[List[Action]], graph: Graph):
    golden_files_distance_dict = {}
    for file_path in golden_files:
        if file_path in graph.graph:
            golden_files_distance_dict[file_path] = None
    
    if not golden_files_distance_dict:
        return None, None, None

    search_nodes_x = []
    search_nodes_y = []

    for i, step in enumerate(steps):
        update_flag = False
        # 每一步可能有多个action
        for action in step:
            if action.function_name == "read":
                update_flag = True
                golden_files_distance_step = {golden_file_path: [] for golden_file_path in golden_files_distance_dict}
                file_path = action.arguments["filePath"]
                if file_path in graph.graph:
                    # 计算当前步读到的到所有golden_file_path的距离
                    for golden_file_path in golden_files_distance_dict:
                        distance = nx.shortest_path_length(graph.graph, file_path, golden_file_path)
                        golden_files_distance_step[golden_file_path].append(distance)
        if update_flag:
            # 找到这一步读到的所有文件到所有golden file的距离的最小值
            golden_files_distance_step = {golden_file_path: min(distance_list) for golden_file_path, distance_list in golden_files_distance_step.items()}       
            for golden_file_path in golden_files_distance_step:
                if golden_files_distance_dict[golden_file_path] != 0:
                    golden_files_distance_dict[golden_file_path] = golden_files_distance_step[golden_file_path]
            avg_distance = sum(golden_files_distance_dict.values()) / len(golden_files_distance_dict)
            search_nodes_x.append(i)
            search_nodes_y.append(avg_distance)
    
    if len(search_nodes_x) < 2:
        slope = None
    else:
        slope = calculate_slope_through_first_point(search_nodes_x, search_nodes_y)
    
    return search_nodes_x, search_nodes_y, slope