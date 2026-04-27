import argparse
import time
import asyncio
import hydra
from threading import Thread
from sft_rollout.engine import CursorCloudAgentEngine, RolloutEngine

@hydra.main(config_path="sft_rollout/config", config_name="local_eval_rollout", version_base=None)
def main(config):
    def run():
        async def generate():
            if config.agent.name == "CursorCloudAgent":
                engine = CursorCloudAgentEngine(config)
            else:
                engine = RolloutEngine(config=config)
            await engine.generate()
        asyncio.run(generate())
    
    t = Thread(target=run)
    t.start()
    t.join()

if __name__ == "__main__":
    start = time.time()
    main()
    print(time.time() - start)