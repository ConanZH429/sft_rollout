import os
import sys
import time
import asyncio
import subprocess
import threading
import traceback
import platform
from pathlib import Path

from typing import Dict, Any

# check platform
os_name = platform.system().lower()

if "windows" in os_name:
    os.environ["MSYSTEM"] = "MINGW64"
    os.environ["LANG"] = "en_US.UTF-8"
    info = r"""[Info] The code runs on the Windows environment. Since some tools use Linux commands, please download and install MSYS2, then install the dependencies required by the tools in the MSYS MINGW64 environment using the following commands:
pacman -Syu
pacman -S mingw-w64-x86_64-ripgrep
pacman -S python
pacman -S mingw-w64-x86_64-python-pip
pip install jedi
Then set the environment variable MSYS_BASH to the absolute path of bash.exe in MSYS2 (the default installation path is generally C:\msys64\usr\bin\bash.exe).""".strip()
    print(info)
    msys_bash_path = os.environ.get("MSYS_BASH", None)
    if not msys_bash_path:
        info = """[Error] You must set the environment variable MSYS_BASH to the absolute path of bash.exe in MSYS2 to run on the Windows environment."""
        print(info)
        exit(0)
    else:
        msys_bash_path = Path(msys_bash_path)
        if not msys_bash_path.exists():
            info = f"""[Error] The absolute path of bash.exe {str(msys_bash_path)} dosn't exists."""
            print(info)
            exit(0)

    msys_bash_path = Path(os.environ.get("MSYS_BASH"))

END_FLAG = "[EXECUTE_CMD_END]"

def winpath2linux(windows_abs_path: str | Path) -> str:
    """
    将 Windows 绝对路径转换为 Linux 格式的相对路径（处理盘符）
    :param windows_abs_path: Windows 绝对路径（字符串或 Path 对象）
    :return: Linux 格式相对路径字符串
    """
    # 1. 转换为 Path 对象，方便统一处理
    win_path = Path(windows_abs_path)
    
    # 2. 验证是否为 Windows 绝对路径（避免无效输入）
    if not win_path.is_absolute():
        win_path = win_path.resolve()
    
    # 3. 提取盘符并处理（C: -> c，去除冒号，转为小写）
    drive = win_path.drive  # 提取结果：'C:' 或 'D:'
    if not drive:
        raise ValueError("该 Windows 路径无有效盘符")
    processed_drive = drive[:-1].lower()  # 去除冒号并小写：'C:' -> 'c'
    
    # 4. 提取盘符后的路径部分，并转换为 Linux 分隔符格式
    # parts 会拆分路径为元组（例：C:\Users\Test -> ('C:', '\\', 'Users', 'Test')）
    # 跳过前 2 个元素（盘符和根目录反斜杠），拼接剩余部分
    path_parts_after_drive = win_path.parts[1:]
    # 用 Linux 斜杠拼接路径部分
    linux_path_part = "/".join(path_parts_after_drive)
    
    # 5. 拼接处理后的盘符和 Linux 路径部分，得到最终结果
    linux_relative_path = f"/{processed_drive}/{linux_path_part}"
    
    return linux_relative_path
    

