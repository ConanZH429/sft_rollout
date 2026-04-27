import time
import json
import aiofiles
from copy import deepcopy
from pathlib import Path
from ..tools.swe_tools.swe_tools import build_cmd
from .enviroment import Environment
from .terminal import WindowsMSYS2Terminal, winpath2linux
from .terminal import LinuxShellTerminal

from ..type import Question, ToolCall, ToolResult
from typing import Dict

def post_process_grep_output(content: str, arguments: Dict, repo_name: str):
    content = content.replace("\\", "/")
    if "path" in arguments:
        path = arguments["path"]
        path_parts = path.split("/")
        if not path_parts[0]:
            path_parts = path_parts[1:]
        if not path_parts[-1]:
            path_parts = path_parts[:-1]
        drive = path_parts[0]
        drive = drive.upper()
        win_path = f"{drive}:/{'/'.join(path_parts[1:])}"
        content = content.replace(win_path, path)
    else:
        content = content.replace("\n./", f"\n/{repo_name}/")
        if content.startswith("./"):
            content = f"/{repo_name}/" + content[2:]
    return content

class LocalEnvironment(Environment):
    def __init__(
        self,
        data: Question,
        **kwargs
    ):
        super().__init__(data=data, **kwargs)
        self.container_len = 10
        self.tool_name = kwargs.get("tool_name", "opencode_tools")
        self.repo_folder = Path(kwargs["repo_folder"]).resolve()
        if not self.repo_folder.exists():
            raise Exception(f"The repo folder {str(self.repo_folder)} does not exists")
        self.mirror_folder = Path(kwargs["mirror_folder"]).resolve()
        self.project_folder = Path.cwd()
        self.tools_folder = Path(f"sft_rollout/tools/{self.tool_name}/tools")
        self.remote_tools_folder: Path = self.repo_folder / "tools"
        self.repo_workspace_folder = self.repo_folder / self.repo_name
        self.platform = kwargs.get("platform", "windows")
        self.terminal = WindowsMSYS2Terminal() if self.platform == "windows" else \
            LinuxShellTerminal(cwd="") if self.platform == "linux" else None
        
        # 命令中/repo_name开头的绝对路径->盘符开头的绝对路径
        # 结果中盘符开头的绝对路径->/repo开头的绝对路径
        if self.platform == "windows":
            self.repo_folder_str: str = winpath2linux(self.repo_folder) # /d/Document/...
        else:
            self.repo_folder_str: str = str(self.repo_folder.resolve())
    
    async def reset(self):
        await super().reset()
        # await self.upload_tools()
        await self.init_terminal()
    
    async def upload_tools(self):
        self.remote_tools_folder.mkdir(exist_ok=True)
        for tool_script in self.tools_folder.glob("*.py"):
            async with aiofiles.open(str(tool_script), "r", encoding="utf-8") as f:
                tool = await f.read()
            async with aiofiles.open(self.remote_tools_folder / f"{tool_script.name}", "w", encoding="utf-8") as f:
                await f.write(tool)
    
    async def windows_make_mirror(self) -> str:
        linux_workspace_folder = winpath2linux(self.repo_workspace_folder)
        self.mirror_container_folder = self.mirror_folder / self.trajectory_id[:self.container_len]
        self.mirror_repo_workspace_folder = self.mirror_container_folder / self.repo_name
        linux_mirror_container_folder = winpath2linux(self.mirror_container_folder)
        linux_mirror_repo_workspace_folder = winpath2linux(self.mirror_repo_workspace_folder)
        mkdir_result = await self.terminal.execute_command(f"mkdir {linux_mirror_container_folder}")        # mkdir container
        cp_result = await self.terminal.execute_command(f"cp -r {linux_workspace_folder} {linux_mirror_repo_workspace_folder}")
        return linux_mirror_repo_workspace_folder
    
    async def linux_make_mirror(self) -> str:
        linux_workspace_folder = str(self.repo_workspace_folder)
        self.mirror_container_folder = self.mirror_folder / self.trajectory_id[:self.container_len]
        self.mirror_repo_workspace_folder = self.mirror_container_folder / self.repo_name
        linux_mirror_container_folder = str(self.mirror_container_folder.resolve())
        linux_mirror_repo_workspace_folder = str(self.mirror_repo_workspace_folder.resolve())
        mkdir_result = await self.terminal.execute_command(f"mkdir {linux_mirror_container_folder}")        # mkdir container
        cp_result = await self.terminal.execute_command(f"cp -r {linux_workspace_folder} {linux_mirror_repo_workspace_folder}")
        self.terminal.cwd = linux_mirror_repo_workspace_folder
        return linux_mirror_repo_workspace_folder
    
    async def init_terminal(self):
        linux_mirror_repo_workspace_folder = await self.windows_make_mirror() if self.platform == "windows" else await self.linux_make_mirror()
        cd_result = await self.terminal.execute_command(f"cd {linux_mirror_repo_workspace_folder}; pwd")
        if cd_result["stdout"] != linux_mirror_repo_workspace_folder:
            info = f"must enter the workspace folder first. Now at {cd_result['stdout']}"
            print(info)
            raise Exception(info)
        checkout_result = await self.terminal.execute_command(f"git stash; git checkout {self.base_commit}")
        commit_hash = await(self.terminal.execute_command(f"git rev-parse HEAD"))
        if commit_hash["stdout"] != self.base_commit:
            info = f"must checkout to {self.base_commit}, but now is at {commit_hash['stdout']}"
            print(info)
            raise Exception(info)
    
    async def close(self):
        if self.platform == "windows":
            linux_mirror_container_folder = winpath2linux(self.mirror_container_folder)
        else:
            linux_mirror_container_folder = str(self.mirror_container_folder.resolve())
        
        if not linux_mirror_container_folder.startswith(f"{self.mirror_container_folder}"):
            raise ValueError(f"You can NOT remove the directory {linux_mirror_container_folder}")
        rm_result = await self.terminal.execute_command(f"rm -rf {linux_mirror_container_folder}")
        await self.terminal.close()
    
    async def custom_run_tool(self, tool_call: ToolCall) -> ToolResult:
        raise Exception("No custom run tool")
        return
        print(f"[run tool][{tool_call.name}] {json.dumps(tool_call.arguments, ensure_ascii=False) if isinstance(tool_call, ToolCall) else tool_call.function.arguments}")
        start = time.time()
        arguments = deepcopy(tool_call.arguments)
        
        # 命令中/repo_name开头的绝对路径->盘符开头的绝对路径
        # arguments中path的开头应该已经存在 / 表示根目录
        if tool_call.name == "get_repo_structure":
            if "repo_path" in arguments:
                arguments["repo_path"] = f"{self.repo_folder_str}{arguments['repo_path']}"
        elif tool_call.name in {"glob", "grep", "list_files", "search_content", "read"}:
            if "path" in arguments:
                arguments["path"] = f"{self.repo_folder_str}{arguments['path']}"
        elif tool_call.name == "lsp":
            if "file" in arguments:
                arguments["file"] = f"{self.repo_folder_str}{arguments['file']}"
        elif tool_call.name == "execute_bash":
            if "/workspace" in arguments["command"]:
                arguments["command"] = arguments["command"].replace("/workspace", f"{self.app_folder_str}/workspace")
        
        cmd = build_cmd(tool_call.name, remote_tools_dir=str(winpath2linux(self.remote_tools_folder)), parameters=arguments)
        
        start = time.time()
        result: Dict = await self.terminal.execute_command(cmd)
        
        if tool_call.name == "search_content":
            result["stdout"] = post_process_grep_output(result["stdout"], arguments, self.repo_name)
        
        # 结果中盘符开头的绝对路径->/repo_name开头的绝对路径
        result["stdout"] = result["stdout"].replace(self.app_folder_str, "")
        result["stderr"] = result["stderr"].replace(self.app_folder_str, "")
        
        if result["failed_reason"]:
            print(f"[run tool][{tool_call.name}]\n{result['failed_reason']}")
            return ToolResult(
                tool_call=tool_call,
                succeed=False,
                failed_reason=result["failed_reason"]
            )
        else:
            tool_result = await self.format_tool_result(stdout=result["stdout"], stderr=result["stderr"])
            if len(tool_result) > 1000:
                print(f"[run tool][{tool_call.name}]\n{tool_result[:1000]}\n<collapse content.....>")
            else:
                print(f"[run tool][{tool_call.name}]\n{tool_result}")
            return ToolResult(
                tool_call=tool_call,
                tool_result=tool_result,
                time=time.time() - start,
                succeed=True,
            )