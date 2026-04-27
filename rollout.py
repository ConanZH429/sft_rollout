import argparse
import time
import asyncio
import hydra
from threading import Thread
from sft_rollout.engine import RolloutEngine

@hydra.main(config_path="sft_rollout/config", config_name="local_rollout", version_base=None)
def main(config):
    def run():
        async def generate():
            engine = RolloutEngine(config=config)
            await engine.generate()
        asyncio.run(generate())
    
    start = time.time()
    t = Thread(target=run)
    t.start()
    t.join()
    print(time.time() - start)

if __name__ == "__main__":
    start = time.time()
    main()
    print(time.time() - start)