import json
from pathlib import Path
from datasets import load_dataset

from ..type import Question
from typing import Union, Literal, Dict

class DeepCodeBench:
    def __init__(
        self,
        dataset_path: Union[str, Path],
        split: Literal["train", "test"],
        **kwargs
    ):
        self.iterator = iter(load_dataset(str(Path(dataset_path)) if isinstance(dataset_path, str) else str(dataset_path), split=split))
        self.max_num = kwargs.get("max_num", -1)
        self.repo = kwargs.get("repo", "all")
        self.down_sample = kwargs.get("down_sample", False)
        if self.down_sample:
            self.max_num = -1
            self.repo = "all"
            with open(str(Path(dataset_path) / "left.json")) as f:
                self.left = json.load(f)
                left = []
                for ids in self.left.values():
                    left += ids
                self.left = set(left)
        self.num = 0
    
    def __iter__(self):
        return self
    
    def __next__(self):
        if self.down_sample:
            return self._down_sample_next()
        else:
            return self._general_next()
    
    def _down_sample_next(self) -> Question:
        while True:
            item = next(self.iterator)
            if item["id"] in self.left:
                item = self.format_repo(item=item)
                return Question(**item)
    
    def _general_next(self) -> Question:
        while True:
            item = next(self.iterator)
            item = self.deepcodebench2question(item=item)
            if self.repo != "all":
                if self.repo in item["metadata"]["repo"]:
                    if self.max_num != -1:
                        if self.num < self.max_num:
                            self.num += 1
                            return Question(**item)
                        else:
                            raise StopIteration
                    else:
                        return Question(**item)
                else:
                    continue
            else:
                if self.max_num != -1:
                    if self.num < self.max_num:
                        self.num += 1
                        return Question(**item)
                    else:
                        raise StopIteration
                else:
                    return Question(**item)
    
    def deepcodebench2question(self, item: Dict):
        deepcodebench_data = {
            "question": item["question"],
            "answer": item["answer"],
            "facts": item["facts"],
            "metadata": item["metadata"],
            "instance_id": item["instance_id"],
            "repo": item["repo"],
            "base_commit": item["repo"],
            "id": item["id"]
        }
        return deepcodebench_data

def get_deepcodebench_dataset(dataset_path: Union[str, Path], split: Literal["train", "test"], **kwargs):
    assert split in {"train", "test"}, "Only 'train' or 'test' for deepcodebench"
    return DeepCodeBench(dataset_path=dataset_path, split=split, **kwargs)