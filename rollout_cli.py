import argparse
import time
import asyncio
import hydra
from threading import Thread
from sft_rollout.engine import OpenCodeCLIRolloutEngine, ClaudeCodeCLIRolloutEngine

@hydra.main(config_path="sft_rollout/config", config_name="local_rollout_cli", version_base=None)
def main(config):
    def run():
        async def generate():
            if config.env.name == "OpenCodeCLI":
                engine = OpenCodeCLIRolloutEngine(config=config)
            elif config.env.name == "ClaudeCodeCLI":
                engine = ClaudeCodeCLIRolloutEngine(config=config)
            else:
                raise ValueError(f"[ERROR] CLI Environment {config.env.name} is not supported now.")
            await engine.generate()
        asyncio.run(generate())
    
    start = time.time()
    t = Thread(target=run)
    t.start()
    t.join()
    print(time.time() - start)

if __name__ == "__main__":
    main()