class WindowsMSYS2Terminal:
    def __init__(self):
        self.process = subprocess.Popen(
            [
                msys_bash_path,
                '--login',
                '-i'
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            encoding='utf-8',
            errors='ignore',
            shell=False,  # 关键：禁用 shell=True，避免 cmd.exe 干扰参数解析
            # 可选：添加创建新窗口标识（Windows 特有），方便查看交互终端
            creationflags=0
        )
        
        self.lock = threading.Lock()
        self.stdout_buffer = []
        self.stderr_buffer = []
        
        self.stdout_thread = threading.Thread(target=self._read_stream_raw, args=(self.process.stdout, self.stdout_buffer, "stdout"), daemon=True)
        self.stderr_thread = threading.Thread(target=self._read_stream_raw, args=(self.process.stderr, self.stderr_buffer, "stderr"), daemon=True)
        
        self.stdout_thread.start()
        self.stderr_thread.start()
    
    def _read_stream_raw(self, stream, buffer, stram_name):
        """原始字节流读取（无缓冲），逐字符读取，避免行缓冲丢失内容"""
        try:
            while self.process and self.process.poll() is None:
                char = stream.read(1)
                if char:
                    with self.lock:
                        buffer.append(char)
                else:
                    continue
        except Exception as e:
            print(f"\n读取 {stram_name} 失败：{str(e)}")
    
    def _find_prompt(self, content: str):
        """从完整内容中查找提示符"""
        start_index = content.rfind(END_FLAG)
        if start_index == -1:
            return False, content
        else:
            return True, content[:start_index]
    
    def _get_buffer_content(self, buffer) -> str:
        """安全获取并清空缓冲区内容"""
        with self.lock:
            content = ''.join(buffer)
            buffer.clear()
        # 换行符，统一为\n
        content = content.replace('\r\n', '\n').replace('\r', '\n')
        return content
    
    def format_error_output(self, error_output: str):
        error_output_list = error_output.split("\n")
        for i in range(len(error_output_list)):
            if END_FLAG in error_output_list[i]:
                break
        i += 1
        error_info_list = []
        while i < len(error_output_list) and "MINGW64" not in error_output_list[i] and "\x07" not in error_output_list[i]:
            error_info_list.append(error_output_list[i])
            i += 1
        error_info = "\n".join(error_info_list)
        error_info.strip()
        return error_info
    
    async def execute_command(self, command: str):
        """执行命令，动态等待完成"""
        
        # 拼接结束标志
        command = f"{command}; echo {END_FLAG}"
        sleep_time = 1 if command.startwith("cp") or command.startwith("rm") else 0.1
        
        if self.process.poll() is not None:
            raise RuntimeError("[msys2 terminal] Terminal has been shutdown.")
        
        try:
            # 清空之前的缓冲区
            self._get_buffer_content(self.stdout_buffer)
            self._get_buffer_content(self.stderr_buffer)
            
            # 发送命令（gbk编码适配Windows CMD）
            self.process.stdin.write(f"{command}\n")
            self.process.stdin.flush()
            print(f"[msys2 terminal] Send command：{command}")
            
            all_output = ""
            
            while True:
                new_output = self._get_buffer_content(self.stdout_buffer)
                all_output += new_output
                
                found, valid_output = self._find_prompt(all_output)
                valid_output = valid_output.strip()
                
                if found:
                    error_output = self._get_buffer_content(self.stderr_buffer)
                    error_output = self.format_error_output(error_output)
                    
                    return {
                        "stdout": valid_output,
                        "stderr": error_output,
                        "failed_reason": ""
                    }

                await asyncio.sleep(sleep_time)
                
        except Exception as e:
            return {
                "stdout": "",
                "stderr": "",
                "failed_reason": str(traceback.format_exc())
            }
    
    async def close(self):
        """关闭进程，释放资源"""
        if self.process and self.process.poll() is None:
            self.process.stdin.write("exit\n")
            self.process.stdin.flush()
            await asyncio.sleep(0.5)
            self.process.terminate()
            self.process.wait(timeout=5)
            print("[msys2 terminal] Terminal closed.")

class LinuxBashTerminal:
    def __init__(self):
        # Linux 下启动交互式 bash
        self.process = subprocess.Popen(
            [
                '/bin/bash',
                '-i',  # 交互式模式
                '-l'   # 登录模式，加载环境变量
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            encoding='utf-8',  # Linux 默认 utf-8
            errors='ignore',
            shell=False,       # Linux
            # Linux 进程创建标志
            preexec_fn=os.setsid
        )
        
        self.lock = threading.Lock()
        self.stdout_buffer = []
        self.stderr_buffer = []
        
        self.stdout_thread = threading.Thread(target=self._read_stream_raw, args=(self.process.stdout, self.stdout_buffer, "stdout"), daemon=True)
        self.stderr_thread = threading.Thread(target=self._read_stream_raw, args=(self.process.stderr, self.stderr_buffer, "stderr"), daemon=True)
        
        self.stdout_thread.start()
        self.stderr_thread.start()
    
    def _read_stream_raw(self, stream, buffer, stram_name):
        """原始字节流读取（无缓冲），逐字符读取，避免行缓冲丢失内容"""
        try:
            while self.process and self.process.poll() is None:
                char = stream.read(1)
                if char:
                    with self.lock:
                        buffer.append(char)
                else:
                    continue
        except Exception as e:
            print(f"\n读取 {stram_name} 失败：{str(e)}")
    
    def _find_prompt(self, content: str):
        """从完整内容中查找提示符"""
        start_index = content.rfind(END_FLAG)
        if start_index == -1:
            return False, content
        else:
            return True, content[:start_index]
    
    def _get_buffer_content(self, buffer) -> str:
        """安全获取并清空缓冲区内容"""
        with self.lock:
            content = ''.join(buffer)
            buffer.clear()
        # 换行符，统一为\n
        content = content.replace('\r\n', '\n').replace('\r', '\n')
        return content
    
    def format_error_output(self, error_output: str):
        error_output_list = error_output.split("\n")
        for i in range(len(error_output_list)):
            if END_FLAG in error_output_list[i]:
                break
        i += 1
        error_info_list = []
        while i < len(error_output_list) and "MINGW64" not in error_output_list[i] and "\x07" not in error_output_list[i]:
            error_info_list.append(error_output_list[i])
            i += 1
        error_info = "\n".join(error_info_list)
        error_info.strip()
        return error_info
    
    async def execute_command(self, command: str) -> Dict[str, str]:
        """执行命令，动态等待完成"""
        if self.process.poll() is not None:
            raise RuntimeError("[msys2 terminal] Terminal has been shutdown.")
        
        try:
            # 清空之前的缓冲区
            self._get_buffer_content(self.stdout_buffer)
            self._get_buffer_content(self.stderr_buffer)
            
            # 发送命令（gbk编码适配Windows CMD）
            self.process.stdin.write(f"{command}\n")
            self.process.stdin.flush()
            print(f"[msys2 terminal] Send command：{command}")
            
            all_output = ""
            
            while True:
                new_output = self._get_buffer_content(self.stdout_buffer)
                all_output += new_output
                
                found, valid_output = self._find_prompt(all_output)
                valid_output = valid_output.strip()
                
                if found:
                    error_output = self._get_buffer_content(self.stderr_buffer)
                    error_output = self.format_error_output(error_output)
                    
                    return {
                        "stdout": valid_output,
                        "stderr": error_output,
                        "failed_reason": ""
                    }

                await asyncio.sleep(0.1)
                
        except Exception as e:
            return {
                "stdout": "",
                "stderr": "",
                "failed_reason": str(traceback.format_exc())
            }
    
    async def close(self):
        """关闭进程，释放资源"""
        if self.process and self.process.poll() is None:
            self.process.stdin.write("exit\n")
            self.process.stdin.flush()
            await asyncio.sleep(0.5)
            self.process.terminate()
            self.process.wait(timeout=5)
            print("[msys2 terminal] Terminal closed.")

class LinuxShellTerminal:
    def __init__(self, cwd: Path | str):
        self.cwd = str(Path(cwd).resolve())

    async def execute_command(self, command: str) -> Dict[str, str]:
        print(f"[shell] Send command：{command}")
        try:
            process = await asyncio.create_subprocess_shell(
                command,
                cwd=self.cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout_bytes, stderr_bytes = await process.communicate()
            
            stdout = stdout_bytes.decode("utf-8", errors="ignore").strip()  # ignore处理特殊字符
            stderr = stderr_bytes.decode("utf-8", errors="ignore").strip()
            
            return {
                "stdout": stdout,
                "stderr": stderr,
                "failed_reason": ""
            }
        except Exception as e:
            return {
                "stdout": "",
                "stderr": "",
                "failed_reason": str(traceback.format_exc())
            }
    
    
    
    async def close(self):
        pass


# class LinuxShellOutputTerminal(LinuxShellTerminal):
#     def __init__(self, cwd: Path | str):
#         self.cwd = str(Path(cwd).resolve())

#     async def _execute_command(self, command: str) -> Dict[str, str]:
#         # 初始化保存变量
#         output = ""
        
#         try:
#             process = await asyncio.create_subprocess_shell(
#                 command,
#                 cwd=self.cwd,
#                 stdout=asyncio.subprocess.PIPE,
#                 stderr=asyncio.subprocess.STDOUT
#             )
            
#             # 实时读取并保存输出
#             while True:
#                 line_bytes = await process.stdout.readline()
#                 if not line_bytes and process.returncode is not None:
#                     break
                
#                 if line_bytes:
#                     # 解码并去除换行符
#                     line = line_bytes.decode("utf-8", errors="ignore").rstrip()
#                     # 1. 实时打印
#                     print(f"[shell out] {line}")
#                     # 2. 追加到保存变量（加换行符还原格式）
#                     output += line + "\n"

#             return_code = await process.wait()
            
#             return output
        
#         except Exception as e:
#             return str(e)
    
#     async def execute_command(self, command: str) -> Dict[str, str]:
#         print(f"[shell] Send command：{command}")
        
#         output = await asyncio.wait_for(
#             self._execute_command(command=command),
#             timeout=30*60
#         )
        
#         return output

class LinuxShellOutputTerminal(LinuxShellTerminal):
    def __init__(self, cwd: Path | str, env_vars: Dict = {}):
        self.cwd = str(Path(cwd).resolve())
        # 保存进程引用，便于后续清理
        self.current_process = None
        self.env_vars = env_vars

    async def _execute_command(self, command: str) -> str:
        # 初始化保存变量
        output = ""
        self.current_process = None  # 重置进程引用
        
        try:
            current_env = os.environ.copy()
            for key, value in self.env_vars.items():
                current_env[key] = value
            process = await asyncio.create_subprocess_shell(
                command,
                cwd=self.cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,  # 将stderr重定向到stdout
                stdin=asyncio.subprocess.DEVNULL,   # 关闭标准输入，避免阻塞
                env=current_env
            )
            self.current_process = process  # 保存进程引用
            
            # 实时读取并保存输出
            while True:
                # 使用超时读取，避免无限等待
                try:
                    line_bytes = await asyncio.wait_for(
                        process.stdout.readline(),
                        timeout=5.0  # 每行读取超时，防止卡死
                    )
                except asyncio.TimeoutError:
                    # 读取超时，检查进程是否还在运行
                    if process.returncode is not None:
                        break
                    continue
                
                if not line_bytes:
                    break
                
                # 解码并去除换行符
                line = line_bytes.decode("utf-8", errors="ignore").rstrip()
                # 1. 实时打印
                print(f"[shell out] {line}")
                # 2. 追加到保存变量（加换行符还原格式）
                output += line + "\n"

            return output
        
        except Exception as e:
            # 异常时确保进程被终止
            self._cleanup_process()
            return f"Command execution error: {str(e)}"
        finally:
            # 无论是否异常，最终都清理资源
            self._cleanup_process()

    def _cleanup_process(self):
        """清理进程资源，确保子进程被终止且管道关闭"""
        if self.current_process:
            process = self.current_process
            try:
                # 如果进程还在运行，强制终止
                if process.returncode is None:
                    process.terminate()  # 先尝试优雅终止
                    # 立即调用wait，避免僵尸进程
                    # 这里用asyncio.create_task，因为这是同步方法
                    asyncio.create_task(process.wait())
            except ProcessLookupError:
                # 进程已不存在，忽略
                pass
            except Exception as e:
                print(f"Warning: Failed to cleanup process: {e}", file=sys.stderr)
            finally:
                # 重置进程引用
                self.current_process = None

    async def execute_command(self, command: str) -> str:
        print(f"[shell] Send command：{command}")
        
        try:
            output = await asyncio.wait_for(
                self._execute_command(command=command),
                timeout=60*60  # 60分钟超时
            )
            return output
        except asyncio.TimeoutError:
            # 超时处理：终止进程并返回超时信息
            self._cleanup_process()
            error_msg = f"Command timeout (60min): {command}"
            print(f"[shell error] {error_msg}")
            return error_msg
        finally:
            # 最终确保清理
            self._cleanup_process()

async def test_terminal():
    terminal = LinuxShellOutputTerminal(cwd="/home/xuelang/data/formatted_repos/transformers")
    
    command = "pwd"
    result = await terminal.execute_command(command)
    print(result)
    
    command = "python /home/zhouhang/sft_rollout/sft_rollout/tools/opencode_tools/tools/grep.py --pattern fast.*buffer"
    result = await terminal.execute_command(command)
    print(result)
    
    command = "python /home/zhouhang/sft_rollout/sft_rollout/tools/opencode_tools/tools/read.py --filePath src/transformers/testing_utils.py"
    result = await terminal.execute_command(command)
    print(result)
    
    command = "python /home/zhouhang/sft_rollout/sft_rollout/tools/opencode_tools/tools/grep.py --pattern fast.*buffer --include '*'"
    result = await terminal.execute_command(command)
    print(result)
    
    print

if __name__ == "__main__":
    asyncio.run(test_terminal())