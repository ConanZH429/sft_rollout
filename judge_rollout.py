import os
os.environ["MSYS_BASH"] = r"PATH TO MSYS BASH.EXE"
os.environ["USER"] = "zhouhang"
import argparse
import time
import asyncio
import hydra
from threading import Thread
from pathlib import Path
from sft_judge.engine import JudgeEngine

@hydra.main(config_path="sft_judge/config", config_name="judge", version_base=None)
def main(config):
    config.judge.llm.api_key = ""
    
    name = "mixadd_glm5_tool2_0317"  # debug
    config.judge.parallel_n = 40

    def run():
        async def judge():
            engine = JudgeEngine(config)
            trajectory_folder = Path(f"rollout/{name}/trajectory")
            await engine.judge(trajectory_folder)
        asyncio.run(judge())
    
    start = time.time()
    t = Thread(target=run)
    t.start()
    t.join()
    print(time.time() - start)

if __name__ == "__main__":
    start = time.time()
    main()
    print(time.time() - start)