import time
import json
from copy import deepcopy

from ..tools.opencode_tools import build_cmd
from .local_enviroment import LocalEnvironment
from .terminal import WindowsMSYS2Terminal, winpath2linux
from ..type import Question, ToolCall, ToolResult
from typing import Dict, Tuple

def transform_path2reletive(tool_name: str, arguments: Dict) -> Tuple[Dict, str]:
    msg = ""
    if "path" in arguments:
        path: str = arguments["path"]
        if path.startswith("/"):
            msg = f"The `path` parameter can not be absolute path start with '/' (received {path}).\nThe `path` parameter is automatically converted to the relative path {path.strip('/')}"
            path = path.lstrip('/')
            arguments["path"] = path
            
    if tool_name == "read" and "filePath" in arguments:
        file_path: str = arguments["filePath"]
        if file_path.startswith("/"):
            msg = f"The `path` parameter can not be absolute path start with '/' (received {file_path}).\nThe `path` parameter is automatically converted to the relative path {file_path.strip('/')}"
            file_path = file_path.lstrip('/')
            arguments["filePath"] = file_path
    
    return arguments, msg

class LocalEnvironmentOpenCode(LocalEnvironment):
    
    async def custom_run_tool(self, tool_call: ToolCall) -> ToolResult:
        print(f"[run tool][{tool_call.name}] {json.dumps(tool_call.arguments, ensure_ascii=False) if isinstance(tool_call, ToolCall) else tool_call.function.arguments}")
        start = time.time()
        arguments = deepcopy(tool_call.arguments)
        msg = ""
        
        # 转化命令为相对路径
        if self.platform == "windows":
            arguments, msg = transform_path2reletive(tool_call.name, arguments)
        
        if self.platform == "windows":
            cmd = build_cmd(tool_call.name, tools_dir=str(winpath2linux(self.tools_folder)), parameters=arguments)
        else:
            cmd = build_cmd(tool_call.name, tools_dir=str(self.tools_folder.resolve()), parameters=arguments)
        
        start = time.time()
        result: Dict = await self.terminal.execute_command(cmd)
        
        if result["failed_reason"]:
            print(f"[run tool][{tool_call.name}]\n{result['failed_reason']}")
            return ToolResult(
                cmd=cmd,
                tool_call=tool_call,
                succeed=False,
                failed_reason=result["failed_reason"]
            )
        else:
            tool_result = await self.format_tool_result(stdout=f"{msg}\n{result['stdout']}" if msg else result['stdout'], stderr=result["stderr"])
            print(f"[run tool][{tool_call.name}]\n{tool_result}")
            return ToolResult(
                cmd=cmd,
                tool_call=tool_call,
                tool_result=tool_result,
                time=time.time() - start,
                succeed=True,
            )