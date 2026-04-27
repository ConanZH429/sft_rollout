import uuid
import time
import asyncio
import traceback
import aiofiles
import json
from pathlib import Path
from copy import deepcopy
from ..tools.opencode_tools import build_cmd
from .enviroment import Environment

from swesandbox import get_global_segym_batch_client
from swesandbox import (
    SEGymClient,
    bash_cmd,
    terminate,
    upload_files,
    FileUnit,
    MessagePayload,
    ResultPayload,
)

from ..type import Question, ToolCall, ToolResult, EnvOutput
from typing import Dict, Tuple, List



class SandboxEnvironment(Environment):
    def __init__(
        self,
        data: Question,
        **kwargs,
    ):
        super().__init__(data=data)
        self.tool_name = kwargs.get("tool_name", "opencode_tools")
        self.sample_id = data.instance_id
        self.commit = data.base_commit
        self.repo = data.repo
        self.dataset = "dcbench"
        self.traj_id = kwargs.get("traj_id", uuid.uuid4().hex)
        self.tools_folder = Path(f"sft_rollout/tools/{self.tool_name}/tools")
        self.remote_tools_folder = kwargs.get("remote_tools_folder", "/tools")
        self.repo_folder = kwargs.get("repo_folder", "/app")
        self.repo_workspace_folder = f"{self.repo_folder}/{self.repo}"
        self.cd_repo = f"cd {self.repo_workspace_folder}"
        self.step_timeout = kwargs.get("step_timeout", 30)
    
    async def reset(self):
        await super().reset()
        await self.upload_tools()
        await self.checkout()
        # await self.test_sandbox()
    
    async def upload_tools(self) -> EnvOutput:
        start_time = time.time()
        file_units: list[FileUnit] = []
        for tool_script in self.tools_folder.glob("*"):
            async with aiofiles.open(str(tool_script), "r", encoding="utf-8") as f:
                tool = await f.read()
            remote_path = f"{self.remote_tools_folder}/{tool_script.name}"
            file_units.append(
                FileUnit(  # type: ignore[call-arg]
                    path=remote_path,
                    content=tool,
                )
            )
        
        for _ in range(5):
            try:
                payload = upload_files(
                    dataset=self.dataset,
                    sample_id=self.sample_id,
                    msg_id=await self._get_new_msg_id(),
                    traj_id=self.traj_id,
                    files=file_units,
                    timeout=self.step_timeout
                )
                await self._send_payload(payload)
                print(f"[environment] Upload tools succeed.")
            except:
                raise Exception(f"[environment] Upload tools failed.\n{traceback.format_exc()}")
    
    async def checkout(self):
        self._run_bash(f"{self.cd_repo}; git checkout {self.commit}", 100)
        result: ResultPayload = self._run_bash('git log -1 --format=%H', 100)
        commit_id = result.detail.stdout.strip()
        if commit_id != self.base_commit:
            raise Exception(f"[environment] Git checkout failed: {result.detail.stderr}")
    
    async def test_sandbox(self):
        import base64
        test_patch_b64 = base64.b64encode(self.test_patch.encode('utf-8')).decode('ascii')
        cmd_patch = (
            f"logger.debugf '%s\\n' '{test_patch_b64}' | base64 -d > test.patch && "
            "test -s test.patch || echo 'Empty patch file' > test.patch"
        )
        result = self._run_bash(cmd_patch, 100)
        if not result.success:
            print(f"[environment] Failed to write patch: {result.detail.stderr}")
        else:
            # 验证文件
            verify = self._run_bash("wc -l test.patch", 100)
            print(f"[environment] Patch file created: {verify.detail.stdout}")
            
            # 应用 patch
            apply_result = self._run_bash("git apply test.patch", 100)
            if apply_result.success:
                print("[environment] Patch applied successfully")
            else:
                print(f"[environment] Patch failed: {apply_result.detail.stderr}")
    
    def pre_process_arguments(self, name: str, arguments: Dict) -> Dict:
        if name in {"grep", "glob", "list"}:
            if "path" not in arguments:
                arguments["path"] = self.repo_workspace_folder
        return arguments
        
        
    async def custom_run_tool(self, tool_call: ToolCall) -> ToolResult:
        print(f"[run tool][{tool_call.name}] {json.dumps(tool_call.arguments, ensure_ascii=False) if isinstance(tool_call, ToolCall) else tool_call.function.arguments}")
        start = time.time()
        arguments = deepcopy(tool_call.arguments)
        
        arguments = self.pre_process_arguments(tool_call.name, arguments)
        
        cmd = build_cmd(tool_call.name, remote_tools_folder=self.remote_tools_folder, parameters=arguments)
        
        result = await self._run_bash(cmd)
        
        if result.success:
            return ToolResult(
                tool_call=tool_call,
                tool_result=self.format_tool_result(stdout=result.detail.stdout, stderr=result.detail.stderr),
                time=time.time() - start,
                succeed=True,
            )
        else:
            return ToolResult(
                tool_call=tool_call,
                tool_result=self.format_tool_result(stdout=result.detail.stdout, stderr=result.detail.stderr),
                time=time.time() - start,
                succeed=False,
                failed_reason=str(result.detail.error_type)
            )
    
    async def _run_bash(self, cmd: str, timeout: float = 300) -> ResultPayload:
        payload = bash_cmd(
            datase=self.dataset,
            sample_id=self.sample_id,
            msg_id=await self._get_new_msg_id(),
            traj_id=self.traj_id,
            cmd=cmd,
            timeout=timeout
        )
        result = await self._send_payload(payload)
        return result
    
    async def _send_payload(self, payload: MessagePayload) -> ResultPayload:
        client = get_global_segym_batch_client()
        # SEGymBatchClient 内部会把短时间内的多个 payload 聚合成一次 post_messages 调用
        result = client.send(payload)
        return result
    
    async def _get_new_msg_id(self) -> str:
        return uuid.uuid4().hex