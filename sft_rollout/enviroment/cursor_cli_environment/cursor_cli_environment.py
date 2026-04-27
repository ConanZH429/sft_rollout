from pathlib import Path
import shlex

from ..local_enviroment import LocalEnvironment
from ..terminal import LinuxShellOutputTerminal
from ...type import Question

from typing import Dict


class CursorCLIEnvironment(LocalEnvironment):
    def __init__(
        self,
        data: Question,
        **kwargs
    ):
        super().__init__(data=data, **kwargs)
        self.model = kwargs.get("model", "auto")
        self.api_key = kwargs["api_key"]
    
    async def reset(self):
        await super().reset()
        cwd = self.terminal.cwd
        await self.terminal.close()
        self.terminal = LinuxShellOutputTerminal(cwd=cwd)
    
    async def run(self, task: str) -> Dict:
        cursor_cmd = f"agent -p -f --api-key {self.api_key} --model {self.model} {shlex.quote(task)}"
        result = await self.terminal.execute_command(cursor_cmd)
        return result