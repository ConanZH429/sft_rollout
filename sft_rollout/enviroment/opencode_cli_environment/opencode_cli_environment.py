from pathlib import Path
import json
import shlex
import os

from ..local_enviroment import LocalEnvironment
from ..terminal import LinuxShellOutputTerminal, LinuxShellTerminal
from ...type import Question

from typing import Dict


class OpenCodeCLIEnvironment(LocalEnvironment):
    def __init__(
        self,
        data: Question,
        **kwargs
    ):
        super().__init__(data=data, **kwargs)
        self.provider = kwargs.get("provider", "DeepSeek")
        self.model = kwargs.get("model", "deepseek_reasoner")
        self.litellm_host = kwargs["litellm_host"]
        self.litellm_port = kwargs["litellm_port"]
        self.opencode_config_path = kwargs["opencode_config_path"]
        self.user_prompt_mode = kwargs["user_prompt_mode"]
        with open("sft_rollout/enviroment/opencode_cli_environment/output_format.md", "r", encoding="utf-8") as f:
            self.output_format = f.read()
        with open("sft_rollout/enviroment/opencode_cli_environment/guideline.md", "r", encoding="utf-8") as f:
            self.guideline = f.read()
    
    async def reset(self):
        await super().reset()
        cwd = self.terminal.cwd
        await self.terminal.close()
        self.terminal = LinuxShellOutputTerminal(cwd=cwd, env_vars={
            "OPENCODE_CONFIG": str(Path(self.opencode_config_path).resolve()),
        })
    
    async def modify_config(self, config):
        # 修改OPENCODE_CONFIG
        with open(str(self.opencode_config_path), "r", encoding="utf-8") as f:
            opencode_config = json.load(f)
        opencode_config["agent"]["plan"]["steps"] = config.rollout.max_step
        opencode_config["agent"]["plan"]["temperature"] = config.env.temperature
        opencode_config["agent"]["plan"]["model"] = f"{config.env.provider}/{config.env.model}"
        opencode_config["provider"]["litellm"]["options"]["baseURL"] = f"http://{self.litellm_host}:{self.litellm_port}/v1"
        with open(str(self.opencode_config_path), "w", encoding="utf-8") as f:
            json.dump(opencode_config, f, indent=4, ensure_ascii=False)
    
    async def run(self, query: str) -> Dict:
        if self.user_prompt_mode == "ori":
            question = query
        elif self.user_prompt_mode == "format":
            question = self.output_format.format(question=query)
        elif self.user_prompt_mode == "guideline":
            question = self.guideline.format(question=query)
        opencode_cmd = f"opencode run --model {self.provider}/{self.model} --format json {shlex.quote(question)}"
        result = await self.terminal.execute_command(opencode_cmd)
        return result