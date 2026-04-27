import os
import time
import asyncio
import hydra
import argparse
from threading import Thread
from pathlib import Path
from sft_filter.engine import FilterEngine

@hydra.main(config_path="sft_filter/config", config_name="filter", version_base=None)
def main(config):
    config.filter_methods = ["sharegpt", "completion", "slow_reasoning", "tool_connect"]
    config.recall.args.recall_threshold = 1.0
    
    name = Path(config.task_run_folder).name
    
    def run():
        async def filter():
            engine = FilterEngine(config)
            await engine.filter(rollout_folder=f"rollout/{name}")
        asyncio.run(filter())
    
    start = time.time()
    t = Thread(target=run)
    t.start()
    t.join()
    print(time.time() - start)

if __name__ == "__main__":
    start = time.time()
    main()
    print(time.time() - start)