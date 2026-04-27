import json
import asyncio
import aiofiles
from pathlib import Path

from typing import Dict, List

class UnionFind:
    """并查集类，用于高效管理和合并关联集合"""
    def __init__(self):
        # 父节点字典：key是元素，value是该元素的父节点（初始时元素的父节点是自己）
        self.parent = {}
        # 记录每个集合的大小（用于按秩合并，优化效率）
        self.size = {}

    def find(self, x):
        """查找元素x的根节点（代表元素），并进行路径压缩"""
        # 如果元素还未初始化，先初始化（首次出现的元素）
        if x not in self.parent:
            self.parent[x] = x
            self.size[x] = 1
        
        # 路径压缩：让x的父节点直接指向根节点，减少后续查找次数
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]

    def union(self, x, y):
        """合并元素x和y所在的集合（按秩合并）"""
        root_x = self.find(x)
        root_y = self.find(y)
        
        # 如果已经在同一个集合，无需合并
        if root_x == root_y:
            return
        
        # 按秩合并：将小集合合并到大集合下，保持树的高度尽可能小
        if self.size[root_x] < self.size[root_y]:
            root_x, root_y = root_y, root_x
        self.parent[root_y] = root_x
        self.size[root_x] += self.size[root_y]

    def merge_subset(self, subset):
        """合并一个子集内的所有元素（将子集内元素依次合并）"""
        if len(subset) < 2:  # 子集只有0/1个元素，无需合并
            return
        # 取第一个元素作为基准，依次合并子集内其他元素
        base = subset[0]
        for elem in subset[1:]:
            self.union(base, elem)

    def get_result(self) -> List[List[str]]:
        """获取最终合并结果：按根节点分组，返回所有关联集合"""
        groups = {}
        # 遍历所有元素，按根节点分组
        for elem in self.parent:
            root = self.find(elem)  # 再次find确保路径压缩完成
            if root not in groups:
                groups[root] = []
            groups[root].append(elem)
        # 返回去重后的集合列表（按元素排序，方便查看）
        return [sorted(group) for group in groups.values()]


class Combiner:
    def __init__(self, litellm_trajectory_folder: Path, read_parallel_n: int = 100):
        self.litellm_trajectory_folder = litellm_trajectory_folder
        self.litellm_trajectories = []
        self.semaphore = asyncio.Semaphore(read_parallel_n)
        self.uf = UnionFind()
    
    def reset(self):
        self.litellm_trajectories = []
        self.uf = UnionFind()
    
    async def read_litellm_trajectory(self, trajectory_path: Path | str) -> Dict:
        async with self.semaphore:
            async with aiofiles.open(str(Path(trajectory_path)), "r", encoding="utf-8") as f:
                f_content = await f.read()
                json_dict = json.loads(f_content)
        return json_dict

    async def read_litellm_trajectories(self):
        json_files = [json_path for json_path in self.litellm_trajectory_folder.glob("*.json")]
        read_tasks = [self.read_litellm_trajectory(json_path) for json_path in json_files]
        self.litellm_trajectories = await asyncio.gather(*read_tasks)
    
    def find_first_user_message(self, litellm_trajectory: Dict) -> Dict:
        for message in litellm_trajectory["messages"]:
            if message["role"] == "user":
                return message
        return None

    def find_relevant_litellm_trajectoy(self, litellm_trajectory: Dict) -> List[str]:
        raise NotImplementedError("Subclass must implement this method")
    
    async def unin_relevant_litellm_trajectory(self) -> List[List[str]]:
        self.reset()
        await self.read_litellm_trajectories()
        for litellm_trajectory in self.litellm_trajectories:
            relevant_trajectory_id_list = self.find_relevant_litellm_trajectoy(litellm_trajectory, [litellm_trajectory["traj_id"]])
            self.uf.merge_subset([litellm_trajectory["traj_id"]] + relevant_trajectory_id_list)
        result = self.uf.get_result()
        with open(str(self.litellm_trajectory_folder.parent / "relevant_litellm_trajectory.json"), "w", encoding="utf-8") as f:
            json.dump(result, f, indent=4, ensure_ascii=False)
        return result