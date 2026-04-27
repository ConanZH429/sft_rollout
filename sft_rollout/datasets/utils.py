import itertools
from pathlib import Path
from .deepcodebench import DeepCodeBench
from .langcodebench import LangCodeBench

def get_datasets(config):
    if config.datasets.name == "deepcodebench":
        return DeepCodeBench(
            dataset_path=Path(config.datasets.path),
            split=config.datasets.split,
            **config.datasets.args
        )
    if config.datasets.name == "langcodebench":
        return LangCodeBench(
            dataset_path=Path(config.datasets.path),
            split=config.datasets.split,
            **config.datasets.args
        )