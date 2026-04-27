import shlex

from ..local_enviroment import LocalEnvironment
from ..terminal import LinuxShellOutputTerminal
from ...type import Question

from typing import Dict

class ClaudeCodeCLIEnvironment(LocalEnvironment):
    def __init__(
        self,
        data: Question,
        **kwargs
    ):
        super().__init__(data=data, **kwargs)
        self.provider = kwargs.get("provider", "DeepSeek")
        self.model = kwargs.get("model", "deepseek_reasoner")
    
    async def reset(self):
        await super().reset()
        cwd = self.terminal.cwd
        await self.terminal.close()
        self.terminal = LinuxShellOutputTerminal(cwd=cwd)
    
    async def modify_config(self, config):
        self.max_step = config.rollout.max_step
        self.temperature = config.env.temperature
        print(f"[Warning] Claude Code 不支持通过配置文件修改温度，请直接修改litellm.yaml")
    
    async def run(self, query: str) -> Dict:
        opencode_cmd = f"claude -p --max-turns {self.max_step} {shlex.quote(query)}"
        result = await self.terminal.execute_command(opencode_cmd)
        return result