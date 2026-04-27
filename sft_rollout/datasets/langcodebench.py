import json
from pathlib import Path
from ..type import Question
from typing import Union, Dict, Literal, List, Set

class LangCodeBench:
    def __init__(
        self,
        dataset_path: Union[str, Path],
        split: Literal["train", "test"],
        **kwargs
    ):
        self.max_num = kwargs.get("max_num", -1)
        self.num = 0
        self.repo = kwargs.get("repo", "all")
        self.down_sample = kwargs.get("down_sample", False)
        downsample_ids = []
        if "deepcodebench" in kwargs["version"] and self.down_sample and split == "train":
            downsample_ids = self.get_downsample_ids(dataset_path)
        self.data_list = []
        for version in kwargs["version"]:
            version_folder = Path(dataset_path) / version
            jsonl_path = version_folder / f"{version}_{split}.jsonl"
            if jsonl_path.exists():
                with open(str(jsonl_path), "r", encoding="utf-8") as f:
                    for json_line in f:
                        if json_line:
                            data = json.loads(json_line)
                            if version == "deepcodebench":
                                if downsample_ids and data["id"] in downsample_ids:
                                    self.data_list.append((data, version))
                                elif not downsample_ids:
                                    self.data_list.append((data, version))
                            else:
                                self.data_list.append((data, version))
        self.iterator = iter(self.data_list)
    
    def get_downsample_ids(self, dataset_path: Union[str, Path]) -> Set[str]:
        with open(str(Path(dataset_path) / "deepcodebench/downsample.json")) as f:
            downsample = json.load(f)
        downsample_ids = []
        for ids in downsample.values():
            downsample_ids += ids
        return set(downsample_ids)
    
    def __iter__(self):
        return self
    
    def __next__(self) -> Question:
        while True:
            item = next(self.iterator)
            item, version = item
            if version == "deepcodebench":
                item = self.deepcodebench2question(item=item)
            else:
                item = self.langcodebench2question(item=item)
            if self.repo != "all":
                if self.repo == item["repo"]:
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
            "repo": item["metadata"]["repo"].split("/")[-1].split(".")[0],
            "base_commit": item["base_commit"],
            "id": item["id"]
        }
        return deepcodebench_data
    
    def langcodebench2question(self, item: Dict):
        deepcodebench_data = {
            "question": item["question"],
            "answer": item["answer"],
            "facts": item["facts"],
            "nodes": item["nodes"],
            "metadata": item["metadata"],
            "instance_id": item["instance_id"],
            "repo": item["metadata"]["repo_url"].split("/")[-1],
            "base_commit": item["base_commit"],
            "id": item["id"]
        }
        return deepcodebench_data